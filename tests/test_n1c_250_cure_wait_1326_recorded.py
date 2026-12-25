"""With every other town tried and Cure Critical 1 of 10 the character waits for the restock (n1-c
life-250, 2026-12-25 13:26:31, town:blocked:survival:cure_critical_ready).

Recorded (tests/extract_n1c_250_cure_wait_1326_fixture.py), replayed through the public ``choose_key``
as the soak CLI ran, to the stop (row 17): the supplier circuit has tried towns 1, 2 and 3, the
Alchemist was seen in this visit and the Temple only in the one before it.

DECLARED CONSTRUCTED (``Town``): every board after row 17 -- the game turn a rest passes, the shop
pages (the last recorded page of each shop; with ``stocked`` 12 Cure Critical on the Temple's) and the
purchase's effect on the pack and the purse.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import restock_wait
from hengbot.model import STORE_TEMPLE, SV_POTION_CURE_CRITICAL, TVAL_POTION, StoreItem
from hengbot.policy_constants import DIRECTION_KEYS, LEAVE_STORE_KEY, RESTOCK_WAIT_MACRO
from hengbot.town_visit import town_visit
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-250-cure-wait-1326"
STOP_ROW = 17
STOP, WAIT = "town:blocked:survival:cure_critical_ready", "town:wait-restock:temple"
# The departure's own rest before the recall read (me_town_rest): past every readiness gate of the town end.
DEPARTING = "depart:destruction-rest"
STEPS = {key: step for step, key in DIRECTION_KEYS.items()}


class Town:
    """The boards after the stop: rests of ``rest`` game turns, shops as last seen."""

    def __init__(self, policy, board, *, stocked, rest):
        self.policy, self.board, self.stocked, self.rest = policy, board, stocked, rest
        self.reasons, self.pages_seen, self.bought = [], 0, 0
        self.pages = {store: record["page"] for (town, store), record in
                      policy._in_store_attribute("_shelf_evidence")["pages"].items() if town == 0}
        self.start = board.turn

    def step(self):
        policy = self.policy
        with contextlib.redirect_stdout(io.StringIO()):
            key = policy.choose_key(self.board)
        reason = policy.last_reason
        self.reasons.append(reason)
        if key:
            policy.confirm_key_posted(key)
        if reason not in (STOP, DEPARTING):
            self.board = self.after(key, reason)
        return key, reason

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the boards after the recorded stop (the module docstring)
    def after(self, key, reason):
        board = self.board
        if key == RESTOCK_WAIT_MACRO:
            return replace(board, turn=board.turn + self.rest)
        if board.store is not None:
            if key == LEAVE_STORE_KEY:
                return replace(board, store=None, turn=board.turn + 10)
            return self.purchase(key)
        if reason.startswith("shop:"):
            store = self.policy._shopping_approach_store_type
            cell = next(grid.position for grid in board.grids.values()
                        if grid.store_number == store)
            page = self.pages[store]
            if store == STORE_TEMPLE and self.stocked:
                page = replace(page, stock_num=(page.stock_num or 0) + 1, items=[*page.items, StoreItem(
                    letter=chr(ord("a") + len(page.items)), name="致命傷の治癒の薬", count=12,
                    tval=TVAL_POTION, sval=SV_POTION_CURE_CRITICAL, price=90)])
            self.pages_seen += 1
            return replace(board, turn=board.turn + 100, store=page,
                           player=replace(board.player, position=cell))
        if key in STEPS:
            dy, dx = STEPS[key]
            at = board.player.position
            return replace(board, turn=board.turn + 10, player=replace(
                board.player, position=type(at)(at.y + dy, at.x + dx)))
        return replace(board, turn=board.turn + 10)

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the purchase's effect (the module docstring)
    def purchase(self, key):
        board = self.board
        row = next(item for item in board.store.items if item.letter == key[1])
        units = int("".join(char for char in key[2:] if char.isdigit()) or 1)
        self.bought += units if row.sval == SV_POTION_CURE_CRITICAL else 0
        return replace(
            board, turn=board.turn + 10, store=None,
            player=replace(board.player, gold=board.player.gold - row.price * units),
            inventory=[replace(item, count=item.count + units)
                       if (item.tval, item.sval) == (row.tval, row.sval) else item
                       for item in board.inventory])


def admitted(town):
    """Whether the full departure gate lets the recall read of this board leave the town."""
    policy = town.policy
    _destination, dungeon = policy._town_recall_destination(town.board)
    return policy._dungeon_entry_allowed(
        town.board, via_recall=True, minimum=False,
        destination_depth=policy._dungeon_entry_depth(town.board, dungeon, via_recall=True))


class CureWait1326Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        root = Path(directory.name)
        policy, cls.journal, steps = load(FIXTURE, root, driver=cli_driver(root))
        for row, supply in steps[:STOP_ROW]:
            with contextlib.redirect_stdout(io.StringIO()):
                policy.choose_key(supply())
            if row["key"]:
                policy.confirm_key_posted(row["key"])
        cls.before, cls.stop_board = policy, steps[STOP_ROW][1]()

    def town(self, **kwargs):
        return Town(copy.deepcopy(self.before), self.stop_board, **kwargs)

    def test_the_stop_board_waits_for_the_cure(self):
        self.assertEqual(self.journal[STOP_ROW]["reason"], STOP)
        town = self.town(stocked=False, rest=3000)
        self.assertEqual(town.policy._cross_town_shopping.tried_towns, [1, 2, 3])
        self.assertEqual(town.step(), (RESTOCK_WAIT_MACRO, WAIT))
        self.assertEqual(restock_wait.wait_ware(town.policy), restock_wait.CURE)

    def test_the_ware_bought_ends_the_wait_and_the_bot_leaves(self):
        town = self.town(stocked=True, rest=3000)
        for _ in range(60):
            _key, reason = town.step()
            if reason in (STOP, DEPARTING):
                break
        self.assertEqual(town.bought, 9, town.reasons)
        self.assertEqual(reason, DEPARTING, town.reasons)
        self.assertIsNone(town.policy._town_restock_wait_until)
        self.assertNotIn(WAIT, town.reasons[town.reasons.index("shop:one-shot-buy"):])
        self.assertTrue(admitted(town))

    def test_no_restock_ends_at_the_stage_bound(self):
        for rest in (3000, 300):  # a whole rest; rests cut short
            with self.subTest(rest=rest):
                town = self.town(stocked=False, rest=rest)
                for _ in range(400):
                    _key, reason = town.step()
                    if reason in (STOP, DEPARTING):
                        break
                self.assertEqual(reason, STOP, town.reasons[-12:])
                self.assertFalse(restock_wait.wait_bound_left(town.policy))
                self.assertEqual(town_visit(town.policy).stage_decisions["buy"], town.pages_seen + 1)
                self.assertEqual(town.pages_seen, 15)

    def test_rests_that_pass_almost_no_time_end_at_the_repetition_guard(self):
        # The guard's own remedy answers from there (policy_town ``_town_blocked_key``).
        town = self.town(stocked=False, rest=10)
        for _ in range(200):
            _key, reason = town.step()
            if reason in (STOP, DEPARTING):
                break
        self.assertIn("town:cycle-break", town.reasons)
        self.assertEqual(town.policy._town_blocked_reason, "repetition")


if __name__ == "__main__":
    unittest.main()
