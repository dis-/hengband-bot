"""Extract the fixture of tests/test_n1e_026_finale_owned_1225_recorded.py.

A read-only copy of the n1-e life-026 town-arrival checkpoint of 2026-12-25 13:04:47 (server
jsonlog/town-arrival/20261225-130447.239369698-turn5696901, copied to
C:/hengband-backups/pdca/finale-owned-search-1225/arr/n1-e/), its first 8 rows (decisions 22472 to
22479) and the remembered loadout searches the town read (``_loadout_memory_path``).

    python tests/extract_n1e_026_finale_owned_1225_fixture.py
"""
from pathlib import Path

from support.town_arrival_fixture import extract

SOURCE = Path("C:/hengband-backups/pdca/finale-owned-search-1225/arr/n1-e"
              "/20261225-130447.239369698-turn5696901")
FIXTURE = Path(__file__).with_name("fixtures") / "n1e-026-finale-owned-1225"
RECORDS = frozenset({"_loadout_report_path", "_equipment_journal_path",
                     "_purchase_source_journal_path", "_map_memory_record_path"})


def main():
    extract(SOURCE, FIXTURE, 8, RECORDS)
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
