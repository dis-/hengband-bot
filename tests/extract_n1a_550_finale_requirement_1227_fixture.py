"""Extract tests/fixtures/n1a-550-finale-requirement-1227/ (test_n1a_550_finale_requirement_1227_recorded.py).

Source: n1-a life-550 (Amberite Chaos Warrior Lv50), build bot-865042405, 2026-12-27, the town arrival
``20261227-034933.215671129-turn24832462`` (back from the expedition at Angband recall depth 96F; the
town stopped 03:52:08 under ``town:blocked:finale-prep-stopped:supplies:not-at-home:75-40``); a
read-only copy in C:/hengband-backups/pdca/finale-healing-surplus-1227/stop/.

Kept: all 100 rows, every copied sidecar, and the last first page each store other than the Home
showed (``pages.json.xz``, for tests/support/town_visit_sim.py).

    PYTHONPATH=.;src;tests python tests/extract_n1a_550_finale_requirement_1227_fixture.py <visit dir>
"""
import gzip
import json
import lzma
import sys
from pathlib import Path

import tests  # noqa: F401 -- isolate live runtime files
from support.town_arrival_fixture import PRESET, extract

NAME = "n1a-550-finale-requirement-1227"
ROWS = 100
HOME = 7


def main() -> None:
    visit = Path(sys.argv[1])
    fixture = Path(__file__).with_name("fixtures") / NAME
    extract(visit, fixture, ROWS)
    pages = {}
    with gzip.open(visit / "journal.jsonl.gz", "rt", encoding="utf-8") as stream:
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
