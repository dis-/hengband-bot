"""A departure short of one Word of Recall top-up whose target's landing refuses the worn kit goes
to the deepest dungeon the character may enter instead of stopping (n1-c life-249, 2026-12-24
05:17:14 and 05:18:39, town:blocked:departure-unsatisfiable).

Recorded (tests/extract_n1c_249_town_stockout_1224_fixture.py): both town-arrival checkpoints of
n1-c life-249 (Zombie Magic-Eater Lv38, HP 719, 8,339 gold, build bot-d5f1b7f3e), replayed through
the public ``choose_key`` as the soak CLI ran.  Sources (sha256 of policy.pkl / journal.jsonl.gz):

  20261224-051709.220644049-turn6334957  629bf915c695... / f0a4eb374223...
  20261224-051834.540425555-turn6335309  dbe923c1e729... / 2f2f4a2235e2...

Word of Recall 10 of the stock target 11 (the dive's line holds), the Temple and the Alchemist sold
out, recall depths Angband 71F and the Castle (dungeon 12) 64F.  The supply stock-out rung waived the scroll
(fundraising_route ``dives`` holds), but the forced departure's minimum failed on
``depth_abilities`` alone: Angband 71F asks speed+10.  The fallback was the 1F set, refused by the
same rule, and the visit stopped.  The rung now asks the town end's own answer for the target's
abilities first (town_end_dive ``town_end_key``): the Castle 64F, which the kit meets.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import fundraising_route, me_inn_refill, town_end_dive
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from town_work_corpus import replay_window

FIXTURES = Path(__file__).with_name("fixtures")
ANGBAND, CASTLE = 1, 12
BLOCKED = "town:blocked:departure-unsatisfiable"


class N1c249TownStockoutTest(unittest.TestCase):
    def replay(self, name):
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        root = Path(holder.name)
        driver = cli_driver(root)
        policy, journal, steps = load(FIXTURES / name, root, driver=driver)
        boards = []

        def kept(supply):
            def board():
                boards.append(supply())
                return boards[-1]
            return board

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            result = replay_window(name, policy, [(row, kept(supply)) for row, supply in steps], driver)
        self.assertEqual(journal[-1]["reason"], BLOCKED)
        # Every row before the stop is the recorded one; the stop row alone is answered otherwise.
        self.assertEqual(result.matched_rows, len(journal) - 1)
        self.assertEqual(result.first_divergence["row"], len(journal) - 1)
        self.assertIn("<town-end-dive> refused=1@71 dungeon=12", out.getvalue())
        self.assertEqual(policy._target_dungeon_id, CASTLE)
        return policy, boards[-1], result.first_divergence["new"]

    def choose(self, policy, board):
        with contextlib.redirect_stdout(io.StringIO()):
            key = policy.choose_key(board)
        if key:
            policy.confirm_key_posted(key)
        return key

    def test_the_first_stop_departs_for_the_enterable_dungeon(self):
        policy, board, answer = self.replay("n1c-249-town-stockout-first-1224")
        self.assertEqual(answer, ["5", town_end_dive.TOWN_REASON])
        # The record: what was short, and what refused the departure.
        self.assertEqual(policy._count_recall_scrolls(board), 10)
        self.assertIn("recall_departure_ready", policy._departure_block_state(board)["failed"])
        self.assertTrue(fundraising_route.dive_can_leave(policy, board))
        self.assertEqual(set(policy._missing_required_abilities(
            board, board.dungeon_recall_depths[ANGBAND])), {"speed+10"})
        landing = board.dungeon_recall_depths[CASTLE]
        self.assertEqual(landing, 64)
        self.assertFalse(policy._missing_required_abilities(board, landing))
        # The next board commits the departure without the scroll; first the counted rest that
        # refills the absorbed *Destruction* (14 of 15 uses), which stops nothing.
        self.assertEqual(self.choose(policy, board), "R81\r")
        self.assertEqual(policy.last_reason, "depart:destruction-rest")
        self.assertEqual(policy._visit_departure_committed, "top-up-adequate")
        self.assertIsNone(policy._fundraising_mode)
        # DECLARED CONSTRUCTED: the rest is done (no refill owed), the board otherwise as recorded.
        with mock.patch.object(me_inn_refill, "destruction_key", return_value=None):
            key = self.choose(policy, board)
        self.assertEqual(policy.last_reason, "town:repetition-depart:recall")
        self.assertTrue(key.startswith("r"), key)
        self.assertEqual(policy._target_dungeon_id, CASTLE)

    def test_the_resumed_stop_steps_off_the_entrance_and_departs(self):
        policy, board, answer = self.replay("n1c-249-town-stockout-resume-1224")
        self.assertEqual(answer, ["1", "town:entrance-step-off:" + town_end_dive.TOWN_REASON])
        self.assertTrue(self.choose(policy, board))
        self.assertEqual(policy._visit_departure_committed, "top-up-adequate")
        self.assertNotEqual(policy.last_reason, BLOCKED)


if __name__ == "__main__":
    unittest.main()
