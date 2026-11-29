"""Extract tests/fixtures/n1c-226-overweight-home-1129/ (tests/test_n1c_226_overweight_home_1129_recorded.py).

Source: n1-c life-226 (Zombie Magic-Eater, CL7), the incident capture
``incident-captures/20261129-210520-town-blocked-overweight-home-unreachable`` copied read-only from the
viewing server to C:/hengband-backups/pdca/captures/n1c-226-overweight-home-1129/:

  town-arrival/           the arrival of 2026-11-29 21:04:44 (turn 86393, build bot-8ae816022),
                          every journal row up to the town:blocked:overweight-home-unreachable stop

Kept: every journal row (the loadout report left out, as the other town-arrival fixtures).

    python tests/extract_n1c_226_overweight_home_1129_fixture.py
"""
import gzip
from pathlib import Path

from support.town_arrival_fixture import extract

ROOT = Path("C:/hengband-backups/pdca/captures/n1c-226-overweight-home-1129")
FIXTURE = Path(__file__).with_name("fixtures") / "n1c-226-overweight-home-1129"


def main():
    rows = len(gzip.decompress((ROOT / "town-arrival" / "journal.jsonl.gz").read_bytes()).splitlines())
    extract(ROOT / "town-arrival", FIXTURE, rows, frozenset({"_loadout_report_path"}))
    print(rows, sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
