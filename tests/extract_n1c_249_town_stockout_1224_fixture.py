"""Extract tests/fixtures/n1c-249-town-stockout-{first,resume}-1224/
(tests/test_n1c_249_town_stockout_1224_recorded.py).

Source: n1-c life-249 (Zombie Magic-Eater Lv38, build bot-d5f1b7f3e), the two town-arrival
checkpoints of 2026-12-24 that ended in town:blocked:departure-unsatisfiable, a read-only copy of
the life's ``jsonlog/town-arrival/`` on the viewing server:

  20261224-051709.220644049-turn6334957/   the return from dungeon 12 64F; its last row is the stop
                                           of 05:17:14 (decision_sequence 17743)
  20261224-051834.540425555-turn6335309/   the restarted process; its last row is the stop of 05:18:39

Kept: every journal row and every sidecar.  Prints the sha256 of each source file read.

    python tests/extract_n1c_249_town_stockout_1224_fixture.py
"""
import hashlib
from pathlib import Path

from support.town_arrival_fixture import extract

ROOT = Path("C:/hengband-backups/pdca/n1c-249-town-stockout-1224/jsonlog/town-arrival")
FIXTURES = Path(__file__).with_name("fixtures")
VISITS = {"n1c-249-town-stockout-first-1224": "20261224-051709.220644049-turn6334957",
          "n1c-249-town-stockout-resume-1224": "20261224-051834.540425555-turn6335309"}
ALL_ROWS = 10_000


def main():
    for name, visit in VISITS.items():
        for path in sorted((ROOT / visit).glob("*.*")):
            if path.is_file():
                print(hashlib.sha256(path.read_bytes()).hexdigest(), f"{visit}/{path.name}")
        extract(ROOT / visit, FIXTURES / name, ALL_ROWS)
        print(name, sorted((path.name, path.stat().st_size) for path in (FIXTURES / name).iterdir()))


if __name__ == "__main__":
    main()
