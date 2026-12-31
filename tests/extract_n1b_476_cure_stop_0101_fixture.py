"""Extract tests/fixtures/n1b-476-cure-stop-0101/ (tests/test_n1b_476_cure_stop_0101_recorded.py).

Source: n1-b life-476 (Warrior-Mage Lv50, build bot-a67fe26e8), the town-arrival checkpoint of its
incident capture on the viewing server, ``~/hengbot-soak/n1-b/life-476/incident-captures/``
20270101-064307-town-blocked-survival-cure_critical_ready (the visit 06:42:48-06:43:07).

Kept: every journal row (the last one the stop) and every sidecar the replay reads; the two large
journals (equipment, purchase sources) are left out.  Prints the sha256 of
each source file read.

    python tests/extract_n1b_476_cure_stop_0101_fixture.py <the capture's town-arrival directory>
"""
import hashlib
import sys
from pathlib import Path

from support.town_arrival_fixture import extract

ROWS = 1000  # every row
LEFT_OUT = frozenset({"_equipment_journal_path", "_purchase_source_journal_path"})


def main():
    visit = Path(sys.argv[1])
    fixture = Path(__file__).with_name("fixtures") / "n1b-476-cure-stop-0101"
    for path in sorted(visit.glob("*.*")):
        if path.is_file():
            print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name)
    extract(visit, fixture, ROWS, LEFT_OUT)
    print(sorted((path.name, path.stat().st_size) for path in fixture.iterdir()))


if __name__ == "__main__":
    main()
