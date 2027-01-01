"""Extract tests/fixtures/n1a-550-destruction-book-take-live-0101/
(tests/test_n1a_550_destruction_book_take_live_0101_recorded.py).

Source: n1-a life-550 (Chaos Warrior Lv50, build bot-bf793610d), the ``town-arrival`` checkpoint
``20270101-161818.088588894-turn40750135`` of ``~/hengbot-soak/n1-a/life-550/jsonlog`` on the viewing
server: the process started in town 2027-01-01 16:18:18 and left 16:19:31 for dungeon 3 23F.

Kept: every sidecar and the journal up to the recall.  Prints the sha256 of each source file read.

    python tests/extract_n1a_550_destruction_book_take_live_0101_fixture.py <the town-arrival directory>
"""
import hashlib
import sys
from pathlib import Path

from support.town_arrival_fixture import extract

ROWS = 158


def main():
    visit = Path(sys.argv[1])
    fixture = Path(__file__).with_name("fixtures") / "n1a-550-destruction-book-take-live-0101"
    for path in sorted(visit.glob("*.*")):
        if path.is_file():
            print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name)
    extract(visit, fixture, ROWS)
    print(sorted((path.name, path.stat().st_size) for path in fixture.iterdir()))


if __name__ == "__main__":
    main()
