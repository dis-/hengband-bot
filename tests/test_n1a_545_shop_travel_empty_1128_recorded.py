"""A shed the store cannot sell leaves the page and departs, never an empty key (n1-a life-545,
MAINTAINABILITY.md 2-3).

Recorded (tests/extract_n1a_545_shop_travel_empty_1128_fixture.py,
``n1a-545-shop-travel-empty-1128``): the town-arrival checkpoint of 2026-11-28 08:42:10 (Amberite
Rogue CL38, build bot-b3b1efe59, arrival turn 7149782), 200 rows.  Row 197 stepped off the
entrance at the town end; the town end's weight rescue (departure_rescues ``overweight-give-way``,
overweight_departure ``relief_spent_key``, 24cfaaf12) found 198.4 lb on a 165.0 lb limit, 0.5 lb
over the 197.9 lb that costs no speed (player-speed.cpp:43-51), every stack retained
(``retained-only``), so it opened the relief and shed 3 of the 8 Hard Biscuits (the cheapest
reserved weight, ``shed_candidates``) to the General Store.  Row 198 travelled there; on row 199,
inside the store, the sale composed nothing -- the reservation refuses a sale of the reserved
food (``store_item_key`` -> None, ``_batch_sale_entry`` None, ``_batch_sell_key`` ``""``) -- and
``_overweight_surplus_sale_key`` returned that ``""``: the driver halted with no-key-exhausted.

The fix: an uncomposable shed sale gives way with ``force`` (what cannot be shed departs, the
2026-11-27 rule) and leaves the page.

Every row is replayed through the public ``choose_key`` posting the recorded key.  Rows from 9 on
do not all reproduce: the equipment search runs under a wall-clock budget
(equipment_optimizer ``timeout_seconds``), so its plan differs between machines and runs; those
rows are listed, not asserted.  Rows 198 and 199 reproduce (the travel and the empty key) with
the weight answers of before 2026-12-04 (test_n1a_546_weight_halt_1204_recorded ``reverted``:
every reserved quantity counted as shed); the store-page tests read that replay.

2026-12-04 (n1-a life-546): the relief counts only the shed its disposal composes, so the biscuits
are no shed at all.  The replay with today's answers gives way at row 80 (170.3 lb on 170.0 lb, no
speed lost, nothing composable to shed); the limit later falls to 165.0 lb, and the waiver lapses
because the same load now costs a speed (overweight_departure ``waived_speed_holds``): row 198
gives way with ``force`` (nothing-to-shed, 198.4 lb on 165.0 lb) and departs without the walk.

DECLARED CONSTRUCTED: the departure after the page is left is read on the recorded row-198 board
(the outside board the travel left from; the store page has no town map).

Held at the recorded rod keepers (tests/support/whole_rod_stacks.py, DECLARED CONSTRUCTED): the
character carries 4 Rods of Teleport Other and 6 Rods of Detection, past the keepers' counts of
2026-12-11 (1 and 3); under them the rods are surplus that the relief sells first, which is
tests/test_n1a_546_rod_hoard_1211_recorded.py's subject, not this one's.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import overweight_departure
from hengbot.latch_onset_capture import checkpoint_bytes, restore_checkpoint_bytes
from hengbot.policy import HengbotPolicy, staged_prompt_chain_matches
from hengbot.policy_constants import LEAVE_STORE_KEY
from support.town_arrival_fixture import load
from support import whole_rod_stacks
from test_n1a_546_weight_halt_1204_recorded import reverted

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-545-shop-travel-empty-1128"
TRAVEL_ROW, STOP_ROW = 198, 199
TRAVEL = ("\x1b`n!.", "shop:travel")
STOP = ("", "shop:travel")
GENERAL_STORE = 0
# The recall read, or (since 2026-11-28, wand_tower_recharge) the Tower trip the recall read starts
# first: this arrival (at Morivant) carries empty Staves of *Destruction* the stay recharges.
DEPARTURES = ("town:recall-to", "town:wand-recharge:")


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def decide(policy, board):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        key = policy.choose_key(board)
    return key, policy.last_reason, out.getvalue()


def replay(scratch, patches=()):
    """(journal, decided rows, followed flags, {row: (checkpoint, board)}, {row: printed}) of every
    recorded row, under ``patches`` (context managers)."""
    decided, followed, saved, printed = [], [], {}, {}
    with contextlib.ExitStack() as stack:
        for patch in patches:
            stack.enter_context(patch)
        policy, journal, steps = load(FIXTURE, Path(scratch))
        for row, (recorded, supply) in enumerate(steps):
            board = supply()
            if row in (TRAVEL_ROW, STOP_ROW):
                saved[row] = (checkpoint_bytes(policy), board)
            key, reason, out = decide(policy, board)
            if row in (TRAVEL_ROW, STOP_ROW):
                printed[row] = (out, getattr(policy, overweight_departure.NAME, None))
            decided.append((key, reason))
            followed.append((key, reason) == (recorded["key"], recorded["reason"]))
            post(policy, recorded["key"])
    return journal, decided, followed, saved, printed


class ShopTravelEmpty545RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = TemporaryDirectory()
        # The weight answers of before 2026-12-04: the recorded travel and empty key.
        journal, cls.decided, cls.followed, saved, _ = replay(
            Path(cls.scratch.name) / "old", (reverted(),))
        cls.recorded = {row: (journal[row]["key"], journal[row]["reason"])
                        for row in (TRAVEL_ROW, STOP_ROW)}
        cls.outside_board = saved[TRAVEL_ROW][1]
        cls.stop_checkpoint, cls.stop_board = saved[STOP_ROW]
        # Today's answers, and today's with the waiver's speed lapse patched out.
        _, cls.fixed, cls.fixed_followed, _, cls.fixed_printed = replay(
            Path(cls.scratch.name) / "fixed")
        _, cls.no_lapse, _, _, cls.no_lapse_printed = replay(
            Path(cls.scratch.name) / "no-lapse",
            (mock.patch.object(overweight_departure, "waived_speed_holds",
                               lambda held, weight, raw: True),))

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def test_the_relief_departs_before_the_walk(self):
        """Today's answers: row 198 gives way with force (no composable shed) and departs."""
        key, reason = self.fixed[TRAVEL_ROW]
        self.assertTrue(key, reason)
        self.assertNotIn("blocked", reason)
        self.assertIn("depart", reason)
        out, waiver = self.fixed_printed[TRAVEL_ROW]
        self.assertIn("<overweight-departure-waived> cause=nothing-to-shed weight=1984 "
                      "limit=1650 allowed=2309 forced=True", out)
        self.assertEqual((waiver["weight"], waiver["limit"], waiver["cause"]),
                         (1984, 1650, "nothing-to-shed"))
        # As in the whole-visit test: rows the replay follows decide no empty key.
        self.assertEqual([row for row, (key, _) in enumerate(self.fixed[:STOP_ROW])
                          if not key and self.fixed_followed[row]], [])

    def test_a_waiver_lapses_when_the_limit_falls(self):
        """Without the speed lapse the row-80 waiver (170.3 lb on 170.0 lb, 203.9 lb allowed) still
        holds 198.4 lb on the 165.0 lb limit: one speed lost, nothing answers the weight."""
        _out, waiver = self.no_lapse_printed[TRAVEL_ROW]
        self.assertEqual((waiver["weight"], waiver["limit"], waiver["allowed"]), (1703, 1700, 2039))
        self.assertNotIn("depart", self.no_lapse[TRAVEL_ROW][1])
        self.assertNotIn("overweight-departure-waived", self.no_lapse_printed[TRAVEL_ROW][0])

    def test_the_recorded_rows(self):
        self.assertEqual(self.recorded[TRAVEL_ROW], TRAVEL)
        self.assertEqual(self.recorded[STOP_ROW], STOP)
        self.assertEqual(self.decided[TRAVEL_ROW], TRAVEL)

    def test_the_whole_visit_decides_no_empty_key(self):
        self.assertEqual(len(self.decided), STOP_ROW + 1)
        # Rows the replay follows (the drifted ones are the equipment search's wall-clock budget,
        # module docstring) decide no empty key, and the stop row does not either.
        self.assertEqual([row for row, (key, _) in enumerate(self.decided)
                          if not key and self.followed[row] and row != STOP_ROW], [])
        self.assertTrue(self.decided[STOP_ROW][0])

    def test_the_shed_is_reserved_food_over_the_tolerated_weight(self):
        policy, board = restore_checkpoint_bytes(HengbotPolicy, self.stop_checkpoint), self.stop_board
        self.assertEqual(board.store.store_type, GENERAL_STORE)
        weight, limit = policy._inventory_weight(board), policy._inventory_weight_limit(board)
        self.assertEqual((weight, limit, overweight_departure.tolerated_weight(limit)),
                         (1984, 1650, 1979))
        self.assertEqual(policy._weight_relief_selection(board).route, "retained-only")
        pending = policy._overweight_surplus_disposal["pending"]
        self.assertEqual((pending["count"], pending["mode"], pending["posted"]), (3, "sale", False))
        item = next(item for item in board.inventory
                    if policy._sale_item_identity(item) == pending["identity"])
        self.assertEqual(policy._retention_surplus(board, item), 0)

    def test_the_stop_board_leaves_the_store_and_departs(self):
        with reverted():
            policy = restore_checkpoint_bytes(HengbotPolicy, self.stop_checkpoint)
            key, reason, out = decide(policy, self.stop_board)
            self.assertEqual((key, reason), (LEAVE_STORE_KEY, "shop:leave-overweight-surplus"))
            self.assertIn("<overweight-departure-waived> cause=shed-sale-uncomposable weight=1984 "
                          "limit=1650 allowed=2309 forced=True", out)
            self.assertFalse(policy._inventory_overweight(self.stop_board))
            post(policy, key)
            reasons = []
            for _ in range(4):
                key, reason, _ = decide(policy, self.outside_board)
                self.assertTrue(key, reason)
                reasons.append(reason)
                post(policy, key)
                if reason.startswith(DEPARTURES):
                    break
            self.assertTrue(reasons[-1].startswith(DEPARTURES), reasons)
            self.assertFalse(any("blocked" in reason for reason in reasons), reasons)
        # Today's answers on the same page: a key, never a stop.
        key, reason, _ = decide(restore_checkpoint_bytes(HengbotPolicy, self.stop_checkpoint),
                                self.stop_board)
        self.assertTrue(key, reason)
        self.assertNotIn("blocked", reason)

    def test_revert_the_uncomposable_sale_returns_the_empty_key(self):
        policy = restore_checkpoint_bytes(HengbotPolicy, self.stop_checkpoint)
        with reverted(), mock.patch.object(overweight_departure, "sale_uncomposed",
                                           lambda _key: False):
            key, reason, _ = decide(policy, self.stop_board)
        self.assertEqual((key, reason), STOP)


def setUpModule():
    # The rod keepers the visit was recorded with (module docstring).
    unittest.addModuleCleanup(whole_rod_stacks.patches().close)


if __name__ == "__main__":
    unittest.main()
