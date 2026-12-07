"""Extract tests/fixtures/n1b-437-rebuy-loop-1208.json.xz (tests/test_n1b_437_rebuy_loop_1208_recorded.py).

Source: n1-b life-437 (Mindflayer Magic-Eater CL29, build bot-cf1e6a8e6), the incident capture of
the 2026-12-08 04:13:45 stop town:blocked:overweight-surplus-rebuy-loop
(``jsonlog/incidents-n1b-437-041352``, read-only).  The capture has no town-arrival checkpoint;
kept:

- ``boards``: state.jsonl.gz rows by index: 8 the arrival at the Home entrance (turn 6626243),
  9/13/14 the Home's three pages (145 stacks), 31 the Weaponsmith after the surplus sale, 85 the
  stop board (turn 6627881).  The Home pages carry no ``grid_map``; the test grafts row 8's;
- ``pages``: the first page (page_top 0) each store other than the Home showed, by store type;
- ``home_knowledge``: the Home knowledge answer of row 80 (the last before the stop);
- ``decisions``: (sequence, turn, key, reason) of bot-decisions.jsonl.gz from the arrival at the
  Home (56636) to the stop;
- ``disposals``: overweight-surplus-disposal.jsonl records of this visit (visit_epoch 6625790);
- ``checkpoint``: the policy-state.json fields the test reads (04:12:52, the visit's arrival:
  ``_home_pending_item``, ``_home_pending_quantity``, ``_town_visit_epoch``).

    python tests/extract_n1b_437_rebuy_loop_1208_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband/bot-client/jsonlog/incidents-n1b-437-041352")
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-437-rebuy-loop-1208.json.xz"
BOARDS = (8, 9, 13, 14, 31, 85)
KNOWLEDGE = 80
HOME = 7
FIRST_DECISION = 56636
EPOCH = 6625790


def _rows(name):
    with gzip.open(ROOT / name, "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def main():
    states = _rows("state.jsonl.gz")
    pages = {}
    for row in states:
        store = row.get("store")
        if store and store["store_type"] != HOME and not store.get("page_top"):
            pages[str(store["store_type"])] = store
    decisions = [row for row in _rows("bot-decisions.jsonl.gz")
                 if row["decision_sequence"] >= FIRST_DECISION]
    with (ROOT / "overweight-surplus-disposal.jsonl").open(encoding="utf-8") as stream:
        disposals = [record for record in map(json.loads, filter(str.strip, stream))
                     if record.get("visit_epoch") == EPOCH]
    with gzip.open(ROOT / "policy-state.json.gz", "rt", encoding="utf-8") as stream:
        checkpoint = json.load(stream)
    data = {
        "boards": {str(index): states[index] for index in BOARDS},
        "pages": pages,
        "home_knowledge": states[KNOWLEDGE],
        "decisions": [[row["decision_sequence"], row["turn"], row["key"], row["reason"]]
                      for row in decisions],
        "disposals": disposals,
        "checkpoint": {
            "created_at": checkpoint["created_at"],
            "_home_pending_item": checkpoint["state"]["_home_pending_item"],
            "_home_pending_quantity": checkpoint["state"]["_home_pending_quantity"],
            "_town_visit_epoch": checkpoint["modes_and_latches"]["_town_visit_epoch"],
        },
    }
    FIXTURE.write_bytes(lzma.compress(json.dumps(data, sort_keys=True).encode("ascii"),
                                      preset=9 | lzma.PRESET_EXTREME))
    print(FIXTURE, FIXTURE.stat().st_size)


if __name__ == "__main__":
    main()
