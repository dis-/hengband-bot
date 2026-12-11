"""Build tests/fixtures/finale-hold-stall-n1d-008-1212.jsonl.gz (n1-d life-008's Angband 99F
floor from the arrival to the halt, 2026-12-12 00:09:45, stationary:exhausted:angband-finale:hold).

Source: the player_turn lines of n1-d life-008's snapshot ring as the incident capture
20261212-000945-stationary-exhausted-angband-finale-hold holds it (snapshots/
snapshots-20261212-000703-2b9e2d.jsonl.gz and snapshots-current.jsonl.gz) on Angband 99F from turn
5888626 (the arrival by the stairs from 98F) to 5896313 (the halt).  The whole floor
is kept: the battle's map memory and its last-seen cell are built by the floor's earlier boards.
Each row keeps only the fields that differ from the previous row and names the rest in ``_same``
(tests/support/finale_416 ``boards``).

Usage: python tests/extract_n1d_008_finale_hold_stall_1212_fixture.py <ring.jsonl.gz> [...]
"""
from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

FIXTURES = Path(__file__).resolve().parent / "fixtures"
OUT = "finale-hold-stall-n1d-008-1212.jsonl.gz"
FIRST, LAST = 5888626, 5896313


def main(rings: list[str]) -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from tests.extract_finale_serpent_death_1124_fixture import ring_lines
    rows = []
    for ring in rings:  # the generations in order, oldest first (they do not overlap)
        for line in ring_lines(Path(ring)):
            try:
                row = json.loads(line)
            except ValueError:
                continue
            floor = row.get("floor") or {}
            if (row.get("type") != "player_turn" or not FIRST <= row.get("turn", 0) <= LAST
                    or floor.get("dungeon_id") != 1 or floor.get("level") != 99):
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
    main(sys.argv[1:])
