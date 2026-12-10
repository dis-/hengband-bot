"""Extract tests/fixtures/n1b-450-overweight-recall-1210/ (tests/test_n1b_450_overweight_recall_1210_recorded.py).

Source: n1-b life-450 (Mindflayer Magic-Eater Lv17, build bot-17c6b11a8), copied read-only from the
viewing server's ``~/hengbot-soak/n1-b/life-450/jsonlog/town-arrival/`` on 2026-12-10 to the
worktree's untracked ``jsonlog/incidents-n1b-450-overweight-recall-1210/ta/``:

- ``20261210-224640.293278514-turn1512677/``: the town-arrival checkpoint of 22:46:40 (turn
  1512677, the Outpost), its 26 journal rows (rest, Home, the Temple and the Alchemist observed and
  left, the end's step-off, the mining cycle and the stop
  town:blocked:survival:recall_departure_ready of 22:46:53) and its sidecars;
- ``20261210-224659.742609151-turn1514671/``: the next arrival's checkpoint (the same town 2000
  game turns later, after the restart), read only for the store pages the first visit did not
  open (the General store, the Weaponsmith, the Black market).

Kept: the first checkpoint, its journal and its sidecars (tests/support/town_arrival_fixture.extract),
and ``boards.json.xz``: the latest page of each store 0-7 (the first visit's pages first) and the
first visit's latest ``~9`` Home list.

    python tests/extract_n1b_450_overweight_recall_1210_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

from support.town_arrival_fixture import PRESET, extract

SOURCE = Path(__file__).resolve().parents[1] / "jsonlog" / "incidents-n1b-450-overweight-recall-1210" / "ta"
VISIT = SOURCE / "20261210-224640.293278514-turn1512677"
LATER = SOURCE / "20261210-224659.742609151-turn1514671"
TARGET = Path(__file__).with_name("fixtures") / "n1b-450-overweight-recall-1210"
ROWS = 26
LEFT_OUT = frozenset({"_loadout_report_path", "_equipment_journal_path",
                      "_purchase_source_journal_path", "_home_disposal.history_path"})
STORES = range(8)


def _boards(visit: Path) -> tuple[dict, dict | None]:
    pages, knowledge = {}, None
    with gzip.open(visit / "journal.jsonl.gz", "rt", encoding="utf-8") as stream:
        for entry in map(json.loads, stream):
            for line in [*entry["inputs"], *([entry["line"]] if entry["line"] else [])]:
                row = json.loads(line)
                if row.get("type") == "store" and row["store"]["store_type"] in STORES:
                    pages[str(row["store"]["store_type"])] = row["store"]
                if row.get("type") == "knowledge":
                    knowledge = row
    return pages, knowledge


def main() -> None:
    extract(VISIT, TARGET, ROWS, left_out=LEFT_OUT)
    pages, knowledge = _boards(VISIT)
    later, _ = _boards(LATER)
    pages = {**later, **pages}
    (TARGET / "boards.json.xz").write_bytes(lzma.compress(json.dumps(
        {"pages": pages, "knowledge": knowledge}, ensure_ascii=False).encode("utf-8"),
        preset=PRESET))


if __name__ == "__main__":
    main()
