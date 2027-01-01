"""The town takes the *Destruction* spell's book out of the Home, two copies (n1-a life-550,
2027-01-01 07:50-07:51).

Recorded (tests/extract_n1a_550_destruction_book_withdraw_0101_fixture.py): a fire breath burned the
only carried [カオス秘術] at 79F.  The visit entered the Home twice with 52 copies there, took an
Identify staff and stopped on town:blocked:unmet:destruction_carried: an equipment plan the pack had
no room to start (pack-space-required) stayed open, and the catalogue's shortages waited for it
(home_cap ``shortage_waits``).

The recorded decisions stand up to the travel to the Home; from there the visit is simulated
(tests/support/town_visit_sim.py, DECLARED CONSTRUCTED: the stores' observable effects only; the
Home's list and the shelves are the recorded ones).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import json
import unittest
from dataclasses import replace
from unittest import mock

from hengbot import (
    destruction_means, equipment_target, home_cap, home_take_admission, realm_spell_book,
    wand_tower_recharge,
)
from hengbot.equipment_optimizer import equipment_move_identity
from hengbot.model import STORE_BLACK
import test_n1a_550_finale_prep_stall_1229_recorded as stall
import test_n1a_550_finale_funds_treadmill_1231_recorded as treadmill

HOME_TRAVEL, HOME_PAGE = 1, 2    # the travel to the Home, the visit's first Home page
TELEPORT, TOUR_TOWN = "1ma", 25  # the inn's teleport, the first board of the tour's other town
CHAOS_MASTERY = (93, 1)          # [カオス秘術]: Word of Destruction


def books(items):
    return [item for item in items if (item.tval, item.sval) == CHAOS_MASTERY]


class Visit(stall.Visit):
    """DECLARED CONSTRUCTED: the inn's teleport to the next town of the Black Market tour answers
    with that town's recorded board and Black Market page, the character as simulated."""
    arrival = black_market = None

    def reply(self, key):
        if key != TELEPORT:
            return super().reply(key)
        following = copy.deepcopy(self.arrival)
        for field in ("inventory", "equipment"):
            following[field] = copy.deepcopy(self.raw[field])
        following["player"]["gold"] = self.raw["player"]["gold"]
        self.pages[STORE_BLACK] = copy.deepcopy(self.black_market)
        self.cells = {(cell["y"], cell["x"]): cell["s"]
                      for cell in following["grid_map"]["cells"] if "s" in cell}
        self.entrance = {store: cell for cell, store in sorted(self.cells.items(), reverse=True)}
        self._quiet(following)
        return following


