"""The recorded Home of n1a-550-home-hoard-1225, shared by its recorded tests.

Recorded: server jsonlog/town-arrival 20261225-050537.664216966-turn21384023, the 05:05 visit of
n1-a life-550 (Lv50 Chaos Warrior, deepest 95F): the checkpoint's policy.pkl, its calibration
sidecar and the first 8 journal rows, unchanged (xz).  Row 7's response lines bring the whole Home
list (the ``knowledge`` answer: 240 stacks, with ``ego_id``); its board is the one asked.

``best-case-gear.json`` is the background worker's own answer (best_case_gear ``run``) to the job
loadout_worker ``compose_jobs`` makes on that board; ``python tests/home_hoard_1225_board.py``
writes it again (minutes).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import gzip
import io
import json
import lzma
import os
import sys
import time
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot.home_disposal import HOME_HISTORY_DIR_ENV
from hengbot.policy import staged_prompt_chain_matches
from hengbot.town_arrival_checkpoint import JOURNAL_FILE, POLICY_FILE
from replay_town_arrival import adopt_calibration, decisions, restore

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-home-hoard-1225"
ANSWER = FIXTURE / "best-case-gear.json"
HOME_LIST_ROW = 7


def recorded_home(directory: Path):
    """(policy, board) with the recorded Home list just read, its Home history kept in ``directory``
    (a history shared with another restored visit refuses to shrink, home_disposal)."""
    with mock.patch.dict(os.environ, {HOME_HISTORY_DIR_ENV: str(directory)}):
        return _recorded_home(directory)


def _recorded_home(directory: Path):
    visit = directory / "town-arrival"
    visit.mkdir()
    (visit / POLICY_FILE).write_bytes(lzma.decompress((FIXTURE / "policy.pkl.xz").read_bytes()))
    (visit / JOURNAL_FILE).write_bytes(gzip.compress(
        lzma.decompress((FIXTURE / "journal.jsonl.xz").read_bytes())))
    runtime = directory / "runtime"
    runtime.mkdir()
    policy = restore(visit, runtime)
    adopt_calibration(policy, FIXTURE / "calibration.json", runtime)
    steps = list(decisions(policy, visit, runtime))
    for _record, supply in steps[:HOME_LIST_ROW]:
        board = supply()
        with contextlib.redirect_stdout(io.StringIO()):
            key = policy.choose_key(board)
        if key:
            policy.confirm_key_posted(key)
            chain = policy.peek_staged_prompt_chain()
            if chain is not None and staged_prompt_chain_matches(chain, key):
                policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})
    return policy, policy.with_known_skill_exp(steps[HOME_LIST_ROW][1]())


def effects_run_out(policy, board):
    """The board once the timed resistances of the return from 95F have run out, with the arrival's
    character calibration: the background worker composes no job while they are shown (DECLARED:
    the one change to a recorded board here)."""
    adopt_calibration(policy, FIXTURE / "calibration.json", policy._character_calibration_path.parent)
    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: only the status bar's timed resistances end
    return replace(board, player=replace(board.player, status_bar=type(board.player.status_bar)(
        effect for effect in board.player.status_bar if not effect.startswith("resist_"))))


def main() -> None:
    from hengbot import best_case_gear, loadout_worker
    with TemporaryDirectory() as holder:
        policy, board = recorded_home(Path(holder))
        job = next(job for job in loadout_worker.compose_jobs(policy, effects_run_out(policy, board))
                   if job["mode"] == best_case_gear.MODE)
        started = time.monotonic()
        answer = best_case_gear.judge_owing_job(job, float(sys.argv[1]) if len(sys.argv) > 1 else 600.0)
        print("seconds", round(time.monotonic() - started, 1), "rounds", answer["rounds"],
              "complete", answer["complete"])
        if answer["complete"]:
            ANSWER.write_text(json.dumps(answer, sort_keys=True, indent=0) + "\n",
                              encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
