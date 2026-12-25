"""Two worn weapons give way to one Home weapon with the pack at its reserve, like any one-for-one
swap (n1-b life-472, 2026-12-25 09:50:28-09:50:42, build bot-9fbec5a0e).

Recorded (tests/extract_n1b_472_dual_swap_1225_fixture.py): the town-arrival checkpoint of the
visit, replayed through the public ``choose_key`` as the soak CLI ran.  The target is the Home's
great axe alone.  At 19 of 23 slots the visit changed the body armour, the cloak and the ring one
at a time (take off, shelve, take, wear), and then left with the rapier and the katana in the
hands (pack-space-required:1).  The to-hit of those hands under the new cloak and ring was -18 and
-42: 5% a blow, 175 hits in 3370 blows until stall:melee at 09:59.

Without the fix the last row answers the recorded step to the shops.  Not replayed: the boards
after it (the recording did not go back to the Home).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-472-dual-swap-1225"
HANDS_ROW = 39


class N1b472DualSwapTest(unittest.TestCase):
    def test_the_hands_change_after_the_other_slots(self):
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        root = Path(holder.name)
        policy, _journal, steps = load(FIXTURE, root, driver=cli_driver(root))
        with contextlib.redirect_stdout(io.StringIO()):
            for index, (row, supply) in enumerate(steps[:HANDS_ROW + 1]):
                board = supply()
                key = policy.choose_key(board)
                if key:
                    policy.confirm_key_posted(key)
                if index < HANDS_ROW - 1:
                    self.assertEqual((key, policy.last_reason), (row["key"], row["reason"]), index)
        self.assertEqual(len(board.inventory), 19)
        self.assertEqual(policy.last_reason, "equipment-transaction:approach-home")
        plan = policy._equipment_transaction_session.plan
        self.assertEqual(
            [(action.kind, action.target_slot) for action in plan.actions],
            [("takeoff", "sub_hand"), ("deposit", None), ("takeoff", "main_hand"),
             ("deposit", None), ("withdraw", None), ("equip", "main_hand")])
        self.assertEqual((plan.blockers, plan.reserve_swap, plan.reserve_use), ((), True, 1))


if __name__ == "__main__":
    unittest.main()