class DestructionBookTest(treadmill._Base):
    FIXTURE = treadmill.FIXTURE.with_name("n1a-550-destruction-book-withdraw-0101")

    def visit(self, start):
        with mock.patch.object(stall, "Visit", Visit):
            town = super().visit(start)
        town.arrival = json.loads(self.journal[TOUR_TOWN]["line"])
        town.black_market = json.loads(self.journal[TOUR_TOWN + 1]["line"])["store"]
        return town

    def home_page(self):
        """The recorded Home page with no take filed: DECLARED, the town board's own filing
        (``_bind_home_destruction_book_withdrawal``) is held, so the page's binder is the one asked."""
        with mock.patch.object(type(self.policy), "_bind_home_destruction_book_withdrawal"):
            self.assertEqual(self.replay(self.policy, self.steps[:HOME_PAGE]), [])
        return self.policy, self.steps[HOME_PAGE][1]()

    def test_the_visit_leaves_with_two_copies(self):
        self.assertEqual(self.replay(self.policy, self.steps[:HOME_TRAVEL]), [])
        town = self.visit(HOME_TRAVEL)
        # The recorded list is the one read after the Identify staff left: its first page before.
        page = json.loads(self.journal[HOME_PAGE]["line"])["store"]["items"]
        town.shelf = [{key: value for key, value in item.items() if key not in ("slot", "letter")}
                      for item in page] + town.shelf[len(page) - 1:]
        self.assertEqual(len(town.shelf), len(self.policy._home_knowledge_items))
        self.assertEqual(books(self.steps[HOME_TRAVEL][1]().inventory), [])
        # DECLARED: the trip to the Tower of Sorcery for the empty staff, asked at the departure, is
        # answered "not now" (its town is not recorded here): the book alone is the means.
        with mock.patch.object(wand_tower_recharge, "_errand_key", return_value=None):
            self.assertTrue(town.run(100), (town.rows, town.events))
        self.assertEqual([item.count for item in books(town.board.inventory)], [2])
        self.assertTrue(destruction_means.departure_carried(self.policy, town.board, 80))
        self.assertFalse([reason for _key, reason in town.rows if "blocked" in reason])
        self.assertEqual(town.refusals, [])

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the recorded Home page with books added to the pack (constructed)
    def test_the_take_and_the_deposit_agree_on_two_copies(self):
        policy, page = self.home_page()
        stock = books(policy._home_knowledge_items)[0]
        self.assertTrue(home_cap.equipment_work_open(policy))
        self.assertEqual(policy._home_take_missing(page, stock), 2)
        for carried, missing, shelved in ((1, 1, 0), (2, 0, 0), (3, 0, 1)):
            with self.subTest(carried=carried):
                stack = replace(stock, slot="z", count=carried)
                board = replace(page, inventory=(*page.inventory, stack))
                self.assertEqual(policy._home_take_missing(board, stock), missing)
                self.assertEqual(policy._home_deposit_quantity(board, stack), shelved)
        # The spare of a carried copy asks for no Home answer of its own; it goes with another take.
        board = replace(page, inventory=(*page.inventory, replace(stock, slot="z", count=1)))
        self.assertFalse(policy._queue_home_catalogue_shortages(board))
        carried = {equipment_move_identity(item) for item in page.inventory}
        other = next(item for item in policy._home_knowledge_items if item.tval in (70, 75)
                     and equipment_move_identity(item) in carried)  # a scroll or potion: no slot
        with mock.patch.object(home_cap, "shortage_waits",
                               lambda _policy, _board, item: item not in (stock, other)), \
                mock.patch.object(policy, "_home_procurement_batch_member", return_value=True), \
                mock.patch.object(policy, "_home_take_missing", return_value=1), \
                mock.patch.object(home_take_admission, "admit", return_value=True):
            self.assertTrue(policy._queue_home_catalogue_shortages(board))
        self.assertEqual((policy._home_pending_item, policy._home_pending_batch),
                         (policy._item_signature(other), [policy._item_signature(stock)]))
        # The spare is given up for its weight, the copy the departure waits for is not.
        with mock.patch("hengbot.town_pack_budget.take_weight_departs",
                        lambda _policy, _board, _item, quantity: quantity <= 1):
            self.assertEqual(policy._home_procurement_units(page, stock, 2), 1)
        # Another cast book keeps its one copy beside the Home's.
        other = next(item for item in page.inventory
                     if realm_spell_book.own_cast_book(policy, page, item))
        self.assertEqual(realm_spell_book.carry_copies(policy, page, other), 1)

    def test_a_planned_swap_holds_every_other_shortage(self):
        """CONSTRUCTED on the recorded page: a session in flight, and a plan without its blocker."""
        policy, page = self.home_page()
        with mock.patch.object(policy, "_equipment_transaction_session", object()):
            self.assertFalse(policy._queue_home_catalogue_shortages(page))
        with mock.patch.object(equipment_target, "loadout_target_blockers", return_value=()):
            self.assertFalse(policy._queue_home_catalogue_shortages(page))
        self.assertTrue(policy._queue_home_catalogue_shortages(page))
        stock = books(policy._home_knowledge_items)[0]
        self.assertEqual(policy._home_pending_item, policy._item_signature(stock))
        self.assertEqual((policy._home_pending_quantity, policy._home_pending_batch), (2, []))


if __name__ == "__main__":
    unittest.main()
