"""Extract tests/fixtures/n1b-424-required-uncomposable-1129/ (tests/test_n1b_424_required_uncomposable_1129_recorded.py).

Source: n1-b life-424 (Klackon Magic-Eater, CL1), the incident capture
``incident-captures/20261129-165803-town-blocked-shop-required-operation-uncomposable`` copied read-only from the
viewing server to C:/hengband-backups/pdca/captures/n1b-424-required-uncomposable-1129/:

  town-arrival/           the arrival of 2026-11-29 16:58:02 (turn 10243, build bot-bcca557e7),
                          every journal row up to the town:blocked:shop-required-operation-uncomposable stop

Kept: every journal row (the loadout report left out, as the other town-arrival fixtures).

    python tests/extract_n1b_424_required_uncomposable_1129_fixture.py
"""
import gzip
from pathlib import Path

from support.town_arrival_fixture import extract

ROOT = Path("C:/hengband-backups/pdca/captures/n1b-424-required-uncomposable-1129")
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-424-required-uncomposable-1129"


def main():
    rows = len(gzip.decompress((ROOT / "town-arrival" / "journal.jsonl.gz").read_bytes()).splitlines())
    extract(ROOT / "town-arrival", FIXTURE, rows, frozenset({"_loadout_report_path"}))
    print(rows, sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
