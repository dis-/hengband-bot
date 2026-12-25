"""Freeze the eight Quest 25 boards around n1-d life-023's restock leave, and every drink of the attempt.

Source: n1-d life-023 (Zombie Magic-Eater CL40, max HP 936; build bot-e108b7490) on hengband.net,
Quest 25 entered 2026-12-25 18:56:17 (turn 2600472), failed 18:56:54 (turn 2605716).  Copied to
C:/hengband-backups/pdca/q25-early-restock-recall-1225:

 * ``q25-023-boards.jsonl.gz``: the rows of turns 2598000-2608000 of
   snapshots-20261225-190305-26be4b.jsonl.gz (saved-copies/n1d-023-q25-20261225);
 * ``keys.txt``: the driver-submit keys of jsonlog/town-work-receipts.jsonl rows 401330-403400 (the
   decision log of that time is rotated away).  From the escape before 'qg' to '<' there are as many
   keys as player-turn boards on the quest floor (579): the k-th key answered the k-th board;
 * ``device-lists-1805.json``: the absorbed lists of the 18:05:27 incident capture's policy state;
 * ``battle-before-637.json``: the phase battle's record the replay (``replay.py``: the 18:00:22
   town-arrival policy over all 579 boards, the recorded keys confirmed) held before board 637.

Only this extraction tool reads the capture; the committed test reads the fixture alone.

    python tests/extract_n1d_023_q25_restock_row_1225_fixture.py [capture-dir]
"""
from __future__ import annotations

import ast
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else "C:/hengband-backups/pdca/q25-early-restock-recall-1225")
OUTPUT = Path(__file__).with_name("fixtures") / "n1d-023-q25-restock-row-1225.json.gz"
QUEST = 25
FIRST, LAST = 637, 644   # rows of the boards file: the last fight, the drink, the read, Recall active


def _healing(board) -> int:
    return sum(item["count"] for item in board["inventory"]
               if item["tval"] == 75 and item["sval"] in (37, 38, 39))


def main():
    keys = [ast.literal_eval(line.split(" ", 1)[1]) for line in
            (ROOT / "keys.txt").read_text(encoding="utf-8").splitlines()]
    keys = keys[keys.index("qg") - 1:keys.index("<") + 1]
    boards = []
    with gzip.open(ROOT / "q25-023-boards.jsonl.gz", "rt", encoding="utf-8") as stream:
        for row, line in enumerate(stream):
            board = json.loads(line)
            if board["type"] == "player_turn" and board["floor"]["quest_id"] == QUEST:
                boards.append((row, board))
    assert len(boards) == len(keys), (len(boards), len(keys))
    counts = [_healing(board) for _row, board in boards]
    drinks = [dict(turn=board["turn"], hp=board["player"]["hp"], max_hp=board["player"]["max_hp"],
                   key=key, before=counts[at], after=counts[at + 1])
              for at, ((_row, board), key) in enumerate(zip(boards, keys))
              if at + 1 < len(counts) and counts[at + 1] < counts[at]]
    kept = [(board, key) for (row, board), key in zip(boards, keys) if FIRST <= row <= LAST]
    case = dict(source="n1d-023-q25-restock-row-1225", entry=dict(turn=boards[0][1]["turn"], healing=counts[0]),
                drinks=drinks, second=dict(boards=[board for board, _key in kept]),
                keys=[key for _board, key in kept],
                device_lists=json.loads((ROOT / "device-lists-1805.json").read_text(encoding="utf-8")),
                battle_record=json.loads((ROOT / f"battle-before-{FIRST}.json").read_text(encoding="utf-8")))
    with gzip.open(OUTPUT, "wt", encoding="utf-8", newline="\n") as stream:
        json.dump(case, stream, ensure_ascii=False, separators=(",", ":"))
    sys.stdout.write(f"{OUTPUT} {OUTPUT.stat().st_size} {len(kept)} {case['entry']} {drinks}\n")


if __name__ == "__main__":
    main()
