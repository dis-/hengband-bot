"""n1-a life-546: a staged equipment plan never wields a sub-hand weapon with both hands empty.

n1-a life-546 (Amberite Rogue Lv50, build bot-9279c5c02) stopped on 2026-12-04 02:23:03 (turn
12363779) on town:blocked:survival:depth_abilities with 1437125 gold.  Its worn kit lacked
resist_conf for the 50F landing; the optimizer's target fixed it (the Home's ドラゴン・ブーツ {r乱}
for the feet, a speed ring) and also moved the war hammer ★アウレ to the sub hand behind the
whip ★『薔薇棘鞭刃』.  The whole batch did not fit the pack, so the planner staged it
(equipment_transaction_planner): the main hand's batch (withdraw the whip, take the hammer off,
wield the whip) did not fit either, and the sub hand's batch kept the hammer's takeoff from the
main hand and its wield into the sub hand.  Row 146 started that two-step plan; row 147 took the
hammer off, row 148 refused the wield (both hands empty: ``wield_slot`` in object/object-info.cpp
chooses the main hand, equipment_mutation ``request_wield`` sub-hand-requires-main-hand), row 149
abandoned the transaction, the visit's equipment work closed (equipment-transaction-failed) with
the feet never changed, and the worn kit's resist_conf gap at 50F stopped the town end (row 167).

The fix: the planner models the hand rule once (``_refused_hand_step``) where plans are composed;
a staged batch the game would refuse is not chosen, and a whole plan with such a step is blocked.

Fixture ``n1a-546-equip-abandon-1204`` (tests/extract_n1a_546_equip_abandon_1204_fixture.py, plus
``character-dump-step91.txt.xz``: the live character dump the row-91 'C' command wrote, put where
the policy reads it after that row so the equipment calibration matches live).  All 168 rows are
replayed through the public ``choose_key`` with the live CLI's rewrites, each step posting the
recorded key; with the fix the replay follows the recording to row 145 and row 146 starts the feet
and ring swap instead.  The revert patches ``_refused_hand_step`` to accept every step.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import equipment_transaction_planner
from hengbot.policy import staged_prompt_chain_matches
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-equip-abandon-1204"
DUMP_STEP = 91
PLAN_STEP = 146
STOP_STEP = 167
HAMMER = "equipped:30b240442967f914:0"


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def replay(*, revert=False):
    """(recorded rows, replayed (key, reason) rows to row 147, the row-146 plan with item names,
    the row-146 worn hands)."""
    rows = []
    with contextlib.ExitStack() as stack:
        raw = stack.enter_context(TemporaryDirectory())
        if revert:
            stack.enter_context(mock.patch.object(
                equipment_transaction_planner, "_refused_hand_step", lambda *args: None))
        scratch = Path(raw)
        driver = cli_driver(scratch)
        policy, _journal, steps = load(FIXTURE, scratch, driver=driver)
        recorded = [row for row, _supply in steps]
        for index, (row, supply) in enumerate(steps):
            board = supply()
            with contextlib.redirect_stdout(io.StringIO()):
                key = driver(policy, board, policy.choose_key(board))
            rows.append((key, policy.last_reason))
            if index == PLAN_STEP:
                catalog = {item.id: item for item in policy._equipment_catalog.items}
                session = policy._equipment_transaction_session
                plan = [(action.kind, action.target_slot, action.item_id,
                         catalog[action.item_id].item.name if action.item_id in catalog else "")
                        for action in (session.plan.actions if session is not None else ())]
                hands = {item.slot: item for item in board.equipment
                         if item.slot in {"main_hand", "sub_hand"}}
            if index == PLAN_STEP + 1:
                return recorded, rows, plan, hands
            post(policy, row["key"])
            if index == DUMP_STEP:
                Path(policy._character_dump_path).write_bytes(
                    lzma.decompress((FIXTURE / "character-dump-step91.txt.xz").read_bytes()))
    raise AssertionError("the fixture ends before the plan step")


class EquipAbandon546Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.recorded, cls.rows, cls.plan, cls.hands = replay()

    def test_the_recording_refuses_the_wield_then_stops(self):
        self.assertEqual(self.recorded[PLAN_STEP + 2]["reason"],
                         "town:entrance-step-off:sub-hand-requires-main-hand")
        self.assertEqual(self.recorded[PLAN_STEP + 3]["reason"],
                         "equipment-transaction:abandon-blocked")
        self.assertEqual(self.recorded[STOP_STEP]["reason"], "town:blocked:survival:depth_abilities")

    def test_the_replay_follows_the_recording_to_the_plan(self):
        for index, (key, _reason) in enumerate(self.rows[:PLAN_STEP]):
            with self.subTest(step=index):
                self.assertEqual(key, self.recorded[index]["key"])

    def test_the_plan_wields_no_sub_hand_weapon_with_both_hands_empty(self):
        self.assertEqual(set(self.hands), {"main_hand"})
        self.assertNotIn(("reposition", "sub_hand"),
                         [(kind, slot) for kind, slot, _id, _name in self.plan])
        self.assertNotIn(("takeoff", "main_hand"),
                         [(kind, slot) for kind, slot, _id, _name in self.plan])

    def test_the_plan_wears_the_resist_confusion_boots(self):
        self.assertTrue(any(kind == "equip" and slot == "feet" and "ドラゴン・ブーツ" in name
                            for kind, slot, _id, name in self.plan), self.plan)

    def test_the_hammer_is_not_taken_off_next(self):
        key, reason = self.rows[PLAN_STEP + 1]
        self.assertNotEqual((key, reason), ("ta", "equipment-transaction:takeoff"))


class EquipAbandon546RevertTest(unittest.TestCase):
    def test_without_the_hand_rule_the_recorded_plan_returns(self):
        _recorded, _rows, plan, _hands = replay(revert=True)
        self.assertEqual([(kind, slot, item_id) for kind, slot, item_id, _name in plan],
                         [("takeoff", "main_hand", HAMMER), ("reposition", "sub_hand", HAMMER)])


if __name__ == "__main__":
    unittest.main()
