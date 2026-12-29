"""Extract tests/fixtures/n1c-255-retention-1229 (test_town_slow_1229_recorded).

A read-only copy of the n1-c life-255 town-arrival checkpoint of 2026-12-29 07:33:31
(jsonlog/town-arrival/20261229-073331.913596269-turn2040793) and its first row.

    python tests/extract_n1c_255_retention_1229_fixture.py <copied checkpoint directory>
"""
from pathlib import Path
import sys

from extract_n1d_022_home_fund_1225_fixture import RECORDS
from support.town_arrival_fixture import extract

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-255-retention-1229"


def main():
    extract(Path(sys.argv[1]), FIXTURE, 1, RECORDS)
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
