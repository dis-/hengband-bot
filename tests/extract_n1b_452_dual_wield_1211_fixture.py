"""Extract tests/fixtures/n1b-452-dual-wield-1211/ (tests/test_n1b_452_dual_wield_1211_recorded.py).

Source: n1-b life-452 (Mindflayer Magic-Eater CL9), the jsonlog town-arrival checkpoint of
2026-12-11 02:15:12 (turn 401566), copied read-only from the viewing server to
C:/hengband-backups/pdca/captures/n1b-452-dual-wield-1211/:

  29 rows: the visit wears Broad Spear (1d9) (+5,+5) {Q34} with Cutlass (1d7) (+2,+1) in the sub
  hand (worn at 02:09:43, the visit before, whose checkpoint the server no longer keeps), shops,
  deposits and descends (row 28) without a swap.

Kept: every journal row (the loadout report left out, as the other town-arrival fixtures).

    python tests/extract_n1b_452_dual_wield_1211_fixture.py
"""
from pathlib import Path

from support.town_arrival_fixture import extract

ROOT = Path("C:/hengband-backups/pdca/captures/n1b-452-dual-wield-1211/"
            "20261211-021512.531570976-turn401566")
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-452-dual-wield-1211"
ROWS = 29


def main():
    extract(ROOT, FIXTURE, ROWS, frozenset({"_loadout_report_path"}))
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
