"""Extract tests/fixtures/n1a-546-packfull-food-1211/ (tests/test_n1a_546_packfull_food_1211_recorded.py).

Source: n1-a life-546 (Amberite Rogue Lv50, 14.7M gold, build bot-92de2bd20), the incident capture
``~/hengbot-soak/n1-a/life-546/incident-captures/20261211-172420-town-blocked-survival-food_ready/``
of the viewing server, copied read-only on 2026-12-11 to the worktree's untracked
``jsonlog/incidents-n1a-546-packfull-food-1211/``:

  town-arrival/           37 rows (arrival turn 19590411, 17:23:02): back from the Mountain by
                          recall with the pack 23/23; row 3 is refused by the full Home (240/240),
                          row 14 buys one Word of Recall, row 16 walks to town 1, rows 28-30 wait
                          for the General Store's restock, row 32 opens the 1F mining cycle and
                          row 36 stops under town:blocked:survival:food_ready (Rations 10/12,
                          Recall 10/11, pack 23 used / 0 free)

Kept: every journal row (the large ledgers the restored policy does not read left out).

    python tests/extract_n1a_546_packfull_food_1211_fixture.py
"""
from pathlib import Path

from support.town_arrival_fixture import extract

ROOT = Path(__file__).resolve().parents[1] / "jsonlog" / "incidents-n1a-546-packfull-food-1211"
FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-packfull-food-1211"
ROWS = 37
LEFT_OUT = frozenset({"_loadout_report_path", "_equipment_journal_path",
                      "_overweight_surplus_record_path", "_map_memory_record_path",
                      "_character_dump_path"})


def main():
    extract(ROOT / "town-arrival", FIXTURE, ROWS, LEFT_OUT)
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
