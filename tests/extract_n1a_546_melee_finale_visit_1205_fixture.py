"""Extract tests/fixtures/n1a-546-melee-finale-1205/pages.json.xz (the store pages of the visit).

Source: the capture of tests/extract_n1a_546_melee_finale_1205_fixture.py (n1-a life-546,
2026-12-05 11:11:57, Angwil), journal rows 0-49 (the visit up to its recall, row 49): the last
first page (page_top 0) each store showed in the rows' inputs, by store type (the Home's is left
out: tests/test_melee_finale_town_visit_1205.py serves the Home from the fixture's ~9 answer).

    python tests/extract_n1a_546_melee_finale_visit_1205_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

from support.town_arrival_fixture import PRESET

ROOT = Path("C:/hengband-backups/pdca/captures/melee-finale-1205/town-arrival-12767104")
TARGET = Path(__file__).with_name("fixtures") / "n1a-546-melee-finale-1205" / "pages.json.xz"
ROWS = 50
HOME = 7


def main():
    pages = {}
    with gzip.open(ROOT / "journal.jsonl.gz", "rt", encoding="utf-8") as stream:
        rows = [json.loads(line) for _index, line in zip(range(ROWS), stream)]
    for row in rows:
        for line in [*row["inputs"], row["line"]]:
            board = json.loads(line) if line else {}
            store = board.get("store")
            if store and store["store_type"] != HOME and not store.get("page_top"):
                pages[str(store["store_type"])] = store
    TARGET.write_bytes(lzma.compress(json.dumps(pages, ensure_ascii=False).encode("utf-8"),
                                     preset=PRESET))
    print(TARGET, TARGET.stat().st_size, sorted(pages))


if __name__ == "__main__":
    main()
