"""Extract tests/fixtures/n1a-550-finale-supplies-short-1227/ (test_n1a_550_finale_supplies_short_1227_recorded.py).

Source: n1-a life-550 (Amberite Chaos Warrior Lv50), build bot-f68ef7b19, 2026-12-27, the town arrival
``20261227-100229.059510019-turn24882262`` that ended in ``town:blocked:finale-supplies-short:
healing,resistance,teleport:not-due:2:0`` at 10:02:41; a read-only copy in
C:/hengband-backups/pdca/n1a-finale-supplies-short-1227/.

Kept: every row and copied sidecar, and the last first page each store other than the Home showed in the
visit before (``20261227-100058.399841536-turn24877571``; ``pages.json.xz``, for
tests/support/town_visit_sim.py).

    PYTHONPATH=.;src;tests python tests/extract_n1a_550_finale_supplies_short_1227_fixture.py <visit dir> <visit before>
"""
import gzip
import json
import lzma
import sys
from pathlib import Path

import tests  # noqa: F401 -- isolate live runtime files
from support.town_arrival_fixture import PRESET, extract

NAME = "n1a-550-finale-supplies-short-1227"
ROWS = 100
HOME = 7


def main() -> None:
    visit, before = map(Path, sys.argv[1:3])
    fixture = Path(__file__).with_name("fixtures") / NAME
    extract(visit, fixture, ROWS)
    pages = {}
    with gzip.open(before / "journal.jsonl.gz", "rt", encoding="utf-8") as stream:
        for text in stream:
            row = json.loads(text)
            for line in [*row["inputs"], row["line"]]:
                store = (json.loads(line) if line else {}).get("store")
                if store and store["store_type"] != HOME and not store.get("page_top"):
                    pages[str(store["store_type"])] = store
    (fixture / "pages.json.xz").write_bytes(lzma.compress(
        json.dumps(pages, ensure_ascii=False).encode("utf-8"), preset=PRESET))
    print(sorted(pages), sorted((path.name, path.stat().st_size) for path in fixture.iterdir()))


if __name__ == "__main__":
    main()
