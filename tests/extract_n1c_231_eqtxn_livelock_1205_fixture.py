"""Extract tests/fixtures/n1c-231-eqtxn-livelock-1205/ for test_n1c_231_eqtxn_livelock_1205_recorded.

Source: n1-c life-231 (Zombie Magic-Eater Lv50), 2026-12-05 21:46:47-21:47:35 (bot-a853b568c),
livelock-exhausted at the Home, capture jsonlog/incidents-n1c-231-214735/: the town-arrival
checkpoint of turn 6108832 with the visit's whole journal (47 rows, through the
home:store-context-exit decision the no-progress guard refused).

    python tests/extract_n1c_231_eqtxn_livelock_1205_fixture.py <capture>
"""
import gzip
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tests  # noqa: F401,E402 -- isolate live runtime files
from support.town_arrival_fixture import extract  # noqa: E402

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-231-eqtxn-livelock-1205"


def main() -> None:
    visit = Path(sys.argv[1]) / "town-arrival"
    rows = len(gzip.decompress((visit / "journal.jsonl.gz").read_bytes()).splitlines())
    extract(visit, FIXTURE, rows)


if __name__ == "__main__":
    main()
