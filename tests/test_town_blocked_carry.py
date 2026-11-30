"""town_blocked_carry: a town:blocked:* reason carries only the halt, or the step off an entrance.

n1-c life-227 (town:blocked:repetition on a step, 2026-11-30 07:33) and n1-a life-546
(town:blocked:equipment-home-unavailable on '5', 2026-11-30 11:31) repeated a blocked reason's key
until loop-detected.  The seam at the ``choose_key`` exit (scripts/designed_stop_lint.py checks it is
there) keeps the step off an entrance under the step-off's name and halts every other step, wait or
rest of a blocked reason (no key: cli stops at once)."""
import tests  # noqa: F401

import unittest
from types import SimpleNamespace

from hengbot import town_blocked_carry as carry
from hengbot.policy_constants import LEAVE_STORE_KEY, WAIT_KEY

BLOCKED = "town:blocked:equipment-home-unavailable"
FINAL = "town:blocked:pack-full-no-room"


def board(*, entrance=False, in_store=False):
    cell = SimpleNamespace(has_entrance=entrance, store_number=7 if entrance else -1,
                           building_special=-1)
    return SimpleNamespace(store=object() if in_store else None,
                           player=SimpleNamespace(position=(36, 90)),
                           grid_at=lambda _position: cell)


def carried(reason, key, snapshot):
    policy = SimpleNamespace(last_reason=reason)
    return carry.carry(policy, snapshot, key), policy.last_reason


class TownBlockedCarryTest(unittest.TestCase):
    def test_a_blocked_wait_or_rest_is_the_halt(self):
        for key in (WAIT_KEY, "R300\r", "R&\r"):
            with self.subTest(key=key):
                self.assertEqual(carried(BLOCKED, key, board()), (None, BLOCKED))
                self.assertTrue(carry.halted(BLOCKED, None))

    def test_a_blocked_step_off_an_entrance_keeps_going_under_the_step_off(self):
        self.assertEqual(carried(BLOCKED, "7", board(entrance=True)),
                         ("7", "town:entrance-step-off:" + BLOCKED))

    def test_a_blocked_step_elsewhere_is_the_halt(self):
        self.assertEqual(carried(BLOCKED, "8", board()), (None, BLOCKED))

    def test_final_stops_other_reasons_and_store_keys_pass(self):
        for reason, key, snapshot in (
                (FINAL, WAIT_KEY, board()),
                ("town:blocked:stage-deadline:home", WAIT_KEY, board()),
                ("shop:travel", "8", board()),
                (BLOCKED, LEAVE_STORE_KEY, board(in_store=True)),
                (BLOCKED, None, board())):
            with self.subTest(reason=reason, key=key):
                self.assertEqual(carried(reason, key, snapshot), (key, reason))

    def test_violation_names_only_blocked_steps_and_waits(self):
        self.assertTrue(carry.violates(BLOCKED, WAIT_KEY))
        self.assertTrue(carry.violates(BLOCKED, "3"))
        self.assertFalse(carry.violates(FINAL, WAIT_KEY))
        self.assertFalse(carry.violates("town:wait-recall", WAIT_KEY))
        self.assertFalse(carry.violates(BLOCKED, LEAVE_STORE_KEY))


if __name__ == "__main__":
    unittest.main()
