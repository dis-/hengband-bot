"""Freeze n1-c life-235's Quest 25 boards of the teleported dreadmaster fight's endless hold.

Source: n1-c life-235 (Zombie Magic-Eater CL40, HP 836) on hengband.net, Quest 25 entered
2026-12-10 22:59:10 (turn 3000368), held on [1,19] from 23:04:37 to the server's stop at 23:29:43
(``stall:floor-dwell:quest-strategy:hold``, capture 20261210-232941-stall-floor-dwell-quest-strategy-hold).
Copied to C:/hengband-backups/pdca/captures/n1c-235-q25-dread-hold-1210:
``decisions-3052990-3053700-and-stop.jsonl.gz`` (the rows of ~/hengbot-soak/n1-c/life-235/jsonlog/
bot-decisions.jsonl{.2,} of turns 3052990-3053700 and from 3151700, one process),
``snapshots-3052990-3053700-and-stop.jsonl.gz`` (the boards of the same turns of
jsonlog/snapshots/snapshots-20261210-230658-a37ab7.jsonl.gz and snapshots-current.jsonl.gz) and
``q25-battle-at-stop.json`` (jsonlog/q25-battle.json at the stop, turn 3151743).  Boards are matched
to decisions by turn as tests/extract_n1e_008_q25_hall_1210_fixture.py matches them.

``hold``: the decisions from 3052994 (the dreadmaster beside the player, struck) through 3053700;
``stop``: the last decisions before the stop (turns from 3151700).

Only this extraction tool reads the capture; the committed test reads the fixture alone.

    python tests/extract_n1c_235_q25_dread_hold_1210_fixture.py [capture-dir]
"""

from __future__ import annotations

import collections
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else "C:/hengband-backups/pdca/captures/n1c-235-q25-dread-hold-1210")
OUTPUT = Path(__file__).with_name("fixtures") / "n1c-235-q25-dread-hold-1210.json.gz"
QUEST = 25
STOP_FROM = 3151700


def _rows(path: Path):
    with gzip.open(path, "rt", encoding="utf-8", errors="surrogateescape") as stream:
        for line in stream:
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def _cut(decisions, by_turn):
    need = collections.Counter(row["turn"] for row in decisions)
    used = collections.Counter()
    boards, recorded = [], []
    for row in decisions:
        same = by_turn[row["turn"]]
        board = same[len(same) - need[row["turn"]] + used[row["turn"]]]
        used[row["turn"]] += 1
        position = row["position"]
        assert (board["player"]["y"], board["player"]["x"]) == (position["y"], position["x"]), row
        boards.append(dict(board, messages=row["messages"]))
        recorded.append({"sequence": row["decision_sequence"], "turn": row["turn"],
                         "reason": row["reason"], "key": row["key"]})
    return {"boards": boards, "recorded": recorded}


def main():
    decisions = [row for row in _rows(ROOT / "decisions-3052990-3053700-and-stop.jsonl.gz")
                 if (row.get("floor") or {}).get("quest_id") == QUEST]
    by_turn = collections.defaultdict(list)
    for row in _rows(ROOT / "snapshots-3052990-3053700-and-stop.jsonl.gz"):
        if row.get("type") == "player_turn":
            by_turn[row["turn"]].append(row)
    hold = [row for row in decisions if 3052994 <= row["turn"] < STOP_FROM]
    stop = [row for row in decisions if row["turn"] >= STOP_FROM]
    for part in (hold, stop):
        sequences = [row["decision_sequence"] for row in part]
        assert sequences == list(range(sequences[0], sequences[0] + len(sequences))), sequences[:3]
    record = json.loads((ROOT / "q25-battle-at-stop.json").read_text(encoding="utf-8"))
    case = {"battle_record": record, "hold": _cut(hold, by_turn), "stop": _cut(stop, by_turn)}
    with gzip.open(OUTPUT, "wt", encoding="utf-8") as stream:
        json.dump(case, stream, ensure_ascii=False, separators=(",", ":"))
    print(OUTPUT, len(case["hold"]["boards"]), len(case["stop"]["boards"]))


if __name__ == "__main__":
    main()
