"""Build tests/fixtures/finale-oscillation-n1b-427-1204.jsonl.gz (n1-b life-427's Angband 99F
floor from the arrival to the halt, 2026-12-04 18:08:36, livelock-exhausted then loop-detected).

Source: the player_turn lines of n1-b life-427's live snapshot ring
(~/hengbot-soak/n1-b/life-427/jsonlog/snapshots/snapshots-current.jsonl.gz as of 18:08; the
incident capture 20261204-180836-livelock-exhausted holds a copy cut at 16 MiB) on Angband 99F
from turn 13068395 (the arrival by the stairs from 97F) to 13074519 (the halt): 2412 boards.
The whole floor is kept: the stand (10,25) on Oberon's row is drawn from the map the floor's
earlier boards built.  Each row keeps only the fields that differ from the previous row and names
the rest in ``_same`` (tests/support/finale_416 ``boards``).

Usage: python tests/extract_n1b_427_finale_oscillation_1204_fixture.py <snapshots-current.jsonl.gz>
"""
from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

FIXTURES = Path(__file__).resolve().parent / "fixtures"
OUT = "finale-oscillation-n1b-427-1204.jsonl.gz"
FIRST, LAST = 13068395, 13074519


def main(ring: str) -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from tests.extract_finale_serpent_death_1124_fixture import ring_lines
    rows = []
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
    main(sys.argv[1])
