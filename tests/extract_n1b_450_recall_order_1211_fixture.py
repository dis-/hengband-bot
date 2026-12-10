"""Extract tests/fixtures/n1b-450-recall-order-1211/ (tests/test_n1b_450_recall_order_1211_recorded.py).

Source: n1-b life-450 (Mindflayer Magic-Eater Lv17, build bot-676775415), copied read-only from the
viewing server's ``~/hengbot-soak/n1-b/life-450/jsonlog/town-arrival/`` on 2026-12-11 to the
worktree's untracked ``jsonlog/incidents-n1b-450-recall-order-1211/ta/``:

- ``20261211-013527.533992421-turn1523531/``: the town-arrival checkpoint of 01:35:27 (turn
  1523531, the Outpost), its 43 journal rows (the General store and the Alchemist observed, the
  Home's oil, 12 Teleportation, a ration, the Black market, the Temple and the Weaponsmith
  observed, the mining cycle and the stop town:blocked:survival:recall_departure_ready of
  01:35:50) and its sidecars;
- ``20261211-013600.171364881-turn1527356/``: the next arrival's checkpoint (after the restart),
  read only for a store page the first visit did not open.

Kept: the first checkpoint, its journal and its sidecars (tests/support/town_arrival_fixture.extract),
and ``boards.json.xz``: the latest page of each store 0-7 (the first visit's pages first) and the
first visit's latest ``~9`` Home list.

    python tests/extract_n1b_450_recall_order_1211_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

from support.town_arrival_fixture import PRESET, extract

SOURCE = Path(__file__).resolve().parents[1] / "jsonlog" / "incidents-n1b-450-recall-order-1211" / "ta"
VISIT = SOURCE / "20261211-013527.533992421-turn1523531"
LATER = SOURCE / "20261211-013600.171364881-turn1527356"
TARGET = Path(__file__).with_name("fixtures") / "n1b-450-recall-order-1211"
ROWS = 43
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
