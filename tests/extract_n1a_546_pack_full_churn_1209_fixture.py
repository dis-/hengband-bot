"""Extract tests/fixtures/n1a-546-pack-full-churn-1209/ (tests/test_n1a_546_pack_full_churn_1209_recorded.py).

Source: n1-a life-546 (Amberite Rogue Lv50, build bot-32934685b), copied read-only from the
viewing server's ``~/hengbot-soak/n1-a/life-546/`` on 2026-12-09 to the worktree's untracked
``jsonlog/incidents-n1a-546-pack-full-churn-1209/``:

- ``ta/20261209-123039.118466742-turn17704901/``: the town-arrival checkpoint of 12:30:39 (turn
  17704901, town 3), its 5 journal rows (the whole visit: Home page, leave, step off, the
  repetition departure's Word of Recall, the wait) and its sidecars;
- ``state-tail2.jsonl.gz`` / ``bot-decisions-tail2.jsonl.gz``: the last 400 state and decision
  rows of 12:31, which hold the dive that followed (turns 17705331-17705349, return:recall under
  pack-full on its sixth decision), the store pages the bot saw in town 3 and one ``~9`` Home
  list (240 rows, turn 17706117).

Kept: the checkpoint, the journal and the sidecars (tests/support/town_arrival_fixture.extract;
the equipment journal, the purchase-source journal and the Home withdrawal history are left out,
the replay reads none of them), and ``boards.json.xz``: the arrival board, the dive's boards and
decision rows, the latest page of each store 0-6 and the Home list.

    python tests/extract_n1a_546_pack_full_churn_1209_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

from support.town_arrival_fixture import PRESET, extract

SOURCE = Path(__file__).resolve().parents[1] / "jsonlog" / "incidents-n1a-546-pack-full-churn-1209"
VISIT = SOURCE / "ta" / "20261209-123039.118466742-turn17704901"
TARGET = Path(__file__).with_name("fixtures") / "n1a-546-pack-full-churn-1209"
ROWS = 5
LEFT_OUT = frozenset({"_loadout_report_path", "_equipment_journal_path",
                      "_purchase_source_journal_path", "_home_disposal.history_path"})
DIVE_TURNS = (17705331, 17705349)
STORES = range(7)


def rows(name):
    with gzip.open(SOURCE / name, "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream]


def main() -> None:
    extract(VISIT, TARGET, ROWS, left_out=LEFT_OUT)
    states = rows("state-tail2.jsonl.gz")
    decisions = rows("bot-decisions-tail2.jsonl.gz")
    low, high = DIVE_TURNS
    dive = [row for row in states
            if row.get("type") == "player_turn" and low <= row["turn"] <= high]
    pages = {}
    for row in states:
        if row.get("type") == "store" and row["store"]["store_type"] in STORES:
            pages[str(row["store"]["store_type"])] = row["store"]
    knowledge = next(row for row in states if row.get("type") == "knowledge")
    dive_decisions = [
        {"turn": row["turn"], "key": row["key"], "reason": row["reason"],
         "inventory": row.get("inventory"), "over_extension": row.get("over_extension"),
         "loot": row.get("loot")}
        for row in decisions if low <= row["turn"] <= high]
    boards = {
        "arrival": json.loads((VISIT / "board.json").read_text(encoding="utf-8")),
        "dive": dive, "dive_decisions": dive_decisions,
        "pages": pages, "knowledge": knowledge,
    }
    (TARGET / "boards.json.xz").write_bytes(lzma.compress(
        json.dumps(boards, ensure_ascii=False).encode("utf-8"), preset=PRESET))
    print(sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
