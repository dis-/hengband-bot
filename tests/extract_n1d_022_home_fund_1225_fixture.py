"""Extract the fixture of tests/test_home_fund_quest_once_1225_recorded.py.

A read-only copy of the n1-d life-022 town-arrival checkpoint of 2026-12-25 00:54:21 in
C:/hengband-backups/pdca/decision-stall-loadout-1224/live/, and its first 7 rows (decisions 13827 to
13833).

    python tests/extract_n1d_022_home_fund_1225_fixture.py
"""
from pathlib import Path

from support.town_arrival_fixture import extract

SOURCE = Path("C:/hengband-backups/pdca/decision-stall-loadout-1224/live/n1-d/town-arrival"
              "/20261225-005421.388056243-turn5217032")
FIXTURE = Path(__file__).with_name("fixtures") / "n1d-022-home-fund-1225"
RECORDS = frozenset({"_loadout_report_path", "_loadout_memory_path", "_equipment_journal_path",
                     "_purchase_source_journal_path", "_map_memory_record_path"})


def main():
    extract(SOURCE, FIXTURE, 7, RECORDS)
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
