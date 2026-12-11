"""A full Home plans the withdraw-first exchange that leaves its entry count unchanged (n1-a life-546,
2026-12-11).

The staff-acquire checkpoint (tests/test_n1a_546_staff_acquire_1211_recorded.py): the Home held 240
of 240 entries and the pack 23 of 23 slots.  Before the fix the visit's first plan put the carried
pieces into that Home first (the first deposit was refused and the visit's failed-deposit record
closed every later plan), and a full Home's deposit never freed a pack slot in the planner's count,
even into the entry the plan's own withdrawal had just freed.

DECLARED CONSTRUCTED: the synthetic pieces below mirror the checkpoint's band-91 target (an empty
sub hand filled from the Home, the worn amulet exchanged for the Home's telepathy amulet, seven
carried pieces outside the target).

Pins: (a) with two free slots under the recovery capacity the full Home's plan wears both pieces,
never holds more Home entries than it began with (``needs_new_home_row``) and shelves a carried
piece only into an entry a withdrawal opened; (b) with one free slot the plan is refused for the
pack (``pack-space-required``), not planned into a refusal; (c) a deposit before any withdrawal is a
net-new entry; (d) a Home with room keeps the recorded order (carried deposits first); (e) a
withdrawal of one piece of a Home stack opens no entry, so the displaced piece is not shelved.
"""
import tests  # noqa: F401  -- live runtime-file isolation, also for bare module runs

import unittest

from hengbot.equipment_optimizer import Loadout, OwnedEquipment
from hengbot.equipment_transaction_planner import (
    PHASE_HOME_PREPARE,
    EquipmentTransaction,
    needs_new_home_row,
    plan_equipment_transactions,
)
from hengbot.model import InventoryItem

RECOVERY_CAPACITY = 22  # town_pack_budget.transaction_capacity(True)


def gear(item_id, origin, *, tval=23, count=1):
    item = InventoryItem(
        slot=item_id, name=item_id, count=count, tval=tval, sval=1,
        aware=True, known=True, fully_known=True, is_equipment=True,
    )
    return OwnedEquipment(item_id, item, origin)


def checkpoint(pack_items, *, telepathy_stack=1):
    hammer = gear("hammer", "equipped")
    amulet = gear("amulet", "equipped", tval=40)
    nunchaku = gear("nunchaku", "home")
    telepathy = gear("telepathy", "home", tval=40, count=telepathy_stack)
    carried = tuple(gear(f"carried-{index}", "pack", tval=36) for index in range(7))
    current = Loadout((("main_hand", hammer), ("neck", amulet)), "one_handed")
    target = Loadout((("main_hand", hammer), ("neck", telepathy), ("sub_hand", nunchaku)),
                     "dual_wield")
    return plan_equipment_transactions(
        (hammer, amulet, nunchaku, telepathy, *carried), current, target,
        current_pack_items=pack_items, home_scan_complete=True,
        home_deposit_available=False, pack_capacity=RECOVERY_CAPACITY)


def kinds(plan):
    return [(action.kind, action.item_id) for action in plan.actions]


class FullHomeExchange(unittest.TestCase):
    def test_two_free_slots_wear_the_target_without_a_new_home_entry(self):
        plan = checkpoint(21)
        self.assertTrue(plan.executable, plan.blockers)
        steps = kinds(plan)
        self.assertIn(("equip", "telepathy"), steps)
        self.assertIn(("equip", "nunchaku"), steps)
        self.assertFalse(needs_new_home_row(plan.actions), steps)
        # The worn amulet goes into the entry the telepathy amulet's withdrawal freed, after it.
        self.assertLess(steps.index(("withdraw", "telepathy")), steps.index(("deposit", "amulet")))
        # No carried piece goes into the Home before a withdrawal freed its entry.
        first_home = next(step for step in steps if step[0] in {"withdraw", "deposit"})
        self.assertEqual(first_home[0], "withdraw", steps)
        self.assertLessEqual(plan.peak_pack_items, 23)

    def test_a_piece_of_a_home_stack_opens_no_entry(self):
        """(e) The Home's five テレパシーのアミュレット share one entry: taking one leaves it, so the
        worn amulet is not shelved (it stays carried) and the plan needs no new entry."""
        plan = checkpoint(20, telepathy_stack=5)
        self.assertTrue(plan.executable, plan.blockers)
        steps = kinds(plan)
        self.assertIn(("equip", "telepathy"), steps)
        self.assertNotIn(("deposit", "amulet"), steps)
        withdraw = next(action for action in plan.actions if action.item_id == "telepathy")
        self.assertFalse(withdraw.opens_home_row)
        self.assertFalse(needs_new_home_row(plan.actions), steps)
        self.assertTrue(needs_new_home_row((withdraw, EquipmentTransaction(
            PHASE_HOME_PREPARE, "deposit", "amulet"))))

    def test_one_free_slot_is_refused_for_the_pack(self):
        plan = checkpoint(22)
        self.assertFalse(plan.executable)
        self.assertTrue(any(blocker.startswith("pack-space-required:") for blocker in plan.blockers),
                        plan.blockers)
        self.assertFalse(any(action.kind == "deposit" and action.phase == PHASE_HOME_PREPARE
                             for action in plan.actions[:1]), kinds(plan))

    def test_a_deposit_before_any_withdrawal_needs_a_new_entry(self):
        deposit = EquipmentTransaction(PHASE_HOME_PREPARE, "deposit", "spare")
        withdraw = EquipmentTransaction(PHASE_HOME_PREPARE, "withdraw", "best")
        self.assertTrue(needs_new_home_row((deposit, withdraw)))
        self.assertFalse(needs_new_home_row((withdraw, deposit)))
        self.assertTrue(needs_new_home_row((withdraw, deposit, deposit)))

    def test_a_home_with_room_keeps_the_carried_deposits_first(self):
        old = gear("old", "equipped")
        spare = gear("spare", "pack")
        best = gear("best", "home")
        plan = plan_equipment_transactions(
            (old, spare, best), Loadout((("main_hand", old),), "one_handed"),
            Loadout((("main_hand", best),), "one_handed"),
            current_pack_items=5, home_scan_complete=True)
        self.assertEqual(kinds(plan)[:2], [("deposit", "spare"), ("withdraw", "best")])


if __name__ == "__main__":
    unittest.main()
