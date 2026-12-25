"""The Home full of pieces neither *identified* nor sold (n1-a life-550, 2026-12-25).

Owner 2026-12-25 「特に自宅に*鑑定*が済んでいないアイテムが大量にある点、売却するべき弱いアイテムを
大量に保管している点は要確認」.  Recorded board: home_hoard_1225_board (the whole Home list of the
05:05 visit).  240 of 240 stacks, 95 known pieces owing their *Identify*, no *Identify* owned: every
one read fate ``identify`` and was held from every sale.

Pins, on that ONE board and with the background worker's own answer to its own job
(``best-case-gear.json``):
1. the pieces whose best case no chosen set wears are sold: fate, the hold every disposal reads,
   the full-Home sale and the *Identify* lists agree; the artifacts still wait for theirs;
2. a piece of the last sets gone, the answer no longer stands and the pieces wait as before;
3. plain torches beside the permanent light, the {Q34} pieces of the finished quest and the
   defective artifact are not Home stock (coordinator D3);
4. one Library trip takes what the pack holds and the spare gold pays, not the whole backlog (D2).

DECLARED: the worker composes in the dungeon; here its job was composed on this town board.  Not
verified here: the sales themselves (no recorded answers to those keys).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import best_case_gear, item_fate, loadout_worker
from hengbot.equipment_optimizer import equipment_move_identity
from home_hoard_1225_board import ANSWER, effects_run_out, recorded_home

SHELF = "home"


class N1a550HomeHoard1225Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.holder = TemporaryDirectory()
        cls.policy, cls.board = recorded_home(Path(cls.holder.name))
        cls.path = Path(cls.holder.name) / best_case_gear.FILE
        cls.policy._best_case_gear_path = cls.path
        cls.owing = [item for item in cls.policy._home_knowledge_items
                     if best_case_gear.owes_identify(item)]

    @classmethod
    def tearDownClass(cls):
        cls.holder.cleanup()

    def setUp(self):
        self.path.unlink(missing_ok=True)
        best_case_gear.refresh_sold_unread(self.policy, self.board)

    def answer(self):
        shutil.copyfile(ANSWER, self.path)
        best_case_gear.refresh_sold_unread(self.policy, self.board)
        return best_case_gear._read_answer(self.path)

    def fate(self, item):
        return item_fate.fate(self.policy, self.board, item, SHELF)

    def test_recorded_shape_waits_without_an_answer(self):
        self.assertEqual(len(self.policy._home_knowledge_items), 240)
        self.assertGreaterEqual(len(self.owing), 90)
        self.assertEqual({self.fate(item) for item in self.owing}, {item_fate.IDENTIFY})
        self.assertTrue(all(item.ego_id for item in self.owing if item.is_ego and not item.is_artifact))
        self.assertEqual(len(self.policy._home_full_identify_targets()), len(self.owing))

    def test_worker_is_asked_with_the_finale_of_the_character(self):
        job = next(job for job in loadout_worker.compose_jobs(
                       self.policy, effects_run_out(self.policy, self.board))
                   if job["mode"] == best_case_gear.MODE)
        self.assertEqual(job["finale_orders"], (True,))   # the spell finale: finale_rank
        self.answer()
        self.assertNotIn(best_case_gear.MODE, [
            job["mode"] for job in loadout_worker.compose_jobs(
                       self.policy, effects_run_out(self.policy, self.board))])

    def test_pieces_no_set_would_wear_are_sold(self):
        verdicts = self.answer()["verdicts"]
        sold = [item for item in self.owing
                if verdicts.get(equipment_move_identity(item)) == best_case_gear.SELL]
        self.assertGreaterEqual(len(sold), 50)
        self.assertFalse([item.name for item in sold if item.is_artifact])
        unsold = []
        for item in sold:
            self.assertEqual(self.fate(item), item_fate.SELL, item.name)
            self.assertFalse(item_fate.awaits_identification(self.policy, self.board, item))
            if self.policy._home_full_sale_candidate(self.board, item) is None:
                unsold.append(item)
        # The best digger stays reserved for a mining set (spare_gear).
        self.assertLessEqual(len(unsold), 1)
        self.assertTrue(all(item.is_digging_tool for item in unsold))
        waiting = [item for item in self.owing if item not in sold]
        self.assertEqual({self.fate(item) for item in waiting}, {item_fate.IDENTIFY})
        self.assertEqual(len(self.policy._home_full_identify_targets()), len(waiting))
        artifacts = [item for item in self.owing if item.is_artifact]
        self.assertGreaterEqual(len(artifacts), 10)
        self.assertTrue(all(item in waiting for item in artifacts))

    def test_answer_falls_with_a_piece_it_stands_on(self):
        answer = self.answer()
        self.assertTrue(self.policy._equipment_catalog.sold_unread)
        best_case_gear.write_answer(self.path, {**answer, "basis": [*answer["basis"], "gone"]})
        best_case_gear.refresh_sold_unread(self.policy, self.board)
        self.assertEqual({self.fate(item) for item in self.owing}, {item_fate.IDENTIFY})


if __name__ == "__main__":
    unittest.main()
