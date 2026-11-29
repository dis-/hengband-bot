"""A departure purchase only the pack refuses gives the purchase up for the visit, no stop
(n1-a life-546, MAINTAINABILITY.md 2 and 3).

Recorded (tests/extract_n1a_546_pack_full_1130_fixture.py, ``n1a-546-pack-full-1130``): the
town-arrival checkpoint of 2026-11-30 07:14:03 (Amberite Rogue CL44, 47832 gold, build
bot-266c42e92, arrival turn 8154176), all 43 rows, replayed as the soak CLI ran
(replay_town_arrival.cli_driver).  Row 12 named home:identify-staff-reserve-no-pack-space (Home's
staves keep the Home batch reserve), the shops bought and sold, and row 42 stopped:
town:blocked:pack-full-no-room.  On the stop board the pack held 19 of 23 stacks (4 free, the
terminal reserve MIN_TERMINAL_FREE_PACK_SLOTS), every stack retained (no Home deposit, sale or
destruction, town_pack_headroom ``room_can_be_made``), and the carried Identify staff had 6
charges: adequate from IDENTIFY_CHARGE_FLOOR, short of the STAFF_IDENTIFY_MIN_CHARGES top-up.
The Magic shop's 20-charge staff (707 gold) is a new stack (a staff of other charges does not
stack, item-entity.cpp:1046-1053), so its purchase kept the four-slot reserve and only the pack
refused it; town_pack_headroom ``early_key`` named the stop.

The fix (town_pack_headroom ``waive_pack_refused_leaf``): the refused purchase is given up for
the visit.  Its leaf (departure_rescues ``leaf_of_category``: identify_staff_ready) is one the
town end departs without (departure_leaf_classes ``departs_when_spent``), so it is waived for the
visit (``waive_for_visit``) and the ordinary flow goes on; the Identify staff stockout mining
(policy ``_identify_staff_procurement_impossible``) does not open for a waived staff, since a
mining run makes no pack room.

Revert proof: with the src change reverted the stop row names town:blocked:pack-full-no-room
again, and both stop-row tests and the generic window test fail.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import departure_leaf_classes, town_pack_budget, town_pack_headroom
from hengbot.cli import _policy_final_stop_required
from hengbot.latch_onset_capture import checkpoint_bytes, restore_checkpoint_bytes
from hengbot.model import STORE_MAGIC, SV_STAFF_IDENTIFY, TVAL_STAFF
from hengbot.policy import HengbotPolicy, staged_prompt_chain_matches
from hengbot.policy_constants import (IDENTIFY_CHARGE_FLOOR, MIN_TERMINAL_FREE_PACK_SLOTS,
                                      PACK_CAPACITY, STAFF_IDENTIFY_MIN_CHARGES)
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-pack-full-1130"
HOME_REFUSAL_ROW, STOP_ROW = 12, 42
STOP_REASON = "town:blocked:pack-full-no-room"
LEAF = "identify_staff_ready"
CARRIED_CHARGES, SHELF_CHARGES, SHELF_PRICE = 6, 20, 707
CARRIED_STACKS = 19
BLOCKED = "town:blocked:"
STOCKOUT_MINING = "identify-staff-stockout-mining"


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def decide(policy, board, driver):
    driver.visit_before = copy.copy(policy._store_visit)
    with contextlib.redirect_stdout(io.StringIO()):
        chosen = policy.choose_key(board)
        reason = policy.last_reason
        key = driver(policy, board, chosen)
    return chosen, reason, key


def staves(board):
    return [item for item in board.inventory
            if item.tval == TVAL_STAFF and item.sval == SV_STAFF_IDENTIFY]


class PackFull546RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = TemporaryDirectory()
        cls.root = Path(cls.scratch.name)
        cls.decided, cls.boards, cls.home_open = [], {}, {}
        driver = cli_driver(cls.root)
        policy, cls.journal, steps = load(FIXTURE, cls.root, driver=driver)
        for row, (recorded, supply) in enumerate(steps):
            board = supply()
            cls.boards[row] = board
            cls.home_open[row] = policy._home_available(board)
            if row == STOP_ROW:
                cls.checkpoint = (checkpoint_bytes(policy), driver.visit_before)
                # The refused purchase as the decision itself reads it (the supplier pages are
                # read inside choose_key's own scope).
                found = cls.refused = []
                original = town_pack_headroom.pack_full_no_room

                def recording(*args, **kwargs):
                    result = original(*args, **kwargs)
                    if result is not None:
                        found.append(result)
                    return result

                with mock.patch.object(town_pack_headroom, "pack_full_no_room", recording):
                    chosen, reason, key = decide(policy, board, driver)
                cls.decided.append((chosen, reason))
                cls.stop_policy = policy
                break
            chosen, reason, key = decide(policy, board, driver)
            cls.decided.append((chosen, reason))
            post(policy, key)

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def recorded(self, row):
        return self.journal[row]["key"], self.journal[row]["reason"]

    def restored(self):
        checkpoint, visit_before = self.checkpoint
        driver = cli_driver(self.root)
        driver.visit_before = visit_before
        return restore_checkpoint_bytes(HengbotPolicy, checkpoint), driver

    def test_the_replay_follows_the_record_up_to_the_stop_row(self):
        self.assertEqual(len(self.journal), STOP_ROW + 1)
        self.assertEqual([row for row in range(STOP_ROW)
                          if self.decided[row] != self.recorded(row)], [])
        self.assertEqual(self.recorded(HOME_REFUSAL_ROW)[1],
                         "home:identify-staff-reserve-no-pack-space")
        self.assertEqual(self.recorded(STOP_ROW)[1], STOP_REASON)

    def test_the_stop_board_is_a_top_up_only_the_pack_refuses(self):
        board = self.boards[STOP_ROW]
        policy, _driver = self.restored()
        self.assertIsNone(board.store)
        self.assertEqual(len(board.inventory), CARRIED_STACKS)
        self.assertEqual(PACK_CAPACITY - len(board.inventory), MIN_TERMINAL_FREE_PACK_SLOTS)
        self.assertEqual(PACK_CAPACITY - CARRIED_STACKS, MIN_TERMINAL_FREE_PACK_SLOTS)
        self.assertEqual([item.charges for item in staves(board)], [CARRIED_CHARGES])
        self.assertTrue(IDENTIFY_CHARGE_FLOOR <= CARRIED_CHARGES < STAFF_IDENTIFY_MIN_CHARGES)
        self.assertTrue(policy._identify_staff_adequate(board, cache_fixed_quest_head=False))
        self.assertFalse(town_pack_headroom.room_can_be_made(policy, board))
        # The reverted tree answers a store type: the refusal is read only where it is a purchase.
        self.assertTrue(self.refused)
        refused = self.refused[0]
        self.assertEqual((refused.supplier, refused.match.category), (STORE_MAGIC, "identify-staff"))
        self.assertEqual((refused.item.tval, refused.item.sval, refused.item.charges,
                          refused.item.price), (TVAL_STAFF, SV_STAFF_IDENTIFY, SHELF_CHARGES,
                                                SHELF_PRICE))
        self.assertFalse(town_pack_budget.purchase_fits(board, refused.item, 1, policy=policy))
        self.assertEqual(departure_leaf_classes.class_of(LEAF), "top-up")

    def test_the_stop_row_gives_the_staff_up_for_the_visit(self):
        chosen, reason = self.decided[STOP_ROW]
        self.assertFalse(reason.startswith(BLOCKED), (chosen, reason))
        self.assertNotIn(STOCKOUT_MINING, reason)
        self.assertFalse(_policy_final_stop_required(self.stop_policy), reason)
        self.assertIn(LEAF, departure_leaf_classes.waived_for_visit(self.stop_policy))
        self.assertIsNone(self.stop_policy._town_blocked_reason)

    def test_no_town_stop_while_a_slot_is_free_and_home_is_reachable(self):
        # Generic over the window: a town:blocked:* stop with a free pack slot and Home open is
        # a pack-room shortage the relief or the visit's waiver answers (MAINTAINABILITY.md 2).
        for row, (chosen, reason) in enumerate(self.decided):
            board = self.boards[row]
            with self.subTest(row=row, reason=reason):
                self.assertFalse(reason.startswith(BLOCKED)
                                 and PACK_CAPACITY - len(board.inventory) > 0
                                 and self.home_open[row], (chosen, reason))


if __name__ == "__main__":
    unittest.main()
