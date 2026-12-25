"""Extract tests/fixtures/n1e-027-staff-search-pingpong-1225/
(tests/test_n1e_027_staff_search_pingpong_1225_recorded.py).

Source: n1-e life-027 (Magic-Eater Lv8), the town-arrival checkpoint of the incident capture
20261225-135613-town-blocked-stage-deadline-buy, a read-only copy from the viewing server (build
bot-4f8ea2014).

Kept: the journal rows up to the second leg out (row 60) and every sidecar.  Prints the
sha256 of each source file read.

    python tests/extract_n1e_027_staff_search_pingpong_1225_fixture.py
"""
import hashlib
from pathlib import Path

from support.town_arrival_fixture import extract

VISIT = Path("C:/hengband-backups/pdca/staff-search-pingpong-1225/"
             "20261225-135613-town-blocked-stage-deadline-buy/town-arrival")
FIXTURE = Path(__file__).with_name("fixtures") / "n1e-027-staff-search-pingpong-1225"
ROWS = 61


def main():
    for path in sorted(VISIT.glob("*.*")):
        if path.is_file():
            print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name)
    extract(VISIT, FIXTURE, ROWS)
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
