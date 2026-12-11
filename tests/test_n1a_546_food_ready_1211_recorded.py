"""Food is bought in the part of the shortage the forced step admits (n1-a life-546, MAINTAINABILITY.md 2).

Recorded (tests/extract_n1a_546_food_ready_1211_fixture.py, ``n1a-546-food-ready-1211``): the
town-arrival checkpoint of 2026-12-11 04:00:00 (Amberite Rogue Lv50, 14,469,092 gold, arrival turn
19492423), 25 journal rows.  Row 2 deposits at the full Home, rows 7-9 sell a Ring of Resist
Disenchantment, rows 13-14 buy 2 Word of Recall and 2 Teleportation, row 16 steps off the
Alchemist's entrance as the town end, row 17 opens the 1F mining cycle, rows 20-22 walk to the Home
for the cycle's Treasure Detection (the Home holds none; the walk was interrupted by the haste's
end, the travel prompt answered by the travel key's ``n`` and the Home page left by ESC), and
row 24 stops as town:blocked:survival:food_ready.  The General Store (store 0) was never entered.

The food: 9 Rations and 10 Hard Biscuits are 10 Rations' worth (food_supply); at the stop's speed
(+22, the Potion of Speed worn off) and the worn regeneration one dive eats 11, so the food is one
Ration below the dive's line (``food_supply.below_trip``) and the town end's food leaf is
mandatory (departure_leaf_classes TOP_UP below its line, not a PROVISIONS leaf: owner 2026-11-30).

Why nothing was bought: the pack weighs 326.7 lb on a 185.0 lb limit with nothing left to shed
(the forced give-way's waiver, 2026-11-27), and the one weight answer (overweight_departure
``addition_departs``, read by town_pack_budget ``purchase_fits``) admits only what stays in the
waived slowdown step (``forced_step_admits``, 2026-12-10), which ends at 332.9 lb.  The order asked
the whole shortage (10, later 9 Rations of 1.0 lb) at once, so the Rations were refused whole, the
General Store's remembered shelf (Rations at 3 gold) read as giving no operation
(``_shelf_evidence_skips_need``), and the food need was never filed on it.  6 Rations fit the step.

The answer is overweight_departure ``forced_step_units`` (n1-b life-450 2026-12-11, landed after
this stop on bot-c383c5f72): ``_purchase_quantity`` buys a stack the forced step cannot take whole
in the units it can, so the shelf reads as giving 6 Rations, the General Store is walked to and the
visit departs.  "Held off" below is that function returning the whole quantity (the build that
stopped).

Every row is replayed through the public ``choose_key`` with the fix held off and compared with the
record.  DECLARED CONSTRUCTED: the General Store's page is the remembered shelf the policy holds
(its shelf evidence) shown at the store's entrance, and the departure test adds the 6 Rations to the
stop board's carried stack.  The restored policies forget their shelf dry runs (``restored``).

Held at the recorded rod keepers (tests/support/whole_rod_stacks.py, DECLARED CONSTRUCTED): the
character carries 44 Rods of Teleport Other and 17 Rods of Detection, past the keepers' counts of
2026-12-11 (1 and 3); under them the rods are surplus that the relief sells first, which is
tests/test_n1a_546_rod_hoard_1211_recorded.py's subject, not this one's.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import dataclasses
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import food_supply, overweight_departure, town_pack_budget
from hengbot.latch_onset_capture import checkpoint_bytes, restore_checkpoint_bytes
from hengbot.model import STORE_GENERAL, TVAL_FOOD
from hengbot.policy import HengbotPolicy, staged_prompt_chain_matches
from support.town_arrival_fixture import load
from support import whole_rod_stacks

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-food-ready-1211"
STEP_OFF_ROW = 16
STOP_ROW = 24
STEP_OFF = ("9", "town:entrance-step-off:town:end-step-off")
STOP = ("5", "town:blocked:survival:food_ready")
SV_RATION = 35
RATIONS_ADMITTED = 6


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


@contextlib.contextmanager
def fix_held_off():
    """The order as recorded: the food's quantity is the whole shortage, whatever the weight."""
    with mock.patch.object(overweight_departure, "forced_step_units",
                           lambda policy, snapshot, item, quantity: quantity):
        yield


def general_store_page(policy, board):
    town = policy._effective_town_id(board)
    record = policy._in_store_attribute("_shelf_evidence")["pages"][(town, STORE_GENERAL)]
    return policy._shelf_page_after_trades(record)


def ration(page):
    return next(item for item in page.items if (item.tval, item.sval) == (TVAL_FOOD, SV_RATION))


