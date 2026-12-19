"""The 99F/100F preparation keeps, takes out of the Home and buys the Scrolls of *Destruction*
up to five, with no readiness behind them (owner 2026-12-19).

Owner 2026-12-19 (verbatim) 「破壊の巻物を決戦に持ち込み、「標的が破壊の円の外にいて即死のときテレポー
トよりも成功率100%の破壊を優先する」決まりを追加」: the battle reads one before the teleport on the
即死 board (tests/test_n1b_460_finale_crowd_destruction_1219_recorded.py); the town brings them
(angband_finale ``DESTRUCTION_SCROLL_CARRY``, coordinator 2026-12-19: every scroll up to five).

Recorded board: n1-c life-222's supplies step in town (tests/test_finale_supplies_1126_recorded.py
``stopped_board``: the census, the deferral set, the Restore Mana carry the capture's).

The capture holds Scrolls of *Destruction* itself: three in the pack, six in the Home census
(slot 26).  DECLARED CONSTRUCTED where a test says so: the pack's or the Home's scrolls changed.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import unittest
from dataclasses import replace
from unittest.mock import patch

from hengbot import angband_finale, finale_prep
from hengbot.model import InventoryItem
from test_finale_supplies_1126_recorded import stopped_board

KIND = angband_finale.DESTRUCTION_SCROLL


def scroll(slot: str, count: int) -> InventoryItem:
    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: a Scroll of *Destruction* stack (a Black Market ware row, or the pack's in with_pack)
    return InventoryItem(slot=slot, name=f"{count}巻の*破壊*の巻物", count=count, tval=KIND[0],
                         sval=KIND[1], aware=True, known=True, fully_known=True, weight=5)


def pack_stack(board):
    return next(item for item in board.inventory if (item.tval, item.sval) == KIND)


def home_stack(policy):
    return next(item for item in policy._home_knowledge_items if (item.tval, item.sval) == KIND)


def with_pack(board, count):
    """The board with the pack's scrolls ``count`` (0: none)."""
    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the pack's Scrolls of *Destruction* set to count
    rest = [item for item in board.inventory if (item.tval, item.sval) != KIND]
    letter = chr(ord(max(item.slot for item in rest)) + 1)
    return replace(board, inventory=[*rest, *([scroll(letter, count)] if count else [])])


def without_home(policy):
    policy._home_knowledge_items = tuple(item for item in policy._home_knowledge_items
                                         if (item.tval, item.sval) != KIND)
    policy._home_knowledge_valid_before = len(policy._home_knowledge_items)


class FinaleDestructionScrollsRecordedTest(unittest.TestCase):
    def setUp(self):
        self.policy, self.board, self.record = stopped_board()
        carry = patch.object(angband_finale, "restore_mana_carry",
                             return_value=self.record["restore_mana_carry"])
        carry.start()
        self.addCleanup(carry.stop)

    def test_the_recorded_board(self):
        self.assertTrue(angband_finale.preparing(self.board))
        self.assertEqual(angband_finale.carried(self.board, KIND), 3)
        self.assertEqual(home_stack(self.policy).count, 6)
        self.assertEqual(angband_finale.owned(self.policy, self.board, KIND), 9)

    def test_the_pack_keeps_its_scrolls_up_to_five(self):
        stack = pack_stack(self.board)
        self.assertEqual(angband_finale.carry_target(self.policy, self.board, stack), 5)
        self.assertEqual(angband_finale.retention(self.policy, self.board, stack), 3)
        seven = with_pack(self.board, 7)
        self.assertEqual(angband_finale.retention(self.policy, seven, pack_stack(seven)), 5)

    def test_the_home_stack_is_taken_up_to_five(self):
        kind, stack, count, addressable = finale_prep._kept_stack(self.policy, self.board)
        self.assertEqual((kind, stack.count, count, addressable), (KIND, 6, 2, True))

    def test_none_at_home_is_no_shortage(self):
        without_home(self.policy)
        self.assertIsNone(finale_prep._kept_stack(self.policy, self.board))
        self.assertNotIn(KIND, angband_finale.carry_counts(self.board, self.policy))

    def test_the_black_market_buys_the_shortfall(self):
        ware = scroll("a", 9)
        self.assertFalse(angband_finale.black_market_wanted(self.policy, self.board, ware))  # 9 owned
        without_home(self.policy)
        one = with_pack(self.board, 1)
        self.assertTrue(angband_finale.black_market_wanted(self.policy, one, ware))
        self.assertEqual(angband_finale.black_market_units(self.policy, one, ware), 4)


if __name__ == "__main__":
    unittest.main()
