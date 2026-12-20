"""Extract tests/fixtures/n1a-550-wand-trip-away-1220/ (tests/test_n1a_550_wand_trip_away_1220_recorded.py).

Source: n1-a life-550 (Amberite Chaos Warrior Lv49, build bot-6c7c7ab8d), the incident capture
``incident-captures/20261220-201419-town-blocked-stage-deadline-buy/`` of the owner halt on
town:blocked:stage-deadline:buy at 2026-12-20 20:14:19, a read-only copy of its ``town-arrival/``
in C:/hengband-backups/pdca/n1a-550-town-alternation-1220/incident-captures/...: the checkpoint
of the visit's arrival (20:13:02, turn 13090181) and its journal.  Rows 26-27 take the inn to
Morivant for the wands (town:wand-recharge:travel), rows 30-31 the fixed quest's prepare-return
back, and row 40 the wand trip's inn again (the cycle repeats to the stop at row 131).

Kept: the first 42 journal rows, the loadout report left out, as the other town-arrival fixtures.

    python tests/extract_n1a_550_wand_trip_away_1220_fixture.py
"""
from pathlib import Path

from support.town_arrival_fixture import extract

ROOT = Path("C:/hengband-backups/pdca/n1a-550-town-alternation-1220/incident-captures/"
            "20261220-201419-town-blocked-stage-deadline-buy/town-arrival")
FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-wand-trip-away-1220"
ROWS = 42


def main():
    extract(ROOT, FIXTURE, ROWS, frozenset({"_loadout_report_path"}))
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
