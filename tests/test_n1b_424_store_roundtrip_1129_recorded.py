"""The buy order names only a ware the purse pays for, and a shop settled by its fruitless rounds
stays settled for every route (n1-b life-424, MAINTAINABILITY.md 2-3).

Recorded (tests/extract_n1b_424_store_roundtrip_1129_fixture.py,
``n1b-424-store-roundtrip-1129``): the town-arrival checkpoint of 2026-11-29 21:14:09 (Klackon
Magic-Eater CL25, build bot-8ae816022, arrival turn 2242341), the first 380 of 712 journal rows,
replayed as the soak CLI ran (``--owner-retired-log-only --in-store-shop-ops``:
replay_town_arrival.cli_driver; without it the replay retires at row 34 where the live bot went
on).  The cross-town shopping trip reached town 1, where the Outpost return fare
(``_outpost_return_fare``, 500) is kept.  Row 22 bought a Word of Recall (227) at the Alchemist:
725 gold left, 225 above the fare.  From row 23 the ordinary buy order (``_next_purchase``) named
the next Word of Recall (227 at the Alchemist, 233 at the Temple) at ``_purchase_quantity`` 0:
the composer (``store_item_key``) refused it, the page composed nothing, and the cheaper wanted
Teleport (60, 14 of 15 carried) behind it was never read.  The observed-shop continuation summed
its own answer (quantity 0 against the kit reserve 0, no fare) and named every leave the buy's
continuation; the town plan's stop walked to the other shop: Temple and Alchemist alternated.
From row 371 (a discounted Recall bought, 554 gold, 54 above the fare) the Teleport alone was
wanted at quantity 0: the outside one-shot set ``shop:buy-teleport`` and composed nothing, and the
plan re-entered the Alchemist (shop:buy-teleport, shop:approach, continue-observed-shop) until the
loop-detected stop.  The 2026-11-28 round count settled each shop after two rounds, but in the
message-released refusal the plan's stop never reads.

The fix: (1) the order reads past a ware ``purchase_funded`` (the composer's own test) refuses;
(2) the observed-shop continuation is that order's answer; (3) the round count's settlement is
the visit's own ledger, read by every route (``_store_settled_for_visit``), released only by more
gold or a shelf that can have turned over.

Rows 0-22 replay through the public ``choose_key`` with the fix (they reproduce); all 380 rows
reproduce with the fix reverted.  DECLARED CONSTRUCTED: the Teleport purchase's reply (row-23 page
with the Teleport stack +1 and the gold less 60, then the row-24 outside board at the Alchemist's
entrance with that pack).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot.latch_onset_capture import checkpoint_bytes, restore_checkpoint_bytes
from hengbot.model import STORE_ALCHEMIST, STORE_TEMPLE
from hengbot.policy import HengbotPolicy, staged_prompt_chain_matches
from hengbot.policy_shop import OBSERVED_WITHOUT_OPERATION_LIMIT
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-424-store-roundtrip-1129"
PAGE_ROW, OUTSIDE_ROW = 23, 24       # the Alchemist page after the Recall; the board outside
TELEPORT_ROW, TELEPORT_OUTSIDE = 376, 377  # the Alchemist page at 554 gold; the board outside
LAST_ROW = 379
FARE = 500
TELEPORT_LETTER, TELEPORT_PRICE = "h", 60
CONTINUE = "town-progress-invariant:continue-observed-shop"
LEAVE = ("\x1b", "shop:observe-and-leave")
ROUND_TRIP = {CONTINUE, "shop:travel", "shop:buy-teleport", "shop:approach"}


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def decide(policy, board, driver):
    driver.visit_before = __import__("copy").copy(policy._store_visit)
    with contextlib.redirect_stdout(io.StringIO()) as out:
        chosen = policy.choose_key(board)
        reason = policy.last_reason
        key = driver(policy, board, chosen)
    return chosen, reason, key, out.getvalue()


def unfunded_named():
    """Revert of (1) and (2): the order names a ware whatever the purse pays."""
    return mock.patch("hengbot.policy_shop.purchase_funded", lambda *_a: True)


def no_settlement():
    """Revert of (3): the round count's settlement answers no route."""
    return mock.patch.object(HengbotPolicy, "_store_settled_for_visit", lambda *_a: False)


def replay(scratch, *patches, through=LAST_ROW, saved=()):
    """Decide rows 0..``through`` posting the recorded key, as the soak CLI did; (decided rows,
    journal, boards, {row: checkpoint before deciding it})."""
    with contextlib.ExitStack() as stack:
        for patch in patches:
            stack.enter_context(patch)
        driver = cli_driver(scratch)
        policy, journal, steps = load(FIXTURE, scratch, driver=driver)
        decided, boards, checkpoints = [], {}, {}
        for row, (recorded, supply) in enumerate(steps):
            if row > through:
                break
            board = supply()
            boards[row] = board
            if row in saved:
                checkpoints[row] = (checkpoint_bytes(policy), driver.visit_before)
            with contextlib.redirect_stdout(io.StringIO()):
                chosen = policy.choose_key(board)
                reason = policy.last_reason
                key = driver(policy, board, chosen)
            decided.append((chosen, reason))
            post(policy, key)
        return decided, journal, boards, checkpoints


