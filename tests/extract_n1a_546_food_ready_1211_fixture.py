"""Extract tests/fixtures/n1a-546-food-ready-1211/ (tests/test_n1a_546_food_ready_1211_recorded.py).

Source: n1-a life-546 (Amberite Rogue Lv50, 14.4M gold), the incident capture
``incident-captures/20261211-040120-town-blocked-survival-food_ready`` copied read-only from the
viewing server to C:/hengband-backups/pdca/captures/n1a-546-food-ready-1211/:

  town-arrival/           25 rows (arrival turn 19492423): the town 3 visit; row 2 deposits at the
                          full Home, rows 7-15 sell a ring and buy Recall and Teleportation, row 20
                          walks to the General Store, row 21 is interrupted by the speed message,
                          row 22 leaves the travel prompt and row 24 stops under
                          town:blocked:survival:food_ready with 10 of 19 Rations

Kept: every journal row (the loadout report left out, as the other town-arrival fixtures).

    python tests/extract_n1a_546_food_ready_1211_fixture.py
"""
from pathlib import Path

from support.town_arrival_fixture import extract

ROOT = Path("C:/hengband-backups/pdca/captures/n1a-546-food-ready-1211/"
            "20261211-040120-town-blocked-survival-food_ready")
FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-food-ready-1211"
ROWS = 25


def main():
    extract(ROOT / "town-arrival", FIXTURE, ROWS, frozenset({"_loadout_report_path"}))
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
