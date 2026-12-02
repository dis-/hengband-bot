r"""Extract tests/fixtures/n1a-546-feet-swap-1202/.

Source: n1-a life-546's town:blocked:stage-deadline:equipment stop of 2026-12-02 10:45:07 (Rogue
Lv50, turn 11111373), copied read-only from the viewing server's incident-captures/
20261202-104506-town-blocked-stage-deadline-equipment/town-arrival/ (the checkpoint of 10:44:19,
turn 11109641; the snapshots left out) to
C:\hengband-backups\pdca\captures\pack-room-one-answer-1202\.  The journal is kept up to the
fourth equipment-mutation:busy row (``ROWS``): the later rows repeat it.

    python tests/extract_n1a_546_feet_swap_1202_fixture.py [capture directory]
"""
import sys
from pathlib import Path

from support.town_arrival_fixture import extract

SOURCE = Path(r"C:\hengband-backups\pdca\captures\pack-room-one-answer-1202")
TARGET = Path(__file__).with_name("fixtures") / "n1a-546-feet-swap-1202"
ROWS = 76


def main() -> None:
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else SOURCE
    visit = next((source / "incident-captures").glob("20261202-104506-*")) / "town-arrival"
    extract(visit, TARGET, ROWS)
    print(ROWS, sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
