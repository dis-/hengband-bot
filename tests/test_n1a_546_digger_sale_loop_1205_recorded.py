"""n1-a life-546 2026-12-05 21:21:53 loop-detected: the full-Home relief chose the carried best
digging tool to sell and the shop's sale admission refused it every time (recorded).

Recorded: tests/fixtures/n1a-546-digger-sale-loop-1205 (the 21:13:20 town arrival in Angwil,
Home 240 of 240; tests/extract_n1a_546_digger_sale_loop_1205_fixture.py).  Rows 0-54 replay as
recorded.  On row 55 the relief (its blocked deposit: the pick itself, for the weight) chose the
carried 穴掘りのドワーフのつるはし (the best of the three tools owned: ★ナイン and ☆翔燕 at Home
dig less) as a clearly useless surplus digger -- ``item_fate._surplus_digger`` read the carried
stack's probe without the stack, so ★ナイン read as the kept tool -- and skipped the standing
digger retention on that ground; the shop step's admission (town_terminal
``gather_store_sale``) asked the retention itself and refused (sale-retains-digging-tool).  The
admission settled the ware (store_settlement ``settle_item``) but the relief never read it and
walked back in: rows 56-578 alternate '1', '9' and ESC at the Weaponsmith until the loop stop.

1. The choice: the surplus-digger answer counts the probed stack itself, so the relief's choice and
   the admission give one answer (retained) and the pick is not chosen.
2. The settlement: DECLARED CONSTRUCTED on the row-55 board, the old build's relief (its sale the
   pick, withdrawn, pack only) and the admission's settlement of the pick; the relief must keep
   it carried and go on, never walk back to the shop.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from dataclasses import replace
from unittest import mock
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import item_fate, store_settlement
from hengbot.home_full_relief import HomeFullRelief, relief_of
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import post

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-digger-sale-loop-1205"
CHOICE_ROW = 55
PICK = ("穴掘りのドワーフのつるはし (1d4) (+10,+3) (+8) {+掘|酸}", 20, 6)
WEAPONSMITH = 2
# The recorded row-55 decision: the walk to the Weaponsmith with the pick.
RECORDED_WALK = ("\x1b`n#.", "shop:travel")


class DiggerSaleLoopRecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = TemporaryDirectory()
        scratch = Path(cls._tmp.name)
        driver = cli_driver(scratch)
        policy, _journal, steps = load(FIXTURE, scratch, driver=driver)
        # DECLARED CONSTRUCTED: the recorded build's identification wait (sensed plain only;
        # melee-home-space-1205 lets ammunition no worn launcher fires settle without one, which
        # changes the relief's first ware at row 3) for the replayed prefix only.
        with mock.patch.object(item_fate, "identification_settles",
                               lambda _policy, _snapshot, item: item_fate.sensed_plain(item)):
            for row, supply in steps[:CHOICE_ROW]:
                board = supply()
                with contextlib.redirect_stdout(io.StringIO()):
                    key = driver(policy, board, policy.choose_key(board))
                assert (key, policy.last_reason) == (row["key"], row["reason"]), (
                    row, key, policy.last_reason)
                post(policy, row["key"])
        cls.policy, cls.driver = policy, staticmethod(driver)
        cls.board = steps[CHOICE_ROW][1]()

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def _pick(self):
        return next(item for item in self.board.inventory
                    if self.policy._item_signature(item) == PICK)

    def _decide(self, policy):
        with contextlib.redirect_stdout(io.StringIO()):
            return self.driver(policy, self.board, policy.choose_key(self.board))

    def test_the_relief_never_chooses_the_ware_the_admission_refuses(self):
        import copy
        policy = copy.deepcopy(self.policy)
        board, pick = self.board, self._pick()
        # The admission's predicate on the carried pick, and on the choice's probe of it.
        self.assertTrue(policy._sale_retains_digging_tool(board, pick))
        probe = replace(board, inventory=tuple(item for item in board.inventory
                                               if item is not pick))
        self.assertIsNone(item_fate.clearly_useless(
            policy, probe, replace(pick, slot=item_fate.HOME_STOCK_SLOT), carried=True))
        self.assertIsNone(policy._home_full_sale_candidate(probe, pick))
        key = self._decide(policy)
        self.assertNotEqual((key, policy.last_reason), RECORDED_WALK)
        relief = relief_of(policy)
        self.assertFalse(relief is not None and relief.sale is not None
                         and relief.sale[0] == PICK, relief)

    def test_a_ware_the_admission_settled_stays_carried(self):
        import copy
        policy = copy.deepcopy(self.policy)
        pick = self._pick()
        # DECLARED CONSTRUCTED: the old build's relief on row 55 (recorded state of build
        # bot-a853b568c) and the row-56 admission's refusal of the pick.
        policy._home_full_relief = HomeFullRelief(
            deposits=((PICK, 1, 1),), remaining=1, town=0, sale=(PICK, WEAPONSMITH, 0),
            withdrawn=True, mode="sale", pack_only=True, taken=(PICK, 1), rank_released=PICK)
        store_settlement.settle_item(policy, store_settlement.SELL,
                                     policy._sale_item_identity(pick), "sale-item-refused")
        key = self._decide(policy)
        self.assertNotEqual((key, policy.last_reason), RECORDED_WALK)
        self.assertEqual(policy.last_reason, "home:full-skip:sale-refused-item-protected")
        relief = relief_of(policy)
        self.assertTrue(relief is None or relief.sale is None or relief.sale[0] != PICK, relief)
        self.assertIn(PICK, {policy._item_signature(item) for item in self.board.inventory})


if __name__ == "__main__":
    unittest.main()
