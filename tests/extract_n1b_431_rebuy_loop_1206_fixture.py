"""Extract tests/fixtures/n1b-431-rebuy-loop-1206/ (tests/test_n1b_431_rebuy_loop_1206_recorded.py).

Source: n1-b life-431 (Klackon Magic-Eater Lv27, build bot-0294dbd22), the 2026-12-06 00:52:38 town
arrival (turn 2486396), the incident capture of the 00:52:59 stop
town:blocked:overweight-surplus-rebuy-loop (``jsonlog/incidents-n1b-431-005259/town-arrival``,
read-only).  Kept: all 53 journal rows (the stop is row 52); the equipment and purchase-source
journals left out (record only).  ``pages.json.xz``: the last first page (page_top 0) each store
other than the Home showed in the rows' inputs and boards, by store type, for the simulated visit
(tests/support/town_visit_sim.py).

    python tests/extract_n1b_431_rebuy_loop_1206_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

from support.town_arrival_fixture import PRESET, extract

ROOT = Path("C:/hengband/bot-client/jsonlog/incidents-n1b-431-005259/town-arrival")
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-431-rebuy-loop-1206"
ROWS = 53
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
