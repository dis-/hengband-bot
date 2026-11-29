"""Extract tests/fixtures/n1b-424-store-roundtrip-1129/ (tests/test_n1b_424_store_roundtrip_1129_recorded.py).

Source: n1-b life-424 (Klackon Magic-Eater, CL25), the incident capture
``incident-captures/20261129-212200-loop-detected`` copied read-only from the viewing server to
C:/hengband-backups/pdca/captures/n1b-424-store-roundtrip-1129/:

  town-arrival/           the arrival of 2026-11-29 21:14:09 (turn 2242341, build bot-8ae816022),
                          712 journal rows (the journal's cap; the loop-detected stop at 21:22:00
                          is past it)

Kept: the first ``ROWS`` journal rows: the arrival to the cross-town Alchemist's purchase page
(row 23), the Temple/Alchemist alternation, and the Teleport round trip from row 376 on (the
loadout report left out, as the other town-arrival fixtures).

    python tests/extract_n1b_424_store_roundtrip_1129_fixture.py
"""
from pathlib import Path

from support.town_arrival_fixture import extract

ROOT = Path("C:/hengband-backups/pdca/captures/n1b-424-store-roundtrip-1129/20261129-212200-loop-detected")
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-424-store-roundtrip-1129"
ROWS = 380


def main():
    extract(ROOT / "town-arrival", FIXTURE, ROWS, frozenset({"_loadout_report_path"}))
    print(ROWS, sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
