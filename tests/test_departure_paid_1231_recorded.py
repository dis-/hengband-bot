"""A 50F+ character's gold set ends once the purse pays what the departure lacks.

n1-b life-476 (Warrior-Mage Lv49, recall depth 95F) 2026-12-31 08:32-09:42: a ``departure-shortage``
set scavenged the Yeek cave 1F from 12 to over 3,000 gold.  The open set shops for a mining trip
only, a scavenge set has no run count, and its gold end is 15,000 (FUNDRAISING_GOLD_TARGET).  The
Home's spare books were sold the evening before (2 of each left), so the sale of 2026-12-30 had
nothing to answer with.  On this arrival 2,735 gold paid the 8 Word of Recall and the 8 Cure Critical
Wounds the departure lacked, and the visit walked back to the cave.

Fixed: the departure's shortage is no gold shortage once the purse pays it (fundraising_route
``departure_paid``, read by the opening and by toolless_set ``settle``).

Recorded (tests/extract_departure_paid_1231_fixture.py).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import fundraising_route, home_cash_sale, toolless_set
from hengbot.policy_constants import STORE_HOME
from test_toolless_set_1226_recorded import Visit

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-476-departure-paid-1231"
CAVE_WALK = 33   # the recorded walk back to the Yeek cave
SHORTAGE = fundraising_route.DEPARTURE_SHORTAGE


@contextlib.contextmanager
def visit():
    with TemporaryDirectory(ignore_cleanup_errors=True) as raw:
        yield Visit(FIXTURE, Path(raw))


def cost(policy, board):
    with policy._outside_fundraising():
        return policy._required_departure_supply_reserve(board, quest_carry=False)


def with_gold(board, gold):
    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the purse alone
    return replace(board, player=replace(board.player, gold=gold))


class DeparturePaidTest(unittest.TestCase):
    def test_the_paid_departure_ends_the_set_and_the_visit_shops(self):
        with visit() as replayed:
            policy = replayed.policy
            self.assertEqual((policy._fundraising_mode, policy._fundraising_cause),
                             ("scavenge", SHORTAGE))
            rows = list(replayed.rows(CAVE_WALK + 1))
            self.assertIn("<mining-set-closed> toolless next=departure gold=2735",
                          replayed.output.getvalue())
            self.assertIsNone(policy._fundraising_mode)
            self.assertEqual([row[1:3] for row in rows[:CAVE_WALK]],
                             [(row[0]["key"], row[0]["reason"]) for row in rows[:CAVE_WALK]])
            self.assertEqual(rows[CAVE_WALK][0]["reason"], "seek-downstairs")
            self.assertEqual(rows[CAVE_WALK][2], "shop:approach")
            self.assertNotIn(policy._shopping_approach_store_type, (None, STORE_HOME))

    def test_no_cash_ware_is_left_at_home(self):
        with visit() as replayed:
            policy = replayed.policy
            board = replayed.steps[0][1]()
            self.assertTrue(policy._home_knowledge_current)
            with policy._outside_fundraising():
                self.assertEqual(
                    home_cash_sale.wares(policy, board, policy._home_knowledge_items), [])

    def test_the_set_neither_reopens_nor_closes_across_the_line(self):
        with visit() as replayed, contextlib.redirect_stdout(replayed.output):
            policy = replayed.policy
            board = replayed.steps[0][1]()
            price = cost(policy, board)
            self.assertLess(price, board.player.gold)
            short, paid = with_gold(board, price - 1), with_gold(board, price)
            # Since 2027-01-01 the short purse sells the Home's surplus first; once that sale is
            # over (home_cash_sale ``end``) the set answers.
            with policy._outside_fundraising():
                self.assertTrue(home_cash_sale.pending(policy, short))
            home_cash_sale.end(policy)
            self.assertFalse(toolless_set.settle(policy, short))
            self.assertEqual(policy._fundraising_mode, "scavenge")
            self.assertTrue(toolless_set.settle(policy, paid))
            self.assertFalse(policy._start_fundraising(paid, SHORTAGE))
            self.assertIsNone(policy._fundraising_mode)
            self.assertTrue(policy._start_fundraising(short, SHORTAGE))

    def test_a_shallow_character_keeps_its_set(self):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the saved recall depths
        with visit() as replayed:
            policy = replayed.policy
            board = replace(replayed.steps[0][1](), dungeon_recall_depths={1: 49})
            self.assertFalse(fundraising_route.dives(policy, board, SHORTAGE))
            self.assertFalse(toolless_set.settle(policy, board))

    def test_the_other_departure_causes_keep_the_gold_line(self):
        with visit() as replayed:
            policy = replayed.policy
            board = replayed.steps[0][1]()
            self.assertTrue(fundraising_route.dives(policy, board, SHORTAGE))
            for cause in fundraising_route.TIME_PASS_CAUSES:
                self.assertFalse(fundraising_route.dives(policy, board, cause))


if __name__ == "__main__":
    unittest.main()
