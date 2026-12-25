"""Extract tests/fixtures/n1b-472-dual-swap-1225/ (tests/test_n1b_472_dual_swap_1225_recorded.py).

Source: n1-b life-472 (Amberite Warrior-Mage Lv33), the town-arrival checkpoint
20261225-095028.945609745-turn6763260, a read-only copy of the life's ``jsonlog/town-arrival/`` on
the viewing server: the visit whose target was the great axe alone and which left with the rapier
and the katana still in the hands.

Kept: the journal rows up to the departure's first step without the hands' change (row 40) and
every sidecar.  Prints the sha256 of each source file read.

    python tests/extract_n1b_472_dual_swap_1225_fixture.py
"""
import hashlib
from pathlib import Path

from support.town_arrival_fixture import extract

VISIT = Path("C:/hengband-backups/pdca/n1b-472-melee-stall-dualwield-1225/town-arrival/"
             "20261225-095028.945609745-turn6763260")
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-472-dual-swap-1225"
ROWS = 40


def main():
    for path in sorted(VISIT.glob("*.*")):
        if path.is_file():
            print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name)
    extract(VISIT, FIXTURE, ROWS)
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
