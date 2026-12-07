"""n1-a life-546: the full Home makes head-room by its fates, not one entry per deposit.

The same visit as tests/test_n1a_546_equipment_home_terminal_1201_recorded.py (fixture
``n1a-546-equipment-home-terminal-1201``: Rogue Lv50, 2026-12-01 17:36-17:37, the Home at 240 of
240 entries, the pack at 19 of 23 slots, 176.9 of 185.0 lb).  Measured over the life's town visits
of 13:19-17:37 (39 visits): the Home stood at 237-240 entries on every one, the full-Home relief
ran in 16 of them, freeing one entry per blocked deposit, and the cap tidy (home_cap, the owner's
「200件（空き40）」) took one ware in 4.5 hours.  At the stop the fates kept 238 of 239 entries.

The fixes, each asserted here on the recorded boards through the policy the visit replays to:

1. The Home is one Home for every town (store/cmd-store.cpp:43,52): the last Home page's
   240/240 is read in the next town of the Black Market tour (policy_home
   ``_home_capacity_fact``), so the optimizer plans no swap whose deposit the full Home refuses
   (recorded step 60: the boot swap's walk to the Home; the boots came off at step 61 and the
   deposit was refused at step 62).
2. A deposit that joins a Home stack takes no entry (home_cap ``deposit_needs_entry``,
   store/store.cpp:111-149): the 4 Potions of Speed bought in the Black Market (step 84) join
   the Home's stack of 15, and no relief begins for them (recorded step 85 began one).
3. A Home chest, and unidentified gear the sensing called average (no ego, no artifact, no
   plus), are sold (or destroyed with no price) instead of kept or waiting for identification
   (item_fate ``settled_at_home`` / ``sensed_plain``, owner 2026-11-22).
4. The cap tidy runs with the pack at its reserve floor, one ware a batch carried to the next
   store (home_cap ``begin`` / ``batch_grows``, the round trip), and a full Home whose fates
   release the entries its deposits need is tidied to the cap first (``begin_for_full_home``).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import dataclasses
import io
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import home_cap, home_supply_cap, item_fate
from hengbot.model import TVAL_CHEST
from hengbot.policy import staged_prompt_chain_matches
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-equipment-home-terminal-1201"
# DECLARED CONSTRUCTED (2026-12-03, meal.py): on step 26 (turn 10712455, hungry) the recorded visit ate
# the pack's first food, a Ration ('Ed', 5000); the meal now eats the strongest that fits, the
# Elvish Waybread ('Ee', 7500, the whole meal in one bite).  The replay posts the recorded 'Ed'.
MEAL_STEP, MEAL_ROW = 26, ("Ee", "town:eat-before-travel")
DUMP_FILE = "character-dump-step48.txt.xz"
DUMP_STEP = 48
# The last recorded board before the boot swap (town 1, outside, the cross-town tour's leg).
TOUR_STEP = 59
SWAP_STEP = 60
BUY_STEP, RELIEF_STEP = 84, 85
SPEED = "スピードの薬 {75%引き}"


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def _reserve_bound_batch(policy, snapshot, relief):
    """home_cap.batch_grows before 2026-12-01: no take while the pack sits at its reserve."""
    return bool(relief.remaining > 0 and not item_fate.home_take_blocked(snapshot)
                and not policy._inventory_overweight(snapshot))


def quiet(call):
    with contextlib.redirect_stdout(io.StringIO()):
        return call()


class HomeHeadroom546Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with TemporaryDirectory() as scratch:
            driver = cli_driver(Path(scratch))
            policy, _journal, steps = load(FIXTURE, Path(scratch), driver=driver)
            cls.recorded = [recorded for recorded, _supply in steps]
            board = steps[0][1]()
            cls.arrival = (board, quiet(lambda: driver(policy, board, policy.choose_key(board))),
                           policy.last_reason, policy._home_full_relief, policy)
        cls.rows = []
        with TemporaryDirectory() as scratch,                 mock.patch.object(item_fate, "settled_at_home", return_value=None),                 mock.patch.object(item_fate, "sensed_plain", return_value=False),                 mock.patch.object(home_cap, "batch_grows", _reserve_bound_batch),                 mock.patch.object(home_supply_cap, "begins_with", return_value=False),                 mock.patch.object(home_supply_cap, "sheds", return_value=False),                 mock.patch.object(home_supply_cap, "past_keep", return_value=False):
            # DECLARED CONSTRUCTED: the Home fates and the tidy's batch bound as recorded (the
            # arrival's tidy take, asserted above, leaves the recorded path at once), and no
            # supply cap (supervisor 2026-12-07, home_supply_cap: the Home's 240 would begin a
            # tidy of the Speed potions' surplus at the arrival), so the replay follows the
            # recorded visit to the tour and the swap.
            driver = cli_driver(Path(scratch))
            policy, _journal, steps = load(FIXTURE, Path(scratch), driver=driver)
            for index, (recorded, supply) in enumerate(steps[:SWAP_STEP + 1]):
                board = supply()
                if index == SWAP_STEP:
                    cls.tour_policy = copy.deepcopy(policy)
                key = quiet(lambda: driver(policy, board, policy.choose_key(board)))
                cls.rows.append((index, recorded, board, key, policy.last_reason,
                                 policy._equipment_transaction_session))
                if index < SWAP_STEP:
                    post(policy, recorded["key"])
                if index == DUMP_STEP:
                    Path(policy._character_dump_path).write_bytes(
                        lzma.decompress((FIXTURE / DUMP_FILE).read_bytes()))
            cls.swap_policy = policy
            cls.tour_board = cls.rows[TOUR_STEP][2]
            cls.relief_board = steps[RELIEF_STEP][1]()

    def test_the_arrival_tidies_the_full_home_to_its_cap(self):
        """The Home of 240 stands 40 over its cap; the tidy takes a sensed-average ware first."""
        self.assertEqual(self.recorded[0]["reason"], "town:recover")
        board, key, reason, relief, policy = self.arrival
        self.assertEqual(len(board.inventory), 17)
        self.assertIsNotNone(relief)
        self.assertTrue(relief.cap)
        self.assertEqual(relief.remaining, 40)
        self.assertIsNotNone(relief.sale, reason)
        self.assertIn("{並}", relief.sale[0][0])
        taken = next(item for item in policy._home_knowledge_items
                     if policy._item_signature(item) == relief.sale[0])
        self.assertTrue(home_cap.sheds(policy, board, taken))
        self.assertTrue(key, reason)
        self.assertFalse(reason.startswith("town:blocked"), reason)

    def test_the_visit_replays_as_recorded_to_the_tour(self):
        for index, recorded, _board, key, reason, _session in self.rows[:SWAP_STEP]:
            with self.subTest(step=index):
                if index == MEAL_STEP:
                    self.assertEqual((recorded["key"], recorded["reason"]),
                                     ("Ed", "town:eat-before-travel"))
                    self.assertEqual((key, reason), MEAL_ROW)
                    continue
                self.assertEqual((key, reason), (recorded["key"], recorded["reason"]))

    def test_the_full_home_is_read_in_the_next_town_and_no_swap_starts(self):
        self.assertEqual(self.recorded[SWAP_STEP]["reason"], "equipment-transaction:travel-home")
        _index, _recorded, board, _key, reason, session = self.rows[SWAP_STEP]
        self.assertNotEqual(board.town_id, self.tour_board.town_id)
        self.assertTrue(self.swap_policy._home_is_full(board))
        self.assertEqual(self.swap_policy._home_capacity_fact(), (240, 240))
        self.assertIsNone(session)
        self.assertFalse(reason.startswith("equipment-transaction:"), reason)

    def test_chests_and_sensed_average_gear_are_shed(self):
        policy, board = copy.deepcopy(self.tour_policy), self.tour_board
        home = policy._home_knowledge_items
        chests = [item for item in home if item.tval == TVAL_CHEST]
        plain = [item for item in home if item_fate.sensed_plain(item)]
        self.assertEqual((len(home), len(chests), len(plain)), (240, 5, 8))
        fates = {item.name: quiet(lambda item=item: item_fate.fate(policy, board, item, item_fate.SHELF))
                 for item in (*chests, *plain)}
        for item in chests:
            self.assertEqual(fates[item.name], item_fate.SELL, item.name)
        # The three Q34-tagged pieces stay (item_need quest-tagged); the other five are sold.
        sold = [item.name for item in plain if fates[item.name] == item_fate.SELL]
        self.assertEqual(len(sold), 5, fates)
        self.assertTrue(all("Q34" not in name for name in sold))
        self.assertGreaterEqual(quiet(lambda: home_cap.shed_count(policy, board)), 11)

    def test_a_deposit_that_joins_a_home_stack_begins_no_relief(self):
        self.assertEqual(self.recorded[BUY_STEP]["reason"], "shop:in-store-buy")
        self.assertEqual(self.recorded[RELIEF_STEP]["reason"], "home:full-queue-surplus-withdraw")
        # DECLARED CONSTRUCTED: the step-85 board is asked of the policy replayed to the tour
        # (the replay of the fixed policy leaves the recorded path at step 60).
        policy, board = copy.deepcopy(self.tour_policy), self.relief_board
        deposit = quiet(lambda: policy._find_home_deposit(board))
        self.assertEqual((deposit.name, deposit.count), (SPEED, 14))
        batch = quiet(lambda: policy._home_deposit_batch(board, deposit))
        self.assertEqual([(item.name, count) for item, count in batch], [(SPEED, 4)])
        self.assertIn(15, [item.count for item in policy._home_knowledge_items if item.name == SPEED])
        self.assertFalse(home_cap.deposit_needs_entry(policy, board, deposit, 4))
        self.assertTrue(home_cap.deposit_needs_entry(policy, board, deposit, 85))
        quiet(lambda: policy._home_full_relief_begins(board))
        relief = policy._home_full_relief
        self.assertTrue(relief is None or (relief.cap and not relief.deposits), relief)

    def test_the_cap_tidy_takes_a_ware_with_the_pack_at_its_reserve(self):
        # DECLARED CONSTRUCTED: the visit's tidy is reopened (it ended before the tour) to ask
        # the full Home's answer on the tour board; the pack holds 19 of 23 slots.
        policy, board = copy.deepcopy(self.tour_policy), self.tour_board
        self.assertTrue(item_fate.home_take_blocked(board))
        home_cap._state(policy)["ended"] = None
        # The tour board's boot swap is open equipment work, which the tidy waits for
        # (home_cap.equipment_work_open, 2026-12-01 n1-a life-546 23:48): asked as if it were done.
        with mock.patch.object(home_cap, "equipment_work_open", return_value=False):
            self.assertTrue(quiet(lambda: home_cap.begin_for_full_home(policy, board, 1)))
            relief = policy._home_full_relief
            self.assertTrue(relief.cap)
            self.assertEqual(relief.remaining, 40)
            quiet(lambda: policy._home_full_relief_key(board))
        relief = policy._home_full_relief
        self.assertIsNotNone(relief, policy.last_reason)
        self.assertIsNotNone(relief.sale, policy.last_reason)
        self.assertEqual(relief.round_trip, relief.sale[0])
        taken = next(item for item in policy._home_knowledge_items
                     if policy._item_signature(item) == relief.sale[0])
        self.assertTrue(home_cap.sheds(policy, board, taken))


if __name__ == "__main__":
    unittest.main()
