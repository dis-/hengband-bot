"""n1-a life-546: the swap that wears resist_pois keeps it worn or carried until it is done.

n1-a life-546 (Rogue Lv50) came back from dungeon 12 45F on 2026-12-02 03:01 (build
bot-34ac38f76) with the 反射のドラゴン・シールド {r毒} in the pack (the 45F enclosure's digger wield
took it off) and stopped on livelock-exhausted at 03:01:42 without resist_pois:

1. the arrival's cap tidy began before the visit's target held its swap (the digger was in hand)
   and its take was still filed while the swap ran (home:cap-tidy-withdraw,
   town:entrance-step-off:home:atomic-withdraw-target-unobserved);
2. the swap (to the 尊厳の宝冠 {r毒} and a new weapon) deposited the carried shield first
   (equipment-transaction:deposit 'dr') and withdrew the crown after it ('pQ');
3. the helm's takeoff then did not fit the pack's reserve (21 of 23 slots) and the swap under
   way was dropped (equipment_capacity ``release_unaffordable_session``) with the crown unworn;
4. the next plan shelved the crown for the shield (home:atomic-deposit 'dr') and the loop guard
   stopped the visit.

The fixes:
1. home_cap ``equipment_work_open`` (the Home's one gate, read by every Home owner's town entry,
   ``holds_home``): open while a digger holds the hand the target's weapon returns to; a
   yielded tidy's filed take is withdrawn.
2. equipment_transaction_planner: a piece that gives a depth ability (or holds a hand) is
   deposited after its replacement is withdrawn and worn, never before (``_protected``).
3. equipment_capacity ``release_unaffordable_session``: a swap under way is not dropped while
   its takeoff fits the pack.
4. equipment_capacity ``abort_rewear_key``: the town end wears a carried piece of a missing
   depth ability before naming a stop (the closing step of an abandoned swap).

Fixture ``n1a-546-equip-atomic-1201`` (tests/extract_n1a_546_equip_atomic_1201_fixture.py): the
visit's town-arrival checkpoint and its 18 journal steps, replayed through the public
``choose_key`` with the live CLI's rewrites (replay_town_arrival.cli_driver), each step posting
the recorded key.  The fixed policy leaves the recording at step 0 (it restores the weapon
before the tidy) and at step 3 (its first Home operation is the crown's withdrawal, not the
shield's deposit); the later recorded boards follow the recorded keys, so:

DECLARED CONSTRUCTED: the swap under way after the crown's withdrawal (the step-3 session with
its first action done) on the recorded step-11 Home page (the crown carried, 21 of 23 slots);
the swap dropped (no session) on the recorded step-4 board (outside, the shield carried); the
town end's material set to the one survival leaf depth_abilities there.  Not verified here: the
boards after the withdrawal (the wears, the deposits, the departure) and the loop guard's count
on them; the game reports the player's abilities, the item lists do not construct them.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
from dataclasses import replace
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import ability_sources, equipment_capacity, home_cap, town_end_mining, town_terminal
from hengbot.equipment_optimizer import equipment_identity
from hengbot.equipment_transaction_planner import PHASE_HOME_FINALIZE
from hengbot.policy import staged_prompt_chain_matches
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-equip-atomic-1201"
ARRIVAL_STEP, SWAP_STEP, DROPPED_STEP, HOME_PAGE_STEP, LAST_STEP = 0, 3, 4, 11, 17
SHIELD = "反射のドラゴン・シールド"
CROWN = "尊厳の宝冠"


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def quiet(call):
    with contextlib.redirect_stdout(io.StringIO()):
        return call()


class EquipAtomic546Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = []
        # DECLARED HELD: the recorded build's mining set, open since an earlier visit's
        # no-safe-destination fundraising, lent the hands (mining_loadout ``hands_lent``) on this
        # arrival, so the swap was planned only after the weapon was wielded back (step 2).  Since
        # 2026-12-02 (town_end_mining ``carry``) that set ends on the arrival from 45F and the
        # first board re-arms the weapon; the replay posts the recorded keys (the recorded step 0
        # walked to the Home with the digger in hand), so the set is held open to keep the
        # recorded order of the hands and the swap.
        with TemporaryDirectory() as scratch,                 mock.patch.object(town_end_mining, "_dive_floor", return_value=False):
            driver = cli_driver(Path(scratch))
            policy, _journal, steps = load(FIXTURE, Path(scratch), driver=driver)
            cls.recorded = [recorded for recorded, _supply in steps]
            boards = {}
            for index, (recorded, supply) in enumerate(steps):
                board = supply()
                boards[index] = board
                if index > SWAP_STEP:
                    continue
                if index == ARRIVAL_STEP:
                    cls.arrival_gate = home_cap.equipment_work_open(policy, board)
                key = quiet(lambda: driver(policy, board, policy.choose_key(board)))
                cls.rows.append((index, key, policy.last_reason,
                                 home_cap.relief_of(policy) is not None))
                if index == SWAP_STEP:
                    cls.swap_policy = copy.deepcopy(policy)
                post(policy, recorded["key"])
            cls.boards = boards

    def _session(self):
        policy = copy.deepcopy(self.swap_policy)
        return policy, policy._equipment_transaction_session

    def test_the_recording_is_the_stop(self):
        reasons = [recorded["reason"] for recorded in self.recorded]
        self.assertEqual(reasons[1], "home:cap-tidy-withdraw")
        self.assertEqual(reasons[5], "equipment-transaction:deposit")
        self.assertEqual(reasons[16], "home:atomic-deposit")
        self.assertEqual(reasons[LAST_STEP], "livelock:exhausted")

    def test_the_tidy_waits_for_the_weapon_and_the_swap(self):
        self.assertTrue(self.arrival_gate)
        for index, key, reason, relief in self.rows:
            with self.subTest(step=index):
                self.assertFalse(reason.startswith("home:cap-tidy"), reason)
                self.assertFalse(relief)
        self.assertEqual(self.rows[2][1:3], ("wsn", "breakout:restore-combat-weapon"))

    def test_the_swap_withdraws_before_it_deposits_a_depth_ability(self):
        _index, key, reason, _relief = self.rows[SWAP_STEP]
        self.assertEqual(reason, "equipment-transaction:atomic-withdraw")
        self.assertIn("p", key)
        self.assertNotIn("d", key)
        _policy, session = self._session()
        actions = session.plan.actions
        pois = ability_sources.ability_flag("resist_pois")
        board = self.boards[SWAP_STEP]
        named = {item.name: item for item in (*board.inventory, *board.equipment)}
        shield = next(item for name, item in named.items() if name.startswith(SHIELD))
        self.assertIn(pois, shield.known_flags)
        kinds = [action.kind for action in actions]
        first_withdraw = kinds.index("withdraw")
        shield_deposit = next(index for index, action in enumerate(actions)
                              if action.kind == "deposit"
                              and action.item_identity == equipment_identity(shield))
        self.assertEqual(actions[0].kind, "withdraw")
        self.assertEqual(shield_deposit, len(actions) - 1)
        self.assertEqual(actions[-1].phase, PHASE_HOME_FINALIZE)
        self.assertLess(first_withdraw, shield_deposit)
        # Every deposit comes after a wear: no slot or carried depth ability goes first.
        first_equip = kinds.index("equip")
        self.assertTrue(all(index > first_equip for index, kind in enumerate(kinds)
                            if kind == "deposit"))

    def test_a_swap_under_way_is_not_dropped_for_the_reserve(self):
        policy, session = self._session()
        session.index = 1  # DECLARED CONSTRUCTED: the crown's withdrawal done.
        self.assertEqual(session.current_action.kind, "takeoff")
        board = self.boards[HOME_PAGE_STEP]
        self.assertTrue(any(item.name.startswith(CROWN) for item in board.inventory))
        self.assertEqual(len(board.inventory), 21)
        equipment_capacity.release_unaffordable_session(policy, board)
        self.assertIs(policy._equipment_transaction_session, session)

    def test_the_swap_under_way_composes_the_helm_s_takeoff(self):
        """2026-12-02 pack-room-one-answer: the helm's takeoff fits the room the swap's plan
        recorded (town_pack_budget ``transaction_room``), so the policy's takeoff (the executor,
        equipment_mutation ``request_takeoff``) composes it at 21 of 23 slots and the release
        keeps the swap.  Before, the release kept the swap under way (its started-recovery
        exception) while the executor refused the takeoff (its one-slot reserve swap only).
        DECLARED CONSTRUCTED: the crown's withdrawal done (session index 1)."""
        from hengbot.policy_constants import EQUIPMENT_SLOT_KEY
        policy, session = self._session()
        session.index = 1
        action = session.current_action
        self.assertEqual(action.kind, "takeoff")
        board = self.boards[HOME_PAGE_STEP]
        key = quiet(lambda: policy._equipment_takeoff(
            board, "transaction-apply", EQUIPMENT_SLOT_KEY[action.target_slot]))
        self.assertIsNotNone(key, policy.last_reason)
        self.assertTrue(key.startswith("t"), key)
        self.assertGreaterEqual(session.plan.reserve_use, 3)

    def test_the_swap_s_every_step_fits_its_recorded_room(self):
        """The whole plan of the swap, walked from the recorded step-3 board through the real
        takeoff, wear, Home take and release admissions (tests/support/transaction_walk.py)."""
        from support.transaction_walk import walk
        policy, session = self._session()
        home = [owned.item for owned in policy._equipment_catalog.items if owned.origin == "home"]
        board = replace(self.boards[SWAP_STEP], store=None)
        self.assertEqual(walk(policy, board, session.plan, home), [])

    def test_a_dropped_swap_wears_the_carried_piece_before_a_stop(self):
        policy, _session = self._session()
        policy._equipment_transaction_session = None  # DECLARED CONSTRUCTED: dropped.
        board = self.boards[DROPPED_STEP]
        item, slot = equipment_capacity.lost_ability_rewear(policy, board)
        self.assertTrue(item.name.startswith(SHIELD))
        self.assertEqual(slot, "sub_hand")
        material = town_terminal.TownEndMaterial(
            unmet=("depth_abilities",), survival_unmet=("depth_abilities",),
            mining_set_open=True, mining_startable=False, rescues_spent=True)
        with mock.patch.object(town_terminal, "gather_town_end", return_value=material), \
                mock.patch.object(town_terminal, "rescue_key", return_value=None):
            key = quiet(lambda: town_terminal.town_end_key(policy, board))
        self.assertEqual(key, "w" + item.slot)
        self.assertEqual(policy.last_reason, "equipment-transaction:abort-rewear")
        self.assertNotEqual(policy._town_blocked_reason, "survival:depth_abilities")


if __name__ == "__main__":
    unittest.main()
