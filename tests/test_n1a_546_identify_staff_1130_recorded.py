"""An Identify staff below its floor is taken from Home into the pack's reserve, no stop
(n1-a life-546, MAINTAINABILITY.md 2).

Recorded (tests/extract_n1a_546_identify_staff_1130_fixture.py, ``n1a-546-identify-staff-1130``):
the town-arrival checkpoint of 2026-11-30 01:00:04 (Amberite Rogue CL43, build bot-5a897b608,
arrival turn 7800811), 131 rows, replayed as the soak CLI ran (replay_town_arrival.cli_driver).
No Identify staff was carried (0 charges, IDENTIFY_CHARGE_FLOOR 5: the forced departure's
minimum leaf ``identify_staff_ready`` below its adequacy), the realm's identification was not
usable, and Home held Identify staves of 21 (two), 10, 7 and 4 charges.  The pack held 19 of 23
stacks (4 free).  Home's staff filers asked more than max(HOME_BATCH_RESERVED_SLOTS,
MIN_FREE_PACK_SLOTS) = 5 free slots, so row 15 (20 stacks) and row 128 (19) named
home:identify-staff-reserve-no-pack-space and closed Home.  On row 26 the Magic shop offered
Identify staves (2x 20 charges at 740 gold, 7x 11 at 632; 13323 gold) and the bot left
(shop:observe-and-leave): a staff is a new stack and the purchase kept the four-slot departure
reserve (town_pack_budget ``purchase_fits``).  The Black Market had none, the 1F mining set
could not start (fundraising-no-digging-tool), and row 130 stopped:
town:blocked:survival:identify_staff_ready.

The fix (town_pack_budget ``identify_floor_reserve_use``, ``identify_staff_take_room``): a staff
below the floor is the dive's own need, like food below one trip, and may fill the departure
reserve down to the one slot the minimum keeps; the three Home filers, the take's composer
(``home_take_fits``) and the purchase (``purchase_fits``) ask the same question.

The reverted replay patches ``identify_floor_reserve_use`` to 0 (the old rule; ``create=True``
keeps it a no-op on a tree without the fix) and follows the record to the stop board.  Since
2026-11-30 the refused staves are a gap (policy_supply ``_home_take_composable``), which opens the
Identify staff stockout set at row 86; the replay holds that set closed (``held_visit``, DECLARED
HELD) to keep the record's visit, and the stop board itself departs without the staff
(tests/test_n1a_546_spent_mining_1130_recorded.py).
The replay also holds the record's digger answers (`record_digger`, DECLARED HELD: since 2026-11-30\nHome's shovel is taken for the open mining set, tests/test_digger_composer_answers_1130_recorded.py).\nDECLARED CONSTRUCTED: the board after the take is row 130's with one 10-charge staff added.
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

from hengbot import departure_leaf_classes, town_pack_budget, town_terminal
from hengbot.latch_onset_capture import checkpoint_bytes, restore_checkpoint_bytes
from hengbot.model import STORE_HOME, STORE_MAGIC, SV_STAFF_IDENTIFY, TVAL_STAFF, TVAL_WAND
from hengbot.policy import HengbotPolicy, staged_prompt_chain_matches
from hengbot.policy_constants import (HOME_BATCH_RESERVED_SLOTS, IDENTIFY_CHARGE_FLOOR,
                                      MIN_FREE_PACK_SLOTS, PACK_CAPACITY)
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-identify-staff-1130"
ARRIVAL_HOME_ROW = 1
FIRST_REFUSAL_ROW = 15
MAGIC_PAGE_ROW = 26
HOME_PAGE_ROW, OUTSIDE_ROW, STOP_ROW = 128, 129, 130
NO_ROOM = "home:identify-staff-reserve-no-pack-space"
STOP_REASON = "town:blocked:survival:identify_staff_ready"
QUEUE = "home:queue-withdraw-identify-staff-reserve"
HOME_STAFF_CHARGES = [21, 10, 7, 4]
# One staff of Home's two-staff 21-charge stack: 21 * 1 / 2 (store/purchase-order.cpp:92 ->
# object/object-stack.cpp:36 distribute_charges).
TAKEN_CHARGES = 10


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


def reverted():
    """The old rule: no staff fills the reserve."""
    return mock.patch.object(town_pack_budget, "identify_floor_reserve_use",
                             lambda *_a, **_k: 0, create=True)


def held_visit():
    """The record's visit: no Identify staff stockout set opens (DECLARED HELD)."""
    return mock.patch.object(HengbotPolicy, "_identify_staff_procurement_impossible",
                             lambda *_a, **_k: False)


def record_digger():
    """The record's digger answers (DECLARED HELD): no digger fills the pack's reserve, and Home's
    usable digger counts as withdrawable (before tests/test_digger_composer_answers_1130_recorded.py;
    ``create=True`` keeps them no-ops on a tree without that fix)."""
    stack = contextlib.ExitStack()
    stack.enter_context(mock.patch.object(
        town_pack_budget, "mining_kit_reserve_use", lambda *_a, **_k: 0, create=True))
    stack.enter_context(mock.patch.object(
        HengbotPolicy, "_home_digger_takeable",
        lambda self, _board, item: (item.is_digging_tool
                                    and not self._equip_blocked_by_identification(item)),
        create=True))
    return stack


def with_staff(board, charges):
    """``board`` with one Identify staff of ``charges`` in the pack (DECLARED CONSTRUCTED)."""
    template = next(item for item in board.inventory if item.tval == TVAL_WAND)
    staff = replace(template, name="鑑定の杖", tval=TVAL_STAFF, sval=SV_STAFF_IDENTIFY, count=1,
                    charges=charges, pval=charges, weight=50)
    pack = list(board.inventory)
    pack.insert(pack.index(template), staff)
    letters = "abcdefghijklmnopqrstuvw"
    return replace(board, inventory=tuple(replace(item, slot=letters[index])
                                          for index, item in enumerate(pack)))


