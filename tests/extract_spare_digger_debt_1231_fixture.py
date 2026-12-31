"""Extract the fixture of tests/test_spare_digger_debt_1231_recorded.py.

Source, a read-only copy in C:/hengband-backups/pdca/n1c-257-restore-blocked-1231/: n1-c life-257
(build bot-84cbe7a0f), the incident capture 20261231-121111 of
equipment-transaction:restore-blocked-terminal.  Its town arrival is back from the mining floor
with a shovel in each hand; row 20 of the journal is the stop.  The loadout reports are left out,
as in the other town-arrival fixtures.

    python tests/extract_spare_digger_debt_1231_fixture.py
"""
from pathlib import Path

from support.town_arrival_fixture import extract

ROOT = Path("C:/hengband-backups/pdca/n1c-257-restore-blocked-1231")
FIXTURES = Path(__file__).with_name("fixtures")

if __name__ == "__main__":
    extract(ROOT / "20261231-121111" / "town-arrival",
            FIXTURES / "n1c-257-spare-digger-debt-1231", 21, frozenset({"_loadout_report_path"}))
