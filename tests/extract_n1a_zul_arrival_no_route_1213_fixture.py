"""Build tests/fixtures/n1a-zul-arrival-no-route-1213/ (n1-a life-546, Zul, 2026-12-13 20:56).

Source: the stop capture of n1-a life-546 (build bot-b85d34f4f, owner-halt no-key-exhausted at
20:56:31), copied read-only by the supervisor: ``state.jsonl.gz`` (the player_turn boards) and
``bot-decisions.jsonl.gz`` (the live decisions 11490-11582).

Kept:

- ``arrival.json.xz``: the first board in Zul (town_id 4, turn 20538807, the player at (64,1)
  after ``town:zul:enter-town`` '>'), as the game sent it.
- ``live-decisions.json.xz``: [sequence, reason, key, [y, x], messages] of decisions
  11557-11582, the walk from Morivant over the global map to the stop.

Usage: python tests/extract_n1a_zul_arrival_no_route_1213_fixture.py <capture directory>
"""
from __future__ import annotations

import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent / "fixtures" / "n1a-zul-arrival-no-route-1213"
ARRIVAL_TURN = 20538807
FIRST_DECISION = 11557


def main(capture: str) -> None:
    root = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(root), str(root / "src")]
    from tests.support.extraction import decision_rows, rows, write_xz

    capture_dir = Path(capture)
    arrival = next(row for row in rows(capture_dir / "state.jsonl.gz")
                   if row.get("turn") == ARRIVAL_TURN
                   and row.get("floor", {}).get("town_id") == 4)
    live = [[row["decision_sequence"], row.get("reason"), row.get("key"),
             [row["position"]["y"], row["position"]["x"]], row.get("messages") or []]
            for row in decision_rows(capture_dir / "bot-decisions.jsonl.gz")
            if row["decision_sequence"] >= FIRST_DECISION]
    write_xz(OUT / "arrival.json.xz", arrival)
    write_xz(OUT / "live-decisions.json.xz", live)
    print(len(live), sorted((path.name, path.stat().st_size) for path in OUT.iterdir()))


if __name__ == "__main__":
    main(sys.argv[1])
