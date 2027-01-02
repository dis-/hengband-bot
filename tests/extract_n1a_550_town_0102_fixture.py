"""Extract the town fixture of tests/test_town_choose_key_slow_0102_recorded.py.

Source, a read-only copy in C:/hengband-backups/pdca/town-choose-key-slow-0102/visits/: n1-a life-550's
town arrival ``20270102-105605.250846223-turn41091811`` and its first 10 journal rows.  Left out: the
loadout memory (its answers are the recording build's) and the journals no decision of these rows reads.

    python tests/extract_n1a_550_town_0102_fixture.py
"""
from pathlib import Path

from support.town_arrival_fixture import extract

ROOT = Path("C:/hengband-backups/pdca/town-choose-key-slow-0102/visits")
FIXTURES = Path(__file__).with_name("fixtures")

if __name__ == "__main__":
    extract(ROOT / "n1-a-20270102-105605.250846223-turn41091811", FIXTURES / "n1a-550-town-0102", 10,
            frozenset({"_loadout_report_path", "_loadout_memory_path", "_purchase_source_journal_path",
                       "_equipment_journal_path"}))
