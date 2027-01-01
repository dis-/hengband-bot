"""The departure's essentials come before the Black Market's wares, and the Home's surplus pays for
them (n1-b life-476, Warrior-Mage Lv50, 2027-01-01 10:05-13:04: some 480,000 gold spent at the Black
Market, then town:blocked:repetition with 1 gold and no Cure Critical Wounds).

Recorded (tests/extract_n1b_476_gold_drain_0101_fixture.py): the last visit from its arrival to the
stop, the Black Market boards the character bought at, the town's last shop pages and Home list.

DECLARED CONSTRUCTED:
* ``ReserveTest``, ``BlackMarketSupplyTest``: the recorded Black Market boards are asked of the last
  visit's policy (its remembered prices and shelves), not of the policy of their own minute.
* ``HomeSaleVisitTest``: from the first decision that differs from the record the visit is simulated
  (tests/support/town_visit_sim.py) on the recorded town, Home list and shop pages; a sale pays
  ``SALE`` gold a unit, a guess between half and three quarters of the staff's value (428-552).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import json
import lzma
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import fundraising_route, home_cash_sale, item_fate
from hengbot.model import (
    STORE_ALCHEMIST, STORE_MAGIC, STORE_TEMPLE, SV_POTION_CURE_CRITICAL, SV_STAFF_IDENTIFY, TVAL_POTION,
    TVAL_STAFF, parse_snapshot,
)
from hengbot.policy_constants import CROSS_TOWN_SHOPPING_RESERVE
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import TownVisit, post

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-476-gold-drain-0101"
STOP = "town:blocked:repetition"
CURE = (TVAL_POTION, SV_POTION_CURE_CRITICAL)
IDENTIFY = (TVAL_STAFF, SV_STAFF_IDENTIFY)
SALE = 300
LIMIT = 450


def rows(name):
    return [json.loads(line) for line in
            lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8").splitlines()]


def kind(item):
    return item.tval, item.sval


class Recorded(unittest.TestCase):
    """The last visit's policy, its journal and its boards."""

    def setUp(self):
        directory = TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.driver = cli_driver(self.root)
        self.policy, self.journal, self.steps = load(FIXTURE, self.root, driver=self.driver)

    def board(self, turn, gold):
        """The recorded Black Market board of ``turn`` with ``gold``."""
        raw = next(row for row in rows("boards.jsonl.xz")
                   if row["turn"] == turn and row["player"]["gold"] == gold)
        return parse_snapshot(raw, self.policy._monrace_knowledge)


class ReserveTest(Recorded):
    def test_the_reserve_holds_the_resupply_the_shortage_and_the_fare(self):
        policy, board = self.policy, self.board(15080016, 18624)
        parts = (policy._departure_resupply_cost(board),
                 policy._required_departure_supply_reserve(board),
                 policy._departure_supplier_fare(board))
        self.assertEqual(parts, (5201, 1556, CROSS_TOWN_SHOPPING_RESERVE))
        self.assertEqual(policy._full_departure_resupply_reserve(board), sum(parts))

    def test_an_optional_potion_waits_when_it_would_spend_the_departure(self):
        # Live: 11,467 of 18,624 and 11,097 of 14,719 paid for a Potion of Resistance.
        for turn, gold in ((15080016, 18624), (15087337, 14719)):
            with self.subTest(turn=turn):
                self.assertIsNone(self.policy._black_market_optional_purchase(self.board(turn, gold)))

    def test_a_purse_above_the_reserve_still_buys(self):
        for turn, gold, price in ((15036774, 73529, 13624), (15083399, 19608, 11467)):
            with self.subTest(turn=turn):
                ware = self.policy._black_market_optional_purchase(self.board(turn, gold))
                self.assertEqual(ware.price, price)


class BlackMarketSupplyTest(Recorded):
    def test_cure_critical_wounds_wait_for_the_temples(self):
        # Live: bought at 1,527, the Temples' at 121.
        for turn, gold in ((15080016, 21678), (15082373, 2301)):
            with self.subTest(turn=turn):
                board = self.board(turn, gold)
                ware = next(item for item in board.store.items if kind(item) == CURE)
                self.assertEqual(ware.price, 1527)
                self.assertTrue(self.policy._black_market_supply_waits(board, ware))
                chosen = self.policy._next_purchase(board)
                self.assertTrue(chosen is None or kind(chosen) != CURE)

    def test_every_town_asked_it_is_bought_as_before(self):
        board = self.board(15080016, 21678)
        ware = next(item for item in board.store.items if kind(item) == CURE)
        # Constructed: every other town known sold out.
        with mock.patch.object(self.policy, "_cross_town_known_sold_out", return_value=True):
            self.assertFalse(self.policy._black_market_supply_waits(board, ware))


