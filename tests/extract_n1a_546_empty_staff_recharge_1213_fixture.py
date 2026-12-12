"""Extract tests/fixtures/n1a-546-empty-staff-recharge-1213/
(tests/test_n1a_546_empty_staff_recharge_1213_recorded.py).

Source: n1-a life-546 (Amberite Rogue Lv50, 16.2M gold, build bot-f633996d5), the viewing server's
town-arrival capture ``20261213-060422.465708059-turn20027051`` (06:04:22, turn 20027051), copied
read-only on 2026-12-13 to the main checkout's untracked
``jsonlog/incidents-n1a-546-norecharge-1213/``: back from the Mountain 45F by recall (pack-full)
carrying an empty Staff of *Destruction* (0 charges); 36 journal rows, row 34 reads the recall
(``rlj``, ``town:repetition-depart:recall``) back to the Mountain without the Tower's recharge.

Kept: every journal row (the large ledgers the restored policy does not read left out), and
``boards.json.xz`` (as tests/extract_n1a_546_staff_acquire_1211_fixture.py): for each town the
journal entered, the latest page of each store and the first board the town showed.

    python tests/extract_n1a_546_empty_staff_recharge_1213_fixture.py [<capture directory>]
"""
import json
import lzma
import sys
from pathlib import Path

from extract_n1a_546_staff_acquire_1211_fixture import _boards
from support.town_arrival_fixture import PRESET, extract

ROOT = (Path(__file__).resolve().parents[1] / "jsonlog" / "incidents-n1a-546-norecharge-1213"
        / "20261213-060422.465708059-turn20027051")
FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-empty-staff-recharge-1213"
ROWS = 36
LEFT_OUT = frozenset({"_loadout_report_path", "_equipment_journal_path",
                      "_overweight_surplus_record_path", "_map_memory_record_path",
                      "_character_dump_path"})


def main():
    visit = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT
    extract(visit, FIXTURE, ROWS, LEFT_OUT)
    (FIXTURE / "boards.json.xz").write_bytes(lzma.compress(json.dumps(
        _boards(visit), ensure_ascii=False).encode("utf-8"), preset=PRESET))
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
