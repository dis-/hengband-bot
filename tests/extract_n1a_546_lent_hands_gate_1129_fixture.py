"""Extract tests/fixtures/n1a-546-lent-hands-gate-1129/ (tests/test_n1a_546_lent_hands_gate_1129_recorded.py).

Source: n1-a life-546 (Amberite Rogue CL41, Angband recall depth 50, the Castle's 42), the town
visit that stopped on ``town:blocked:depth-gate:destination-50:missing-destruction,resist_neth,
see_invisible,telepathy`` (loop-detected 2026-11-29 18:30:15), read-only copies in
C:/hengband-backups/pdca/captures/n1a-546-depth-gate-1129/: the incident capture
20261129-183014-loop-detected's ``town-arrival/`` (the 18:28:20 arrival, turn 6626108, back from
a supply stock-out's one-run mining set with ドワーフのショベル in the main hand).

Kept: journal rows 0-58 (row 56 live opened the no-safe-destination fundraising), the checkpoint
and the sidecars (tests/support/town_arrival_fixture.extract), xz-compressed.

    python tests/extract_n1a_546_lent_hands_gate_1129_fixture.py
"""
from pathlib import Path

from support.town_arrival_fixture import extract

VISIT = Path("C:/hengband-backups/pdca/captures/n1a-546-depth-gate-1129/incident-captures/"
             "20261129-183014-loop-detected/town-arrival")
TARGET = Path(__file__).with_name("fixtures") / "n1a-546-lent-hands-gate-1129"
ROWS = 59


def main() -> None:
    extract(VISIT, TARGET, ROWS, frozenset({"_loadout_report_path"}))
    print(sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
