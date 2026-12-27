"""Extract tests/fixtures/n1a-550-dump-loop-1227/ (test_n1a_550_dump_loop_1227_recorded.py).

Source: n1-a life-550 (Amberite Chaos Warrior Lv50), build bot-ae09d16e7, 2026-12-27, the town
arrival ``20261227-142220.352658989-turn24958192`` (back from Angband 99F; loop-detected 14:22:29);
a read-only copy in C:/hengband-backups/pdca/n1a-dump-loop-1227/, with the character sheet the
game wrote last (``bot_rogue2.txt``, the thirteenth dump of turn 24958278).

Kept: every row, every copied sidecar, that sheet, and for tests/support/town_visit_sim.py the last
first page each store other than the Home showed and the last Home list, over this visit and the
one before it, which also shows the two forgotten pieces known (``20261227-141324.446398337-turn24892102``).

    PYTHONPATH=.;src;tests python tests/extract_n1a_550_dump_loop_1227_fixture.py <copy dir>
"""
import gzip
import json
import lzma
import sys
from pathlib import Path

import tests  # noqa: F401 -- isolate live runtime files
from support.town_arrival_fixture import PRESET, extract

NAME = "n1a-550-dump-loop-1227"
VISIT = "20261227-142220.352658989-turn24958192"
BEFORE = "20261227-141324.446398337-turn24892102"
SHEET = "bot_rogue2.txt"
HOME = 7
FORGOTTEN = ("main_ring", "neck")


def main() -> None:
    source = Path(sys.argv[1])
    fixture = Path(__file__).with_name("fixtures") / NAME
    extract(source / VISIT, fixture, 1000)
    pages, home, board = {}, None, None
    for visit in (BEFORE, VISIT):
        with gzip.open(source / visit / "journal.jsonl.gz", "rt", encoding="utf-8") as stream:
            for text in stream:
                row = json.loads(text)
                if visit == BEFORE and row["line"] and '"equipment"' in row["line"]:
                    board = row["line"]
                for line in [*row["inputs"], row["line"]]:
                    if not line or ('"store"' not in line and '"knowledge"' not in line):
                        continue
                    data = json.loads(line)
                    store, knowledge = data.get("store"), data.get("knowledge")
                    if store and store["store_type"] != HOME and not store.get("page_top"):
                        pages[str(store["store_type"])] = store
                    if isinstance(knowledge, dict) and knowledge.get("items") is not None:
                        home = data
    # The two pieces as worn before the glimpse of Igolonak made the character forget them.
    known = {item["slot"]: item for item in json.loads(board)["equipment"] if item["slot"] in FORGOTTEN}
    shown = {"pages": pages, "home": home, "known": known}
    for name, data in (("pages.json.xz", json.dumps(shown, ensure_ascii=False)
                        .encode("utf-8")), (SHEET + ".xz", (source / SHEET).read_bytes())):
        (fixture / name).write_bytes(lzma.compress(data, preset=PRESET))
    print([(item["name"], item["known"]) for item in known.values()], sorted(pages), len(home["knowledge"]["items"]),
          sorted((path.name, path.stat().st_size) for path in fixture.iterdir()))


if __name__ == "__main__":
    main()
