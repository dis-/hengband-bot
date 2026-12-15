"""Freeze n1-c life-239's Angband 90F visit of 2026-12-16 02:33-02:34: the walk to *Destruction*
and the explore alternated until ``stuck:deep-recall``.

Source: n1-c life-239 on hengband.net, copied to
C:/hengband-backups/pdca/captures/n1c-239-stale-t1-walk-1216:

 * ``n1-c-6519971-state.jsonl.gz``: the board stream's tail (the 90F visit from turn 6519241 to
   the Recall read on 6519971);
 * ``n1-c-6519971-dec.jsonl.gz``: the decision log's tail (the live reasons of those boards).

The fixture keeps the visit's player-turn boards from the first in the stream to the Recall's
(the clock, health bars and progress dropped) and the live reason of each decided turn.

    python tests/extract_stale_t1_walk_1216_fixture.py [source-dir]
"""

from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

ROOT = (Path(sys.argv[1]) if len(sys.argv) > 1
        else Path("C:/hengband-backups/pdca/captures/n1c-239-stale-t1-walk-1216"))
OUTPUT = Path(__file__).with_name("fixtures") / "stale-t1-walk-1216"
DUNGEON, LEVEL = 1, 90
LAST_TURN = 6519971
DROPPED = ("clock", "health_bar", "progress", "riding_health_bar")
PRESET = 9 | lzma.PRESET_EXTREME


def _rows(path):
    with gzip.open(path, "rt", encoding="utf-8", errors="surrogateescape") as stream:
        try:
            for line in stream:
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    continue
        except EOFError:
            return


def main():
    reasons = {}
    for row in _rows(ROOT / "n1-c-6519971-dec.jsonl.gz"):
        if (row.get("floor") or {}).get("level") == LEVEL and row.get("turn") is not None:
            reasons[str(row["turn"])] = row.get("reason")
    boards = []
    for raw in _rows(ROOT / "n1-c-6519971-state.jsonl.gz"):
        if raw.get("type") != "player_turn":
            continue
        floor = raw.get("floor") or {}
        if (floor.get("dungeon_id"), floor.get("level")) != (DUNGEON, LEVEL):
            boards = []
            continue
        for name in DROPPED:
            raw.pop(name, None)
        boards.append(raw)
        if raw.get("turn") == LAST_TURN:
            break
    kept = {str(raw["turn"]) for raw in boards}
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "boards.json.xz").write_bytes(lzma.compress(json.dumps(
        {"source": "n1c-239-stale-t1-walk-1216",
         "reasons": {turn: reason for turn, reason in reasons.items() if turn in kept},
         "boards": boards},
        ensure_ascii=False, separators=(",", ":")).encode("utf-8", "surrogateescape"), preset=PRESET))
    sys.stdout.write(f"{OUTPUT} {len(boards)} boards\n")


if __name__ == "__main__":
    main()
