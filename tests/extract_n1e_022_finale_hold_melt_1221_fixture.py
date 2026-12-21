"""Build tests/fixtures/finale-hold-melt-n1e-022-1221.jsonl.gz (n1-e life-022's Angband 99F
boards before the second stop, 2026-12-21 20:03:06, stationary:exhausted:angband-finale:hold).

Source: the player_turn lines of the stop's capture (captures/20261221-200306-stationary-exhausted-
angband-finale-hold/state.jsonl.gz, C:/hengband-backups/state-logs/n1e-022-finale-hold-20261221/
n1e022hold2.tgz) on Angband 99F, in the recorded order.  Each row keeps only the fields that differ
from the previous row and names the rest in ``_same`` (tests/support/finale_416 ``boards``).

Usage: python tests/extract_n1e_022_finale_hold_melt_1221_fixture.py <state.jsonl.gz>
"""
from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

FIXTURES = Path(__file__).resolve().parent / "fixtures"
OUT = "finale-hold-melt-n1e-022-1221.jsonl.gz"


def main(source: str) -> None:
    rows = []
    with gzip.open(source, "rt", encoding="utf-8") as stream:
        for line in stream:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            floor = row.get("floor") or {}
            if (row.get("type") == "player_turn" and floor.get("dungeon_id") == 1
                    and floor.get("level") == 99):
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
