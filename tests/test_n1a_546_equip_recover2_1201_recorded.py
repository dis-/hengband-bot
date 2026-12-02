"""n1-a life-546: the recovery swap's withdrawal may use the pack's reserve; the town end runs it.

n1-a life-546 (Rogue Lv50) resumed on 2026-12-02 01:54:29 (build bot-b2bdc9db1) and stopped again at
01:55:05 under town:blocked:survival:depth_abilities.  The 00:55 fix (e64c6bbb70) let the swap's
plan use the pack's reserve, so the swap that wears the 反射のドラゴン・シールド {r毒} reached the
Home page (step 25) -- and its withdrawal was refused there: not by another owner's claim on the
shield (``item_available`` answered True, the reserved-item prefix was composed) but by the Home
take's pack admission (town_pack_budget ``home_take_fits``: 19 of 23 slots, the reserve kept),
which did not know the plan's room (equipment-transaction:withdraw-reservation-refused).

The fixes:
1. the Home take's admission reads the room the swap's plan recorded (town_pack_budget
   ``transaction_reserve_use``, 2026-12-02 pack-room-one-answer: the one answer of the plan, the
   executor, the withdrawal and the release; it replaced the withdrawal's own
   ``depth_gap_reserve_use`` exception): the swap's withdrawal of the piece it wears to close a
   missing depth ability may fill the reserve the plan's peak reaches.
2. town_terminal ``town_end_key``: a survival:depth_abilities stop is not named while a carried or
   Home piece gives the missing ability (policy ``_equipment_survival_room``); the swap runs.

Fixture ``n1a-546-equip-recover2-1201`` (tests/extract_n1a_546_equip_recover2_1201_fixture.py): the
resume's town-arrival checkpoint and its 40 journal steps, replayed through the public
``choose_key`` with the live CLI's rewrites (replay_town_arrival.cli_driver), each step posting the
recorded key.  The replay is the recording to step 11; at step 12 the live process walked to the
General Store before its periodic save while the replay saves first (the save's timing), so steps
12-24 are decided on the recorded boards with the replay's own state and step 25 -- the recorded
Home page with the shield -- is decided on that state.

DECLARED CONSTRUCTED (the town end's property): on every board of steps 12-24 (outside, on an
entrance, in a store, on the Home page; the swap is planned from step 12) the town end's material
is set to the one survival leaf depth_abilities, its rescues spent and no mining cycle startable,
so the verdict is the named stop; the town end then runs the swap (or leaves the store page for
it) instead while the shield is at Home.  Not
verified here: the boards after the withdrawal (the pack's take, the wear, the departure); the
player's abilities are the game's to report, not constructible from the item lists.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
from dataclasses import replace
import io
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import town_pack_budget, town_terminal
from hengbot.equipment_optimizer import equipment_identity
from hengbot.policy import staged_prompt_chain_matches
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-equip-recover2-1201"
DUMP_FILE = "character-dump.txt.xz"
DUMP_STEP = 21
MATCHED_STEPS = 12
WITHDRAW_STEP, STOP_STEP = 25, 39
# The boards of the replay's swap in flight (planned from step 12): outside, on an entrance, in
# a store and on the Home page.
PROPERTY_STEPS = range(12, WITHDRAW_STEP)
REFUSED = "equipment-transaction:withdraw-reservation-refused"
STOP = "town:blocked:survival:depth_abilities"
SHIELD = "反射のドラゴン・シールド"


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def quiet(call):
    with contextlib.redirect_stdout(io.StringIO()):
        return call()


class EquipRecover2546Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = []
        cls.properties = []
        with TemporaryDirectory() as scratch:
            driver = cli_driver(Path(scratch))
            policy, _journal, steps = load(FIXTURE, Path(scratch), driver=driver)
            cls.recorded = [recorded for recorded, _supply in steps]
            for index, (recorded, supply) in enumerate(steps[:WITHDRAW_STEP + 1]):
                board = supply()
                if index in PROPERTY_STEPS:
                    cls._town_end_property(index, copy.deepcopy(policy), board)
                if index == WITHDRAW_STEP:
                    cls.session = policy._equipment_transaction_session
                    action = cls.session.plan.actions[0]
                    cls.shield = next(item for item in board.store.items if item.is_equipment
                                      and equipment_identity(item) == action.item_identity)
                    cls.take_fits = town_pack_budget.home_take_fits(
                        board, cls.shield, 1, policy=policy)
                    cls.reserve_use = town_pack_budget.transaction_reserve_use(
                        policy, cls.shield)
                    from support.transaction_walk import walk
                    home = [item for item in board.store.items if item.is_equipment]
                    cls.walk = walk(policy, replace(board, store=None), cls.session.plan, home)
                key = quiet(lambda: driver(policy, board, policy.choose_key(board)))
                cls.rows.append((index, recorded, board, key, policy.last_reason))
                if index < WITHDRAW_STEP:
                    post(policy, recorded["key"])
                if index == DUMP_STEP:
                    Path(policy._character_dump_path).write_bytes(
                        lzma.decompress((FIXTURE / DUMP_FILE).read_bytes()))
            cls.home_board = cls.rows[WITHDRAW_STEP][2]

    @classmethod
    def _town_end_property(cls, index, policy, board):
        """DECLARED CONSTRUCTED: the town end's material is the one survival leaf depth_abilities,
        its rescues spent and no mining cycle startable (the verdict is the named stop)."""
        material = town_terminal.TownEndMaterial(
            unmet=("depth_abilities",), survival_unmet=("depth_abilities",),
            mining_set_open=True, mining_startable=False, rescues_spent=True)
        room = policy._equipment_survival_room(board)
        with mock.patch.object(town_terminal, "gather_town_end", return_value=material),                 mock.patch.object(town_terminal, "rescue_key", return_value=None):
            key = quiet(lambda: town_terminal.town_end_key(policy, board))
        cls.properties.append((index, room, key, policy.last_reason, policy._town_blocked_reason))

    def test_the_resume_replays_as_recorded_to_its_save(self):
        for index, recorded, _board, key, reason in self.rows[:MATCHED_STEPS]:
            with self.subTest(step=index):
                self.assertEqual((key, reason), (recorded["key"], recorded["reason"]))
        self.assertEqual(self.recorded[WITHDRAW_STEP]["reason"], REFUSED)
        self.assertEqual(self.recorded[STOP_STEP]["reason"], STOP)

    def test_the_withdrawal_of_the_shield_is_admitted(self):
        self.assertIsNotNone(self.session)
        self.assertTrue(self.shield.name.startswith(SHIELD))
        self.assertEqual(len(self.home_board.inventory), 19)
        self.assertFalse(town_pack_budget.permits(self.home_board, 1))
        self.assertEqual(self.reserve_use, self.session.plan.reserve_use)
        self.assertGreaterEqual(self.reserve_use, 1)
        self.assertTrue(self.take_fits)
        _index, _recorded, _board, key, reason = self.rows[WITHDRAW_STEP]
        self.assertEqual(reason, "equipment-transaction:withdraw")
        self.assertTrue(key.startswith("p"), key)

    def test_every_step_of_the_swap_fits_its_recorded_room(self):
        """2026-12-02 pack-room-one-answer: the recovery swap's whole plan, walked from the
        recorded Home page board (19 of 23 slots) through the real takeoff, wear, Home take and
        release admissions (tests/support/transaction_walk.py), meets no refusal.  Before, the
        withdrawal had its own depth-gap exception and the takeoffs after it the executor's
        one-slot reserve swap only."""
        self.assertEqual(self.walk, [])

    def test_no_depth_ability_stop_while_a_piece_gives_it(self):
        self.assertEqual([index for index, *_rest in self.properties], list(PROPERTY_STEPS))
        for index, room, key, reason, blocked in self.properties:
            with self.subTest(step=index):
                self.assertTrue(room)
                self.assertNotEqual(blocked, "survival:depth_abilities")
                self.assertNotEqual(reason, STOP)
                self.assertTrue(key, reason)

if __name__ == "__main__":
    unittest.main()
