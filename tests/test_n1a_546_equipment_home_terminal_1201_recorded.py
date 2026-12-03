"""n1-a life-546: the equipment swap's repeated Home route failure closes the swap, not the bot.

n1-a life-546 (Rogue Lv50, HP 1129, 98065 gold, *Destruction* staffs in the pack, build
bot-26dd025c4) stopped in town on 2026-12-01 17:37:31 (turn 10713805) under the named halt
equipment-transaction:home-route-repeat-terminal with the Home at 240/240.  In the second town of
the Black Market tour the optimizer's swap (the worn ☆南蛮王孟獲の硬革ブーツ to the Home, better
boots from the Home) took the boots off (step 61) and the 240/240 Home refused their deposit
(step 62, 「我が家にはもう置く場所がない」); the abandonment put them back on (step 65).  The
full-Home relief then took and destroyed a chest from the Home (steps 87-90), the freed entry
cleared the swap's full-Home tombstone, and the optimizer planned the same swap again (step 94).
While the relief held the Home for its next chest (its take pending, its errand active) the swap's
Home route had no step (steps 100 and 102, equipment-transaction:home-route-unavailable), each
abandonment (steps 101 and 103) found nothing taken off, the optimizer planned the same swap again,
and the second identical abandonment armed the repeat terminal that halted the bot (step 104) --
with all twelve slots worn: no invariant was broken, only an optional swap could not run.

Fixture ``n1a-546-equipment-home-terminal-1201``
(tests/extract_n1a_546_equipment_home_terminal_1201_fixture.py): the town-arrival checkpoint, the
visit's 105 journal steps and the dump the game wrote for the departure ``C`` dump (step 48),
replayed through the public ``choose_key`` with the live CLI's rewrites
(replay_town_arrival.cli_driver), each step posting the recorded key.  The fix
(policy_equipment ``_close_equipment_route_repeat``): the repeat closes the visit's transaction
(``_equipment_transaction_visit_closure`` reason ``home-route-repeat``, read by the optimizer's
preparation and ``_equipment_home_work_deferred``), so no plan is made again this visit and the
town plan goes on; the worn kit departs (owner 2026-11-30: optional work that cannot be done does
not stop the bot).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from unittest import mock

from hengbot import equipment_transaction_planner
from hengbot.policy import staged_prompt_chain_matches
from hengbot.policy_constants import (
    HOME_ROUTE_REPEAT_CLOSURE, POLICY_FINAL_STOP_PREFIXES, POLICY_FINAL_STOP_REASONS,
)
from replay_town_arrival import cli_driver
from support.home_headroom_1201 import before_head_room
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-equipment-home-terminal-1201"
# DECLARED CONSTRUCTED (2026-12-03, meal.py): on step 26 (turn 10712455, hungry) the recorded visit ate
# the pack's first food, a Ration ('Ed', 5000); the meal now eats the strongest that fits, the
# Elvish Waybread ('Ee', 7500, the whole meal in one bite).  The replay posts the recorded 'Ed'.
MEAL_STEP, MEAL_ROW = 26, ("Ee", "town:eat-before-travel")
DUMP_FILE = "character-dump-step48.txt.xz"
# Step 48 posts the departure ``C`` dump; the next board reads the file the game wrote for it.
DUMP_STEP = 48
TAKEOFF_STEP, REFUSED_STEP, REWORN_STEP, REPLAN_STEP = 61, 62, 65, 94
ROUTE_STEPS, ABANDON_STEPS, STOP_STEP = (100, 102), (101, 103), 104
STOP = "equipment-transaction:home-route-repeat-terminal"
BOOTS = "☆南蛮王孟獲の硬革ブーツ"
# Decisions of the last board after the stop step, each posting its own key.
AGAIN = 6
SLOTS = frozenset({"main_hand", "sub_hand", "bow", "main_ring", "sub_ring", "neck", "light",
                   "body", "outer", "head", "arms", "feet"})


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def decide(driver, policy, board):
    with contextlib.redirect_stdout(io.StringIO()):
        return driver(policy, board, policy.choose_key(board))


def halts(reason):
    return (reason in POLICY_FINAL_STOP_REASONS or reason.startswith(POLICY_FINAL_STOP_PREFIXES)
            or reason.startswith("town:blocked:"))


class EquipmentHomeTerminal546Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = []
        cls.again = []
        # DECLARED CONSTRUCTED: replayed under the Home rules it was recorded with (the 2026-12-01
        # head-room fix changes this full-Home visit, tests/support/home_headroom_1201.py), and
        # the swap orders it was recorded with (the 2026-12-02 order of the depth pieces,
        # equipment_transaction_planner ``_protected``: from step 100 the departure's 80F lacks
        # resist_shard, the ドラゴン・ブーツ give it, and the swap withdraws them before the boots
        # come off, so the plans before and after differ and the repeat is counted from step 101 on).
        with TemporaryDirectory() as scratch, before_head_room(), mock.patch.object(
                equipment_transaction_planner, "_protected", return_value=False):
            driver = cli_driver(Path(scratch))
            policy, _journal, steps = load(FIXTURE, Path(scratch), driver=driver)
            cls.recorded = [recorded for recorded, _supply in steps]
            board = key = None
            for index, (recorded, supply) in enumerate(steps[:STOP_STEP + 1]):
                board = supply()
                key = decide(driver, policy, board)
                session = policy._equipment_transaction_session
                cls.rows.append((index, recorded, board, key, policy.last_reason, session,
                                 tuple(policy._equipment_transaction_owned_items),
                                 policy._equipment_transaction_visit_closure))
                if index < STOP_STEP:
                    post(policy, recorded["key"])
                if index == DUMP_STEP:
                    Path(policy._character_dump_path).write_bytes(
                        lzma.decompress((FIXTURE / DUMP_FILE).read_bytes()))
            for _ in range(AGAIN):
                post(policy, key)
                key = decide(driver, policy, board)
                cls.again.append((key, policy.last_reason, policy._equipment_transaction_session))
            cls.deferred = policy._equipment_home_work_deferred()

    def test_the_visit_replays_as_recorded_to_the_second_abandonment(self):
        for index, recorded, _board, key, reason, *_rest in self.rows[:STOP_STEP]:
            with self.subTest(step=index):
                if index == MEAL_STEP:
                    self.assertEqual((recorded["key"], recorded["reason"]),
                                     ("Ed", "town:eat-before-travel"))
                    self.assertEqual((key, reason), MEAL_ROW)
                    continue
                self.assertEqual((key, reason), (recorded["key"], recorded["reason"]))

    def test_the_recorded_visit_halted_on_the_repeat_terminal(self):
        self.assertEqual((self.recorded[STOP_STEP]["key"], self.recorded[STOP_STEP]["reason"]),
                         ("5", STOP))
        for step in ROUTE_STEPS:
            self.assertTrue(self.recorded[step]["reason"].endswith(
                "equipment-transaction:home-route-unavailable"), step)
        for step in ABANDON_STEPS:
            self.assertEqual(self.recorded[step]["reason"], "equipment-transaction:abandon-blocked")

    def test_the_full_home_refused_the_boots_and_the_abandonment_wore_them_again(self):
        _index, _recorded, board, key, reason, *_rest = self.rows[TAKEOFF_STEP]
        self.assertEqual((key, reason), ("tl", "equipment-transaction:takeoff"))
        board = self.rows[REFUSED_STEP + 1][2]
        self.assertIn("我が家にはもう置く場所がない。", board.messages)
        _index, _recorded, _board, key, reason, *_rest = self.rows[REWORN_STEP]
        self.assertEqual((key, reason), ("ws", "equipment-transaction:equip"))

    def test_the_same_swap_was_planned_again_after_the_relief_freed_an_entry(self):
        session = self.rows[REPLAN_STEP][5]
        self.assertIsNotNone(session)
        self.assertEqual([action.kind for action in session.plan.actions],
                         ["takeoff", "deposit", "withdraw", "equip"])

    def test_nothing_was_half_done_when_the_route_repeated(self):
        for step in (*ROUTE_STEPS, *ABANDON_STEPS, STOP_STEP):
            _index, _recorded, board, _key, _reason, _session, owned, _closure = self.rows[step]
            with self.subTest(step=step):
                self.assertEqual(owned, ())
                self.assertEqual({item.slot for item in board.equipment}, SLOTS)
                self.assertTrue(any(item.slot == "feet" and BOOTS in item.name
                                    for item in board.equipment))

    def test_the_repeat_closes_the_swap_for_the_visit(self):
        _index, _recorded, _board, _key, _reason, session, _owned, closure = self.rows[
            ABANDON_STEPS[1]]
        self.assertIsNone(session)
        self.assertIsNotNone(closure)
        self.assertEqual(closure["reason"], HOME_ROUTE_REPEAT_CLOSURE)
        self.assertTrue(self.deferred)

    def test_the_stop_board_goes_on_without_a_halt(self):
        _index, _recorded, _board, key, reason, session, _owned, _closure = self.rows[STOP_STEP]
        self.assertTrue(key, (key, reason))
        self.assertNotEqual(reason, STOP)
        self.assertFalse(halts(reason), reason)
        self.assertIsNone(session)
        for key, reason, session in self.again:
            with self.subTest(reason=reason):
                self.assertFalse(halts(reason), reason)
                self.assertIsNone(session)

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
