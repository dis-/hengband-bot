"""n1-a life-546: the Zul trip's extra food no longer holds the ordinary dive in town.

n1-a life-546 (Rogue Lv50, HP 1129/1129, food "full", 19630 gold, 4 free pack slots) stopped in
town on 2026-12-01 22:22:43 (build bot-418f10bf4, turn 10808385) under
town:blocked:survival:food_ready.  It carried 10 Elvish Waybread {@0} (75000 food = 15 Rations'
worth); one dive eats 10 at its digestion (48 a 50-game-turn interval, food_supply
``trip_rations``) and the departure target is 11.  The character has a curable mutation, so the
Zul trip (owner 2026-11-07) is wanted and adds its own food (zul_trip ``extra_food_items``: 7) to
the target (18) -- and, until this fix, to the dive's adequacy line (policy ``_food_adequate``:
17).  The stores had too little; the trip waited for its food (zul_trip ``town_key`` asks
``_food_ready``); the town end read the food leaf below its line, a mandatory leaf; the 1F mining
cycle could not start; and the town end named the survival halt with a full stomach.

The halt is older than 574b811b2f (the restock change): ``_food_adequate`` has counted the trip's
extra since 2026-11-28.  The fix: the dive's adequacy is the dive's own line; the trip keeps its
own gate and is asked again on the next visit.

Fixture ``n1a-546-food-ready-halt-1201`` (tests/extract_n1a_546_food_ready_halt_1201_fixture.py):
the town-arrival checkpoint, the visit's 292 journal steps and the dump the game wrote for the
visit's last ``C`` dump (written after steps 237 and 279), replayed through the public
``choose_key`` with the live CLI's rewrites (replay_town_arrival.cli_driver).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import food_supply, home_cap, zul_trip
from hengbot.policy import staged_prompt_chain_matches
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-food-ready-halt-1201"
DUMP_FILE = "character-dump.txt.xz"
DUMP_STEPS = (237, 279)
STOP_STEP = 291
STOP = "town:blocked:survival:food_ready"


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


_BEGIN = home_cap.begin


def _session_bound_begin(policy, snapshot):
    """home_cap.begin as recorded: only a session in flight held the tidy off."""
    return policy._equipment_transaction_session is None and _BEGIN(policy, snapshot)


class FoodReadyHalt546Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = []
        # DECLARED CONSTRUCTED: the tidy's wait for open equipment work (2026-12-01, n1-a life-546
        # 23:48, home_cap.equipment_work_open) is held to the rule the visit was recorded with.
        with TemporaryDirectory() as scratch, mock.patch.object(
                home_cap, "equipment_work_open", return_value=False), mock.patch.object(
                home_cap, "begin", _session_bound_begin):
            driver = cli_driver(Path(scratch))
            policy, _journal, steps = load(FIXTURE, Path(scratch), driver=driver)
            for index, (recorded, supply) in enumerate(steps[:STOP_STEP + 1]):
                board = supply()
                if index == STOP_STEP:
                    with contextlib.redirect_stdout(io.StringIO()):
                        cls.food = policy._supply_ledger(board, policy._planned_depth())["food"]
                        cls.extra = zul_trip.extra_food_items(policy, board)
                        cls.adequate = policy._food_adequate(board)
                with contextlib.redirect_stdout(io.StringIO()):
                    key = driver(policy, board, policy.choose_key(board))
                cls.rows.append((index, recorded, board, key, policy.last_reason))
                if index < STOP_STEP:
                    post(policy, recorded["key"])
                if index in DUMP_STEPS:
                    Path(policy._character_dump_path).write_bytes(
                        lzma.decompress((FIXTURE / DUMP_FILE).read_bytes()))

    def test_the_visit_replays_as_recorded_to_the_stop(self):
        for index, recorded, _board, key, reason in self.rows[:STOP_STEP]:
            with self.subTest(step=index):
                self.assertEqual((key, reason), (recorded["key"], recorded["reason"]))
        self.assertEqual(self.rows[STOP_STEP][1]["reason"], STOP)

    def test_a_full_stomach_carries_one_dive_and_more(self):
        board = self.rows[STOP_STEP][2]
        player = board.player
        self.assertEqual(player.food_state, "full")
        self.assertEqual(food_supply.carried_rations(board.inventory), 15)
        self.assertEqual(food_supply.trip_rations(player), 10)
        self.assertEqual((self.food.count, self.food.required_departure), (15, 18))
        self.assertEqual(self.extra, 7)
        self.assertTrue(self.adequate)

    def test_the_town_end_departs_on_the_ordinary_dive(self):
        _index, _recorded, _board, key, reason = self.rows[STOP_STEP]
        self.assertTrue(key, reason)
        self.assertNotIn("town:blocked", reason)
        self.assertNotEqual(reason, STOP)

# DECLARED HELD (2026-12-02): this visit was recorded under the optional Black Market buy-out
# (owner 2026-11-05); since optional_stock (supervisor 2026-12-02) an optional potion past the
# carry target and one more at Home is not bought, and the recorded buys leave the replay.  The
# module replays the visit under the recorded rule; test_n1a_546_bm_tour_1202_recorded holds the
# new one.
_OPTIONAL_RULE_HELD = []


def setUpModule():
    from unittest import mock as _mock
    from hengbot import optional_stock as _optional_stock
    for name in ("purchase_allowance", "carry_shortage"):
        patcher = _mock.patch.object(_optional_stock, name, lambda *_args: None)
        patcher.start()
        _OPTIONAL_RULE_HELD.append(patcher)


def tearDownModule():
    while _OPTIONAL_RULE_HELD:
        _OPTIONAL_RULE_HELD.pop().stop()


if __name__ == "__main__":
    unittest.main()
