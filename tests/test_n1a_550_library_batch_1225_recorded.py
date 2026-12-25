"""One Library trip takes a batch, not the whole backlog (coordinator 2026-12-25 D2, n1-a life-550).

Recorded board: home_hoard_1225_board.  The Morivant Library (1,300 gold a piece) is the one
*Identify* always on offer; its trip bound every owing Home piece at once (more than the pack
holds), so ``prepare-home`` found no room and the trip ended for that set.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import shutil
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import best_case_gear, town_pack_budget
from hengbot.equipment_optimizer import equipment_move_identity
from hengbot.policy_constants import MORIVANT_FULL_IDENTIFY_COST, TOWN_TELEPORT_COST
from home_hoard_1225_board import ANSWER, recorded_home


class N1a550LibraryBatch1225Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.holder = TemporaryDirectory()
        cls.policy, cls.board = recorded_home(Path(cls.holder.name))
        cls.policy._best_case_gear_path = Path(cls.holder.name) / best_case_gear.FILE
        shutil.copyfile(ANSWER, cls.policy._best_case_gear_path)
        best_case_gear.refresh_sold_unread(cls.policy, cls.board)

    @classmethod
    def tearDownClass(cls):
        cls.holder.cleanup()

    def batch(self, gold=None):
        """The batch on the recorded board (32,538 gold), or with another purse."""
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: an extra case, only the gold differs
        board = self.board if gold is None else replace(
            self.board, player=replace(self.board.player, gold=gold))
        return self.policy._morivant_home_batch(board, [])

    def test_the_pack_bounds_the_batch(self):
        self.assertGreater(len(self.policy._home_full_identify_targets()), 40)
        room = (town_pack_budget.free_slots(self.board)
                - town_pack_budget.MIN_TERMINAL_FREE_PACK_SLOTS)
        batch = self.batch()
        self.assertEqual(len(batch), min(max(room, 2), len(self.policy._home_full_identify_targets())))
        verdicts = best_case_gear._read_answer(self.policy._best_case_gear_path)["verdicts"]
        self.assertEqual({verdicts.get(equipment_move_identity(item)) for item in batch},
                         {best_case_gear.IDENTIFY})

    def test_the_spare_gold_bounds_the_batch(self):
        reserve = self.policy._required_departure_supply_reserve(self.board)
        self.assertIsNotNone(reserve)
        gold = reserve + 2 * TOWN_TELEPORT_COST + 2 * MORIVANT_FULL_IDENTIFY_COST
        self.assertEqual(len(self.batch(gold)), 2)
        self.assertEqual(self.batch(gold - 2 * MORIVANT_FULL_IDENTIFY_COST), [])

    def test_a_trip_that_read_nothing_gives_way(self):
        first = self.batch()
        tried = {tuple(sorted(self.policy._item_signature(item) for item in first))}
        before, self.policy._morivant_full_identify_attempted = (
            self.policy._morivant_full_identify_attempted, tried)
        try:
            self.assertNotEqual(self.batch()[0], first[0])
        finally:
            self.policy._morivant_full_identify_attempted = before


if __name__ == "__main__":
    unittest.main()
