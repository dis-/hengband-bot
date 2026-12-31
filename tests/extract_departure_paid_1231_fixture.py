"""Extract the fixture of tests/test_departure_paid_1231_recorded.py.

Source, a read-only copy in C:/hengband-backups/pdca/n1b-476-gold-drain-churn-1231/: n1-b life-476
(build bot-5f2666426), the town arrival ``20261231-093420.943336057-turn12174415`` (back from the
Yeek cave 1F with 2,735 gold) and its first 34 journal rows: row 33 is the walk back to the cave.
The loadout reports are left out, as in the other town-arrival fixtures.

    python tests/extract_departure_paid_1231_fixture.py
"""
from pathlib import Path

from support.town_arrival_fixture import extract

ROOT = Path("C:/hengband-backups/pdca/n1b-476-gold-drain-churn-1231/town-arrival")
FIXTURES = Path(__file__).with_name("fixtures")

if __name__ == "__main__":
    extract(ROOT / "20261231-093420.943336057-turn12174415",
            FIXTURES / "n1b-476-departure-paid-1231", 34, frozenset({"_loadout_report_path"}))
