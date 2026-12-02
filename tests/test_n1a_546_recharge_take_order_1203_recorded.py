"""n1-a life-546: the empty *Destruction* staves for the Tower recharge wait for the visit's mandatory
purchases (supervisor 2026-12-03).

n1-a life-546 (Rogue Lv50, staves used from the pack; owner 2026-11-28 「盗賊が破壊の杖をチャージして
使い回せるようにして」) came back from Angband 84F on 2026-12-02 20:39 with 8 of 11 Word of Recall and
8 of 10 Cure Critical Wounds.  On the Home page of row 12 (fixture ``n1a-546-recall-ready-1202``,
tests/extract_n1a_546_recall_ready_1202_fixture.py) the catalogue shortage bound the Home's three
0-charge staves for the planned Tower recharge (destruction_means ``home_recharge_take``), and row 13
took them (``5 pt3``): the pack's staff stack became 4 x 0 and its weight 1669 -> 1819 (limit 1750)
before either supply was bought.  The trip itself runs at the recall read and never ran.

The fix: the take waits while the visit's mandatory purchases still need the room
(destruction_means ``home_recharge_take_now``, town_pack_budget ``take_leaves_purchase_room``: the
take's slots and weight together with the purchases' through ``permits`` and the one weight answer),
and the Home staves are taken only when the trip's gold margin pays for their recharge too
(``home_take_paid``); otherwise they stay at Home and the carried staff is still recharged.

DECLARED CONSTRUCTED: on main the replay leaves the recording at row 3 (the 2026-12-02 equipment
transaction changes compose another deposit), so ``choose_key`` on the row-12 board answers that
transaction and never reaches the Home close.  The tests ask the Home close's own entry,
``_queue_home_catalogue_shortages(board, departure_blocking_only=True)`` (policy.py's Home branch of
``choose_key``), on the row-12 board with the policy replayed to it (recorded keys posted).  The
"after the purchases" board is row 12 with the two supply stacks raised to their targets; the
"gold" boards are that one with the gold set just above, and two staves below, the trip's line.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import destruction_means, morivant_tower, town_pack_budget, wand_tower_recharge
from hengbot.latch_onset_capture import checkpoint_bytes, restore_checkpoint_bytes
from hengbot.policy import HengbotPolicy, staged_prompt_chain_matches
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-recall-ready-1202"
QUEUE_ROW = 12
QUEUE = "home:queue-catalogue-shortage"
TAKE = ("5 pt3\r\x1b", "home:atomic-withdraw")


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def reverted():
    """The fix reverted: the planned take is made whatever the purchases still need."""
    return mock.patch.object(destruction_means.Means, "home_recharge_take_now",
                             destruction_means.Means.home_recharge_take)


class RechargeTakeOrder546Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with TemporaryDirectory() as scratch:
            driver = cli_driver(Path(scratch))
            policy, cls.journal, steps = load(FIXTURE, Path(scratch), driver=driver)
            for row, (recorded, supply) in enumerate(steps):
                board = supply()
                if row == QUEUE_ROW:
                    cls.board = board
                    cls.checkpoint = checkpoint_bytes(policy)
                    break
                with contextlib.redirect_stdout(io.StringIO()):
                    driver(policy, board, policy.choose_key(board))
                post(policy, recorded["key"])
        policy = cls.restored()
        cls.staff = next(item for item in policy._home_knowledge_items
                         if destruction_means.is_staff(item))
        stocked = []
        for item in cls.board.inventory:
            if item.is_recall_scroll:
                item = replace(item, count=11)
            elif policy._store_item_is_supply(item, "cure"):
                item = replace(item, count=10)
            stocked.append(item)
        cls.stocked = replace(cls.board, inventory=tuple(stocked))

    @classmethod
    def restored(cls):
        return restore_checkpoint_bytes(HengbotPolicy, cls.checkpoint)

    def queue(self, board, *patches):
        policy = self.restored()
        with contextlib.ExitStack() as stack:
            for patch in patches:
                stack.enter_context(patch)
            bound = policy._queue_home_catalogue_shortages(board, departure_blocking_only=True)
        quantities = getattr(policy, "_home_pending_quantities", {}) or {}
        return bound, policy._home_pending_item, dict(quantities)

    def staff_taken(self, result):
        bound, pending, quantities = result
        if not (bound and pending == self.restored()._item_signature(self.staff)):
            return False, None
        # The quantities are keyed by the bare name (no inscription): the one bound stack's.
        self.assertEqual(len(quantities), 1)
        return True, next(iter(quantities.values()))

    def test_the_recording(self):
        self.assertEqual(self.journal[QUEUE_ROW]["reason"], QUEUE)
        self.assertEqual((self.journal[QUEUE_ROW + 1]["key"], self.journal[QUEUE_ROW + 1]["reason"]),
                         TAKE)
        self.assertEqual((self.staff.count, self.staff.charges), (3, 0))
        policy = self.restored()
        ledger = policy._supply_ledger(self.board, policy._planned_depth())
        self.assertEqual((ledger["recall"].count, ledger["recall"].required_departure), (8, 11))
        self.assertEqual((ledger["cure"].count, ledger["cure"].required_departure), (8, 10))

    def test_the_take_waits_for_the_purchases(self):
        policy = self.restored()
        means = destruction_means.Means(policy, self.board)
        # The trip stays planned and still covers the shortage (no staff is bought for it).
        self.assertTrue(means.recharge_planned)
        self.assertEqual(means.home_recharge_take(self.staff), 3)
        self.assertTrue(means.recharge_covers())
        # Word of Recall and Cure Critical Wounds: one new slot each, 3 x 0.5 + 2 x 0.4 lb.
        self.assertEqual(town_pack_budget.pending_purchases(policy, self.board), (2, 23))
        self.assertFalse(town_pack_budget.take_leaves_purchase_room(policy, self.board, self.staff, 3))
        self.assertEqual(means.home_recharge_take_now(self.staff), 0)
        self.assertEqual(self.staff_taken(self.queue(self.board)), (False, None))

    def test_revert_takes_the_staves_as_recorded(self):
        self.assertEqual(self.staff_taken(self.queue(self.board, reverted())), (True, 3))

    def test_after_the_purchases_the_staves_are_taken(self):
        policy = self.restored()
        self.assertEqual(town_pack_budget.pending_purchases(policy, self.stocked), (0, 0))
        self.assertEqual(destruction_means.Means(policy, self.stocked).home_recharge_take_now(self.staff), 3)
        self.assertEqual(self.staff_taken(self.queue(self.stocked)), (True, 3))

    def test_only_staves_the_gold_pays_for(self):
        policy = self.restored()
        per_staff = (morivant_tower.recharge_all_price(self.staff, morivant_tower.device_definitions())
                     // self.staff.count)
        self.assertEqual(per_staff, 3750)
        # The trip with the carried staff alone, then the Home staves' price on top.
        reserve = policy._full_departure_resupply_reserve(self.stocked)
        line = (morivant_tower.recharge_cost(self.stocked) + 2 * wand_tower_recharge.TOWN_TELEPORT_COST
                + reserve)
        paid = replace(self.stocked, player=replace(self.stocked.player, gold=line + 3 * per_staff))
        means = destruction_means.Means(policy, paid)
        self.assertEqual((means.home_take_units, means.home_take_paid), (3, 3))
        self.assertEqual(self.staff_taken(self.queue(paid)), (True, 3))
        # Two staves' price short: the Home staves stay, the carried staff is still recharged.
        short = replace(paid, player=replace(paid.player, gold=line + per_staff))
        means = destruction_means.Means(policy, short)
        self.assertEqual((means.home_take_paid, means.recharge_planned), (0, True))
        self.assertTrue(means.retained_for_recharge(next(
            item for item in short.inventory if destruction_means.is_staff(item))))
        self.assertEqual(self.staff_taken(self.queue(short)), (False, None))

if __name__ == "__main__":
    unittest.main()
