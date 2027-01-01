"""The Home's *Destruction* spell book is taken by a process that never read its list (n1-a life-550,
2027-01-01 16:18-16:19).

Recorded (tests/extract_n1a_550_destruction_book_take_live_0101_fixture.py): a new process started in
town with the last [カオス秘術] burned.  A spell list is read from a carried book only, so the spell
read as not learned and the 52 copies at Home as no means; the two Home pages went to a deposit and
to the equipment catalogue, and the visit left for dungeon 3 23F with the two other Chaos books.

The recorded decisions stand up to the Home's list; from there the visit is simulated
(tests/support/town_visit_sim.py, DECLARED CONSTRUCTED: the stores' observable effects only).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import unittest
from dataclasses import replace
from unittest import mock

from hengbot import destruction_means, equipment_target, realm_spell_book, realm_spells
from hengbot.model import DUNGEON_ANGBAND
import test_n1a_550_finale_prep_stall_1229_recorded as stall
import test_n1a_550_finale_funds_treadmill_1231_recorded as treadmill

HOME_LIST = 3                    # the visit's first ~9
CHAOS_MASTERY = (93, 1)          # [カオス秘術]: Word of Destruction
WORD_OF_DESTRUCTION = realm_spells.CHAOS_WORD_OF_DESTRUCTION
STAFF_OF_DESTRUCTION = (55, 29)
# The book's list as the process before this one kept it (the town-arrival checkpoint of 07:48:35):
# spell id -> (status, level, mana, fail).
LIST = {8: ("untried", 17, 16, 5), 9: ("untried", 19, 19, 5), 10: ("untried", 21, 21, 5),
        11: ("available", 23, 14, 3), 12: ("available", 25, 15, 3), 13: ("available", 25, 17, 3),
        14: ("available", 30, 19, 3), 15: ("untried", 35, 64, 17)}


def books(items):
    return [item for item in items if (item.tval, item.sval) == CHAOS_MASTERY]


def show_list(policy, player, **status):
    """The list of [カオス秘術] as the game shows it; ``status`` of Word of Destruction."""
    rows = dict(LIST)
    if status:
        rows[WORD_OF_DESTRUCTION] = (status["status"], *rows[WORD_OF_DESTRUCTION][1:])
    realm_spells.observe_list(policy, {"turn": 0, "player": player, "spell_list": {
        "realm_id": realm_spells.REALM_CHAOS, "spells": [
            {"spell_id": spell, "status": shown, "name": "", "level": level, "mana": mana,
             "fail": fail} for spell, (shown, level, mana, fail) in rows.items()]}})


class Visit(stall.Visit):
    """DECLARED CONSTRUCTED: a browse shows the browsed book's list, nothing on the board."""

    def reply(self, key):
        if self.policy.last_reason != realm_spell_book.BROWSE_REASON:
            return super().reply(key)
        book = next(item for item in self.raw["inventory"] if item["slot"] == key[1])
        if (book["tval"], book["sval"]) == CHAOS_MASTERY:
            show_list(self.policy, self.raw["player"])
        return copy.deepcopy(self.raw)


