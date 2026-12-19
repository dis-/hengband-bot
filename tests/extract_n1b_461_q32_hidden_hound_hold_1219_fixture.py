"""Freeze n1-b life-461's Quest 32 stop: the hold on the stair [19,4] for a fire hound that hid.

Source: n1-b life-461 (Golem Magic-Eater Lv38, HP 708/708, build bot-04309ce5d) on the viewing server,
stopped by the watcher with ``stationary:exhausted:quest:blocked:hold`` on the quest floor [0,25,32] at
2026-12-19 13:48:58.  The capture is C:/hengband-backups/state-logs/n1b-461-quest-hold-20261219/
n1b461-hold.tgz (read in place, not unpacked):

 * ``state.jsonl.gz``: the last 140 player-turn boards (turns 3981424-3982834), all on [19,4];
 * ``bot-decisions.jsonl.gz``: the last 200 decisions, kept as sequence, turn, reason, key, cell and HP;
 * ``policy-state.json.gz``: the policy's summary at 13:48:41; kept: the hold's fields
   (``_quest_hold_threats``, ``_quest_hold_served``, ``_quest_strategy_initial_hold_turns``,
   ``_quest_strategy_post_wave_light_attempted`` when present) and the navigator's ``hold_turns``.

Only this tool reads the copy; the committed test reads the fixture.

    python tests/extract_n1b_461_q32_hidden_hound_hold_1219_fixture.py [capture.tgz]
"""

from __future__ import annotations

import gzip
import io
import json
import lzma
import sys
import tarfile
from pathlib import Path

CAPTURE = Path("C:/hengband-backups/state-logs/n1b-461-quest-hold-20261219/n1b461-hold.tgz")
STOP = "captures/20261219-134856-stationary-exhausted-quest-blocked-hold"
OUTPUT = Path(__file__).with_name("fixtures") / "n1b-461-q32-hidden-hound-hold-1219"
QUEST = 32
POLICY_FIELDS = ("_quest_hold_threats", "_quest_hold_served", "_quest_strategy_initial_hold_turns",
                 "_quest_strategy_post_wave_light_attempted")
PRESET = 9 | lzma.PRESET_EXTREME


def _member(archive: tarfile.TarFile, name: str) -> bytes:
    return gzip.decompress(archive.extractfile(f"{STOP}/{name}").read())


def _rows(payload: bytes):
    for line in io.StringIO(payload.decode("utf-8", "surrogateescape")):
        try:
            yield json.loads(line)
        except json.JSONDecodeError:
            continue


def main():
    with tarfile.open(Path(sys.argv[1]) if len(sys.argv) > 1 else CAPTURE) as archive:
        states = _member(archive, "state.jsonl.gz")
        decisions = _member(archive, "bot-decisions.jsonl.gz")
        policy_state = json.loads(_member(archive, "policy-state.json.gz"))
    boards = [raw for raw in _rows(states)
              if raw.get("type") == "player_turn" and raw["floor"].get("quest_id") == QUEST]
    recorded = [{"sequence": row["decision_sequence"], "turn": row["turn"], "reason": row["reason"],
                 "key": row["key"], "position": [row["position"]["y"], row["position"]["x"]],
                 "hp": row["player"]["hp"]}
                for row in _rows(decisions)
                if "decision_sequence" in row and "player" in row and row["floor"]["quest_id"] == QUEST]
    latches = policy_state["modes_and_latches"]
    policy = {name: latches[name] for name in POLICY_FIELDS if name in latches}
    policy["navigator_hold_turns"] = policy_state["quest_navigators"][str(QUEST)]["hold_turns"]
    policy["created_at"] = policy_state["created_at"]
    case = {"source": STOP, "boards": boards, "recorded": recorded, "policy_state": policy}
    OUTPUT.mkdir(parents=True, exist_ok=True)
    target = OUTPUT / "stop.json.xz"
    target.write_bytes(lzma.compress(json.dumps(case, ensure_ascii=False, separators=(",", ":"))
                                     .encode("utf-8", "surrogateescape"), preset=PRESET))
    sys.stdout.write(f"{target} {len(boards)} boards, {len(recorded)} decisions, "
                     f"{target.stat().st_size} bytes\n")


if __name__ == "__main__":
    main()
