"""With every town sold out of Cure Critical the character waits for the restock: the wait on the
Temple and the Alchemist is the cure's, not an unneeded Word of Recall one (n1-c life-250,
2026-12-25 09:38:06).

Recorded: the restarted process's visit of tests/test_n1c_250_tried_towns_stale_1225_recorded.py,
replayed to its last board (row 30): Magic-Eater Lv37, 58,518 gold, recall depth 53F, Cure Critical 1
of 10, none in the Outpost, Word of Recall adequate.

DECLARED CONSTRUCTED (no record of it exists): the supplier circuit's record with every other town
tried, given just before row 30; the later boards are row 30 with its turn moved on; the buy stage's
spent count in the deadline test.  Not run: the restocked shelf and its purchase.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import restock_wait, town_visit_plan
from hengbot.model import STORE_ALCHEMIST, STORE_TEMPLE
from hengbot.policy_constants import RESTOCK_WAIT_MACRO
from hengbot.policy_types import CrossTownShoppingExpedition
from hengbot.town_visit import town_visit
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-250-tried-towns-stale-1225"
STOP_ROW = 30
WAIT_REASON = "town:wait-restock:temple"


def choose(policy, board):
    with contextlib.redirect_stdout(io.StringIO()):
        key = policy.choose_key(board)
    return key, policy.last_reason


class CureRestockWaitKeptTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        root = Path(directory.name)
        policy, _journal, steps = load(FIXTURE, root, driver=cli_driver(root))
        for row, supply in steps[:STOP_ROW]:
            choose(policy, supply())
            if row["key"]:
                policy.confirm_key_posted(row["key"])
        cls.before, cls.board = policy, steps[STOP_ROW][1]()

    def policy(self, *, tried):
        policy = copy.deepcopy(self.before)
        if tried:
            policy._cross_town_shopping = CrossTownShoppingExpedition(
                trigger_town_id=0, blocking_categories=("cure-critical",),
                shortage_costs={"cure-critical": 900}, reserve=1000, required_gold=1900,
                candidate_order=(1, 2, 3), tried_towns=[1, 2, 3])
        return policy

    def test_every_town_sold_out_waits_for_the_restock(self):
        policy = self.policy(tried=True)
        self.assertEqual(choose(policy, self.board), (RESTOCK_WAIT_MACRO, WAIT_REASON))
        self.assertEqual(set(policy._town_restock_waiting_for), {STORE_TEMPLE, STORE_ALCHEMIST})
        self.assertEqual(restock_wait.wait_ware(policy), restock_wait.CURE)
        self.assertFalse(restock_wait.recall_wait_installed(policy))
        policy.confirm_key_posted(RESTOCK_WAIT_MACRO)
        until = policy._town_restock_wait_until
        # The wait goes on inside its window and while the shelves are still known sold out
        # (``_shelf_stop_tried``); then the shops are seen again.
        inside = replace(self.board, turn=until - 1)
        self.assertEqual(choose(policy, inside), (RESTOCK_WAIT_MACRO, WAIT_REASON))
        for waited in range(20):
            policy.confirm_key_posted(RESTOCK_WAIT_MACRO)
            _key, reason = choose(policy, replace(self.board, turn=until + 1000 * waited))
            if reason != WAIT_REASON:
                break
        self.assertTrue(reason.startswith("shop:"), reason)
        self.assertGreater(waited, 0)

    def test_another_town_left_comes_before_the_wait(self):
        policy = self.policy(tried=False)
        _key, reason = choose(policy, self.board)
        self.assertEqual(reason, "town:cross-town-shopping:travel-1")
        self.assertEqual(restock_wait.wait_ware(policy), restock_wait.CURE)  # installed, not begun

    def test_the_stage_deadline_ends_the_wait(self):
        policy = self.policy(tried=True)
        stage = restock_wait.WAIT_STAGE
        town_visit(policy).stage_decisions[stage] = (
            town_visit_plan.STAGE_DEADLINES[stage] - restock_wait.RESTOCK_CYCLE)
        self.assertFalse(restock_wait.wait_bound_left(policy))
        _key, reason = choose(policy, self.board)
        self.assertEqual(reason, "town:entrance-step-off:town:end-step-off")  # the town end answers
        self.assertIsNone(policy._town_restock_wait_until)


if __name__ == "__main__":
    unittest.main()
