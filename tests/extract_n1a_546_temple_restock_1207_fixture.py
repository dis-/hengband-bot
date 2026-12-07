"""Extract tests/fixtures/n1a-546-temple-restock-1207/ (tests/test_n1a_546_temple_restock_1207_recorded.py).

Source: n1-a life-546 (Amberite Rogue Lv50, build bot-3daf181b7), the 2026-12-07 12:34:17 town
arrival (turn 14937071), the incident capture of the 12:35:00 stop town:blocked:stage-deadline:buy
(``jsonlog/incidents-n1a-546-123500/20261207-123500-town-blocked-stage-deadline-buy/town-arrival``,
read-only).  Kept: all 31 journal rows (the stop is row 30); the equipment and purchase-source
journals left out (record only).  ``pages.json.xz``: the last first page (page_top 0) each store
other than the Home showed in the rows' inputs and boards, by store type, for the simulated visit
(tests/support/town_visit_sim.py).

    python tests/extract_n1a_546_temple_restock_1207_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

from support.town_arrival_fixture import PRESET, extract

ROOT = Path("C:/hengband/bot-client/jsonlog/incidents-n1a-546-123500/"
            "20261207-123500-town-blocked-stage-deadline-buy/town-arrival")
FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-temple-restock-1207"
ROWS = 31
LEFT_OUT = frozenset({"_equipment_journal_path", "_purchase_source_journal_path"})
HOME = 7


def main():
    extract(ROOT, FIXTURE, ROWS, LEFT_OUT)
    pages = {}
    with gzip.open(ROOT / "journal.jsonl.gz", "rt", encoding="utf-8") as stream:
        rows = [json.loads(line) for _index, line in zip(range(ROWS), stream)]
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
