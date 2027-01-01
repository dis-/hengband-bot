"""Extract tests/fixtures/n1a-550-finale-set-supplies-0101/
(tests/test_n1a_550_finale_set_supplies_0101_recorded.py).

Source: n1-a life-550 (Chaos Warrior Lv50, build bot-bf793610d), the ``town-arrival`` directory of the
capture ``20270101-202349-town-blocked-finale-prep-stopped-supplies-not-at-home-75-40`` (kept under
C:/hengband-backups/pdca/finale-supplies-weight-0101/capture): the town visit of 2027-01-01
20:22:47-20:23:49, stopped as ``town:blocked:finale-prep-stopped:supplies:not-at-home:75-40``.

Kept: every sidecar and the whole journal.  Prints the sha256 of each source file read.

    python tests/extract_n1a_550_finale_set_supplies_0101_fixture.py <the town-arrival directory>
"""
import hashlib
import sys
from pathlib import Path

from support.town_arrival_fixture import extract

ROWS = 56


def main():
    visit = Path(sys.argv[1])
    fixture = Path(__file__).with_name("fixtures") / "n1a-550-finale-set-supplies-0101"
    for path in sorted(visit.glob("*.*")):
        if path.is_file():
            print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name)
    extract(visit, fixture, ROWS)
    print(sorted((path.name, path.stat().st_size) for path in fixture.iterdir()))


if __name__ == "__main__":
    main()
