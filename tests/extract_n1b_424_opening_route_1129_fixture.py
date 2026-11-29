"""Extract tests/fixtures/n1b-424-opening-route-1129/ (tests/test_n1b_424_opening_route_1129_recorded.py).

Source: n1-b life-424 (Klackon Magic-Eater CL15; build bf1449a9b), copied read-only from the viewing
server (``~/hengbot-soak/n1-b/life-424/jsonlog/town-arrival``) to
C:/hengband-backups/pdca/captures/me-q34-at-birth-1129/:

  town-arrival/20261129-181311.228463514-turn868241/
                          the Outpost visit of 18:13:11: the Q34 report (row 38), the Ring of
                          Warning, the opening route's shops, a shovel bought (rows 51-52) and the
                          stop ``quest:blocked:opening-route`` (row 54,
                          ``purchase-pack-full:fundraising-detection``)

Kept: every journal row (the loadout report left out, as the other town-arrival fixtures).

    python tests/extract_n1b_424_opening_route_1129_fixture.py
"""
from pathlib import Path

from support.town_arrival_fixture import extract

ROOT = Path("C:/hengband-backups/pdca/captures/me-q34-at-birth-1129/town-arrival")
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-424-opening-route-1129"
ROWS = 55


def main():
    extract(ROOT / "20261129-181311.228463514-turn868241", FIXTURE, ROWS,
            frozenset({"_loadout_report_path"}))
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
