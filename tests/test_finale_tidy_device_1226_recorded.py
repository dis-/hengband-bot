"""The Magic-Eater's preparation makes its room by the same tidy step (finale_prep ``tidy``).

Coordinator 2026-12-26 (n1a-550-spell-finale-prep-1225, round 3): "if the same shortage can stop a
DEVICE finale, the same answer applies there through the same code path".  With room for the supplies
the ammunition step's end goes to ``supplies`` as before (also
tests/test_finale_no_ammo_1123_recorded.py); short of it, the stacks nobody uses go to the Home first.

Recorded: tests/fixtures/n1d-008-finale-food-wand-loop-1211, its first town board short of the
supplies' room (a Magic-Eater).  DECLARED CONSTRUCTED: the phase put at the end of its ammunition
step on that board, and the roomy pack (the supplies' stacks alone).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import finale_prep, finale_style, finale_use
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import post

FIXTURE = Path(__file__).with_name("fixtures") / "n1d-008-finale-food-wand-loop-1211"


class DeviceTidyRecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the recorded pack without its ammunition (the ammunition step done)
        holder = TemporaryDirectory(ignore_cleanup_errors=True)
        cls.addClassCleanup(holder.cleanup)
        driver = cli_driver(Path(holder.name))
        cls.policy, _journal, steps = load(FIXTURE, Path(holder.name), driver=driver)
        for row, supply in steps:
            board = supply()
            with contextlib.redirect_stdout(io.StringIO()):
                driver(cls.policy, board, cls.policy.choose_key(board))
            cls.board = replace(
                board, inventory=[item for item in board.inventory if not item.is_ammo])
            if board.in_town and finale_prep.room_short(cls.policy, cls.board) > 0:
                break
            post(cls.policy, row["key"])

    def ended(self, board):
        """The step the ammunition step's end goes to on ``board``."""
        held = finale_prep.phase(self.policy)
        finale_prep._reset(held)
        held.in_town, held.step, held.since = True, finale_prep.AMMO, self.policy._decision_sequence
        finale_prep.observe(self.policy, board, {})
        return held

    def test_a_short_pack_goes_through_the_tidy_step(self):
        self.assertTrue(finale_style.device(self.board))
        self.assertGreater(finale_prep.room_short(self.policy, self.board), 0)
        held = self.ended(self.board)
        self.assertEqual((held.step, held.packed), (finale_prep.TIDY, True))
        for item in finale_prep.releases(self.policy, self.board):
            self.assertIsNone(finale_use.claim(self.policy, self.board, item), item.name)

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the recorded pack cut to what the finale uses
    def test_a_roomy_pack_goes_to_the_supplies_as_before(self):
        used = [item for item in self.board.inventory
                if finale_use.claim(self.policy, self.board, item) is not None]
        roomy = replace(self.board, inventory=used[:10])
        self.assertEqual(finale_prep.room_short(self.policy, roomy), 0)
        held = self.ended(roomy)
        self.assertEqual((held.step, held.packed), (finale_prep.SUPPLIES, False))


if __name__ == "__main__":
    unittest.main()
