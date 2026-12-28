"""Extract tests/fixtures/n1b-472-untried-circuit-2057/ (tests/test_n1b_472_untried_circuit_1228_recorded.py).

Source: n1-b life-472 (Warrior-Mage Lv43, build bot-049d74a7d), the town-arrival checkpoint of the
visit 2026-12-28 20:57:38-21:00:11 on the viewing server,
``~/hengbot-soak/n1-b/life-472/jsonlog/town-arrival/20261228-205738.185523130-turn14214142/``.
Kept: the journal to the forced departure (the last row) and every sidecar.

    python tests/extract_n1b_472_untried_circuit_1228_fixture.py <the checkpoint directory>
"""
import gzip
import hashlib
import json
import sys
from pathlib import Path

from support.town_arrival_fixture import extract

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-472-untried-circuit-2057"
DEPARTURE = "town:repetition-depart:recall"


def main():
    visit = Path(sys.argv[1])
    for path in sorted(visit.glob("*.*")):
        if path.is_file():
            print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name)
    with gzip.open(visit / "journal.jsonl.gz", "rt", encoding="utf-8") as stream:
        reasons = [json.loads(line).get("reason") for line in stream if line.strip()]
    extract(visit, FIXTURE, reasons.index(DEPARTURE) + 1)
    print(len(reasons), reasons.index(DEPARTURE) + 1,
          sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
