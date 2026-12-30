"""Extract the fixture of tests/test_spare_book_sale_1230_recorded.py.

Source, a read-only copy in C:/hengband-backups/pdca/n1b-476-scavenge-churn-1230/: n1-b life-476
(build bot-ab639b3b3), the town arrival ``20261230-222943.966866837-turn10777529`` (back from the
Yeek cave 1F with 332 gold) and its first 4 journal rows.  The loadout reports are left out, as in
the other town-arrival fixtures.

    python tests/extract_spare_book_sale_1230_fixture.py
"""
from pathlib import Path

from support.town_arrival_fixture import extract

ROOT = Path("C:/hengband-backups/pdca/n1b-476-scavenge-churn-1230/town-arrival")
FIXTURES = Path(__file__).with_name("fixtures")

if __name__ == "__main__":
    extract(ROOT / "20261230-222943.966866837-turn10777529",
            FIXTURES / "n1b-476-spare-book-sale-1230", 4, frozenset({"_loadout_report_path"}))
