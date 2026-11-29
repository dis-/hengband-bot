"""The open mining set's digger is the composer's answer, and Home's shovel is taken into the pack's
reserve (n1-a life-546, MAINTAINABILITY.md rules 2-3).

Recorded: the n1-a life-546 town arrival of tests/test_n1a_546_identify_staff_1130_recorded.py
(fixture ``n1a-546-identify-staff-1130``, 2026-11-30 01:00:04, Amberite Rogue CL43), replayed through
the public ``choose_key`` as the soak CLI ran.  A ``prepare`` mining set was open from the visit
before (00:55, town:cross-town-shopping-needs-funds) and no digger was carried.  Home held 穴掘りの
ドワーフのシャベル (and a cursed, unidentified ☆戦闘用つるはし『翔燕』), the General Store sold シャ
ベル at 74 and 1078 gold and つるはし at 125 (13693 gold carried), and the pack held 20, then 19, of
23 stacks.  Every decision row of the visit refused the fundraising terminal with
fundraising-no-digging-tool, and row 130 stopped town:blocked:survival:identify_staff_ready.

Cause: two answers to "can a digger be had".  ``_has_withdrawable_digging_tool`` counted Home's
shovel, so the General Store's shovels were never bought; Home's take of it needed a new slot,
which the four-slot departure reserve refused (Home's catalogue shortage binder computed
23 - 19 - 4 = 0 slots by hand).  The fix: the digger of an open digging mining set may use the
reserve as a minimum leaf does (town_pack_budget ``mining_kit_reserve_use``, through
``home_take_fits`` / ``purchase_fits``), Home's digger counts only when the composer takes it
(``_home_digger_takeable`` = policy_supply ``_home_take_composable``), the shelf's only when the
composer buys it (``_shelf_row_composable``), and the binder asks ``home_take_fits``.

The replay follows the record under the old rules (DECLARED HELD: ``identify_floor_reserve_use`` and
``mining_kit_reserve_use`` answer 0, and ``_home_digger_takeable`` is the old "Home holds a usable
digger"; ``create=True`` keeps them no-ops on a tree without the fix; the Identify staff stockout set
stays closed as in the record, ``held_visit``).  The Home page of row 128 and the entrance of row 129
are then decided under the digger fix, the Identify staff's reserve use still held at 0 (DECLARED
HELD: with it the staff is taken first, test_n1a_546_identify_staff_1130_recorded.py).
DECLARED CONSTRUCTED: the board after the take is row 130's with Home's shovel added to the pack.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import town_pack_budget, town_terminal
from hengbot.latch_onset_capture import checkpoint_bytes, restore_checkpoint_bytes
from hengbot.model import STORE_GENERAL, STORE_HOME
from hengbot.policy import HengbotPolicy
from hengbot.policy_constants import MIN_TERMINAL_FREE_PACK_SLOTS, PACK_CAPACITY
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from test_n1a_546_identify_staff_1130_recorded import (FIXTURE, STOP_REASON, STOP_ROW, decide,
                                                       held_visit, post, record_digger,
                                                       reverted)

GENERAL_PAGE_ROW = 17
HOME_PAGE_ROW, OUTSIDE_ROW = 128, 129
NO_ROOM = "home:identify-staff-reserve-no-pack-space"
QUEUE = "home:queue-catalogue-shortage"
WITHDRAW = "home:atomic-withdraw"
SHOVEL = "穴掘りのドワーフのシャベル (1d3) (+15,+9) (+8) {+掘|酸}"
# The General Store's cheapest digger on row 17 and the gold carried then.
SHELF_SHOVEL_PRICE, GOLD = 74, 13693


def home_shovel(policy):
    return next(owned.item for owned in policy._equipment_catalog.items
                if owned.origin == "home" and owned.item.name == SHOVEL)


class DiggerComposerAnswers546RecordedTest(unittest.TestCase):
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
                if row in (HOME_PAGE_ROW, STOP_ROW):
                    cls.checkpoints[row] = (checkpoint_bytes(policy), driver.visit_before)
                if row == STOP_ROW:
                    break
                chosen, reason, key = decide(policy, board, driver)
                cls.decided.append((chosen, reason))
                post(policy, recorded["key"] if key is None else key)

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def restored(self, row):
        checkpoint, visit_before = self.checkpoints[row]
        driver = cli_driver(self.root)
        driver.visit_before = visit_before
        return restore_checkpoint_bytes(HengbotPolicy, checkpoint), driver

    def test_the_old_rules_follow_the_record(self):
        self.assertEqual([row for row, decided in enumerate(self.decided)
                          if decided != (self.journal[row]["key"], self.journal[row]["reason"])],
                         [])
        self.assertEqual(self.journal[HOME_PAGE_ROW]["reason"], NO_ROOM)
        self.assertEqual(self.journal[STOP_ROW]["reason"], STOP_REASON)
        page = self.boards[GENERAL_PAGE_ROW]
        self.assertEqual((page.store.store_type, page.player.gold), (STORE_GENERAL, GOLD))
        self.assertEqual(min(item.price for item in page.store.items if item.is_digging_tool),
                         SHELF_SHOVEL_PRICE)
        home = self.boards[HOME_PAGE_ROW]
        self.assertEqual(home.store.store_type, STORE_HOME)
        self.assertEqual(PACK_CAPACITY - len(home.inventory), MIN_TERMINAL_FREE_PACK_SLOTS)
        policy, _ = self.restored(STOP_ROW)
        board = self.boards[STOP_ROW]
        self.assertEqual(policy._fundraising_mode, "prepare")
        self.assertFalse(policy._has_digging_tool(board))
        self.assertTrue(town_terminal.gather_fundraising(policy, board).missing_digger)

    def test_home_hands_the_shovel_into_the_reserve(self):
        policy, driver = self.restored(HOME_PAGE_ROW)
        board = self.boards[HOME_PAGE_ROW]
        shovel = home_shovel(policy)
        with reverted(), held_visit():
            chosen, reason, key = decide(policy, board, driver)
            self.assertEqual((chosen, reason), ("\x1b", QUEUE))
            self.assertEqual(policy._home_pending_item, policy._item_signature(shovel))
            post(policy, key)
            outside = self.boards[OUTSIDE_ROW]
            self.assertIsNone(outside.store)
            chosen, reason, _key = decide(policy, outside, driver)
        self.assertEqual(reason, WITHDRAW)
        self.assertTrue(chosen.startswith("5") and "p" in chosen, chosen)
        self.assertEqual(policy._home_atomic_withdraw_pending[2].name, SHOVEL)
        # The one answer: the reserve the open set's digger may use, and Home's digger counts.
        fresh, _ = self.restored(HOME_PAGE_ROW)
        self.assertEqual(town_pack_budget.mining_kit_reserve_use(fresh, board, shovel),
                         town_pack_budget.MINING_KIT_RESERVE_USE)
        self.assertTrue(fresh._home_digger_takeable(board, shovel))

    def test_the_carried_shovel_opens_the_mining_departure(self):
        policy, _ = self.restored(STOP_ROW)
        board = self.boards[STOP_ROW]
        pack = [*board.inventory, replace(home_shovel(policy), slot="")]
        letters = "abcdefghijklmnopqrstuvw"
        carried = replace(board, inventory=tuple(replace(item, slot=letters[index])
                                                 for index, item in enumerate(pack)))
        self.assertIs(town_terminal.verdict_fundraising(
            town_terminal.gather_fundraising(policy, carried)), town_terminal.ADMIT)
        with reverted(), held_visit(), contextlib.redirect_stdout(io.StringIO()):
            chosen = policy.choose_key(carried)
        self.assertTrue(chosen, policy.last_reason)
        self.assertFalse(policy.last_reason.startswith("town:blocked:"), policy.last_reason)
        self.assertEqual(policy._fundraising_mode, "prepare")


if __name__ == "__main__":
    unittest.main()
