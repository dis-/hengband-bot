"""Extract tests/fixtures/n1c-250-cure-critical-trip-1225/
(tests/test_n1c_250_cure_critical_trip_1225_recorded.py).

Source: n1-c life-250 (Magic-Eater Lv37), the town-arrival checkpoint
20261225-044254.006194239-turn2335896, a read-only copy of the life's ``jsonlog/town-arrival/`` on
the viewing server: the visit whose Cure Critical trip was sent home from every town, until the stop
of 04:43:25.

Kept: the journal rows up to the arrival in Telmora (row 58) and every sidecar.  Prints the
sha256 of each source file read.

    python tests/extract_n1c_250_cure_critical_trip_1225_fixture.py
"""
import hashlib
from pathlib import Path

from support.town_arrival_fixture import extract

VISIT = Path("C:/hengband-backups/pdca/n1e-026-bm-tour-outpost-pingpong-1225/c250/town-arrival/"
             "20261225-044254.006194239-turn2335896")
FIXTURE = Path(__file__).with_name("fixtures") / "n1c-250-cure-critical-trip-1225"
ROWS = 59


def main():
    for path in sorted(VISIT.glob("*.*")):
        if path.is_file():
            print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name)
    extract(VISIT, FIXTURE, ROWS)
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
