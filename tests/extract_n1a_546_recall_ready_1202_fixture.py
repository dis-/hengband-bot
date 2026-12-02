r"""Extract tests/fixtures/n1a-546-recall-ready-1202/.

Source: n1-a life-546's town:blocked:survival:recall_departure_ready stop of 2026-12-02 20:39:40
(Rogue Lv50, turn 11139180, build bot-71c25f177), copied read-only from the viewing server's
incident-captures/20261202-203940-town-blocked-survival-recall_departure_ready/town-arrival/
(the checkpoint of 20:39:25, turn 11138822; the snapshots left out) to
C:\hengband-backups\pdca\captures\recall-ready-2039-1202\.  All 31 journal rows are kept.

    python tests/extract_n1a_546_recall_ready_1202_fixture.py [capture directory]
"""
import sys
from pathlib import Path

from support.town_arrival_fixture import extract

SOURCE = Path(r"C:\hengband-backups\pdca\captures\recall-ready-2039-1202")
TARGET = Path(__file__).with_name("fixtures") / "n1a-546-recall-ready-1202"
ROWS = 31


def main() -> None:
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else SOURCE
    visit = next((source / "incident-captures").glob("20261202-203940-*")) / "town-arrival"
    extract(visit, TARGET, ROWS)
    print(ROWS, sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
