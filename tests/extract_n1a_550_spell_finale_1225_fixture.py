"""Extract tests/fixtures/n1a-550-spell-finale-1225/ (tests/test_n1a_550_spell_finale_gear_1225_recorded.py).

Source: n1-a life-550 (Amberite Chaos Warrior Lv50, Angband recall depth 95), its town arrival of
2026-12-25 05:15:17 (turn 21400091), a read-only copy (scp).  The checkpoint of the 05:01 town
visit had already been rotated away on the server.  Kept: the arrival's live policy, the first
``ROWS`` journal rows (the visit's loadout search runs on row 6) and the sidecars but the journals
no decision of these rows reads.

    python tests/extract_n1a_550_spell_finale_1225_fixture.py
"""
import tests  # noqa: F401 -- isolate live runtime files

from pathlib import Path

from support.town_arrival_fixture import extract

VISIT = Path("C:/hengband-backups/pdca/n1a-550-spell-finale-prep-1225/town-arrival/"
             "20261225-051517.418919164-turn21400091")
FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-spell-finale-1225"
ROWS = 7
LEFT_OUT = frozenset({"_purchase_source_journal_path", "_overweight_surplus_record_path",
                      "_loadout_memory_path", "_loadout_report_path"})


if __name__ == "__main__":
    extract(VISIT, FIXTURE, ROWS, LEFT_OUT)
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))
