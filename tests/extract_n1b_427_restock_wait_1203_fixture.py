r"""Extract tests/fixtures/n1b-427-restock-wait-1203/.

Source: n1-b life-427's town:blocked:stage-deadline:buy stop of 2026-12-03 07:02:18 (Magic-Eater
Lv42, turn 10317094, build bot-6680a7f3a), copied read-only from the viewing server's
incident-captures/20261203-070218-town-blocked-stage-deadline-buy/town-arrival/ (the arrival's
checkpoint of 07:01:53, turn 10301901; the snapshots left out) to
C:\hengband-backups\pdca\captures\broke-restock-wait-1203\.  All 53 journal rows are kept.

    python tests/extract_n1b_427_restock_wait_1203_fixture.py [capture directory]
"""
import sys
from pathlib import Path

from support.town_arrival_fixture import extract

SOURCE = Path(r"C:\hengband-backups\pdca\captures\broke-restock-wait-1203")
TARGET = Path(__file__).with_name("fixtures") / "n1b-427-restock-wait-1203"
ROWS = 53


def main() -> None:
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else SOURCE
    visit = next((source / "incident-captures").glob("20261203-070218-*")) / "town-arrival"
    extract(visit, TARGET, ROWS)
    print(ROWS, sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
