r"""Extract tests/fixtures/n1a-546-unsellable-leave-1201/.

Source: n1-a life-546's town:blocked:stage-deadline:sell stop of 2026-12-01 00:53:56 (Rogue CL47,
build a29197ba4), copied read-only from the viewing server's
incident-captures/20261201-005356-town-blocked-stage-deadline-sell/town-arrival/ (the checkpoint
of 00:53:29, turn 9632261; the snapshots left out) to
C:\hengband-backups\pdca\captures\n1a-546-unsellable-leave-1201\.

The fixture keeps the checkpoint (``policy.pkl``), all 51 journal rows of the visit (the full-Home
sale of the dark book, rows 24-27; the Weaponsmith's six unsellable-leave rounds, rows 32-49; the
stop, row 50) and the sidecar files (tests/support/town_arrival_fixture.extract).

    python tests/extract_n1a_546_unsellable_leave_1201_fixture.py [capture directory]
"""
import sys
from pathlib import Path

from support.town_arrival_fixture import extract

SOURCE = Path(r"C:\hengband-backups\pdca\captures\n1a-546-unsellable-leave-1201")
TARGET = Path(__file__).with_name("fixtures") / "n1a-546-unsellable-leave-1201"
ROWS = 51


def main() -> None:
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else SOURCE
    visit = next((source / "incident-captures").glob("20261201-005356-*")) / "town-arrival"
    extract(visit, TARGET, ROWS)
    print(sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
