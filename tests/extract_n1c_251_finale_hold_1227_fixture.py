"""Build the fixtures of tests/test_n1c_251_finale_hold_1227_recorded.py (n1-c life-251, Angband 99F,
the stop of 2026-12-27 20:13:35, stationary:exhausted:angband-finale:hold).

- finale-hold-n1c-251-1227.jsonl.gz: ``state.jsonl.gz`` of the stop's capture, its 90 player_turn
  lines in the recorded order.
- finale-hold-n1c-251-1227-earlier.jsonl.gz: of the same floor's earlier boards (the incident
  capture's ``snapshots-current`` ring, 1816 boards, turns 6884136-6890312) those that hold the last
  recorded view of some cell, in the recorded order: the map the live process remembered (a
  snapshot carries only the cells the game sent on that board).

Each row keeps only the fields that differ from the previous row and names the rest in ``_same``
(tests/support/finale_416 ``boards``).

Usage: python tests/extract_n1c_251_finale_hold_1227_fixture.py <state.jsonl.gz> <earlier.jsonl.gz>
"""
from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent / "fixtures"
NAME = "finale-hold-n1c-251-1227"


def player_turns(source: str) -> list:
    with gzip.open(source, "rt", encoding="utf-8") as stream:
        return [row for row in map(json.loads, stream) if row.get("type") == "player_turn"]


def last_views(rows: list) -> list:
    """The rows that hold the last view of some cell."""
    seen, kept = set(), []
    for row in reversed(rows):
        cells = {(y, x + step) for y, x, length, _ in row["grid_map"]["runs"]
                 for step in range(length)}
        if cells - seen:
            seen |= cells
            kept.append(row)
    return kept[::-1]


def write(rows: list, name: str) -> None:
    previous = {}
    with gzip.GzipFile(OUT / name, "wb", mtime=0) as stream:
        for row in rows:
            same = [key for key in row if key in previous and previous[key] == row[key]
                    and key not in ("type", "turn")]
            written = {key: value for key, value in row.items() if key not in same}
            if same:
                written["_same"] = same
            line = json.dumps(written, ensure_ascii=False, separators=(",", ":")) + "\n"
            stream.write(line.encode("utf-8"))
            previous = row


if __name__ == "__main__":
    write(player_turns(sys.argv[1]), f"{NAME}.jsonl.gz")
    write(last_views(player_turns(sys.argv[2])), f"{NAME}-earlier.jsonl.gz")
