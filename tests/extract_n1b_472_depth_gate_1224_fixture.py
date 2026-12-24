"""Extract tests/fixtures/n1b-472-depth-gate-1224/ (tests/test_n1b_472_depth_gate_1224_recorded.py).

Source: n1-b life-472 (Amberite Warrior-Mage Lv29), the town-arrival checkpoint
20261224-152843.862499651-turn4563093, a read-only copy of the life's ``jsonlog/town-arrival/`` on
the viewing server: the process restarted on the very board (turn 4563093) of the stop of 15:28:37.
The stopped processes' own checkpoints were no longer retained.

Kept: every journal row and every sidecar.  Prints the sha256 of each source file read.

    python tests/extract_n1b_472_depth_gate_1224_fixture.py
"""
import hashlib
from pathlib import Path

from support.town_arrival_fixture import extract

VISIT = Path("C:/hengband-backups/pdca/n1b-472-depth-gate-resist-conf-1224/new2/"
             "20261224-152843.862499651-turn4563093")
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-472-depth-gate-1224"
ALL_ROWS = 10_000


def main():
    for path in sorted(VISIT.glob("*.*")):
        if path.is_file():
            print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name)
    extract(VISIT, FIXTURE, ALL_ROWS)
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
