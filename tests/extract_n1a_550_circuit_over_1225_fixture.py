"""Extract tests/fixtures/n1a-550-circuit-over-1225/
(tests/test_n1a_550_circuit_over_1225_recorded.py).

Source: n1-a life-550, the town-arrival checkpoint 20261225-130015.669672916-turn22223762, a
read-only copy of the life's ``jsonlog/town-arrival/`` on the viewing server (build bot-0272341e9).

Kept: the journal rows up to the second paid leg to Telmora (row 75) and every sidecar.  Prints the
sha256 of each source file read.

    python tests/extract_n1a_550_circuit_over_1225_fixture.py
"""
import hashlib
from pathlib import Path

from support.town_arrival_fixture import extract

VISIT = Path("C:/hengband-backups/pdca/circuit-town-held-until-shelves-1225/"
             "20261225-130015.669672916-turn22223762")
FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-circuit-over-1225"
ROWS = 76


def main():
    for path in sorted(VISIT.glob("*.*")):
        if path.is_file():
            print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name)
    extract(VISIT, FIXTURE, ROWS)
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
