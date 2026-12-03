r"""Extract tests/fixtures/n1a-546-cure-critical-deposit-1203/.

Source: n1-a life-546's town:blocked:survival:cure_critical_ready stop of 2026-12-03 17:14:56
(Amberite Rogue Lv50, turn 12188279, build bot-c75349709), copied read-only from the viewing
server's incident-captures/20261203-171456-town-blocked-survival-cure_critical_ready/town-arrival/
(the checkpoint of 17:14:19, turn 12186492; the snapshots left out).  All 66 journal rows are kept.

    python tests/extract_n1a_546_cure_critical_deposit_1203_fixture.py <capture directory>
"""
import sys
from pathlib import Path

from support.town_arrival_fixture import extract

TARGET = Path(__file__).with_name("fixtures") / "n1a-546-cure-critical-deposit-1203"
ROWS = 66


def main() -> None:
    capture = Path(sys.argv[1])
    extract(capture / "town-arrival", TARGET, ROWS)
    print(ROWS, sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