class StoreRoundTrip424RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = TemporaryDirectory()
        root = Path(cls.scratch.name)
        for name in ("revert", "fix", "counted"):
            (root / name).mkdir()
        cls.revert, cls.journal, cls.boards, cls.checkpoints = replay(
            root / "revert", unfunded_named(), no_settlement(),
            saved=(PAGE_ROW, TELEPORT_ROW))
        cls.fix, _, _, _ = replay(root / "fix", through=PAGE_ROW - 1)
        cls.counted, _, _, _ = replay(root / "counted", unfunded_named(), through=PAGE_ROW + 12)
        cls.driver_root = root

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def recorded(self, row):
        return self.journal[row]["key"], self.journal[row]["reason"]

    def restored(self, row):
        checkpoint, visit_before = self.checkpoints[row]
        policy = restore_checkpoint_bytes(HengbotPolicy, checkpoint)
        driver = cli_driver(self.driver_root)
        driver.visit_before = visit_before
        return policy, driver

    def test_the_reverted_replay_follows_the_record(self):
        self.assertEqual([row for row, decided in enumerate(self.revert)
                          if decided != self.recorded(row)], [])
        self.assertEqual(self.fix, [self.recorded(row) for row in range(PAGE_ROW)])
        page = self.boards[PAGE_ROW]
        self.assertEqual((page.store.store_type, page.player.gold), (STORE_ALCHEMIST, 725))
        policy, _ = self.restored(PAGE_ROW)
        self.assertEqual(policy._outpost_return_fare(page), FARE)
        with unfunded_named():
            recall = policy._next_purchase(page)
        self.assertTrue(recall.is_recall_scroll)
        self.assertEqual(policy._purchase_quantity(page, recall), 0)
        self.assertTrue(policy._next_purchase(page).is_teleport_scroll)
        # The record's tail: the two shops alternate, then the Teleport round trip.
        tail = {self.recorded(row)[1] for row in range(PAGE_ROW + 2, LAST_ROW + 1)}
        self.assertLessEqual(tail - {"shop:in-store-buy", "shop:in-store-done",
                                     "shop:observe-and-leave"}, ROUND_TRIP)

    def test_the_teleport_behind_the_unfunded_recall_is_bought(self):
        policy, driver = self.restored(PAGE_ROW)
        page = self.boards[PAGE_ROW]
        chosen, reason, key, _ = decide(policy, page, driver)
        self.assertEqual((chosen, reason), (f"p{TELEPORT_LETTER}1\r\r", "shop:in-store-buy"))
        post(policy, key)
        bought = replace(
            page, turn=page.turn + 3,
            inventory=tuple(replace(item, count=item.count + 1) if item.is_teleport_scroll
                            else item for item in page.inventory),
            player=replace(page.player, gold=page.player.gold - TELEPORT_PRICE))
        chosen, reason, key, _ = decide(policy, bought, driver)
        self.assertEqual((chosen, reason), ("\x1b", "shop:in-store-done"))
        post(policy, key)
        outside = self.boards[OUTSIDE_ROW]
        outside = replace(outside, turn=bought.turn + 3, inventory=bought.inventory,
                          player=replace(outside.player, gold=bought.player.gold))
        chosen, reason, key, _ = decide(policy, outside, driver)
        # Neither shop composes a Recall above the fare: the visit returns, no round trip.
        self.assertEqual(reason, "fixedquest:prepare-return")
        self.assertTrue(key.startswith("\x1b`"), key)
        self.assertNotIn(policy._shopping_approach_store_type, (STORE_TEMPLE, STORE_ALCHEMIST))

    def test_the_unfunded_teleport_page_leaves_and_is_not_reentered(self):
        policy, driver = self.restored(TELEPORT_ROW)
        page = self.boards[TELEPORT_ROW]
        self.assertEqual(self.recorded(TELEPORT_ROW), ("\x1b", CONTINUE))
        self.assertEqual(page.player.gold - FARE, 54)
        chosen, reason, key, _ = decide(policy, page, driver)
        self.assertEqual((chosen, reason), ("\x1b", "shop:observe-and-leave"))
        post(policy, key)
        self.assertEqual(self.recorded(TELEPORT_OUTSIDE), ("7", "shop:buy-teleport"))
        chosen, reason, key, _ = decide(policy, self.boards[TELEPORT_OUTSIDE], driver)
        self.assertNotIn(reason, ROUND_TRIP)
        self.assertFalse(reason.startswith("town:blocked"), reason)
        self.assertTrue(key, reason)

    def test_the_settlement_alone_ends_the_alternation(self):
        # (1)-(2) reverted, (3) kept: the record's alternation until each shop's
        # OBSERVED_WITHOUT_OPERATION_LIMIT-th fruitless round, then no route walks back in.
        first = next(row for row, decided in enumerate(self.counted)
                     if decided != self.recorded(row))
        settled = {}
        for row in range(PAGE_ROW + 1, first + 1):
            board = self.boards[row]
            if board.store is not None:
                settled[board.store.store_type] = settled.get(board.store.store_type, 0) + 1
        self.assertEqual(settled, {STORE_TEMPLE: OBSERVED_WITHOUT_OPERATION_LIMIT,
                                   STORE_ALCHEMIST: OBSERVED_WITHOUT_OPERATION_LIMIT - 1})
        self.assertEqual(self.counted[first], LEAVE)
        # The Temple settled at ``first``; the walk to the Alchemist (recorded), its settling
        # round, then the next outside board.
        outside = first + 3
        self.assertEqual(self.counted[outside - 1], LEAVE)
        chosen, reason = self.counted[outside]
        self.assertNotIn(reason, ROUND_TRIP)
        self.assertFalse(reason.startswith("town:blocked"), reason)
        self.assertTrue(chosen, reason)


if __name__ == "__main__":
    unittest.main()
