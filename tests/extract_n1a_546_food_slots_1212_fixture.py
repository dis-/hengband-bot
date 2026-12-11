"""Extract tests/fixtures/n1a-546-food-slots-1212/ (tests/test_n1a_546_food_slots_1212_recorded.py).

Source: n1-a life-546 (Amberite Rogue Lv50, 14.93M gold, build bot-14cc5760f), the incident capture
``~/hengbot-soak/n1-a/life-546/incident-captures/20261212-024031-town-blocked-survival-food_ready/``
of the viewing server, copied read-only on 2026-12-12 to the worktree's untracked
``jsonlog/incidents-n1a-546-food-1212/``:

  town-arrival/           102 rows (arrival turn 19717753, 02:38:02): back by recall with the pack
                          23/23 (258.2 lb of 185.0 lb); the General Stores (rows 6, 23, 57, 87) and
                          Alchemists (rows 8, 12, 25, 44, 58) are observed with Rations and Teleport
                          scrolls on the shelves, one Teleport scroll and six Biscuits are bought,
                          the Rations eaten twice (rows 10, 67), and row 101 stops under
                          town:blocked:survival:food_ready (Rations 10/12, Teleport 10/15)

Kept: every journal row (the large ledgers the restored policy does not read left out), and
``boards.json.xz`` (as tests/extract_n1a_546_staff_acquire_1211_fixture.py): for each town the
journal entered, the latest page of each store and the first board the town showed.

    python tests/extract_n1a_546_food_slots_1212_fixture.py
"""
import lzma
import json
from pathlib import Path

from extract_n1a_546_staff_acquire_1211_fixture import _boards
from support.town_arrival_fixture import PRESET, extract

ROOT = Path(__file__).resolve().parents[1] / "jsonlog" / "incidents-n1a-546-food-1212"
FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-food-slots-1212"
ROWS = 102
LEFT_OUT = frozenset({"_loadout_report_path", "_equipment_journal_path",
                      "_overweight_surplus_record_path", "_map_memory_record_path",
                      "_character_dump_path"})


def main():
    extract(ROOT / "town-arrival", FIXTURE, ROWS, LEFT_OUT)
    (FIXTURE / "boards.json.xz").write_bytes(lzma.compress(json.dumps(
        _boards(ROOT / "town-arrival"), ensure_ascii=False).encode("utf-8"), preset=PRESET))
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
