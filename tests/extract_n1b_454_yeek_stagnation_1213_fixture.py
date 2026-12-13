"""Extract tests/fixtures/n1b-454-yeek-stagnation-1213/
(tests/test_n1b_454_yeek_stagnation_1213_recorded.py).

Source: n1-b life-454 (Mind Flayer Magic-Eater Lv33, HP 326, build bot-b4975b095 or earlier), the
viewing server's town-arrival capture ``20261213-110716.804807817-turn13112172`` (11:07:16, turn
13112172), copied read-only on 2026-12-13 to the main checkout's untracked
``jsonlog/incidents-n1b-454-yeek-stagnation-1213/``: back from the Yeek cave 11F by recall
(food-hungry) after 21 hours of going up and down its 10-12F; 68 journal rows, row 65 reads the
recall back to the Yeek cave (``rhb``, ``town:recall-to-yeek-cave``).

Kept: the first 66 journal rows (through the read) and the sidecars the restored policy reads (the
large ledgers it does not read left out, as tests/extract_n1a_546_empty_staff_recharge_1213_fixture.py).

    python tests/extract_n1b_454_yeek_stagnation_1213_fixture.py [<capture directory>]
"""
import sys
from pathlib import Path

from support.town_arrival_fixture import extract

ROOT = (Path(__file__).resolve().parents[1] / "jsonlog" / "incidents-n1b-454-yeek-stagnation-1213"
        / "20261213-110716.804807817-turn13112172")
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-454-yeek-stagnation-1213"
ROWS = 66
LEFT_OUT = frozenset({"_loadout_report_path", "_equipment_journal_path",
                      "_overweight_surplus_record_path", "_map_memory_record_path",
                      "_character_dump_path"})


def main():
    visit = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT
    extract(visit, FIXTURE, ROWS, LEFT_OUT)
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
