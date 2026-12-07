"""Extract tests/fixtures/n1b-435-guardian-bounce-1207.json.xz (tests/test_n1b_435_guardian_bounce_1207_recorded.py).

Source: n1-b life-435 (Mindflayer Magic-Eater CL27, build bot-1e7fa7054), the incident capture of
the 2026-12-07 21:39:07 stop town:blocked:guardian-bounce-no-alternate
(``jsonlog/incidents-n1b-435-213913/captures/20261207-213913-town-blocked-guardian-bounce-no-alternate``,
read-only).  The capture has no town-arrival checkpoint; kept:

- ``boards``: the state.jsonl.gz boards the visit's decisions were made on (by their row index):
  101 the town arrival (turn 4038331), 103 the board of the first decision (shop:travel), 105-107
  the Alchemist's pages of the two purchases and the leave, 108 the launcher enchantment, 109 the
  board after it (the character dump, then the stop on the same turn);
- ``trap_door``: the messages of the first 18F board (turn 4038045): the trap door from 17F;
- ``decisions``: (sequence, turn, key, reason) of bot-decisions.jsonl.gz from the recall on 18F to
  the stop, and the stop row's ``over_extension`` and ``departure_block.failed``;
- ``checkpoint``: the policy-state.json fields the test reads (``_conquest_committed``,
  ``_conquest_ledger``, ``_last_return_trigger``).

    python tests/extract_n1b_435_guardian_bounce_1207_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband/bot-client/jsonlog/incidents-n1b-435-213913/captures/"
            "20261207-213913-town-blocked-guardian-bounce-no-alternate")
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-435-guardian-bounce-1207.json.xz"
BOARDS = (101, 103, 105, 106, 107, 108, 109)
TRAP_DOOR_TURN = 4038045
FIRST_DECISION = 59186
CHECKPOINT_KEYS = ("_conquest_committed", "_conquest_ledger", "_last_return_trigger")


def _rows(name):
    with gzip.open(ROOT / name, "rt", encoding="utf-8", errors="surrogateescape") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def main():
    states = _rows("state.jsonl.gz")
    trap_door = next(row for row in states if row.get("turn") == TRAP_DOOR_TURN)
    decisions = [row for row in _rows("bot-decisions.jsonl.gz")
                 if row["decision_sequence"] >= FIRST_DECISION]
    stop = decisions[-1]
    with gzip.open(ROOT / "policy-state.json.gz", "rt", encoding="utf-8") as stream:
        checkpoint = json.load(stream)
    modes = checkpoint["modes_and_latches"]
    data = {
        "boards": {str(index): states[index] for index in BOARDS},
        "trap_door": {"turn": trap_door["turn"], "floor": trap_door["floor"],
                      "messages": trap_door["messages"]},
        "decisions": [[row["decision_sequence"], row["turn"], row["key"], row["reason"]]
                      for row in decisions],
        "over_extension": stop["over_extension"],
        "departure_failed": stop["departure_block"]["failed"],
        "checkpoint": {key: modes[key] for key in CHECKPOINT_KEYS},
    }
    FIXTURE.write_bytes(lzma.compress(json.dumps(data, sort_keys=True).encode("ascii"),
                                      preset=9 | lzma.PRESET_EXTREME))
    print(FIXTURE, FIXTURE.stat().st_size)


if __name__ == "__main__":
    main()
