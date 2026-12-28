"""Extract tests/fixtures/n1b-472-cure-stop-1044/ and -1113/ (tests/test_n1b_472_cure_stop_1228_recorded.py).

Source: n1-b life-472 (Warrior-Mage Lv43, build bot-2b5aabf3b), the town-arrival checkpoints of its
incident captures on the viewing server, ``~/hengbot-soak/n1-b/life-472/incident-captures/``:
20261228-104418-town-blocked-survival-cure_critical_ready (the visit 10:43:49-10:44:18) and
20261228-111357-town-blocked-survival-cure_critical_ready (11:12:07-11:13:57).

Kept: every journal row (55 and 152, the last one the stop) and every sidecar.  Prints the sha256
of each source file read.

    python tests/extract_n1b_472_cure_stop_1228_fixture.py <directory holding the two captures>
"""
import hashlib
import sys
from pathlib import Path

from support.town_arrival_fixture import extract

CAPTURES = {
    "n1b-472-cure-stop-1044": ("20261228-104418-town-blocked-survival-cure_critical_ready", 55),
    "n1b-472-cure-stop-1113": ("20261228-111357-town-blocked-survival-cure_critical_ready", 152),
}


def main():
    for name, (capture, rows) in CAPTURES.items():
        visit = Path(sys.argv[1]) / capture / "town-arrival"
        fixture = Path(__file__).with_name("fixtures") / name
        for path in sorted(visit.glob("*.*")):
            if path.is_file():
                print(hashlib.sha256(path.read_bytes()).hexdigest(), capture[:15], path.name)
        extract(visit, fixture, rows)
        print(sorted((path.name, path.stat().st_size) for path in fixture.iterdir()))


if __name__ == "__main__":
    main()
