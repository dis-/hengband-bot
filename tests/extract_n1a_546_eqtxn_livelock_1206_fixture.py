"""Extract tests/fixtures/n1a-546-eqtxn-livelock-1206/ (tests/test_n1a_546_eqtxn_livelock_1206_recorded.py).

Source: n1-a life-546 (Amberite Rogue Lv50, build bot-4b7795c59), the 2026-12-06 04:55:13 town
arrival (turn 13574761), the incident capture of the 04:56:59 stop livelock-exhausted at the Home
(``jsonlog/incidents-n1a-546-045659/town-arrival``, read-only).  Kept: all 205 journal rows (the
stop is row 204); the equipment and purchase-source journals left out (record
only).  ``pages.json.xz``: the last first page (page_top 0) each store other than the
Home showed in the rows' inputs and boards, by store type, for the simulated visit
(tests/support/town_visit_sim.py).

    python tests/extract_n1a_546_eqtxn_livelock_1206_fixture.py <capture>
"""
import gzip
import json
import lzma
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tests  # noqa: F401,E402 -- isolate live runtime files
from support.town_arrival_fixture import PRESET, extract  # noqa: E402

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-eqtxn-livelock-1206"
HOME = 7
LEFT_OUT = frozenset({"_equipment_journal_path", "_purchase_source_journal_path"})


def main() -> None:
    visit = Path(sys.argv[1]) / "town-arrival"
    with gzip.open(visit / "journal.jsonl.gz", "rt", encoding="utf-8") as stream:
        rows = [json.loads(line) for line in stream]
    extract(visit, FIXTURE, len(rows), LEFT_OUT)
    pages = {}
    for row in rows:
        for line in [*row["inputs"], row["line"]]:
            board = json.loads(line) if line else {}
            store = board.get("store")
            if store and store["store_type"] != HOME and not store.get("page_top"):
                pages[str(store["store_type"])] = store
    (FIXTURE / "pages.json.xz").write_bytes(lzma.compress(
        json.dumps(pages, ensure_ascii=False).encode("utf-8"), preset=PRESET))
    print(sorted(pages), sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
