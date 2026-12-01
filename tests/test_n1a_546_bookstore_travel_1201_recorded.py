"""n1-a life-546: the weight relief's walk to the Bookstore travels there instead of raising.

n1-a life-546 (Rogue Lv50, town 3, 41415 gold, 177.9 lb carried, the Home full at 240 entries)
halted on crash:IndexError: tuple index out of range on 2026-12-01 14:33:51 (build bot-d01771cf6,
turn 10618660).  The overweight relief (policy_home ``_overweight_surplus_sale_key``) sold its
surplus at the General store and the Armoury (rows 13-28), then chose the spare
``Lv3 仙術の魔法書[紋様仙術]`` (1 of 2) and travelled to the Magic shop (row 29).  The Magic shop's
page could not inscribe it (row 32, ``shop:sale-inscription-unavailable-leave``), which settles the
Magic shop for selling this visit (store_settlement, 91dda91858).  On the next board the relief's
open buyers (``store_settlement.open_sale_stores``) of the book were (8, Black market), the
Bookstore first (the relief's buyer order has listed store 8 since c12029848d, 2026-10-10), and
``_shopping_approach_answer`` composed the native travel with ``TOWN_TRAVEL_STORE_SYMBOLS[8]`` on a
tuple of the eight stores 0-7: IndexError.

The game's travel selects the Bookstore by ')' (target/grid-selector.cpp:112: the store whose
terrain symbol is '9', lib/edit/TerrainDefinitions.jsonc BOOKSTORE), and town 3 has one at
(28, 69).  The fix: the selector keys are read only through ``town_travel_store_symbol`` /
``town_travel_store_key`` (scripts/composed_key_lint.py), which know the Bookstore and answer
None (walk) for a store the travel cannot select.

Fixture ``n1a-546-bookstore-travel-1201`` (tests/extract_n1a_546_bookstore_travel_1201_fixture.py):
the town-arrival checkpoint of 14:33:20 and the visit's 33 decisions, replayed through the public
``choose_key`` with the live CLI's rewrites (replay_town_arrival.cli_driver), each row posting the
recorded key, then the crash board (row 33, DECLARED CONSTRUCTED from the capture's last snapshot:
the decision raised before the journal wrote its row).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import policy_shop
from hengbot.latch_onset_capture import checkpoint_bytes, restore_checkpoint_bytes
from hengbot.model import STORE_BOOK, STORE_MAGIC, STORE_MUSEUM, TVAL_STAFF, Position
from hengbot.policy import HengbotPolicy, staged_prompt_chain_matches
from hengbot.policy_constants import town_travel_store_key, town_travel_store_symbol
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-bookstore-travel-1201"
MAGIC_TRAVEL_ROW, INSCRIPTION_LEAVE_ROW, CRASH_ROW = 29, 32, 33
BOOK = "Lv3 仙術の魔法書[紋様仙術]"
BOOKSTORE_ENTRANCE = Position(28, 69)
BOOKSTORE_TERRAIN = 82  # TerrainDefinitions.jsonc BOOKSTORE
ESCAPE = chr(27)
DIRECTIONS = frozenset("12346789")


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def decide(driver, policy, board):
    with contextlib.redirect_stdout(io.StringIO()):
        return driver(policy, board, policy.choose_key(board))


class TravelSymbolTest(unittest.TestCase):
    def test_the_bookstore_has_the_selector_key_and_an_unknown_store_none(self):
        self.assertEqual(town_travel_store_symbol(STORE_MAGIC), "&")
        self.assertEqual(town_travel_store_symbol(STORE_BOOK), ")")
        self.assertEqual(town_travel_store_key(STORE_BOOK), ESCAPE + "`n).")
        for store_type in (STORE_MUSEUM, 10, -1, None):
            self.assertIsNone(town_travel_store_symbol(store_type))
            self.assertIsNone(town_travel_store_key(store_type))


class BookstoreTravel546Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = []
        with TemporaryDirectory() as scratch:
            driver = cli_driver(Path(scratch))
            policy, _journal, steps = load(FIXTURE, Path(scratch), driver=driver)
            cls.recorded = [recorded for recorded, _supply in steps]
            for index, (recorded, supply) in enumerate(steps):
                board = supply()
                before = checkpoint_bytes(policy) if index == CRASH_ROW else None
                key = decide(driver, policy, board)
                cls.rows.append((index, recorded, board, key, policy.last_reason))
                if before is not None:
                    # The same board with a store the travel cannot select: the walk answers.
                    probe = restore_checkpoint_bytes(HengbotPolicy, before)
                    with mock.patch.object(policy_shop, "town_travel_store_key",
                                           lambda _store_type: None, create=True):
                        cls.walk = (decide(driver, probe, board), probe.last_reason)
                if index < CRASH_ROW:
                    post(policy, recorded["key"])
            cls.policy = policy

    def test_the_visit_replays_as_recorded_to_the_magic_shop_leave(self):
        self.assertEqual(len(self.rows), CRASH_ROW + 1)
        for index, recorded, _board, key, reason in self.rows[:CRASH_ROW]:
            with self.subTest(row=index):
                self.assertEqual((key, reason), (recorded["key"], recorded["reason"]))
        self.assertEqual(self.recorded[MAGIC_TRAVEL_ROW]["key"], town_travel_store_key(STORE_MAGIC))
        self.assertEqual(self.recorded[INSCRIPTION_LEAVE_ROW]["reason"],
                         "shop:sale-inscription-unavailable-leave")
        self.assertTrue(self.recorded[CRASH_ROW]["reason"].startswith("crash:IndexError"))

    def test_the_crash_board_travels_to_the_bookstore(self):
        _index, _recorded, board, key, reason = self.rows[CRASH_ROW]
        self.assertIsNone(board.store)
        pending = self.policy._overweight_surplus_disposal["pending"]
        self.assertEqual((pending["identity"][0], pending["count"], pending["mode"]), (BOOK, 1, "sale"))
        self.assertEqual(self.policy._shopping_approach_store_type, STORE_BOOK)
        self.assertEqual(self.policy._shopping_approach_goal, BOOKSTORE_ENTRANCE)
        entrance = board.grid_at(BOOKSTORE_ENTRANCE)
        self.assertEqual((entrance.store_number, entrance.terrain_id), (STORE_BOOK, BOOKSTORE_TERRAIN))
        self.assertEqual((key, reason), (town_travel_store_key(STORE_BOOK), "shop:travel"))

    def test_a_store_without_a_travel_key_is_walked_to(self):
        key, reason = self.walk
        self.assertIn(key, DIRECTIONS, (key, reason))
        self.assertFalse(reason.startswith("town:blocked"), reason)

    def test_the_destruction_staffs_are_not_the_relief_ware(self):
        _index, _recorded, board, _key, _reason = self.rows[CRASH_ROW]
        staffs = [item for item in board.inventory
                  if item.tval == TVAL_STAFF and "*破壊*" in item.name]
        self.assertTrue(staffs)
        pending = self.policy._overweight_surplus_disposal["pending"]
        self.assertNotIn("*破壊*", pending["identity"][0])


if __name__ == "__main__":
    unittest.main()
