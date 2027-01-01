"""Freeze the n1-d life-034 Quest 25 patrol stop of 2027-01-01 (tests/test_n1d_034_q25_patrol_0101_recorded.py).

Source: the viewing Magic-Eater n1-d life-034 (Lv40, Zombie, build bot-f872dd6dc) on Quest 25
『幽霊屋敷』 (floor (0, 48, 25)), every phase of the plan over (battle phase 11), the KILL_ALL patrol
owning the floor from turn 3819668 until ``quest:blocked:quest-patrol-rounds`` (2027-01-01
08:22:17, turn 3823772).  Cut read-only on the viewing server into
C:/hengband-backups/pdca/n1d-034-q25-0101/window.json.gz: from the life's state.jsonl the first board
of each game turn 3813570-3813602 (the quylthulg's blink) and 3819640-3823772 (the druj's end and the
patrol), their rows of bot-decisions.jsonl, jsonlog/q25-battle.json at the stop, and the remembered
magic-eater lists of the incident capture's policy-state.json (20270101-082217).

Only this extraction tool reads the copy; the committed test reads the fixture.
"""

from __future__ import annotations

import gzip
import json
from pathlib import Path


SOURCE = Path("C:/hengband-backups/pdca/n1d-034-q25-0101/window.json.gz")
OUTPUT = Path(__file__).with_name("fixtures") / "n1d-034-q25-patrol-0101.json.gz"


def main():
    with gzip.open(SOURCE, "rt", encoding="utf-8") as stream:
        case = json.load(stream)
    with gzip.open(OUTPUT, "wt", encoding="utf-8", newline="\n") as stream:
        json.dump(case, stream, ensure_ascii=False, sort_keys=True)
    print(OUTPUT.name, len(case["boards"]), len(case["decisions"]))


if __name__ == "__main__":
    main()
