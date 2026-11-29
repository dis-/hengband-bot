"""Replay a town stop from an incident capture's town-arrival checkpoint.

An incident capture written since 2026-11-03 holds ``town-arrival/``
(hengbot.town_arrival_checkpoint): the policy pickled just before the first
decision of the town visit, the visit's journal (per decision: the response
lines delivered since the previous decision, the CLI timer latches, the
store-screen verification, the board, and what choose_key returned) and the
decision-log rows from the arrival on.  ``replay`` restores the policy and
decides every journalled board through the public ``choose_key``, comparing
key and reason with the journal (town_work_corpus.replay_window: it stops at
the first difference and acknowledges each matching key as posted).

    PYTHONPATH="src;tests;." python tests/replay_town_arrival.py <incident-capture-dir>

A journal that reached its cap stopped there (``journal-truncated.json``):
its rows still replay, and ``journal_truncated`` names the first decision
left out, so the stop itself is not among the replayed rows.

Not journalled: a key the executor refused and re-chose on the same board
(cli refuse_key_posting), and the CLI's own key rewrites (validate_read_key,
owner retirement) - compare the decision-log rows for those.  ``--live-flags``
applies those rewrites as the live CLI did (``cli_driver``): the soak runs
with ``--owner-retired-log-only`` and ``--in-store-shop-ops`` (linux_soak.py),
and without the forgiveness a long visit replays into
``town:blocked:owner-retired`` where the live bot went on.
"""
import tests  # noqa: F401  -- isolate runtime files before policy imports

import argparse
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from hengbot.cli import _consume_response_sequence, _handle_owner_retirement
from hengbot.latch_onset_capture import restore_checkpoint_bytes
from hengbot.model import parse_snapshot
from hengbot.policy import HengbotPolicy
from hengbot.runtime_paths import configured_home_history_dir, configured_runtime_dir
from hengbot.town_arrival_checkpoint import (
    DIRECTORY, JOURNAL_FILE, SIDECAR_DIRECTORY, TRUNCATED_FILE, policy_file, restore_runtime_files,
)
from hengbot.warrior_optimization import load_character_calibration
from town_work_corpus import replay_window


def journal(visit: Path) -> list[dict]:
    with gzip.open(visit / JOURNAL_FILE, "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def restore(visit: Path, scratch: Path | None = None) -> HengbotPolicy:
    """The arrival policy, reading the runtime files it read at the arrival.

    With ``scratch``, the character dump (not a runtime-directory file) is
    re-pointed there, and every captured runtime file is written to the
    restored policy's isolated locations.
    """
    policy = restore_checkpoint_bytes(HengbotPolicy, policy_file(visit).read_bytes())
    if scratch is not None:
        if policy._character_dump_path is not None:
            policy._character_dump_path = scratch / Path(policy._character_dump_path).name
        roots = tuple(root for root in (configured_runtime_dir(),
                                        configured_home_history_dir(), scratch)
                      if root is not None)
        restore_runtime_files(policy, visit, roots)
    return policy


def adopt_calibration(policy, recorded: Path, scratch: Path) -> None:
    """Read the character calibration recorded at the arrival.

    It lives only in its runtime file, under the live bot's path and tied to
    the live process's session id; without it the equipment optimizer answers
    calibration-required and every transaction's replay diverges.
    """
    policy._character_calibration_path = scratch / recorded.name
    policy._character_calibration_path.write_bytes(recorded.read_bytes())
    policy._calibration_session_id = load_character_calibration(
        policy._character_calibration_path).session_id
    policy._character_calibration = None
    policy._character_calibration_loaded = False


def decisions(policy, visit: Path, scratch: Path):
    """(recorded decision, board supplier) pairs for ``replay_window``."""
    for index, entry in enumerate(journal(visit)):
        def supply(entry=entry):
            inputs = [line + "\n" for line in entry["inputs"]]
            _consume_response_sequence(
                inputs, policy, lambda _key: True, policy._monrace_knowledge,
                parse_snapshots=False,
                knowledge_ledger_path=scratch / "knowledge.jsonl",
            )
            line = entry["line"] if entry["line"] is not None else entry["inputs"][-1]
            for name, value in entry["cli_latches"].items():
                setattr(policy, name, tuple(value) if isinstance(value, list) else value)
            policy.observe_store_screen(entry["store_screen_verified"])
            return parse_snapshot(json.loads(line), policy._monrace_knowledge)
        yield {"row": index, "key": entry["key"], "reason": entry["reason"]}, supply


def cli_driver(scratch: Path, *, owner_retired_log_only: bool = True):
    """The live CLI's rewrites after ``choose_key`` (cli.py main loop), for replay_window.

    ``validate_read_key`` then ``_handle_owner_retirement`` with the soak's
    ``--owner-retired-log-only`` (its log goes to ``scratch``).  The
    retirement observer compares the store visit before the decision, so the
    driver is called with the board the decision was made on.
    """
    args = SimpleNamespace(owner_retired_log_only=owner_retired_log_only,
                           decision_log=scratch / "bot-decisions.jsonl")

    def drive(policy, board, key):
        key = policy.validate_read_key(board, key)
        return _handle_owner_retirement(args, board, key, policy, drive.visit_before)

    drive.visit_before = None
    return drive


def live_decisions(policy, visit: Path, scratch: Path, driver):
    """``decisions`` with the store visit before each decision kept for ``driver``."""
    import copy
    for recorded, supply in decisions(policy, visit, scratch):
        def supply_live(supply=supply):
            board = supply()
            driver.visit_before = copy.copy(policy._store_visit)
            return board
        yield recorded, supply_live


def truncation(visit: Path) -> dict | None:
    """Where a journal that reached its cap stopped, or None."""
    path = visit / TRUNCATED_FILE
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def replay(capture: Path, live_flags: bool = False):
    """Restore the capture's arrival policy and replay its visit."""
    visit = capture / DIRECTORY
    with TemporaryDirectory(prefix="town-arrival-replay-") as raw:
        policy = restore(visit, Path(raw))
        calibration = visit / SIDECAR_DIRECTORY / "_character_calibration_path"
        if calibration.is_file():
            adopt_calibration(policy, calibration, Path(raw))
        if live_flags:
            policy._in_store_ops_enabled = True
            driver = cli_driver(Path(raw))
            result = replay_window(capture.name, policy,
                                   live_decisions(policy, visit, Path(raw), driver), driver)
        else:
            result = replay_window(capture.name, policy, decisions(policy, visit, Path(raw)))
    result.journal_truncated = truncation(visit)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("capture", type=Path, help="incident-captures/<stamp>-<kind>")
    parser.add_argument("--live-flags", action="store_true",
                        help="apply the soak CLI's --owner-retired-log-only/--in-store-shop-ops")
    options = parser.parse_args()
    result = replay(options.capture, options.live_flags)
    print(json.dumps(result.__dict__, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
