"""Extract tests/fixtures/n1a-546-recall-stockout-halt-1209/ (tests/test_n1a_546_recall_stockout_halt_1209_recorded.py).

Source: n1-a life-546 (Amberite Rogue Lv50, build bot-32934685b), copied read-only from the
viewing server's ``~/hengbot-soak/n1-a/life-546/`` on 2026-12-09 to the worktree's untracked
``jsonlog/incidents-n1a-546-pack-full-churn-1209/``:

- ``ta/20261209-133658.003600650-turn17790663/``: the town-arrival checkpoint of 13:36:58 (turn
  17790663, the Outpost), its 7 journal rows (rest, Home page, leave, the Magic shop, the
  Alchemist, the identify-staff mining step-off, and the stop
  town:blocked:survival:recall_departure_ready of 13:37:19) and its sidecars;
- ``state-tail-1337.jsonl.gz``: the last 600 state rows before the stop, which hold the store
  pages the bot saw in the Outpost and one ``~9`` Home list (240 rows).

Kept: the checkpoint, the journal and the sidecars (tests/support/town_arrival_fixture.extract),
and ``boards.json.xz``: the latest page of each store 0-6 and the Home list.

    python tests/extract_n1a_546_recall_stockout_halt_1209_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

from support.town_arrival_fixture import PRESET, extract

SOURCE = Path(__file__).resolve().parents[1] / "jsonlog" / "incidents-n1a-546-pack-full-churn-1209"
VISIT = SOURCE / "ta" / "20261209-133658.003600650-turn17790663"
TARGET = Path(__file__).with_name("fixtures") / "n1a-546-recall-stockout-halt-1209"
ROWS = 7
LEFT_OUT = frozenset({"_loadout_report_path", "_equipment_journal_path",
                      "_purchase_source_journal_path", "_home_disposal.history_path"})
STORES = range(7)


def main() -> None:
    extract(VISIT, TARGET, ROWS, left_out=LEFT_OUT)
    with gzip.open(SOURCE / "state-tail-1337.jsonl.gz", "rt", encoding="utf-8") as stream:
        states = [json.loads(line) for line in stream]
    pages, knowledge = {}, None
    for row in states:
        if row.get("type") == "store" and row["store"]["store_type"] in STORES:
            pages[str(row["store"]["store_type"])] = row["store"]
        if row.get("type") == "knowledge":
            knowledge = row
    (TARGET / "boards.json.xz").write_bytes(lzma.compress(json.dumps(
        {"pages": pages, "knowledge": knowledge}, ensure_ascii=False).encode("utf-8"),
        preset=PRESET))


if __name__ == "__main__":
    main()
