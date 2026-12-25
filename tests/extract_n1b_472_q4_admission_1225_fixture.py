"""Extract tests/fixtures/n1b-472-q4-admission-1225/ (tests/test_n1b_472_q4_admission_1225_recorded.py).

Source: n1-b life-472 (Amberite Warrior-Mage Lv34), the town-arrival checkpoint
20261225-143305.586744783-turn7111753, a read-only copy of the life's ``jsonlog/town-arrival/`` on
the viewing server: the visit that put the rapier and the katana on again, 4 minutes before the
second stop of the day.

Kept: the journal rows up to the visit's first equipment step (row 4) and every sidecar.  Prints
the sha256 of each source file read.

    python tests/extract_n1b_472_q4_admission_1225_fixture.py
"""
import hashlib
from pathlib import Path

from support.town_arrival_fixture import extract

VISIT = Path("C:/hengband-backups/pdca/q4-admission-melee-main-1225/ta/"
             "20261225-143305.586744783-turn7111753")
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-472-q4-admission-1225"
ROWS = 5


def main():
    for path in sorted(VISIT.glob("*.*")):
        if path.is_file():
            print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name)
    extract(VISIT, FIXTURE, ROWS)
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
