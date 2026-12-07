"""Extract tests/fixtures/n1b-435-digger-loop-1207/ (tests/test_n1b_435_digger_loop_1207_recorded.py).

Source: n1-b life-435 (Mindflayer Magic-Eater Lv8, build bot-8ef62e978), the local copy of the
2026-12-07 17:08 evidence of the digger loop (``jsonlog/incidents-n1b-435-digger-loop-1207``,
read-only; its ``town-arrival/`` holds the live bot's town-arrival checkpoints, copied from the
server's ``life-435/jsonlog/town-arrival``):

- the 17:08:02 town arrival (turn 253975, decision 3287 before it): the checkpoint, its four
  journal rows (take off, wield, reposition the two tulwars, descend), the sidecars;
- ``run.json.xz``: the decision rows of the Yeek cave 1F run that followed (decisions 3292-3316,
  turns 253999-254235: the mining loadout's ``ta``, five explores, the abandon, the climb) and,
  per row, the last board of its turn from ``state-tail.jsonl.gz``; with them the first town
  board after the climb (the next arrival, turn 254236);
- ``pages.json.xz``: the last first page (page_top 0) each store showed in ``state-tail.jsonl.gz``
  (the Home's 17 rows at turn 252619), for the simulated visit (tests/support/town_visit_sim.py).

    python tests/extract_n1b_435_digger_loop_1207_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

from support.town_arrival_fixture import PRESET, extract

INCIDENT = Path("C:/hengband/bot-client/jsonlog/incidents-n1b-435-digger-loop-1207")
VISIT = INCIDENT / "town-arrival" / "20261207-170802.070683396-turn253975"
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-435-digger-loop-1207"
ROWS = 4
LEFT_OUT = frozenset({"_equipment_journal_path", "_loadout_report_path",
                      "_purchase_source_journal_path"})
FIRST_RUN_DECISION, LAST_RUN_DECISION = 3292, 3316
KEPT = ("decision_sequence", "turn", "key", "reason")


def _write(name, value):
    (FIXTURE / name).write_bytes(lzma.compress(
        json.dumps(value, ensure_ascii=False).encode("utf-8"), preset=PRESET))


def main():
    extract(VISIT, FIXTURE, ROWS, LEFT_OUT)
    with gzip.open(INCIDENT / "state-tail.jsonl.gz", "rt", encoding="utf-8") as stream:
        boards = [json.loads(line) for line in stream]
    by_turn = {}
    first = {}
    pages = {}
    for board in boards:
        by_turn[board["turn"]] = board
        first.setdefault(board["turn"], board)
        store = board.get("store")
        if store and not store.get("page_top"):
            pages[str(store["store_type"])] = store
    with gzip.open(INCIDENT / "bot-decisions.jsonl.gz", "rt", encoding="utf-8") as stream:
        rows = [json.loads(line) for line in stream]
    run = [{**{field: row[field] for field in KEPT}, "board": by_turn[row["turn"]]}
           for row in rows
           if FIRST_RUN_DECISION <= row["decision_sequence"] <= LAST_RUN_DECISION
           and row["floor"]["level"] > 0]
    # The run's return: the first town board after the climb (the next arrival, turn 254236).
    arrival = next(board for board in boards
                   if board["turn"] > run[-1]["turn"] and board["floor"]["in_town"])
    _write("run.json.xz", {"rows": run, "arrival": first[arrival["turn"]]})
    _write("pages.json.xz", pages)
    print(len(run), sorted(pages), sorted((path.name, path.stat().st_size)
                                          for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
