"""n1-a life-546: the swap's takeoff fits the room its plan was admitted with.

n1-a life-546 (Rogue Lv50) stopped on 2026-12-02 10:45:07 on town:blocked:stage-deadline:equipment
after 18 decisions labelled equipment-mutation:busy (turns 11111304-11111369, 19 of 23 slots).
Replayed from the visit's arrival (all 92 journal rows match on main 06975e862), every one of the
18 was the same refusal: the boot swap (take off the worn boots, wear a carried pair, deposit
the old ones) was admitted by the planner with its peak at 20 of 23 (the recovery room of equipment_capacity ``survival_room``), and
``EquipmentMutationExecutor.request_takeoff`` refused the boots' takeoff with ``town-pack-budget``
(its own exception was the one-slot reserve swap only, and this plan was no reserve swap).  The
unstarted session was then dropped by ``release_unaffordable_session`` (the same narrower
exception) and the identical plan made again on the next decision; policy_equipment labelled the
refusal ``equipment-mutation:busy``.  Not an item reservation, not a Home owner: the budget.

The fix (2026-12-02 pack-room-one-answer): the plan records the room it was admitted with
(town_pack_budget ``transaction_room`` -> ``EquipmentTransactionPlan.reserve_use``); the takeoff,
the wear, the Home withdrawal and the release read it (``transaction_step_fits``,
``transaction_reserve_use``).  A takeoff the executor still refuses is named
(equipment-transaction:takeoff-refused:<reason>) and blocks the session, so its abandonment answers
it instead of the same plan being made again.

Fixture ``n1a-546-feet-swap-1202`` (tests/extract_n1a_546_feet_swap_1202_fixture.py): the
visit's town-arrival checkpoint and its first 76 journal rows, replayed through the public
``choose_key`` with the live CLI's rewrites, each step posting the recorded key.

DECLARED CONSTRUCTED (the refusal's name): on the recorded step-72 board the session's plan with
its recorded room set to 0 (a plan admitted on another board), so the executor refuses the takeoff.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import town_pack_budget
from hengbot.policy import staged_prompt_chain_matches
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-feet-swap-1202"
# The first recorded equipment-mutation:busy (the entrance step-off) and the board before it.
BUSY_STEP = 72
BUSY = "equipment-mutation:busy"


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def quiet(call):
    with contextlib.redirect_stdout(io.StringIO()):
        return call()


class FeetSwap546Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = []
        # The recording's build had no reserve for a departure supply below its count
        # (town_pack_budget ``supply_floor_reserve_use``, 2026-12-03, n1-a life-546 17:14): with it
        # a short supply's ten units are bought first (pa10, recorded pd1) and the replay leaves the
        # recording before the swap this test reads.  It is held off so the recorded boards are reached.
        hold = mock.patch.object(town_pack_budget, "supply_floor_reserve_use", lambda *_: 0)
        hold.start()
        cls.addClassCleanup(hold.stop)
        with TemporaryDirectory() as scratch:
            driver = cli_driver(Path(scratch))
            policy, _journal, steps = load(FIXTURE, Path(scratch), driver=driver)
            cls.recorded = [recorded for recorded, _supply in steps]
            for index, (recorded, supply) in enumerate(steps[:BUSY_STEP + 1]):
                board = supply()
                if index == BUSY_STEP:
                    cls.before = copy.deepcopy(policy)
                    cls.board = board
                key = quiet(lambda: driver(policy, board, policy.choose_key(board)))
                cls.rows.append((index, key, policy.last_reason))
                if index == BUSY_STEP:
                    cls.session = policy._equipment_transaction_session
                    cls.drivers = [driver]
                    break
                post(policy, recorded["key"])

    def test_the_recording_is_the_stop(self):
        self.assertEqual(self.recorded[BUSY_STEP]["reason"], "town:entrance-step-off:" + BUSY)
        self.assertTrue(all(row["reason"] == BUSY for row in self.recorded[BUSY_STEP + 1:]))
        self.assertEqual(len(self.board.inventory), 19)

    def test_the_replay_follows_the_recording_to_the_swap(self):
        for index, key, reason in self.rows[:BUSY_STEP]:
            with self.subTest(step=index):
                self.assertEqual((key, reason), (self.recorded[index]["key"],
                                                 self.recorded[index]["reason"]))

    def test_the_admitted_takeoff_is_composed(self):
        _index, key, reason = self.rows[BUSY_STEP]
        self.assertEqual(reason, "equipment-transaction:takeoff")
        self.assertTrue(key.startswith("t"), key)
        plan = self.session.plan
        self.assertEqual([action.kind for action in plan.actions], ["takeoff", "equip", "deposit"])
        self.assertEqual(plan.actions[0].target_slot, "feet")
        # The plan's peak is one above the reserve line: the room it recorded is one slot.
        self.assertEqual(plan.peak_pack_items, town_pack_budget.TRANSACTION_PACK_CAPACITY + 1)
        self.assertEqual(plan.reserve_use, 1)
        self.assertFalse(plan.reserve_swap)

    def test_a_refused_takeoff_is_named_and_closes_the_session(self):
        policy = copy.deepcopy(self.before)
        board = self.board
        import hengbot.policy_equipment as policy_equipment
        from unittest import mock
        # The swap planned on the step before (the session in the policy before step 72).
        held = policy._equipment_transaction_session
        self.assertIsNotNone(held)
        self.assertEqual(held.plan.reserve_use, 1)
        # DECLARED CONSTRUCTED: a plan admitted on another board (no room recorded), and the
        # release that would drop it first switched off, so the executor itself refuses.
        held.plan = replace(held.plan, reserve_use=0)
        with mock.patch.object(policy_equipment, "release_unaffordable_session",
                               lambda *_args: None):
            quiet(lambda: self.drivers[0](policy, board, policy.choose_key(board)))
            # On the entrance cell the step-off carries the refusal's name (no busy).
            self.assertTrue(policy.last_reason.endswith(
                "equipment-transaction:takeoff-refused:town-pack-budget"), policy.last_reason)
            session = policy._equipment_transaction_session
            self.assertIsNotNone(session)
            self.assertFalse(session.executable)
            self.assertIn("takeoff-refused:town-pack-budget", session.blockers)


if __name__ == "__main__":
    unittest.main()
