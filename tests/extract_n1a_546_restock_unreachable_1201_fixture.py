r"""Extract tests/fixtures/n1a-546-restock-unreachable-1201/.

Source: n1-a life-546's town:blocked:restock-store-unreachable stop of 2026-12-01 20:44:06 (Rogue
Lv50, build bot-aeb3f9d22, 25 s after the restart, turn 10765340), copied read-only from the
viewing server's incident-captures/20261201-204406-town-blocked-restock-store-unreachable/
town-arrival/ (the checkpoint of 20:43:45, turn 10764601; the snapshots left out) to
C:\hengband-backups\pdca\captures\restock-unreachable-1201\.

The fixture keeps the checkpoint (``policy.pkl``), every journal row of the visit (the weight
deposit of 47 arrows, the General Store's purchase of 45 arrows, its two empty visits and the
stop) and the sidecar files (tests/support/town_arrival_fixture.extract).

    python tests/extract_n1a_546_restock_unreachable_1201_fixture.py [capture directory]
"""
import gzip
import sys
from pathlib import Path

from support.town_arrival_fixture import extract

SOURCE = Path(r"C:\hengband-backups\pdca\captures\restock-unreachable-1201")
TARGET = Path(__file__).with_name("fixtures") / "n1a-546-restock-unreachable-1201"


def main() -> None:
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else SOURCE
    visit = next((source / "incident-captures").glob("20261201-204406-*")) / "town-arrival"
    rows = len(gzip.decompress((visit / "journal.jsonl.gz").read_bytes()).splitlines())
    extract(visit, TARGET, rows)
    print(rows, sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