class HomeSaleVisitTest(Recorded):
    def visit(self):
        """(the simulated visit, the row it left the record at)."""
        policy = self.policy
        for index, (row, supply) in enumerate(self.steps):
            board = supply()
            with contextlib.redirect_stdout(io.StringIO()):
                key = self.driver(policy, board, policy.choose_key(board))
            if (key, policy.last_reason) != (row["key"], row["reason"]):
                break
            post(policy, key)
        home = rows("home.json.xz")[0]
        # A store page's line carries no map: the visit's first board's.
        raw = {"grid_map": json.loads(self.journal[0]["line"])["grid_map"],
               **json.loads(self.journal[index]["line"])}
        town = TownVisit(
            policy, raw,
            pages={row["store"]["store_type"]: row["store"] for row in rows("pages.jsonl.xz")},
            shelf=home["knowledge"]["items"], home_answer=home, driver=self.driver,
            scratch=self.root, sale_price=lambda _item: SALE)
        following = town.reply(key) if key else town.raw
        post(policy, key)
        town.raw = following
        return town, index

    def test_the_recorded_visit_stopped_with_the_surplus_at_home(self):
        self.assertEqual(self.journal[-1]["reason"], STOP)
        self.assertEqual(json.loads(self.journal[-1]["line"])["player"]["gold"], 1)
        board = self.steps[0][1]()
        self.assertFalse(any(kind(item) == CURE for item in board.inventory))
        self.assertFalse(fundraising_route.departure_paid(self.policy, board))
        sale = home_cash_sale.wares(self.policy, board, self.policy._home_knowledge_items)
        self.assertTrue(sale)
        for (_candidate, store, _value), row in sale:
            self.assertEqual((kind(row), store), (IDENTIFY, STORE_MAGIC))

    def test_the_visit_sells_the_surplus_and_pays_the_departure(self):
        town, index = self.visit()
        self.assertEqual(index, 1)  # the first Home page: live, it left without a take
        for _ in range(LIMIT):
            board, key = town.decide()
            self.assertFalse(self.policy.last_reason.startswith("town:blocked"), town.events)
            if not key:
                continue
            following = town.reply(key)
            post(self.policy, key)
            town.raw = following
            if key.startswith("~9"):
                town.consume_home_answer()
            if self.policy.last_reason.startswith("town:cross-town-shopping:travel"):
                break
        # Each row out is sold at once; one staff for the dive comes from the Home, not the shop.
        moves = [(event[0], event[-1]) for event in town.events if "鑑定の杖" in str(event)]
        self.assertEqual(moves, [("withdraw", 5), ("sell", 5), ("withdraw", 8), ("sell", 8),
                                 ("withdraw", 1), ("deposit", 1), ("withdraw", 1), ("sell", 1),
                                 ("withdraw", 5), ("sell", 5)])
        self.assertEqual([event[1:] for event in town.events if event[0] == "buy"], [
            (STORE_ALCHEMIST, "帰還の詔の巻物", 10), (STORE_ALCHEMIST, "テレポートの巻物", 1),
            (STORE_ALCHEMIST, "知能復活の薬", 1), (STORE_TEMPLE, "致命傷の治癒の薬", 5)])
        # The Temple's 5 are all it had: the other 5 are another town's, the trip paid.
        self.assertEqual(self.policy.last_reason, "town:cross-town-shopping:travel-1")
        self.assertEqual(town.refusals, [])


class OrdinarySurplusTest(unittest.TestCase):
    def test_a_short_purse_sells_the_ordinary_sweeps_wares_too(self):
        """n1-a life-530's Home (2026-11-18): rings and amulets of no rank beside the cash wares."""
        with TemporaryDirectory(ignore_cleanup_errors=True) as raw:
            policy, _journal, steps = load(FIXTURE.with_name("n1a-530-home-cash-sale-1118"), Path(raw))
            policy._fundraising_mode = None
            board = steps[0][1]()
            # TEST_FAKERY_LINT_ALLOW: recorded-mutated: an empty purse, no Cure Critical Wounds left
            poor = replace(board, player=replace(board.player, gold=0),
                           inventory=[item for item in board.inventory if kind(item) != CURE])
            self.assertFalse(fundraising_route.departure_paid(policy, poor))
            stock = policy._home_knowledge_items
            ordinary = {item.name for _, item in item_fate.ordinary_sweep_rows(policy, poor, stock)
                        if not home_cash_sale.ware(policy, poor, item)}
            self.assertTrue(ordinary)
            self.assertLessEqual(ordinary, {item.name for _, item in
                                            home_cash_sale.wares(policy, poor, stock)})


if __name__ == "__main__":
    unittest.main()
