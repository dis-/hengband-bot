"""Extract tests/fixtures/n1b-472-gate-destination-1224/
(tests/test_n1b_472_gate_destination_1224_recorded.py).

Source: n1-b life-472 (Amberite Warrior-Mage Lv29), the town-arrival checkpoint
20261224-163324.125406561-turn4691396, a read-only copy of the life's ``jsonlog/town-arrival/`` on
the viewing server: the visit that rested for the restock 16:33:52-16:54 until the guard retired
the character.

Kept: the journal rows up to the first rest (row 58) and every sidecar.  Prints the sha256 of each
source file read.

    python tests/extract_n1b_472_gate_destination_1224_fixture.py
"""
import hashlib
from pathlib import Path

from support.town_arrival_fixture import extract

VISIT = Path("C:/hengband-backups/pdca/n1b-472-gate-destination-1224/rec/town-arrival/"
             "20261224-163324.125406561-turn4691396")
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-472-gate-destination-1224"
ROWS = 59


def main():
    for path in sorted(VISIT.glob("*.*")):
        if path.is_file():
            print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name)
    extract(VISIT, FIXTURE, ROWS)
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
