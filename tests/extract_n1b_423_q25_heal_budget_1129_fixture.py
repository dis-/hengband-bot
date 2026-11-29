"""Extract tests/fixtures/n1b-423-q25-heal-budget-1129/.

Source: n1-b life-423 (Klackon Magic-Eater CL40, HP 722) on hengband.net, copied read-only to
C:/hengband-backups/pdca/n1b-423-q25-heal-budget-1129/:

 * ``town-arrival-turn5352124/``: the town-arrival checkpoint of the 2026-11-29 12:31:24 Outpost
   visit (jsonlog/town-arrival/20261129-123122.319112582-turn5352124/).  The fixture keeps its
   first 36 journal rows (the Home screen, the walk to the quest building, row 35 decision 66735
   ``fixedquest:request`` '9q\x1b' that took Quest 25) and the sidecars the restored policy reads,
   less the large journals no decision here reads;
 * ``pull_b.json`` (``pull_b.py`` run over jsonlog/snapshots/snapshots-20261129-123351-fdf65c and
   -125155-b1a061): the first Quest 25 board (turn 5400314, the entry) and the 23 player-turn boards
   of turns 5437638-5437704 (decisions 71919-71941: phase 2's look-out, the shots at the pen, the
   Healing potion at HP 442 and the ``quest25:restock-recall`` 'rl' at HP 722/722);
 * ``decisions_b.json``: those 23 decisions of jsonlog/bot-decisions.jsonl.1 (sequence, turn, key,
   reason, HP);
 * ``quest-attempts.jsonl``.

Only this extraction tool reads the capture; the committed test reads the fixture alone.

    PYTHONPATH="src;tests" python tests/extract_n1b_423_q25_heal_budget_1129_fixture.py
"""
import json
import lzma
from pathlib import Path

from support.town_arrival_fixture import PRESET, extract

SOURCE = Path("C:/hengband-backups/pdca/n1b-423-q25-heal-budget-1129")
TARGET = Path(__file__).with_name("fixtures") / "n1b-423-q25-heal-budget-1129"
ROWS = 36   # through row 35, decision 66735 (fixedquest:request)
LEFT_OUT = frozenset({"_loadout_report_path", "_equipment_journal_path", "_purchase_source_journal_path",
                      "_home_disposal.history_path", "_map_memory_record_path"})
HEALING_SVALS = (37, 38, 39)   # Healing, *Healing*, Life (quest_plan_base.healing_potion_count)


def _healing(board) -> int:
    return sum(item["count"] for item in board["inventory"]
               if item["tval"] == 75 and item["sval"] in HEALING_SVALS and item.get("aware"))


if __name__ == "__main__":
    extract(SOURCE / "town-arrival-turn5352124", TARGET, ROWS, LEFT_OUT)
    pulled = json.loads((SOURCE / "pull_b.json").read_text(encoding="utf-8"))
    decisions = json.loads((SOURCE / "decisions_b.json").read_text(encoding="utf-8"))
    boards = pulled["boards"]
    assert len(boards) == len(decisions) and all(
        board["turn"] == row["turn"] for board, row in zip(boards, decisions))
    assert decisions[-1]["reason"] == "quest25:restock-recall"
    attempts = [json.loads(line) for line in (SOURCE / "quest-attempts.jsonl").read_text(
        encoding="utf-8").splitlines() if line.strip()]
    restock = {"entry": {"turn": pulled["first"]["turn"], "healing": _healing(pulled["first"])},
               "boards": boards, "recorded": decisions,
               "attempts": [row for row in attempts if row["quest"] == 25]}
    (TARGET / "restock.json.xz").write_bytes(lzma.compress(
        json.dumps(restock, ensure_ascii=False, sort_keys=True).encode("utf-8"), preset=PRESET))
