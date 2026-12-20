"""Extract tests/fixtures/n1d-015-relief-census-1220/ (tests/test_n1d_015_relief_census_1220_recorded.py).

Source: n1-d life-015 (Magic Eater Lv50), the capture
``captures/20261220-195837-no-key-exhausted/`` of the owner halt on no-key-exhausted at
2026-12-20 19:58:37 (build bot-6c7c7ab8d), and a read-only copy of the visit's town-arrival
checkpoint ``jsonlog/town-arrival/20261220-195807.760574053-turn7622262`` in
C:/hengband-backups/pdca/n1d-015-nokey-1220/: the arrival (19:58:07) and the whole visit's journal
(23 rows); row 22 is the stop, ``shop:approach`` with no key.

Kept: every journal row, the loadout report left out, as the other town-arrival fixtures.

    python tests/extract_n1d_015_relief_census_1220_fixture.py
"""
from pathlib import Path

from support.town_arrival_fixture import extract

ROOT = Path("C:/hengband-backups/pdca/n1d-015-nokey-1220/jsonlog/town-arrival")
FIXTURE = Path(__file__).with_name("fixtures") / "n1d-015-relief-census-1220"
ROWS = 23


def main():
    extract(ROOT / "20261220-195807.760574053-turn7622262", FIXTURE, ROWS,
            frozenset({"_loadout_report_path"}))
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
