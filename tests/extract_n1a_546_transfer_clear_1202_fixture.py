r"""Extract tests/fixtures/n1a-546-transfer-clear-1202/.

Source: n1-a life-546's town:blocked:survival:equipment_transfer_clear stop of 2026-12-02 10:46:52
(Rogue Lv50, turn 11112100, build bot-06975e862), copied read-only from the viewing server's
incident-captures/20261202-104652-town-blocked-survival-equipment_transfer_clear/town-arrival/
(the resume's checkpoint of 10:46:24, turn 11111373; the snapshots left out) to
C:\hengband-backups\pdca\captures\pack-room-one-answer-1202\.  All 37 journal rows are kept.

    python tests/extract_n1a_546_transfer_clear_1202_fixture.py [capture directory]
"""
import sys
from pathlib import Path

from support.town_arrival_fixture import extract

SOURCE = Path(r"C:\hengband-backups\pdca\captures\pack-room-one-answer-1202")
TARGET = Path(__file__).with_name("fixtures") / "n1a-546-transfer-clear-1202"
ROWS = 37


def main() -> None:
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else SOURCE
    visit = next((source / "incident-captures").glob("20261202-104652-*")) / "town-arrival"
    extract(visit, TARGET, ROWS)
    print(ROWS, sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
