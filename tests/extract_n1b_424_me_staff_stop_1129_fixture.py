"""Extract tests/fixtures/n1b-424-me-staff-stop-1129/ (tests/test_n1b_424_me_staff_stop_1129_recorded.py).

Source: n1-b life-424 (Klackon Magic-Eater, CL15), the incident capture
``incident-captures/20261129-185257-quest-blocked-me-staff`` copied read-only from the
viewing server to C:/hengband-backups/pdca/captures/n1b-424-me-staff-stop-1129/:

  town-arrival/           the arrival of 2026-11-29 18:52:04 (turn 874214, build bot-af41eb12b),
                          every journal row up to the quest:blocked:me-staff stop

Kept: every journal row (the loadout report left out, as the other town-arrival fixtures).

    python tests/extract_n1b_424_me_staff_stop_1129_fixture.py
"""
import gzip
from pathlib import Path

from support.town_arrival_fixture import extract

ROOT = Path("C:/hengband-backups/pdca/captures/n1b-424-me-staff-stop-1129")
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-424-me-staff-stop-1129"


def main():
    rows = len(gzip.decompress((ROOT / "town-arrival" / "journal.jsonl.gz").read_bytes()).splitlines())
    extract(ROOT / "town-arrival", FIXTURE, rows, frozenset({"_loadout_report_path"}))
    print(rows, sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
