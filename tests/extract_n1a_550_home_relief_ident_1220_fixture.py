"""Extract tests/fixtures/n1a-550-home-relief-ident-1220/ (tests/test_n1a_550_home_relief_ident_1220_recorded.py).

Source: n1-a life-550 (Amberite Chaos Warrior Lv46), the incident capture
``incident-captures/20261220-010246-town-blocked-stage-deadline-home/`` of the owner halt on
town:blocked:stage-deadline:home at 2026-12-20 01:02:46 (build bot-2efc0b0a6), a read-only copy
of its ``town-arrival/`` in C:/hengband-backups/pdca/n1a-550-progress-1220/inc0102/town-arrival:
the checkpoint of the visit's arrival (00:59-01:00) and its journal; rows 7-10 are the Home-full
relief's skips of the carried known egos for want of *Identify*
(home:full-skip:identification-source-unavailable).

Kept: the first 12 journal rows, the loadout report left out, as the other town-arrival fixtures.

    python tests/extract_n1a_550_home_relief_ident_1220_fixture.py
"""
from pathlib import Path

from support.town_arrival_fixture import extract

ROOT = Path("C:/hengband-backups/pdca/n1a-550-progress-1220/inc0102/town-arrival")
FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-home-relief-ident-1220"
ROWS = 12


def main():
    extract(ROOT, FIXTURE, ROWS, frozenset({"_loadout_report_path"}))
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
