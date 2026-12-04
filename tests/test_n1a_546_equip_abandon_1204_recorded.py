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

The second part (coordinator 2026-12-04, ``FailedItemSalvage546Test``) reaches the recorded
abandonment with that rule reverted: the boots swap, which does not move the failed hammer, is
planned again (policy_equipment ``_failed_item_depth_salvage``; reverted, no session), and the
town end with the pack 0-3 slots shorter names no stop.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import equipment_transaction_planner, town_terminal
from hengbot.model import STORE_ALCHEMIST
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


ABANDON_STEP = 149
SHORT_SLOTS = (0, 1, 2, 3)


def abandoned(*, salvage=True, step=None):
    """(policy, board) of row 152, three rows after the recorded abandonment, replayed with the
    planner's hand rule reverted (so the recorded two-step plan and its abandonment happen),
    each step posting the recorded key.  ``salvage=False`` also reverts the failed-item salvage
    (policy_equipment ``_failed_item_depth_salvage``)."""
    from hengbot import policy_equipment
    stack = contextlib.ExitStack()
    raw = stack.enter_context(TemporaryDirectory())
    stack.enter_context(mock.patch.object(
        equipment_transaction_planner, "_refused_hand_step", lambda *args: None))
    if not salvage:
        owner = next(cls for cls in vars(policy_equipment).values()
                     if isinstance(cls, type) and "_failed_item_depth_salvage" in vars(cls))
        stack.enter_context(mock.patch.object(
            owner, "_failed_item_depth_salvage", lambda *args, **kwargs: None))
    scratch = Path(raw)
    driver = cli_driver(scratch)
    policy, _journal, steps = load(FIXTURE, scratch, driver=driver)
    for index, (row, supply) in enumerate(steps):
        board = supply()
        if index == (ABANDON_STEP + 3 if step is None else step):
            return stack, policy, board
        with contextlib.redirect_stdout(io.StringIO()):
            driver(policy, board, policy.choose_key(board))
        post(policy, row["key"])
        if index == DUMP_STEP:
            Path(policy._character_dump_path).write_bytes(
                lzma.decompress((FIXTURE / "character-dump-step91.txt.xz").read_bytes()))
    raise AssertionError("the fixture ends before the abandonment")


def with_short_pack(board, short):
    """DECLARED CONSTRUCTED: ``board`` with ``short`` more carried stacks (copies of its last)."""
    from dataclasses import replace
    extra = [replace(board.inventory[-1], slot=chr(ord("a") + len(board.inventory) + n),
                     name=f"constructed stack {n}") for n in range(short)]
    return replace(board, inventory=list(board.inventory) + extra)


class FailedItemSalvage546Test(unittest.TestCase):
    """After the recorded abandonment (DECLARED CONSTRUCTED: reached with the planner's hand
    rule reverted, the boards from row 150 on are the recording's), the target's boots swap,
    which does not move the failed war hammer and gives the 50F landing's resist_conf, is planned
    again; without the salvage the failed target leaves no plan."""

    @classmethod
    def setUpClass(cls):
        stack, cls.policy, cls.board = abandoned()
        with stack:
            cls.failed = set(cls.policy._equipment_transaction_failed_items)
            catalog = {item.id: item for item in cls.policy._equipment_catalog.items}
            session = cls.policy._equipment_transaction_session
            cls.plan = [(action.kind, action.target_slot,
                         catalog[action.item_id].item.name if action.item_id in catalog else "")
                        for action in (session.plan.actions if session is not None else ())]
            # Property (coordinator 2026-12-04): supplies complete, no affordable purchase
            # left, the failed transaction recorded, the pack 0-3 slots shorter: never a stop.
            cls.ends = []
            for short in SHORT_SLOTS:
                policy = copy.deepcopy(cls.policy)
                board = with_short_pack(cls.board, short)
                with contextlib.redirect_stdout(io.StringIO()):
                    key = town_terminal.town_end_key(policy, board)
                cls.ends.append((short, key, policy.last_reason, policy._town_blocked_reason))
        stack, policy, board = abandoned(salvage=False)
        with stack:
            cls.unsalvaged = policy._equipment_transaction_session

    def test_the_hammer_is_the_failed_item(self):
        self.assertIn(HAMMER, self.failed)

    def test_the_boots_swap_is_planned_again(self):
        self.assertTrue(any(kind == "equip" and slot == "feet" and "ドラゴン・ブーツ" in name
                            for kind, slot, name in self.plan), self.plan)
        self.assertFalse(any(slot in {"main_hand", "sub_hand"} for _kind, slot, _name in self.plan))

    def test_without_the_salvage_nothing_is_planned(self):
        self.assertIsNone(self.unsalvaged)

    def test_no_short_pack_stops_the_town_end(self):
        for short, key, reason, blocked in self.ends:
            with self.subTest(short=short):
                self.assertIsNone(blocked, (key, reason))
                self.assertFalse(str(reason).startswith("town:blocked"), (key, reason))


EXHAUSTED_STEP = 163


class MiningKitDetection546Test(unittest.TestCase):
    """DECLARED CONSTRUCTED: the recorded path to row 163 (the planner's hand rule and the
    salvage reverted, so the boards are the recording's): the town end's mining set has its
    digger (row 158 took it out of the Home, 20 of 23 slots used) and no Treasure Detection.
    The kit's detection may use the reserve as the digger does (town_pack_budget
    ``mining_kit_reserve_use``): the errand plan visits the Alchemist instead of ending the set on
    fundraise:fallback-exhausted-plan (the recorded row 163, then the stop of row 167)."""

    @classmethod
    def setUpClass(cls):
        stack, policy, board = abandoned(salvage=False, step=EXHAUSTED_STEP)
        with stack:
            cls.recorded = load_rows()[EXHAUSTED_STEP]
            cls.material = town_terminal.gather_fundraising(policy, board)
            cls.inventory = len(board.inventory)
            with contextlib.redirect_stdout(io.StringIO()):
                policy.choose_key(board)
            cls.reason = policy.last_reason
            plan = policy._town_errand_plan
            cls.stops = list(getattr(plan, "stops", ()) or ())

    def test_the_recording_ends_the_set(self):
        self.assertEqual(self.recorded["reason"],
                         "town:entrance-step-off:fundraise:fallback-exhausted-plan")

    def test_the_kit_lacks_only_detection_with_the_digger_carried(self):
        self.assertEqual(self.inventory, 20)
        self.assertFalse(self.material.missing_digger)
        self.assertTrue(self.material.missing_detection)

    def test_the_alchemist_is_visited(self):
        self.assertIn(STORE_ALCHEMIST, self.stops)
        self.assertNotIn("fallback-exhausted", self.reason)


def load_rows():
    with TemporaryDirectory() as raw:
        scratch = Path(raw)
        _policy, _journal, steps = load(FIXTURE, scratch, driver=cli_driver(scratch))
        return [row for row, _supply in steps]


if __name__ == "__main__":
    unittest.main()
