"""Freeze n1-b life-434's Quest 34 death: the Magic-Eater meleed the killer bee from HP 72 to 0.

Source: n1-b life-434 (Mindflayer Magic-Eater, CL6, 92 HP; 2026-12-07 14:32-14:33 on hengband.net), the
incident capture copied to C:/hengband/bot-client/jsonlog/incidents-n1b-434-q34-death-1207/captures/
20261207-143308-mining-set-moot:

 * ``state.jsonl.gz``: every board of the life (turn 9, the birth in the Outpost, to 2037, the death);
 * ``bot-decisions.jsonl.gz``: the decisions of those boards.

Kept: the birth board (the replay's prime), the Quest 34 boards (442, the entry, to 2037; the last board
of each turn, the one decided) and the recorded (turn, reason, key) of the Q34 decisions.

    python tests/extract_n1b_434_q34_bee_melee_1207_fixture.py [capture-dir]
"""

from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
    "C:/hengband/bot-client/jsonlog/incidents-n1b-434-q34-death-1207/captures/20261207-143308-mining-set-moot")
OUTPUT = Path(__file__).with_name("fixtures") / "n1b-434-q34-bee-melee-1207.json.xz"
QUEST = 34


def main():
    birth, boards = None, {}
    with gzip.open(ROOT / "state.jsonl.gz", "rt", encoding="utf-8") as stream:
        for line in stream:
            raw = json.loads(line)
            if raw.get("type") != "player_turn":
                continue
            if birth is None:
                birth = raw
            if raw["floor"].get("quest_id") == QUEST:
                boards[raw["turn"]] = raw   # the last board of the turn: the one decided
    recorded = []
    with gzip.open(ROOT / "bot-decisions.jsonl.gz", "rt", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            if (row.get("floor") or {}).get("quest_id") == QUEST:
                recorded.append({"turn": row["turn"], "reason": row["reason"], "key": row["key"]})
    OUTPUT.write_bytes(lzma.compress(json.dumps(
        {"source": "n1b-434-q34-bee-melee-1207", "birth": birth,
         "boards": [boards[turn] for turn in sorted(boards)], "recorded": recorded},
        ensure_ascii=False).encode("utf-8"), preset=9 | lzma.PRESET_EXTREME))
    print(OUTPUT.name, OUTPUT.stat().st_size)


if __name__ == "__main__":
    main()
