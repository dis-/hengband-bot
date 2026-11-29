"""A provision the composer refuses is a gap, and with no 1F mining left the town end departs without
it (n1-a life-546, owner 2026-11-30 「採掘をもう1回許す」, MAINTAINABILITY.md 2-3).

Recorded: the n1-a life-546 town arrival of tests/test_n1a_546_identify_staff_1130_recorded.py
(fixture ``n1a-546-identify-staff-1130``, 131 rows), replayed through the public ``choose_key`` as
the soak CLI ran, under that module's ``reverted`` rule (no Identify staff fills the pack's
reserve: the composer refuses every staff, as on the record), and with the record's digger answers\n(`record_digger`, DECLARED HELD: the open mining set's shovel stays at Home, as on the record).  No staff was carried (0 of
IDENTIFY_CHARGE_FLOOR 5), Home held staves of 21, 10, 7 and 4 charges, the Magic shop sold two,
no digger was carried, and row 130 stopped town:blocked:survival:identify_staff_ready.

* Row 86 (the town end after the Black Market): Home's staves are refused by the composer's own
  pack answer (town_pack_budget ``home_take_fits``) and the shelf's by ``purchase_fits``, so the
  shortage is a gap (policy_supply ``_home_take_composable``, ``_shelf_row_composable``) and the
  Identify staff stockout's mining path answers (town:identify-staff-stockout-mining).  The
  record stepped off for the end (it counted Home's refused staves as a supplier).
* Row 130 (the stop): the visit as recorded (DECLARED HELD: ``_identify_staff_procurement_impossible``
  answers False for rows 0-129, so the stockout set of row 86 does not open and the replay keeps
  the record's visit).  The town end's rescues answer nothing and no 1F mining can be started
  for it, so it departs without the Identify staff (verdict ``waive``, cause
  town-end-mining-spent) and the next visit asks again.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import departure_leaf_classes
from hengbot.latch_onset_capture import checkpoint_bytes, restore_checkpoint_bytes
from hengbot.policy import HengbotPolicy
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from test_n1a_546_identify_staff_1130_recorded import (FIXTURE, STOP_REASON, STOP_ROW, decide,
                                                       held_visit, post, record_digger,
                                                       reverted)

END_ROW = 86
RECORDED_END = ("2", "town:entrance-step-off:town:end-step-off")
STOCKOUT_MINING = "town:entrance-step-off:town:identify-staff-stockout-mining"
WAIVED = "<town-end-waived> identify_staff_ready cause=town-end-mining-spent"


class SpentMining546RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = TemporaryDirectory()
        cls.root = Path(cls.scratch.name)
        cls.boards, cls.checkpoints = {}, {}
        with reverted(), held_visit(), record_digger():
            driver = cli_driver(cls.root)
            policy, cls.journal, steps = load(FIXTURE, cls.root, driver=driver)
            for row, (recorded, supply) in enumerate(steps):
                board = supply()
                cls.boards[row] = board
                if row in (END_ROW, STOP_ROW):
                    cls.checkpoints[row] = (checkpoint_bytes(policy), driver.visit_before)
                if row == STOP_ROW:
                    break
                _chosen, _reason, key = decide(policy, board, driver)
                post(policy, recorded["key"] if key is None else key)

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def restored(self, row):
        checkpoint, visit_before = self.checkpoints[row]
        driver = cli_driver(self.root)
        driver.visit_before = visit_before
        return restore_checkpoint_bytes(HengbotPolicy, checkpoint), driver

    def test_the_record(self):
        self.assertEqual((self.journal[END_ROW]["key"], self.journal[END_ROW]["reason"]),
                         RECORDED_END)
        self.assertEqual(self.journal[STOP_ROW]["reason"], STOP_REASON)

    def test_the_refused_staves_are_a_gap_the_mining_path_answers(self):
        policy, driver = self.restored(END_ROW)
        board = self.boards[END_ROW]
        with reverted(), record_digger():
            self.assertTrue(policy._identify_staff_purchase_gap(board))
            _chosen, reason, _key = decide(policy, board, driver)
        self.assertEqual(reason, STOCKOUT_MINING)

    def test_the_stop_board_departs_without_the_staff(self):
        policy, driver = self.restored(STOP_ROW)
        board = self.boards[STOP_ROW]
        out = io.StringIO()
        with reverted(), held_visit(), record_digger(), contextlib.redirect_stdout(out):
            chosen = policy.choose_key(board)
            reason = policy.last_reason
        self.assertNotEqual(reason, STOP_REASON)
        self.assertFalse(reason.startswith("town:blocked:"), reason)
        self.assertTrue(chosen, reason)
        self.assertIn(WAIVED, out.getvalue())
        self.assertEqual(policy._departure_block["town_end_waived"], ["identify_staff_ready"])
        self.assertIn("identify_staff_ready", departure_leaf_classes.waived_for_visit(policy))
        # The forced departure's minimum holds it for this visit only.
        with reverted():
            self.assertTrue(policy._visit_departure_minimum(board)[0]["holds"])
        policy._town_visit_epoch = (policy._town_visit_epoch or 0) + 1
        self.assertEqual(departure_leaf_classes.waived_for_visit(policy), frozenset())


if __name__ == "__main__":
    unittest.main()
