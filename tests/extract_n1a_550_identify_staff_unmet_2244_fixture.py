"""Extract tests/fixtures/n1a-550-identify-staff-unmet-2244/ (test_n1a_550_identify_staff_unmet_2244_recorded.py).

Source: n1-a life-550 (Amberite Chaos Warrior Lv50), build bot-adb6861da, 2026-12-26, the town arrival
``20261226-224423.556453674-turn24539402`` that ended in town:blocked:unmet:identify_staff_ready at
22:44:45; a read-only copy in C:/hengband-backups/pdca/n1a-identify-staff-unmet-2244/.

Kept: all 29 rows, every copied sidecar, the last first page each store other than the Home showed
(``pages.json.xz``, for tests/support/town_visit_sim.py) and ``best-case-gear.json``, the answer file
the live loadout worker wrote at 22:44:28.896, between rows 7 and 8 (the arrival's sidecar holds the
answer before it; the two differ by the spare ドラゴン・グローブ's "sell").

    python tests/extract_n1a_550_identify_staff_unmet_2244_fixture.py <visit dir> <best-case-gear.json>
"""
import gzip
import json
import lzma
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tests  # noqa: F401,E402 -- isolate live runtime files
from support.town_arrival_fixture import PRESET, extract  # noqa: E402

NAME = "n1a-550-identify-staff-unmet-2244"
ROWS = 29
HOME = 7


def main() -> None:
    visit, answer = Path(sys.argv[1]), Path(sys.argv[2])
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
    (fixture / "best-case-gear.json").write_bytes(answer.read_bytes())
    print(sorted(pages), sorted((path.name, path.stat().st_size) for path in fixture.iterdir()))


if __name__ == "__main__":
    main()
