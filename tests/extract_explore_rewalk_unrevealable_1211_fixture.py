"""Freeze n1-c life-235's Angband 95F floor of 2026-12-11 20:37: the explore walked the same ground again and again.

Source: n1-c life-235 (Zombie Magic-Eater Lv47) on hengband.net.  Copied to
C:/hengband-backups/pdca/captures/n1c-235-rewalk-1211:

 * ``snapshots-20261211-204106-08f047.jsonl.gz``: the snapshot generation of 20:15-20:41 (the floor
   from turn FIRST_TURN, the 93F->95F arrival at 20:37:34);
 * ``town-arrival/policy.pkl`` and ``board.json``: the process's next town-arrival checkpoint
   (20:56:06, turn 5499471, the same character 19 minutes later).  The checkpoint of 20:34 before
   the floor had been rotated away on the server when this was copied.

The fixture keeps the checkpoint, its town board and the floor's player-turn boards from
FIRST_TURN to LAST_TURN (the end of the back-and-forth, 20:40:20).

    python tests/extract_explore_rewalk_unrevealable_1211_fixture.py [source-dir]
"""

from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

ROOT = (Path(sys.argv[1]) if len(sys.argv) > 1
        else Path("C:/hengband-backups/pdca/captures/n1c-235-rewalk-1211"))
OUTPUT = Path(__file__).with_name("fixtures") / "explore-rewalk-unrevealable-1211"
FIRST_TURN = 5487473
LAST_TURN = 5489960
PRESET = 9 | lzma.PRESET_EXTREME


def _rows(stream):
    try:
        for line in stream:
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue
    except EOFError:
        return


def main():
    boards = []
    with gzip.open(ROOT / "snapshots-20261211-204106-08f047.jsonl.gz", "rt", encoding="utf-8",
                   errors="surrogateescape") as stream:
        for raw in _rows(stream):
            if raw.get("type") == "player_turn" and FIRST_TURN <= raw["turn"] <= LAST_TURN:
                boards.append(raw)
    town = json.loads((ROOT / "town-arrival" / "board.json").read_text(encoding="utf-8",
                                                                       errors="surrogateescape"))
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "policy.pkl.xz").write_bytes(
        lzma.compress((ROOT / "town-arrival" / "policy.pkl").read_bytes(), preset=PRESET))
    (OUTPUT / "boards.json.xz").write_bytes(lzma.compress(json.dumps(
        {"source": "n1c-235-rewalk-1211", "town": town, "boards": boards},
        ensure_ascii=False, separators=(",", ":")).encode("utf-8", "surrogateescape"), preset=PRESET))
    sys.stdout.write(f"{OUTPUT} {len(boards)} boards\n")


if __name__ == "__main__":
    main()
