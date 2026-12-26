"""Extract tests/fixtures/n1a-550-identify-staff-stranded-1226/ (test_n1a_identify_staff_stranded_1226_recorded.py).

Source: n1-a life-550 (Amberite Chaos Warrior Lv50), build bot-2b5dd9bf0, 2026-12-26, the town arrival
``20261226-140242.050880216-turn24302210`` (the restart into the stopped visit) that ended in
town:blocked:supply-load-retained:food_ready at 14:03:04; a read-only copy in
C:/hengband-backups/pdca/n1a-identify-staff-stranded-1226/.
  journal.jsonl.gz  sha256 7155c9540808ef2886ed4674072cc9f981d137b2bd1878957679682a45ecd979
  policy.pkl        sha256 4e96d30fee030eb2169d5d0f6e9870b8e609df26c632feb896dd912b96db25ec
  sidecars.json     sha256 ce84ecf060eec6cd7cc4fde982b021dbead42f374b9f90a2767dacce84f5a2ec

Kept: all 23 rows, every copied sidecar and ``pages.json.xz``, the last first page each store other
than the Home showed, for the simulated visit (tests/support/town_visit_sim.py).

    python tests/extract_n1a_550_identify_staff_stranded_1226_fixture.py <visit dir>
"""
import gzip
import json
import lzma
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tests  # noqa: F401,E402 -- isolate live runtime files
from support.town_arrival_fixture import PRESET, extract  # noqa: E402

NAME = "n1a-550-identify-staff-stranded-1226"
ROWS = 23
HOME = 7


def main() -> None:
    visit, fixture = Path(sys.argv[1]), Path(__file__).with_name("fixtures") / NAME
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
