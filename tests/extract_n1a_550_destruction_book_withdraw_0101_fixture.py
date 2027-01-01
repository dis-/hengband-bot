"""Extract tests/fixtures/n1a-550-destruction-book-withdraw-0101/
(tests/test_n1a_550_destruction_book_withdraw_0101_recorded.py).

Source: n1-a life-550 (Chaos Warrior Lv50, build bot-f872dd6dc), the ``town-arrival`` checkpoint of the
incident capture ``~/hengbot-soak/n1-a/life-550/incident-captures/
20270101-075113-town-blocked-unmet-destruction_carried`` on the viewing server (back in town
2027-01-01 07:50:44 from the Gold Mine 79F, stopped 07:51:13).

Kept: every sidecar and the whole journal.  Prints the sha256 of each source file read.

    python tests/extract_n1a_550_destruction_book_withdraw_0101_fixture.py <the town-arrival directory>
"""
import hashlib
import sys
from pathlib import Path

from support.town_arrival_fixture import extract

ROWS = 33


def main():
    visit = Path(sys.argv[1])
    fixture = Path(__file__).with_name("fixtures") / "n1a-550-destruction-book-withdraw-0101"
    for path in sorted(visit.glob("*.*")):
        if path.is_file():
            print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name)
    extract(visit, fixture, ROWS)
    print(sorted((path.name, path.stat().st_size) for path in fixture.iterdir()))


if __name__ == "__main__":
    main()
