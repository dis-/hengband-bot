"""The stock-turnover rest inside its window is no stage operation: the buy stage's deadline does
not count it (n1-a life-550, 2026-12-21 00:35:43).

n1-a life-550 (Amberite Chaos Warrior Lv49, 9,928 gold, build bot-240922dd1) stopped on
town:blocked:stage-deadline:buy.  Its Identify staff held 17 of 20 charges and the Magic shop had
been tried this visit, so the departure shortage installed the Magic shop's restock window
(policy_town shortages, policy_shop ``_retry_after_store_restock``: 1000 game turns from turn
13444249).  Decision 3920 rested 275 game turns; then an awake ズアオアトリ known by telepathy
(race never killed: rest_disturbance) ended each ``R300`` within one player turn, 6-14 game turns,
and every rest counted as a buy operation (town_arbiter registers ``town:wait-restock`` under
shop-buy) until the deadline (2 x 9) named the stop at decision 3936, turn 13444665: 416 of the
window's 1000 game turns had passed.

The rest passes game time and its window is game time (the wait's key gives way at the window's
end, policy_town ``_town_restock_wait_key``), so the stage deadline, judged in one place
(town_visit_plan ``stage_deadline_stop`` / ``note_decision``), leaves it uncounted while the
window is open (``is_restock_window_wait``) and counts again once the window has ended.

Recorded (tests/extract_n1a_550_restock_deadline_1221_fixture.py): the 17 boards and decision rows
3920-3936, replayed in order on ONE production policy through the deadline's two entries, each
board's reason the recorded one.

DECLARED BY HAND:
* the restock window (``_town_restock_waiting_for`` the Magic shop, ``_town_restock_wait_until``
  13444249 + STORE_RESTOCK_WAIT_TURNS) and the buy stage's count before decision 3920 (2: the live
  count reached 18 at the 16th rest).  The capture keeps the boards from decision 3905 only and no
  checkpoint of the process start, so the visit's first 50 decisions are not replayed;
* decision 3936's reason: the recorded stop replaced the wait (town:wait-restock:magic), which is
  the reason the deadline judged on that board;
* the following boards: the stop's board with the turn at and past the window's end.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import json
import lzma
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import town_visit_plan
from hengbot.model import STORE_MAGIC, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy_constants import RESTOCK_WAIT_MACRO, STORE_RESTOCK_WAIT_TURNS
from hengbot.town_visit import town_visit
from support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-restock-deadline-1221.json.xz"
WAIT_REASON = "town:wait-restock:magic"
STOP = town_visit_plan.STAGE_DEADLINE_STOP_PREFIX + "buy"
WINDOW_START = 13444249
BUY_COUNT_BEFORE = 2


def replay(scratch: Path, *, after_window: int = 0):
    """The deadline's verdict for every recorded board (and ``after_window`` boards past the
    window's end), on one policy; the buy stage's count after the replay."""
    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the boards after the window are the stop's board with the turn at and past the window's end (declared in the module docstring)
    with lzma.open(FIXTURE, "rt", encoding="utf-8") as stream:
        record = json.load(stream)
    scratch.mkdir(parents=True, exist_ok=True)
    policy = _policy(scratch, load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc"))
    policy._town_restock_waiting_for = (STORE_MAGIC,)
    policy._town_restock_wait_until = WINDOW_START + STORE_RESTOCK_WAIT_TURNS
    boards = [parse_snapshot(raw, policy._monrace_knowledge) for raw in record["boards"]]
    town_visit(policy).stage_decisions["buy"] = BUY_COUNT_BEFORE
    until = policy._town_restock_wait_until
    following = [replace(boards[-1], turn=until + step) for step in range(after_window)]
    verdicts = []
    for board, row in zip(boards + following,
                          record["decisions"] + [{"key": RESTOCK_WAIT_MACRO}] * after_window):
        key = row["key"] if row.get("reason") != STOP else RESTOCK_WAIT_MACRO
        policy.last_reason = WAIT_REASON
        verdict = town_visit_plan.stage_deadline_stop(policy, board, key)
        verdicts.append(verdict)
        if verdict is None:
            town_visit_plan.note_decision(policy, board, key)
    return record, verdicts, town_visit(policy).stage_decisions.get("buy")


class RestockDeadline1221RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = TemporaryDirectory()
        cls.addClassCleanup(scratch.cleanup)
        cls.record, cls.verdicts, cls.buy = replay(Path(scratch.name))
        cls.after, cls.after_verdicts, cls.after_buy = replay(Path(scratch.name) / "after",
                                                              after_window=20)

    def test_record(self):
        rows = self.record["decisions"]
        self.assertEqual([row["reason"] for row in rows], [WAIT_REASON] * 16 + [STOP])
        self.assertEqual({row["key"] for row in rows[:16]}, {RESTOCK_WAIT_MACRO})
        turns = [row["turn"] for row in rows]
        self.assertEqual(turns[1] - turns[0], 275)
        # After the first rest each R300 passed one player turn: game time, but little of it.
        self.assertTrue(all(0 < later - earlier <= 14 for earlier, later in zip(turns[1:], turns[2:])))
        self.assertLess(turns[-1], WINDOW_START + STORE_RESTOCK_WAIT_TURNS)

    def test_the_rest_in_its_window_does_not_spend_the_buy_deadline(self):
        # Live: the 17th board (decision 3936) named town:blocked:stage-deadline:buy.
        self.assertEqual(self.verdicts, [None] * 17)
        self.assertEqual(self.buy, BUY_COUNT_BEFORE)

    def test_past_the_window_the_stage_counts_again(self):
        # Bounded: a wait answered past its window's end is counted, and the deadline still names
        # the stop of a stage going round without its window.
        verdicts = self.after_verdicts
        self.assertEqual(verdicts[:17], [None] * 17)
        deadline = town_visit_plan.STAGE_DEADLINES["buy"]
        self.assertEqual(verdicts[17:17 + deadline - BUY_COUNT_BEFORE], [None] * (deadline - BUY_COUNT_BEFORE))
        self.assertEqual(verdicts[17 + deadline - BUY_COUNT_BEFORE], STOP)


if __name__ == "__main__":
    unittest.main()
