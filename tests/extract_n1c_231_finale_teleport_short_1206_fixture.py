"""Extract tests/fixtures/n1c-231-finale-teleport-short-1206/ (tests/test_n1c_231_finale_teleport_short_1206_recorded.py).

Source: n1-c life-231 (zombie Magic-Eater Lv50, preparing the 99F/100F finale), the 2026-12-06
01:06:40 town arrival (turn 6205172), the incident capture of the 01:07:13 stop
``town:blocked:finale-supplies-short:teleport:not-due:1:0``
(``jsonlog/incidents-n1c-231-010719/town-arrival``, read-only).  Its 46 journal rows: the finale
swap at Home (rows 3-37), the Home list (rows 39-40), the Alchemist (rows 41-43: 2 Word of Recall
bought, 31 Teleportation left on its shelf at 58 gold), the stop (rows 44-45).

Kept: every journal row; the equipment and purchase-source journals left out (record only).

    python tests/extract_n1c_231_finale_teleport_short_1206_fixture.py
"""
from pathlib import Path

from support.town_arrival_fixture import extract

ROOT = Path(__file__).resolve().parents[1] / "jsonlog" / "incidents-n1c-231-010719" / "town-arrival"
FIXTURE = Path(__file__).with_name("fixtures") / "n1c-231-finale-teleport-short-1206"
ROWS = 46
LEFT_OUT = frozenset({"_equipment_journal_path", "_purchase_source_journal_path"})


def main():
    extract(ROOT, FIXTURE, ROWS, LEFT_OUT)
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
