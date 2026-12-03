"""n1-b life-427: a Word of Recall shortfall the purse cannot buy does not wait for restock.

n1-b life-427 (Magic-Eater Lv42, build bot-6680a7f3a) stopped on 2026-12-03 07:02:18 (turn
10317094) on town:blocked:stage-deadline:buy.  It came home from 86F with 9 Word of Recall
scrolls (target 11 at the 90F planned depth) and 86 gold; the Temple and the Alchemist sold the
scroll at 214.  The recall leaf was the only unmet departure leaf, and the recall departure owner
(policy_town ``_town_special_key``) handed the visit to the restock wait (policy
``_recall_restock_key``): R300 thirteen times, the two suppliers re-observed, nothing affordable,
the wait again.  At row 32 the unaffordable Alchemist page opened a one-run mining set (the old
recall-price cause), which then waited on a digger it could not buy.  The buy stage's deadline
stopped the visit at row 52.

The fix (restock_wait): the wait passes time only while the recall is below the dive's own line
(policy ``_recall_adequate``: the dungeon's recall-shortage return plus the departure read, 4 here)
and a seen shelf row is one the composer buys (or none was seen).  Otherwise the town end answers;
a departure every leaf of which may be waived, of a character whose recall depth dives for its
gold, mines nothing (town_terminal ``verdict_town_end``) and departs with the 9 scrolls.

Fixture ``n1b-427-restock-wait-1203`` (tests/extract_n1b_427_restock_wait_1203_fixture.py): the
arrival's town-arrival checkpoint and all 53 journal rows, replayed through the public
``choose_key`` with the live CLI's rewrites, each step posting the recorded key.  On 6680a7f3a the
replay follows the recording to the stop (rows 0-52).  With the fix rows 0-1 follow it and row 2
leaves the wait; the boards after it are the recording's, so the following step is taken on the
recorded row-2 board with the character moved one square off the store entrance as the key asked
(DECLARED CONSTRUCTED below).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import restock_wait
from hengbot.model import Position
from hengbot.policy import staged_prompt_chain_matches
from hengbot.town_terminal import gather_town_end, verdict_town_end
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-427-restock-wait-1203"
WAIT_STEP = 2
STOP_STEP = 52
WAIT = "town:wait-restock:temple"
STOP = "town:blocked:stage-deadline:buy"
DIRECTIONS = {"1": (1, -1), "2": (1, 0), "3": (1, 1), "4": (0, -1),
              "6": (0, 1), "7": (-1, -1), "8": (-1, 0), "9": (-1, 1)}


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def decide(driver, policy, board):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        key = driver(policy, board, policy.choose_key(board))
    return key, policy.last_reason, out.getvalue()


class RestockWait427Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = []
        with TemporaryDirectory() as raw:
            scratch = Path(raw)
            driver = cli_driver(scratch)
            policy, _journal, steps = load(FIXTURE, scratch, driver=driver)
            cls.recorded = [recorded for recorded, _supply in steps]
            for index, (recorded, supply) in enumerate(steps):
                board = supply()
                if index == WAIT_STEP:
                    cls.before = copy.deepcopy(policy)
                    cls.board = board
                key, reason, log = decide(driver, policy, board)
                cls.rows.append((index, key, reason))
                if index == WAIT_STEP:
                    cls.wait_log = log
                    # DECLARED CONSTRUCTED: the next board is the row-2 board with the character
                    # one square along the key's direction (the step off the store entrance); the
                    # recording has no such board, the recorded build waited instead.
                    cls.step_key = key
                    if key in DIRECTIONS:
                        dy, dx = DIRECTIONS[key]
                        here = board.player.position
                        post(policy, key)
                        stepped = replace(board, turn=board.turn + 10, player=replace(
                            board.player, position=Position(here.y + dy, here.x + dx)))
                        cls.after = decide(driver, policy, stepped)
                    break
                post(policy, recorded["key"])

    def test_the_recording_waits_then_stops(self):
        self.assertEqual(self.recorded[WAIT_STEP]["reason"], WAIT)
        self.assertEqual(self.recorded[STOP_STEP]["reason"], STOP)
        self.assertEqual(sum(1 for row in self.recorded if row["reason"] == WAIT), 13)

    def test_the_replay_follows_the_recording_to_the_wait(self):
        for index, key, reason in self.rows[:WAIT_STEP]:
            with self.subTest(step=index):
                self.assertEqual((key, reason), (self.recorded[index]["key"],
                                                 self.recorded[index]["reason"]))

    def test_the_wait_board_holds_nine_scrolls_and_no_purse(self):
        policy, board = self.before, self.board
        recall = policy._supply_ledger(board, policy._planned_depth())["recall"]
        self.assertEqual((recall.count, recall.required_departure, board.player.gold), (9, 11, 86))
        self.assertTrue(policy._recall_adequate(board))
        self.assertFalse(restock_wait.recall_purchase_after_wait(policy, board))
        self.assertFalse(restock_wait.recall_wait_admissible(policy, board))

    def test_the_recall_does_not_wait(self):
        _index, key, reason = self.rows[WAIT_STEP]
        self.assertNotEqual(key, "R300\r")
        self.assertFalse(reason.startswith("town:wait-restock"), reason)
        self.assertFalse(reason.startswith("town:blocked"), reason)
        self.assertIn("<restock-unwaitable>", self.wait_log)
        # The town end's own step off the entrance.
        self.assertEqual(reason, "town:entrance-step-off:town:end-step-off")

    def test_the_town_end_departs_with_the_scrolls_carried(self):
        policy = copy.deepcopy(self.before)
        with contextlib.redirect_stdout(io.StringIO()):
            end = verdict_town_end(gather_town_end(policy, self.board))
        # Rescues first, never the 1F mining: the dive earns the gold (recall depth 86F).
        self.assertEqual((end.kind, end.conditions), ("rescue", ("recall_departure_ready",)))
        key, reason, log = self.after
        self.assertTrue(key, reason)
        self.assertFalse(reason.startswith(("town:wait-restock", "town:blocked",
                                            "town:end-mining")), reason)
        self.assertIn("<town-end-waived> recall_departure_ready cause=top-up-adequate", log)
        self.assertIn("forced_departure cause=top-up-adequate", log)
        self.assertIsNone(self.before._fundraising_mode)


if __name__ == "__main__":
    unittest.main()
