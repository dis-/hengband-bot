"""Extract tests/fixtures/n1e-026-bm-tour-pingpong-1225/
(tests/test_n1e_026_bm_tour_pingpong_1225_recorded.py).

Source: n1-e life-026 (Magic-Eater Lv50), the town-arrival checkpoint
20261225-041009.759866397-turn5252252, a read-only copy of the life's ``jsonlog/town-arrival/`` on
the viewing server: the visit whose inn legs alternated from 04:11:03 until the town-residence stop
of 04:22:33.

Kept: the journal rows up to the second leg to Morivant (row 150) and every sidecar.  Prints the
sha256 of each source file read.

    python tests/extract_n1e_026_bm_tour_pingpong_1225_fixture.py
"""
import hashlib
from pathlib import Path

from support.town_arrival_fixture import extract

VISIT = Path("C:/hengband-backups/pdca/n1e-026-bm-tour-outpost-pingpong-1225/town-arrival/"
             "20261225-041009.759866397-turn5252252")
FIXTURE = Path(__file__).with_name("fixtures") / "n1e-026-bm-tour-pingpong-1225"
ROWS = 151


def main():
    for path in sorted(VISIT.glob("*.*")):
        if path.is_file():
            print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name)
    extract(VISIT, FIXTURE, ROWS)
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
