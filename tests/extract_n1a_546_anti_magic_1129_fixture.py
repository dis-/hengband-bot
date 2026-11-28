"""Extract tests/fixtures/n1a-546-anti-magic-1129/ (tests/test_anti_magic_watch_1129_recorded.py).

Source: n1-a life-546 (Amberite Rogue CL32, Sorcery), copied read-only from the viewing server
(``~/hengbot-soak/n1-a/life-546/jsonlog``) to C:/hengband-backups/pdca/captures/n1a-546-antimagic-1129/:

  town-arrival/20261129-075710.864997251-turn3777356/
                          the last town-arrival checkpoint before the stop (07:57:11, the town
                          after the second ascent), wearing ☆金属帽子『忍び足』 [3,+15] (+4隠密) {.}
                          (put on at 07:56:49, turn 3776315); its one journal row descends
  snapshots-current.jsonl.gz
                          the snapshot ring; lines 1722-1725 are the boards of the last descent
                          to dungeon 2 1F (turn 3777357): the arrival, the board the live bot
                          cast 'mba' on, and the first two barrier messages

    python tests/extract_n1a_546_anti_magic_1129_fixture.py
"""
import gzip
import lzma
from pathlib import Path

from support.town_arrival_fixture import PRESET, extract

ROOT = Path("C:/hengband-backups/pdca/captures/n1a-546-antimagic-1129")
FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-anti-magic-1129"
ROWS = 1
RING_LINES = range(1722, 1726)


def main():
    extract(ROOT / "town-arrival" / "20261129-075710.864997251-turn3777356", FIXTURE, ROWS,
            frozenset({"_loadout_report_path"}))
    with gzip.open(ROOT / "snapshots-current.jsonl.gz", "rt", encoding="utf-8") as stream:
        lines = [line for index, line in enumerate(stream) if index in RING_LINES]
    (FIXTURE / "dungeon-boards.jsonl.xz").write_bytes(
        lzma.compress("".join(lines).encode("utf-8"), preset=PRESET))
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
