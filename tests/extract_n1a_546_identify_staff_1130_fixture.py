"""Extract tests/fixtures/n1a-546-identify-staff-1130/ (tests/test_n1a_546_identify_staff_1130_recorded.py).

Source: n1-a life-546 (Amberite Rogue, CL43), the incident capture
``incident-captures/20261130-010122-town-blocked-survival-identify_staff_ready`` copied read-only
from the viewing server to C:/hengband-backups/pdca/captures/n1a-546-identify-staff-1130/capture/:

  town-arrival/           the arrival of 2026-11-30 01:00:04 (turn 7800811, build bot-5a897b608),
                          every journal row up to the town:blocked:survival:identify_staff_ready stop

Kept: every journal row (the loadout report left out, as the other town-arrival fixtures).

    python tests/extract_n1a_546_identify_staff_1130_fixture.py
"""
import gzip
from pathlib import Path

from support.town_arrival_fixture import extract

ROOT = Path("C:/hengband-backups/pdca/captures/n1a-546-identify-staff-1130/capture")
FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-identify-staff-1130"


def main():
    rows = len(gzip.decompress((ROOT / "town-arrival" / "journal.jsonl.gz").read_bytes()).splitlines())
    extract(ROOT / "town-arrival", FIXTURE, rows, frozenset({"_loadout_report_path"}))
    print(rows, sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
