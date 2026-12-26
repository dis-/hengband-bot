"""Extract tests/fixtures/n1b-472-merge-take-repetition-1227/ (test_n1b_472_merge_take_repetition_1227_recorded.py).

Source: n1-b life-472 (Warrior-Mage Lv42), build bot-865042405, 2026-12-27, the town arrival that ended
in town:blocked:repetition at 05:49:25 (turn 12925939); a read-only copy in
C:/hengband-backups/pdca/n1b-q31-town-repetition-1227/second/.

Kept: every row, every copied sidecar, and the last first page each store other than the Home showed
(``pages.json.xz``, for tests/support/town_visit_sim.py).

    python tests/extract_n1b_472_merge_take_repetition_1227_fixture.py <visit dir>
"""
import gzip
import json
import lzma
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tests  # noqa: F401,E402 -- isolate live runtime files
from support.town_arrival_fixture import PRESET, extract  # noqa: E402

NAME = "n1b-472-merge-take-repetition-1227"
HOME = 7


def main() -> None:
    visit = Path(sys.argv[1])
    fixture = Path(__file__).with_name("fixtures") / NAME
    pages, rows = {}, 0
    with gzip.open(visit / "journal.jsonl.gz", "rt", encoding="utf-8") as stream:
        for text in stream:
            row = json.loads(text)
            rows += 1
            for line in [*row["inputs"], row["line"]]:
                store = (json.loads(line) if line else {}).get("store")
                if store and store["store_type"] != HOME and not store.get("page_top"):
                    pages[str(store["store_type"])] = store
    extract(visit, fixture, rows)
    (fixture / "pages.json.xz").write_bytes(lzma.compress(
        json.dumps(pages, ensure_ascii=False).encode("utf-8"), preset=PRESET))
    print(rows, sorted(pages), sorted((path.name, path.stat().st_size) for path in fixture.iterdir()))


if __name__ == "__main__":
    main()
