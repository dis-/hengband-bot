"""Build tests/fixtures/finale-leave-n1e-013-1217.jsonl.gz (n1-e life-013's last Angband 100F
boards, 2026-12-17 11:04, the death after the leave was decided).

Source: the player_turn lines of n1-e life-013's state ring at the death
(C:/hengband-backups/state-logs/n1e-013-finale-death-20261217/state.jsonl.gz), turns 5216423
(the first board it keeps) to 5216592 (the last board before the death).  The ring keeps only
these 82 boards: the floor's map memory before them is not in it.  Each row keeps only the fields
that differ from the previous row and names the rest in ``_same`` (tests/support/finale_416
``boards``).

Usage: python tests/extract_n1e_013_finale_leave_1217_fixture.py <state.jsonl.gz>
"""
from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

FIXTURES = Path(__file__).resolve().parent / "fixtures"
OUT = "finale-leave-n1e-013-1217.jsonl.gz"
FIRST, LAST = 5216423, 5216592


def main(source: str) -> None:
    rows = []
    with gzip.open(source, "rt", encoding="utf-8") as stream:
        for line in stream:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            floor = row.get("floor") or {}
            if (row.get("type") != "player_turn" or not FIRST <= row.get("turn", 0) <= LAST
                    or floor.get("dungeon_id") != 1 or floor.get("level") != 100):
                continue
            rows.append(row)
    previous = None
    with gzip.open(FIXTURES / OUT, "wt", encoding="utf-8") as stream:
        for row in rows:
            written = row
            if previous is not None:
                same = [key for key in row if key in previous and previous[key] == row[key]
                        and key not in ("type", "turn")]
                written = {key: value for key, value in row.items() if key not in same}
                if same:
                    written["_same"] = same
            stream.write(json.dumps(written, ensure_ascii=False, separators=(",", ":")) + "\n")
            previous = row
    print(len(rows), rows[0]["turn"], rows[-1]["turn"])


if __name__ == "__main__":
    main(sys.argv[1])
