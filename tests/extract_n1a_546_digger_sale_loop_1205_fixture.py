"""Extract tests/fixtures/n1a-546-digger-sale-loop-1205/ (tests/test_n1a_546_digger_sale_loop_1205_recorded.py).

Source: n1-a life-546 (Amberite Rogue Lv50), 2026-12-05 21:13:20 town arrival (turn 13282691,
Angwil, Home 240 of 240), the incident capture of the 21:21:53 loop-detected stop
(``jsonlog/incidents-n1a-546-212153/town-arrival``, read-only).  Row 55 of its journal travels to
the Weaponsmith to sell the carried 穴掘りのドワーフのつるはし for the full-Home relief; the sale
admission refuses it (sale-retains-digging-tool) and rows 56-578 re-enter the shop.

Kept: the first 61 journal rows; the equipment and purchase-source journals left out (record
only).

    python tests/extract_n1a_546_digger_sale_loop_1205_fixture.py
"""
from pathlib import Path

from support.town_arrival_fixture import extract

ROOT = Path("C:/hengband/bot-client/jsonlog/incidents-n1a-546-212153/town-arrival")
FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-digger-sale-loop-1205"
ROWS = 61
LEFT_OUT = frozenset({"_equipment_journal_path", "_purchase_source_journal_path"})


def main():
    extract(ROOT, FIXTURE, ROWS, LEFT_OUT)
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
