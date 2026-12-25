"""Extract tests/fixtures/n1c-250-tried-towns-stale-1225/
(tests/test_n1c_250_tried_towns_stale_1225_recorded.py).

Source: n1-c life-250 (Magic-Eater Lv37), the town-arrival checkpoint
20261225-093759.639692175-turn2337427, a read-only copy of the life's ``jsonlog/town-arrival/`` on
the viewing server: the restarted process's visit, to the stop of 09:38:06 (its last row).

Kept: every journal row (31) and every sidecar.  Prints the sha256 of each source file read.

    python tests/extract_n1c_250_tried_towns_stale_1225_fixture.py
"""
import hashlib
from pathlib import Path

from support.town_arrival_fixture import extract

VISIT = Path("C:/hengband-backups/pdca/n1c-250-tried-towns-stale-1225/town-arrival/"
             "20261225-093759.639692175-turn2337427")
FIXTURE = Path(__file__).with_name("fixtures") / "n1c-250-tried-towns-stale-1225"
ROWS = 31


def main():
    for path in sorted(VISIT.glob("*.*")):
        if path.is_file():
            print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name)
    extract(VISIT, FIXTURE, ROWS)
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
