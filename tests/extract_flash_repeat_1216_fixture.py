"""Freeze n1-a life-550's Angband 68F visit of 2026-12-16 18:17-18:23: the *Destruction* flashes
printed right after a flash came as 「燃えるような閃光が発生した！ <xN>」.

Source: n1-a life-550 on hengband.net (jsonlog/snapshots/snapshots-current.jsonl.gz as of 18:26,
the board stream), copied to C:/hengband-backups/flash-repeat-1216/n1a.  The decision log of the
visit had rotated away before it could be copied.

The fixture keeps the visit's player-turn boards (the clock, health bars and progress dropped).

    python tests/extract_flash_repeat_1216_fixture.py [snapshot.jsonl.gz]
"""

from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

SOURCE = (Path(sys.argv[1]) if len(sys.argv) > 1
          else Path("C:/hengband-backups/flash-repeat-1216/n1a/snapshots-current.jsonl.gz"))
OUTPUT = Path(__file__).with_name("fixtures") / "flash-repeat-1216"
DUNGEON, LEVEL = 1, 68
# A board of the visit (the second flash of 23:19, 「… <x2>」).
INSIDE_TURN = 6172196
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
    visits, boards = [], []
    for raw in _rows(SOURCE):
        if raw.get("type") != "player_turn":
            continue
        floor = raw.get("floor") or {}
        if (floor.get("dungeon_id"), floor.get("level")) != (DUNGEON, LEVEL) or floor.get("in_town"):
            if boards:
                visits.append(boards)
                boards = []
            continue
        for name in DROPPED:
            raw.pop(name, None)
        boards.append(raw)
    if boards:
        visits.append(boards)
    boards = next(visit for visit in visits if visit[0]["turn"] <= INSIDE_TURN <= visit[-1]["turn"])
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "boards.json.xz").write_bytes(lzma.compress(json.dumps(
        {"source": "n1a-550-flash-repeat-1216", "boards": boards},
        ensure_ascii=False, separators=(",", ":")).encode("utf-8", "surrogateescape"), preset=PRESET))
    sys.stdout.write(f"{OUTPUT} {len(boards)} boards, turns {boards[0]['turn']}-{boards[-1]['turn']}\n")


if __name__ == "__main__":
    main()