class BookTakeTest(treadmill._Base):
    FIXTURE = treadmill.FIXTURE.with_name("n1a-550-destruction-book-take-live-0101")

    def town(self):
        self.assertEqual(self.replay(self.policy, self.steps[:HOME_LIST]), [])
        self.steps[HOME_LIST][1]()    # the recorded answers: the two carried books' lists
        with mock.patch.object(stall, "Visit", Visit):
            return self.visit(HOME_LIST)

    def dive(self, board):
        """The landing of the finale's gold dive picked on ``board`` (``_finale_funds_dive_key``)."""
        depth = self.policy._dungeon_entry_depth(board, DUNGEON_ANGBAND, via_recall=True)
        dungeon = self.policy._pick_alternate_dungeon(
            board, max_entry_depth=depth - 1, prefer_deepest=True,
            refused_dungeon=DUNGEON_ANGBAND, depth_floor=False)
        return self.policy._dungeon_entry_depth(board, dungeon, via_recall=True)

    def take(self, town):
        """Decide until the book is in the pack and its list read; the Home's keys on the way."""
        first = None
        for _ in range(60):
            board, key = town.decide()
            first = first or board
            if destruction_means.Means(self.policy, board).carried_spell_uses > 0:
                return first, board
            if key:
                self.answer(town, key)
        self.fail((town.rows, town.events))

    def test_the_book_is_taken_and_opens_the_deep_dive(self):
        town = self.town()
        first, board = self.take(town)
        self.assertEqual(books(first.inventory), [])
        self.assertEqual([item.count for item in books(board.inventory)], [2])
        self.assertIn(("5", "home:atomic-withdraw"), [(key[:1], why) for key, why in town.rows])
        # In the town it arrived in, before the other towns' Black Markets.
        self.assertEqual(board.town_id, first.town_id)
        self.assertTrue(destruction_means.departure_carried(self.policy, board, 80))
        self.assertGreaterEqual(self.dive(board), 50)
        # The recorded choice: read as no means, the staff empty, the deepest landing is 23F.
        with mock.patch.object(destruction_means.Means, "spell_uses", 0), \
                mock.patch.object(destruction_means.Means, "carried_spell_uses", 0):
            self.assertEqual(self.dive(board), 23)

    def test_a_charged_staff_does_not_leave_the_book_at_home(self):
        """DECLARED CONSTRUCTED: the recorded board with its empty staff charged, as the visit's
        recharge left it before the departure."""
        town = self.town()
        staff = next(item for item in town.raw["inventory"]
                     if (item["tval"], item["sval"]) == STAFF_OF_DESTRUCTION)
        staff["charges"] = staff["pval"] = 5
        staff["name"] = staff["name"].replace("(0回分)", "(5回分)")
        first, board = self.take(town)
        self.assertTrue(destruction_means.Means(self.policy, first).carried())
        self.assertEqual([item.count for item in books(board.inventory)], [2])

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the recorded Home list with the named fact changed (constructed)
    def test_when_the_take_is_filed(self):
        policy, town = self.policy, self.town()
        board, key = town.decide()
        self.answer(town, key)
        board, _key = town.decide()
        stock = books(policy._home_knowledge_items)[0]

        def asked(board):
            return destruction_means.Means(policy, board).home_book_take(stock)

        def filed():
            policy._home_pending_item = None
            with mock.patch.object(policy, "_town_space_deposit_actionable", return_value=False):
                policy._bind_home_destruction_book_withdrawal(board)
            return policy._home_pending_item
        self.assertIsNone(realm_spells.listing(policy, CHAOS_MASTERY[1]))
        self.assertTrue(asked(board))
        # One carried: none is asked for, its list not read yet.
        self.assertFalse(asked(replace(board, inventory=(
            *board.inventory, replace(stock, slot="z", count=1)))))
        self.assertFalse(asked(replace(board, player=replace(board.player, level=29))))
        with mock.patch.object(realm_spells.anti_magic_watch, "spells_blocked", return_value=True):
            self.assertFalse(asked(board))
        self.assertEqual(filed(), policy._item_signature(stock))
        self.assertEqual(policy._home_pending_quantity, 2)
        # The page's first work goes before it: the swap in flight, and the one that can start.
        with mock.patch.object(policy, "_equipment_transaction_session", object()):
            self.assertIsNone(filed())
        with mock.patch.object(equipment_target, "loadout_target_blockers", return_value=()):
            self.assertIsNone(filed())
        # The list, once read, answers: learned, or not.
        player = {"mp": board.player.mp, "level": board.player.level}
        show_list(policy, player)
        self.assertTrue(asked(board))
        show_list(policy, player, status="unknown")
        self.assertFalse(asked(board))
        self.assertIsNone(filed())


if __name__ == "__main__":
    unittest.main()
