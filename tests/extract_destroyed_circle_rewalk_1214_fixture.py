"""Freeze n1-e life-011's Angband 95F floor of 2026-12-14 03:2x-03:44: the explore walked its own
*Destruction* circles again and again.

Source: n1-e life-011 on hengband.net, copied to
C:/hengband-backups/pdca/captures/n1e-011-destroyed-rewalk-1214:

 * ``n1e-state-tail.jsonl.gz``: the board stream's tail (93F, 94F and the 95F visit, turns
   7833428-7841201);
 * ``n1e-decisions.jsonl.gz``: the decision log from turn 7837290 (03:35:49) on.

The fixture keeps the 95F visit's player-turn boards (from its first board, turn 7834839, to the
last, 7841201; the clock, health bars and progress dropped), the turns the live bot decided
``explore`` on, and the turns of its map-area casts (``me-power:*:map-area``).

    python tests/extract_destroyed_circle_rewalk_1214_fixture.py [source-dir]
"""

from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

ROOT = (Path(sys.argv[1]) if len(sys.argv) > 1
        else Path("C:/hengband-backups/pdca/captures/n1e-011-destroyed-rewalk-1214"))
OUTPUT = Path(__file__).with_name("fixtures") / "destroyed-circle-rewalk-1214"
DUNGEON, LEVEL = 1, 95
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
    explore, mapped = [], []
    for row in _rows(ROOT / "n1e-decisions.jsonl.gz"):
        reason = row.get("reason") or ""
        if (row.get("floor") or {}).get("level") != LEVEL:
            continue
        if reason == "explore":
            explore.append(row["turn"])
        elif reason.startswith("me-power:") and reason.endswith(":map-area"):
            mapped.append(row["turn"])
    visits, boards = [], []
    for raw in _rows(ROOT / "n1e-state-tail.jsonl.gz"):
        if raw.get("type") != "player_turn":
            continue
        floor = raw.get("floor") or {}
        if (floor.get("dungeon_id"), floor.get("level")) != (DUNGEON, LEVEL):
            if boards:
                visits.append(boards)
                boards = []
            continue
        for name in DROPPED:
            raw.pop(name, None)
        boards.append(raw)
    if boards:
        visits.append(boards)
    boards = visits[-1]
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "boards.json.xz").write_bytes(lzma.compress(json.dumps(
        {"source": "n1e-011-destroyed-rewalk-1214", "explore_turns": explore, "mapped_turns": mapped,
         "boards": boards},
        ensure_ascii=False, separators=(",", ":")).encode("utf-8", "surrogateescape"), preset=PRESET))
    sys.stdout.write(f"{OUTPUT} {len(boards)} boards, {len(explore)} explore turns\n")


if __name__ == "__main__":
    main()
