"""Property: a town visit short of its Word of Recall reaches a sale, the mining or the departure.

The class (MAINTAINABILITY.md rule 2, coordinator 2026-12-03): a town wait or retry whose success
condition cannot become true in the board's wallet and stock.  n1-b life-427 (2026-12-03 07:02,
town:blocked:stage-deadline:buy) waited for a recall restock 13 times with 9 scrolls, 86 gold and
both suppliers selling the scroll at 214: a turnover changes neither the purse nor the price.

Board: the recorded row-2 board of n1-b life-427's town visit (fixture
``n1b-427-restock-wait-1203``, the replay of rows 0-1 through ``choose_key``), its first
``town:wait-restock:temple``.  DECLARED CONSTRUCTED: the purse (0, 86, 213, 214, 5000 gold), the
carried Word of Recall scrolls (0, 2, 3, 4, 9, 11; target 11, the dive's line 4), whether a digger
can be had (the town end's ``mining_startable`` and-ed with it) and whether Home holds cash wares
(home_cash_sale: sold first while the purse is under the fundraising line, owner 2026-11-18,
modelled as one sale worth CASH_SALE gold).  Each state is walked with the real answers: the
recall restock wait's admission (restock_wait ``recall_wait_admissible``), a purchase when a seen
shelf row is one the composer buys (policy ``_shelf_row_composable``), and the town end's verdict
(town_terminal ``gather_town_end`` / ``verdict_town_end``, its rescues answered as spent).

Asserted for every state: an admitted wait can end in a purchase (no unaffordable seen row
admits it); the walk ends in at most MAX_STEPS steps on mine, waive or depart -- a named stop only
for a recall below the dive's line with no digger (the owner kept that mandatory stop,
2026-11-30); and a character whose recall depth dives for its gold (86F here) with the recall at
or above the line never mines and departs.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import itertools
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import home_cash_sale, restock_wait
from hengbot.town_terminal import gather_town_end, verdict_town_end
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from test_n1b_427_restock_wait_1203_recorded import FIXTURE, WAIT_STEP, decide, post

GOLD = (0, 86, 213, 214, 5000)
SCROLLS = (0, 2, 3, 4, 9, 11)
CASH_SALE = 20000
MAX_STEPS = 16
LEAF = "recall_departure_ready"


def with_purse(board, gold, scrolls, scroll):
    """``board`` with ``gold`` and ``scrolls`` of the recorded Word of Recall stack ``scroll``."""
    inventory = [item for item in board.inventory if not item.is_recall_scroll]
    if scrolls:
        inventory.append(replace(scroll, count=scrolls))
    return replace(board, inventory=inventory, player=replace(board.player, gold=gold))


def walk(policy, board, scroll, digger, cash):
    """The visit's outcome and the trace of its steps."""
    trace = []
    for _ in range(MAX_STEPS):
        policy._decision_sequence += 1
        gold = board.player.gold
        scrolls = policy._count_recall_scrolls(board)
        if cash and home_cash_sale.under_line(policy, board):
            trace.append("sell")
            cash = False
            board = with_purse(board, gold + CASH_SALE, scrolls, scroll)
            continue
        if restock_wait.recall_wait_admissible(policy, board):
            rows = restock_wait._seen_recall_rows(policy, board)
            buyable = [item for item in rows if policy._shelf_row_composable(board, item)]
            if rows and not buyable:
                return "unaffordable-wait", trace
            trace.append("buy" if buyable else "wait")
            if not buyable:
                return "stock-out-wait", trace
            board = with_purse(board, gold - min(item.price for item in buyable), scrolls + 1, scroll)
            continue
        with contextlib.redirect_stdout(io.StringIO()):
            material = gather_town_end(policy, board)
        material = replace(material, mining_startable=material.mining_startable and digger)
        end = verdict_town_end(material)
        if end.kind == "rescue":
            end = verdict_town_end(replace(material, rescues_spent=True))
        trace.append(end.kind)
        return end.kind, trace
    return "unbounded", trace


class RestockWaitPropertyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with TemporaryDirectory() as raw:
            scratch = Path(raw)
            driver = cli_driver(scratch)
            policy, _journal, steps = load(FIXTURE, scratch, driver=driver)
            for index, (recorded, supply) in enumerate(steps):
                board = supply()
                if index == WAIT_STEP:
                    break
                decide(driver, policy, board)
                post(policy, recorded["key"])
        cls.policy, cls.board = policy, board
        cls.line = max(2, policy._recall_shortage_retreat_threshold(policy._planned_depth()) + 1)
        scroll = next(item for item in board.inventory if item.is_recall_scroll)
        cls.results = {}
        for gold, scrolls, digger, cash in itertools.product(GOLD, SCROLLS, (True, False),
                                                             (True, False)):
            start = with_purse(board, gold, scrolls, scroll)
            cls.results[(gold, scrolls, digger, cash)] = walk(policy, start, scroll, digger, cash)

    def test_the_board_is_the_recorded_wait(self):
        self.assertEqual(self.line, 4)
        self.assertEqual(self.policy._count_recall_scrolls(self.board), 9)
        prices = {item.price for item in restock_wait._seen_recall_rows(self.policy, self.board)}
        self.assertEqual(prices, {214})

    def test_no_admitted_wait_lacks_a_purchase(self):
        for state, (outcome, trace) in self.results.items():
            with self.subTest(state=state, trace=trace):
                self.assertNotIn(outcome, {"unaffordable-wait", "unbounded"})

    def test_every_visit_reaches_a_sale_the_mining_or_the_departure(self):
        for (gold, scrolls, digger, cash), (outcome, trace) in self.results.items():
            with self.subTest(gold=gold, scrolls=scrolls, digger=digger, cash=cash, trace=trace):
                if outcome == "stop":
                    # The owner's mandatory stop: below the dive's line and no mining to start.
                    self.assertFalse(digger)
                    self.assertLess(scrolls, self.line)
                else:
                    self.assertIn(outcome, {"mine", "waive", "depart"})
                if cash and gold < 3000:
                    self.assertEqual(trace[0], "sell")

    def test_at_the_line_a_deep_character_departs_without_mining(self):
        for (gold, scrolls, digger, cash), (outcome, trace) in self.results.items():
            if scrolls < self.line:
                continue
            with self.subTest(gold=gold, scrolls=scrolls, digger=digger, cash=cash, trace=trace):
                self.assertNotIn("mine", trace)
                self.assertIn(outcome, {"waive", "depart"})


if __name__ == "__main__":
    unittest.main()
