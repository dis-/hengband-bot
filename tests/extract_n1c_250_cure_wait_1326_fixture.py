"""Extract tests/fixtures/n1c-250-cure-wait-1326/ (tests/test_n1c_250_cure_wait_1326_recorded.py).

Source: n1-c life-250 (Magic-Eater Lv39), the town-arrival checkpoint of its incident capture
20261225-132631-town-blocked-survival-cure_critical_ready, a read-only copy from the viewing server:
the visit from the arrival (13:26:25) to the stop of 13:26:31 (its last row).

Kept: every journal row (18) and every sidecar.  Prints the sha256 of each source file read.

    python tests/extract_n1c_250_cure_wait_1326_fixture.py
"""
import hashlib
from pathlib import Path

from support.town_arrival_fixture import extract

VISIT = Path("C:/hengband-backups/pdca/cure-restock-wait-kept-1225/c250-1326/"
             "20261225-132631-town-blocked-survival-cure_critical_ready/town-arrival")
FIXTURE = Path(__file__).with_name("fixtures") / "n1c-250-cure-wait-1326"
ROWS = 18


def main():
    for path in sorted(VISIT.glob("*.*")):
        if path.is_file():
            print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name)
    extract(VISIT, FIXTURE, ROWS)
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