class FoodReady546RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = TemporaryDirectory()
        policy, journal, steps = load(FIXTURE, Path(cls.scratch.name))
        cls.recorded = {row: (journal[row]["key"], journal[row]["reason"])
                        for row in (STEP_OFF_ROW, STOP_ROW)}
        cls.replayed = []
        cls.boards, cls.checkpoints = {}, {}
        with fix_held_off():
            for row, (recorded, supply) in enumerate(steps[:STOP_ROW + 1]):
                board = supply()
                if row in (STEP_OFF_ROW, STOP_ROW):
                    cls.boards[row], cls.checkpoints[row] = board, checkpoint_bytes(policy)
                key, reason, _ = decide(policy, board)
                cls.replayed.append(((key, reason), (recorded["key"], recorded["reason"])))
                post(policy, recorded["key"])

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def restored(self, row):
        """The policy at ``row``, its shelf dry runs forgotten: the checkpoint's cache holds the
        verdicts the held-off order gave for this very pack (keyed by the pack, not the code), and
        a deployed build starts a new process, whose policy holds none."""
        policy = restore_checkpoint_bytes(HengbotPolicy, self.checkpoints[row])
        policy._in_store_attribute("_shelf_evidence_cache").clear()
        return policy

    def setUp(self):
        self.assertEqual(self.recorded[STEP_OFF_ROW], STEP_OFF)
        self.assertEqual(self.recorded[STOP_ROW], STOP)

    def test_the_replay_follows_the_record_to_the_stop(self):
        unmatched = [row for row, (decided, recorded) in enumerate(self.replayed)
                     if decided != recorded]
        self.assertEqual(unmatched, [])

    def test_the_food_is_below_one_dive_and_the_weight_admits_six_rations(self):
        policy, board = self.restored(STOP_ROW), self.boards[STOP_ROW]
        player = board.player
        self.assertEqual((player.food_state, player.gold, player.speed), ("normal", 14474074, 132))
        self.assertEqual(food_supply.carried_rations(board.inventory), 10)
        self.assertEqual(food_supply.trip_rations(player), 11)
        self.assertTrue(food_supply.below_trip(player, board.inventory))
        self.assertFalse(policy._food_adequate(board))
        limit, weight = policy._inventory_weight_limit(board), policy._inventory_weight(board)
        self.assertEqual((weight, limit), (3267, 1850))
        self.assertEqual(overweight_departure.waiver_weight(limit, weight), 3329)
        self.assertFalse(overweight_departure.sheddable(policy, board))
        page = general_store_page(policy, board)
        ware = ration(page)
        self.assertEqual((ware.price, ware.weight), (3, 10))
        self.assertGreaterEqual(ware.count, 9)
        view = dataclasses.replace(board, store=page)
        self.assertFalse(town_pack_budget.weight_departs(policy, view, ware, 9))
        self.assertTrue(town_pack_budget.weight_departs(policy, view, ware, RATIONS_ADMITTED))
        self.assertEqual(overweight_departure.forced_step_units(policy, view, ware, 9),
                         RATIONS_ADMITTED)
        self.assertEqual(policy._purchase_quantity(view, ware), RATIONS_ADMITTED)
        with fix_held_off():
            self.assertEqual(policy._purchase_quantity(view, ware), 9)

    def test_the_town_end_walks_to_the_general_store(self):
        policy = self.restored(STEP_OFF_ROW)
        key, reason, _ = decide(policy, self.boards[STEP_OFF_ROW])
        self.assertEqual(reason, "shop:approach")
        self.assertEqual(policy._store_visit.store_type, STORE_GENERAL)
        self.assertTrue(key.startswith("\x1b`"), repr(key))

    def test_the_general_store_sells_six_rations(self):
        # DECLARED CONSTRUCTED: the remembered page at the General Store's entrance.
        policy, board = self.restored(STEP_OFF_ROW), self.boards[STEP_OFF_ROW]
        page = general_store_page(policy, board)
        key, reason, _ = decide(policy, board)
        self.assertEqual(reason, "shop:approach")
        post(policy, key)
        entrance = policy._town_map.store_position(STORE_GENERAL)
        at_entrance = dataclasses.replace(
            board, player=dataclasses.replace(board.player, position=entrance), messages=())
        inside = dataclasses.replace(at_entrance, store=page, turn=board.turn + 50)
        outside = dataclasses.replace(at_entrance, store=None, turn=board.turn + 60)
        again = dataclasses.replace(inside, turn=board.turn + 70)
        keys = []
        for view in (inside, outside, again):
            key, reason, _ = decide(policy, view)
            keys.append((key, reason))
            post(policy, key)
        self.assertEqual(keys[-1], (f"p{ration(page).letter}{RATIONS_ADMITTED}\r\r\x1b",
                                    "shop:one-shot-buy"), keys)

    def test_the_stop_board_walks_to_the_general_store(self):
        policy = self.restored(STOP_ROW)
        key, reason, _ = decide(policy, self.boards[STOP_ROW])
        self.assertNotEqual((key, reason), STOP)
        self.assertEqual(reason, "shop:approach")
        self.assertEqual(policy._store_visit.store_type, STORE_GENERAL)

    def test_with_the_six_rations_the_stop_board_departs(self):
        # DECLARED CONSTRUCTED: the stop board with the 6 Rations on the carried stack.
        policy, board = self.restored(STOP_ROW), self.boards[STOP_ROW]
        fed = dataclasses.replace(board, inventory=tuple(
            dataclasses.replace(item, count=item.count + RATIONS_ADMITTED)
            if (item.tval, item.sval) == (TVAL_FOOD, SV_RATION) else item
            for item in board.inventory))
        self.assertEqual(policy._inventory_weight(fed), 3327)
        self.assertTrue(policy._food_adequate(fed))
        key, reason, _ = decide(policy, fed)
        self.assertNotIn("blocked", reason)
        self.assertEqual(reason, "town:repetition-depart:recall")
        self.assertTrue(key.startswith("r"), repr(key))


def setUpModule():
    # The rod keepers the visit was recorded with (module docstring).
    unittest.addModuleCleanup(whole_rod_stacks.patches().close)


if __name__ == "__main__":
    unittest.main()
