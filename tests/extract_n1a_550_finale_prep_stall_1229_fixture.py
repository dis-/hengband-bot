"""Extract tests/fixtures/n1a-550-finale-prep-stall-1229/ (tests/test_n1a_550_finale_prep_stall_1229_recorded.py).

Source: n1-a life-550 (Chaos Warrior Lv50, build bot-2bc665ae7), the town-arrival checkpoint of the
viewing server's ``~/hengbot-soak/n1-a/life-550/jsonlog/town-arrival/20261229-041758.947688822-turn25447641``
(back in town 2026-12-29 04:17:58; the visit stopped at 04:20:47, capture
20261229-042051-town-blocked-repetition).

Kept: every journal row and every sidecar.  Prints the sha256 of each source file read.

    python tests/extract_n1a_550_finale_prep_stall_1229_fixture.py <the checkpoint directory>
"""
import hashlib
import sys
from pathlib import Path

from support.town_arrival_fixture import extract


def main():
    visit = Path(sys.argv[1])
    fixture = Path(__file__).with_name("fixtures") / "n1a-550-finale-prep-stall-1229"
    for path in sorted(visit.glob("*.*")):
        if path.is_file():
            print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name)
    extract(visit, fixture, None)
    print(sorted((path.name, path.stat().st_size) for path in fixture.iterdir()))


if __name__ == "__main__":
    main()
