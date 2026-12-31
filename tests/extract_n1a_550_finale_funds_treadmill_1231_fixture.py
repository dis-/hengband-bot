"""Extract the fixture of tests/test_n1a_550_finale_funds_treadmill_1231_recorded.py.

Sources, read-only copies of n1-a life-550's records (build bot-84cbe7a0f): the town arrival
``20261231-120917.629441581-turn39205201`` with its first 80 journal rows (four purchases of
*Identify*, then the pages of stores 3, 2 and 6), and ``bm-1036.jsonl.gz``, the snapshots' two boards of game turn 39069707 (the Black
Market's page, 2026-12-31 10:36:02, before and after the Restore Wisdom at 48,807).  The loadout
reports are left out, as in the other town-arrival fixtures.

    python tests/extract_n1a_550_finale_funds_treadmill_1231_fixture.py <directory of the copies>
"""
import shutil
import sys
from pathlib import Path

from support.town_arrival_fixture import extract

TARGET = Path(__file__).with_name("fixtures") / "n1a-550-finale-funds-treadmill-1231"

if __name__ == "__main__":
    copies = Path(sys.argv[1])
    extract(copies / "ta" / "20261231-120917.629441581-turn39205201", TARGET, 80,
            frozenset({"_loadout_report_path"}))
    # The incident capture 20261231-124826-town-blocked-stage-deadline-home's arrival (12:45:56).
    extract(copies / "halt" / "town-arrival", TARGET.with_name("n1a-550-home-deadline-1231"), 85,
            frozenset({"_loadout_report_path"}))
    shutil.copyfile(copies / "bm-1036.jsonl.gz", TARGET / "black-market-1036.jsonl.gz")
