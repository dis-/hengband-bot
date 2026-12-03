r"""Extract tests/fixtures/n1b-427-jerky-buy-1203/.

Source: n1-b life-427's loop-detected stop of 2026-12-03 12:33:55 (Magic-Eater Lv42, build
bot-7f5381c42), copied read-only from the viewing server's
incident-captures/20261203-123355-loop-detected/town-arrival/ (the arrival's checkpoint at turn
10616153; the snapshots left out) to C:\hengband-backups\pdca\captures\n1b-427-wild-global-loop-1203\.
The first 37 journal rows are kept: row 36 is the General Store's buy of 24 Jerky (turn 10616865)
with Rations and Elvish Waybread on the page.

    python tests/extract_n1b_427_jerky_buy_1203_fixture.py [capture directory]
"""
import sys
from pathlib import Path

from support.town_arrival_fixture import extract

SOURCE = Path(r"C:\hengband-backups\pdca\captures\n1b-427-wild-global-loop-1203")
TARGET = Path(__file__).with_name("fixtures") / "n1b-427-jerky-buy-1203"
ROWS = 37


def main() -> None:
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else SOURCE
    visit = next((source / "incident-captures").glob("20261203-123355-*")) / "town-arrival"
    extract(visit, TARGET, ROWS)
    print(ROWS, sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
