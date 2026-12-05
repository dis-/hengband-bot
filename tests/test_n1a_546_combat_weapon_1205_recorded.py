"""n1-a life-546: the swap's off-hand batch no longer wields the weapon beside the digger, and the
re-arm takes a main-hand digger off when the weapon is worn in the off hand.

n1-a life-546 (Amberite Rogue Lv50, build bot-310fb1e20) stopped on 2026-12-05 03:12:31 (turn
12669328) on town:blocked:survival:combat_weapon_ready.  It came back from the 1F mining run
(fundraise:ascend) with the 魔法の穴掘りのドワーフのつるはし (1d4) (+10,+3) (+8) in the main hand
and the war hammer (9d3) (+19,+21) carried, 21 of 23 slots.  Journal rows (fixture
``n1a-546-combat-weapon-1205``, the capture's town arrival, 30 rows):

* rows 0-13: the weight deposit, the Home catalogue, three stores, a save and a character dump;
  the visit's target (a depth-ability recovery: resist_acid/resist_cold missing for 91F) wields
  the Home's クォータースタッフ in the main hand and the hammer in the off hand;
* row 14 (equipment-transaction:equip, 'wuy'): the plan admitted with the reserve
  (equipment_capacity, ``transaction_capacity(True)``) held only the off-hand batch: the main
  hand's batch (take the pick off, withdraw the staff) did not fit, and the hammer's did.
  do_cmd_wield put the hammer in the off hand beside the pick (「二刀流で戦いますか？」 'y');
* rows 17-26: ``_town_restore_weapon_key`` found no weapon in the pack (combat-weapon-unavailable),
  the Home's ``_home_rearm_key`` paged three times (home:seek-combat-weapon-page) and filed a take
  it could not compose (home-errand:filed:none), twice;
* rows 28-29: town:end-mining-cycle, then the stop with the pick in the main hand.

The fixes: the planner keeps the hands one unit (equipment_transaction_planner
``_unarms_main_hand``: no staged batch leaves the main hand without the combat weapon its target
puts there), and the re-arm takes the main-hand digger off when the off hand holds the weapon
(mining_loadout ``off_hand_weapon_beside_digger``; the takeoff may use the departure minimum's
reserve, town_pack_budget ``rearm_reserve_use``).  ``reverted`` patches both back.

All rows are replayed through the public ``choose_key`` with the live CLI's rewrites, each step
posting the recorded key.  After the first decision that differs from the recording the boards
are still the recorded ones (the replay does not move the game); only the decisions up to that
row, and the recorded stop board's own decision, are asserted.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import equipment_transaction_planner, mining_loadout
from hengbot.policy import staged_prompt_chain_matches
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-combat-weapon-1205"
DUMP_ROW = 13
WIELD_ROW = 14
RETURN_ROW = 16
STOP_ROW = 29
STOP = "town:blocked:survival:combat_weapon_ready"
PICK_ID = "equipped:cb5030ad7d8bc796:0"
HAMMER_ID = "pack:30b240442967f914:0"
STAFF_ID = "home:1353278df31400e4:0"


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def reverted(*, planner: bool, rearm: bool) -> contextlib.ExitStack:
    """The answers before the fix: the staged off-hand batch admitted alone (planner), the re-arm
    reading only the pack (rearm)."""
    stack = contextlib.ExitStack()
    if planner:
        stack.enter_context(mock.patch.object(
            equipment_transaction_planner, "_unarms_main_hand", lambda *args, **kwargs: False))
    if rearm:
        stack.enter_context(mock.patch.object(
            mining_loadout, "off_hand_weapon_beside_digger", lambda policy, snapshot: None))
    return stack


def replay(*, planner: bool, rearm: bool, until: int, plan_at=None):
    """(recorded rows, decided (key, reason) rows, the session plan after row ``plan_at``)."""
    rows, plan = [], None
    with contextlib.ExitStack() as stack:
        raw = stack.enter_context(TemporaryDirectory())
        stack.enter_context(reverted(planner=planner, rearm=rearm))
        scratch = Path(raw)
        driver = cli_driver(scratch)
        policy, _journal, steps = load(FIXTURE, scratch, driver=driver)
        recorded = [row for row, _supply in steps]
        for index, (row, supply) in enumerate(steps[:until + 1]):
            board = supply()
            with contextlib.redirect_stdout(io.StringIO()):
                key = driver(policy, board, policy.choose_key(board))
            rows.append((key, policy.last_reason))
            if index == plan_at:
                session = policy._equipment_transaction_session
                plan = None if session is None else [
                    (action.kind, action.item_id, action.target_slot)
                    for action in session.plan.actions]
            post(policy, row["key"])
    return recorded, rows, plan


class CombatWeapon546Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.recorded, cls.reverted_rows, cls.reverted_plan = replay(
            planner=True, rearm=True, until=STOP_ROW, plan_at=WIELD_ROW)
        _recorded, cls.fixed_rows, cls.fixed_plan = replay(
            planner=False, rearm=False, until=DUMP_ROW, plan_at=DUMP_ROW)
        _recorded, cls.rearm_rows, _plan = replay(planner=True, rearm=False, until=STOP_ROW)

    def test_the_recording_wields_the_hammer_beside_the_pick_then_stops(self):
        self.assertEqual(self.recorded[WIELD_ROW]["key"], "wuy")
        self.assertEqual(self.recorded[STOP_ROW]["reason"], STOP)
        self.assertEqual(self.reverted_rows,
                         [(row["key"], row["reason"]) for row in self.recorded[:STOP_ROW + 1]])
        self.assertEqual(self.reverted_plan, [("equip", HAMMER_ID, "sub_hand")])

    def test_the_swap_arms_the_main_hand_before_the_off_hand(self):
        recorded = [(row["key"], row["reason"]) for row in self.recorded[:DUMP_ROW]]
        self.assertEqual(self.fixed_rows[:DUMP_ROW], recorded)
        self.assertEqual(self.fixed_rows[DUMP_ROW][1], "equipment-transaction:travel-home")
        hands = [(kind, item_id, slot) for kind, item_id, slot in self.fixed_plan
                 if slot in ("main_hand", "sub_hand")]
        self.assertEqual(hands, [("takeoff", PICK_ID, "main_hand"),
                                 ("equip", STAFF_ID, "main_hand"),
                                 ("equip", HAMMER_ID, "sub_hand")])

    def test_the_re_arm_takes_the_pick_off_beside_the_worn_hammer(self):
        recorded = [(row["key"], row["reason"]) for row in self.recorded[:RETURN_ROW]]
        self.assertEqual(self.rearm_rows[:RETURN_ROW], recorded)
        # The first town board after the off-hand wield, outside a store.
        self.assertEqual(self.rearm_rows[RETURN_ROW], ("ta", "town:restore-combat-weapon"))
        # The recorded stop board.
        self.assertEqual(self.rearm_rows[STOP_ROW], ("ta", "town:restore-combat-weapon"))
        self.assertNotIn("home:seek-combat-weapon-page",
                         [reason for _key, reason in self.rearm_rows])


if __name__ == "__main__":
    unittest.main()
