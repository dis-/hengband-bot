"""Extract tests/fixtures/n1a-550-finale-swap-hold-1230/ (tests/test_n1a_550_finale_swap_hold_1230_recorded.py).

Source: n1-a life-550 (Chaos Warrior Lv50, build bot-e17e648ac), the town-arrival checkpoint of the
viewing server's ``~/hengbot-soak/n1-a/life-550/incident-captures/20261230-002751-town-blocked-repetition/town-arrival``
(back in town 2026-12-30 00:24:11; the visit stopped at 00:27:51).

Kept: every sidecar, and the journal's rows up to the second board of ``town:finale-hold:phase``
(row 141).  Prints the sha256 of each source file read.

    python tests/extract_n1a_550_finale_swap_hold_1230_fixture.py <the checkpoint directory>
"""
import hashlib
import sys
from pathlib import Path

from support.town_arrival_fixture import extract

ROWS = 142


def main():
    visit = Path(sys.argv[1])
    fixture = Path(__file__).with_name("fixtures") / "n1a-550-finale-swap-hold-1230"
    for path in sorted(visit.glob("*.*")):
        if path.is_file():
            print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name)
    extract(visit, fixture, ROWS)
    print(sorted((path.name, path.stat().st_size) for path in fixture.iterdir()))


if __name__ == "__main__":
    main()