class IdentifyStaff546RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = TemporaryDirectory()
        cls.root = Path(cls.scratch.name)
        cls.decided, cls.boards, cls.checkpoints = [], {}, {}
        with reverted(), held_visit(), record_digger():
            driver = cli_driver(cls.root)
            policy, cls.journal, steps = load(FIXTURE, cls.root, driver=driver)
            for row, (recorded, supply) in enumerate(steps):
                board = supply()
                cls.boards[row] = board
                if row in (ARRIVAL_HOME_ROW, MAGIC_PAGE_ROW, HOME_PAGE_ROW, STOP_ROW):
                    cls.checkpoints[row] = (checkpoint_bytes(policy), driver.visit_before)
                chosen, reason, key = decide(policy, board, driver)
                cls.decided.append((chosen, reason))
                post(policy, key)

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def recorded(self, row):
        return self.journal[row]["key"], self.journal[row]["reason"]

    def restored(self, row):
        checkpoint, visit_before = self.checkpoints[row]
        driver = cli_driver(self.root)
        driver.visit_before = visit_before
        return restore_checkpoint_bytes(HengbotPolicy, checkpoint), driver

    def test_the_reverted_replay_follows_the_record_to_the_stop(self):
        # The stop row departs since 2026-11-30 (owner 「採掘をもう1回許す」).
        self.assertEqual([row for row, decided in enumerate(self.decided)
                          if decided != self.recorded(row)], [STOP_ROW])
        self.assertEqual(self.recorded(FIRST_REFUSAL_ROW)[1], NO_ROOM)
        self.assertEqual(self.recorded(HOME_PAGE_ROW)[1], NO_ROOM)
        self.assertEqual(self.recorded(STOP_ROW)[1], STOP_REASON)
        page = self.boards[HOME_PAGE_ROW]
        self.assertEqual(page.store.store_type, STORE_HOME)
        self.assertEqual(PACK_CAPACITY - len(page.inventory), 4)
        self.assertEqual(max(HOME_BATCH_RESERVED_SLOTS, MIN_FREE_PACK_SLOTS), 5)
        policy, _ = self.restored(HOME_PAGE_ROW)
        self.assertEqual(policy._total_identify_staff_charges(page), 0)
        self.assertFalse(policy._identify_staff_adequate(page))
        self.assertEqual(sorted({item.charges for item in policy._home_knowledge_items
                                 if item.tval == TVAL_STAFF and item.sval == SV_STAFF_IDENTIFY
                                 and item.charges > 0}, reverse=True), HOME_STAFF_CHARGES)

    def test_the_magic_shop_sells_a_staff_into_the_reserve(self):
        page = self.boards[MAGIC_PAGE_ROW]
        self.assertEqual(self.recorded(MAGIC_PAGE_ROW), ("\x1b", "shop:observe-and-leave"))
        self.assertEqual((page.store.store_type, len(page.inventory)), (STORE_MAGIC, 19))
        staff = next(item for item in page.store.items if item.letter == "l")
        self.assertEqual((staff.tval, staff.sval, staff.count, staff.charges, staff.price),
                         (TVAL_STAFF, SV_STAFF_IDENTIFY, 2, 20, 740))
        policy, driver = self.restored(MAGIC_PAGE_ROW)
        chosen, reason, _key = decide(policy, page, driver)
        self.assertEqual((chosen, reason), ("pl1\r\r", "shop:in-store-buy"))

    def test_home_hands_a_staff_into_the_reserve(self):
        policy, driver = self.restored(HOME_PAGE_ROW)
        chosen, reason, key = decide(policy, self.boards[HOME_PAGE_ROW], driver)
        self.assertEqual((chosen, reason), ("\x1b", QUEUE))
        post(policy, key)
        outside = self.boards[OUTSIDE_ROW]
        self.assertIsNone(outside.store)
        chosen, reason, key = decide(policy, outside, driver)
        self.assertEqual(reason, "home:atomic-withdraw")
        self.assertTrue(chosen.startswith("5p") and chosen.endswith("1\r\x1b"), chosen)

    def test_the_arrivals_first_home_page_takes_the_staff(self):
        # The visit's first Home page (20 stacks, 3 free): the take comes before the arrival's
        # deposit, as it does on the first Home page of a restarted process.
        page = self.boards[ARRIVAL_HOME_ROW]
        self.assertEqual(self.recorded(ARRIVAL_HOME_ROW)[1], "home:atomic-deposit")
        self.assertEqual((page.store.store_type, PACK_CAPACITY - len(page.inventory)),
                         (STORE_HOME, 3))
        policy, driver = self.restored(ARRIVAL_HOME_ROW)
        self.assertEqual(decide(policy, page, driver)[:2], ("\x1b", QUEUE))

    def test_the_carried_staff_departs(self):
        policy, _ = self.restored(STOP_ROW)
        board = with_staff(self.boards[STOP_ROW], TAKEN_CHARGES)
        self.assertGreaterEqual(TAKEN_CHARGES, IDENTIFY_CHARGE_FLOOR)
        self.assertTrue(policy._identify_staff_adequate(board))
        material = town_terminal.gather_town_end(policy, board)
        self.assertEqual(material.survival_unmet, ())
        self.assertTrue(departure_leaf_classes.only_waivable(
            policy, board, material.unmet, material.survival_unmet), material.unmet)
        # The staff stays carried: no release, and no space deposit asks it back.
        self.assertEqual(policy._identify_staff_release_plan(board), {})
        self.assertFalse(policy._town_space_deposit_actionable(board))


if __name__ == "__main__":
    unittest.main()
