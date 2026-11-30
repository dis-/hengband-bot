r"""Extract tests/fixtures/n1a-546-weight-halt-1201/.

Source: n1-a life-546's town:blocked:survival:inventory_weight_ready stop of 2026-12-01 03:38:54
(Rogue CL47, build e835e262a), copied read-only from the viewing server's
incident-captures/20261201-033854-town-blocked-survival-inventory_weight_ready/town-arrival/ (the
checkpoint of 03:38:40, turn 9752191; the snapshots left out) to
C:\hengband-backups\pdca\captures\n1a-546-weight-halt-1201\.

The fixture keeps the checkpoint (``policy.pkl``), all 14 journal rows of the visit (the recall
scroll purchase, row 4; the town end's mining cycle, row 7; the stop, row 13) and the sidecar
files (tests/support/town_arrival_fixture.extract).

    python tests/extract_n1a_546_weight_halt_1201_fixture.py [capture directory]
"""
import sys
from pathlib import Path

from support.town_arrival_fixture import extract

SOURCE = Path(r"C:\hengband-backups\pdca\captures\n1a-546-weight-halt-1201")
TARGET = Path(__file__).with_name("fixtures") / "n1a-546-weight-halt-1201"
ROWS = 14


def main() -> None:
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else SOURCE
    visit = next((source / "incident-captures").glob("20261201-033854-*")) / "town-arrival"
    extract(visit, TARGET, ROWS)
    print(sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
