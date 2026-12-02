"""n1-a life-546: one answer decides what the departure pack keeps; no Home round trip in a visit.

n1-a life-546 (Rogue CL43) stopped at town:blocked:stage-deadline:equipment on 2026-11-30 03:42:57
(build bot-ff61a4685).  The Black Market's optional buy-out (owner 2026-11-05) bought Speed and
Healing over the 10 carried (rows 150, 151) and the Home deposit shelved the excess once (row 154):
store -> pack -> Home, as decided.  The loop was the Potion of Resistance: before each one on the
shelf the Home-first gate took one more of the 166 at Home with 10 carried
(``_procurement_missing_amount``'s fall-through answers 1 for a kind it does not name) and the
deposit put it back: '5pC1' then 'di1' (rows 162, 164) and again '5pC1', 'di2' after the shelf's
bottle was bought (rows 169, 173, 175), seven times until the stage deadline.

Fixture ``n1a-546-home-churn-1130`` (tests/extract_n1a_546_home_churn_1130_fixture.py): the
town-arrival checkpoint and the visit's first 180 decisions, replayed through the public
``choose_key`` with the live CLI's rewrites (replay_town_arrival.cli_driver), each row posting the
recorded key.

- The fix: a Home take reads what the Home deposit leaves in the pack (pack_carry,
  ``_home_take_missing``).  Rows 150 and 151 bought as recorded until 2026-12-02; since then the
  optional buy stops at the carry target plus one more at Home (optional_stock, supervisor
  2026-12-02) and those shelves are not bought; on row 154's Home page the deposit shelves exactly
  the recorded excess; no decision takes a Potion of Resistance, Speed or Healing
  out of the Home, and none leaves the Home for a pending take (home:leave-for-pending-withdraw).
- DECLARED CONSTRUCTED (``kept_units`` answers every unit kept and the Resistance potion's carry
  target and allowance are not asked, optional_stock ``carry_shortage``/``purchase_allowance``:
  the take side as recorded): the
  take of row 162 is composed as recorded, and the visit invariant (home_round_trip) refuses the
  deposit of row 164 that put it back.

Both runs also hold the generic rules over the window: no item the replayed decisions moved
between the pack and the Home moves back within the visit, no decision heads into the Home at a
state it was entered at twice (test_home_settle_1130_recorded), and no decision stops the town.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import re
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import optional_stock, pack_carry
from hengbot.item_identity import display_signature, memory_identity_of_signature
from hengbot.model import STORE_HOME, SV_POTION_HEALING, SV_POTION_RESISTANCE, SV_POTION_SPEED, TVAL_POTION
from hengbot.policy_constants import EMERGENCY_POTION_CARRY_TARGET
from hengbot.policy import staged_prompt_chain_matches
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from test_home_settle_1130_recorded import GenericHomeEntries

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-home-churn-1130"
SPEED_BUY_ROW, HEALING_BUY_ROW, EXCESS_DEPOSIT_ROW = 150, 151, 154
TAKE_ROW, DEPOSIT_ROW = 162, 164
RESISTANCE = (TVAL_POTION, SV_POTION_RESISTANCE)
SPEED, HEALING = (TVAL_POTION, SV_POTION_SPEED), (TVAL_POTION, SV_POTION_HEALING)
# The carry cap the retention keeps of each.
CARRIED = EMERGENCY_POTION_CARRY_TARGET
# A Home or shop operation: the outside entry's wait ('5') and page turns (' ') before it.
OPERATION = re.compile(r"([pd])([A-Za-z])")
WITHDRAW, DEPOSIT, BUY = "withdraw", "deposit", "buy"


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def identity(item):
    return memory_identity_of_signature(display_signature(item))


def kind_count(board, kind):
    return sum(item.count for item in board.inventory if (item.tval, item.sval) == kind)


def replay(probe_row=None):
    """[(row, recorded, board, key, reason)] with each row posting the recorded key, and on
    ``probe_row`` {pack slot: units the Home deposit shelves} (``_home_deposit_units``)."""
    rows, probe = [], {}
    with TemporaryDirectory() as scratch:
        driver = cli_driver(Path(scratch))
        policy, _journal, steps = load(FIXTURE, Path(scratch), driver=driver)
        for index, (recorded, supply) in enumerate(steps):
            board = supply()
            if index == probe_row:
                probe = {item.slot: (min(item.count, policy._home_deposit_quantity(board, item))
                                     if policy._home_deposit_candidate(item, board) else 0)
                         for item in board.inventory}
            with contextlib.redirect_stdout(io.StringIO()):
                key = driver(policy, board, policy.choose_key(board))
            rows.append((index, recorded, board, key, policy.last_reason))
            post(policy, recorded["key"])
    return rows, probe


def transfers(board, key, reason, home_page):
    """[(direction, item identity)] a decision's key moves between the pack, a shop and the Home."""
    if not key or not reason.startswith(("home:", "equipment-transaction:", "shop:in-store-buy")):
        return []
    body = key.lstrip("5 ")
    moves = []
    for command, letter in OPERATION.findall(body if body[:1] in "pd" else ""):
        if command == "d":
            item = next((item for item in board.inventory if item.slot == letter), None)
            direction = DEPOSIT
        elif board.store is not None and board.store.store_type != STORE_HOME:
            item = next((item for item in board.store.items if item.letter == letter), None)
            direction = BUY
        else:
            item = (home_page or {}).get(letter)
            direction = WITHDRAW
        if item is not None:
            moves.append((direction, identity(item)))
    return moves


class GenericVisitRules(GenericHomeEntries):
    rows: list

    def moves(self):
        """(row, key, reason, direction, item) of the decisions' own moves, in order."""
        home_page = None
        for index, _recorded, board, key, reason in self.rows:
            if board.store is not None and board.store.store_type == STORE_HOME:
                home_page = {item.letter: item for item in board.store.items}
            for direction, item in transfers(board, key, reason, home_page):
                yield index, key, reason, direction, item

    def assert_never_after(self, direction, earlier_directions):
        moved = {}
        for index, key, reason, moving, item in self.moves():
            earlier = moved.setdefault(item, set())
            if moving == direction:
                with self.subTest(row=index, key=key, reason=reason, item=item):
                    self.assertFalse(earlier & earlier_directions, earlier)
            earlier.add(moving)

    def test_no_item_makes_a_home_round_trip(self):
        self.assert_never_after(DEPOSIT, {WITHDRAW})
        self.assert_never_after(WITHDRAW, {DEPOSIT})

    def test_no_decision_halts_the_town(self):
        for index, _recorded, _board, key, reason in self.rows:
            with self.subTest(row=index, key=key):
                self.assertFalse(reason.startswith("town:blocked"), reason)


class PackCarry546Test(GenericVisitRules, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.shelved = replay(EXCESS_DEPOSIT_ROW)

    def test_the_black_market_leaves_the_shelf_past_the_allowance(self):
        # Supervisor 2026-12-02 (optional_stock): 10 carried of each and the Home stocked, so the
        # recorded buy-out of rows 150 and 151 is no optional buy now.
        for row in (SPEED_BUY_ROW, HEALING_BUY_ROW):
            index, recorded, board, key, reason = self.rows[row]
            with self.subTest(row=index):
                self.assertEqual(recorded["reason"], "shop:in-store-buy")
                self.assertNotEqual(reason, "shop:in-store-buy")
                self.assertFalse(key.startswith("p"), (key, reason))

    def test_the_home_deposit_shelves_exactly_the_bought_excess(self):
        _index, recorded, board, _key, _reason = self.rows[EXCESS_DEPOSIT_ROW]
        self.assertEqual(recorded["key"], "dh1\rdf5\r\x1b")
        for kind in (SPEED, HEALING):
            stack = next(item for item in board.inventory if (item.tval, item.sval) == kind)
            with self.subTest(kind=kind):
                self.assertGreater(stack.count, CARRIED)
                self.assertEqual(self.shelved[stack.slot], stack.count - CARRIED)

    def test_no_decision_takes_the_potions_out_of_the_home(self):
        _index, recorded, board, _key, _reason = self.rows[TAKE_ROW]
        self.assertEqual((recorded["key"], recorded["reason"]), ("5pC1\r\x1b", "home:atomic-withdraw"))
        self.assertEqual(kind_count(board, RESISTANCE), CARRIED)
        kinds = {RESISTANCE, SPEED, HEALING}
        home_page = None
        for index, _recorded, board, key, reason in self.rows:
            if board.store is not None and board.store.store_type == STORE_HOME:
                home_page = {item.letter: item for item in board.store.items}
            with self.subTest(row=index, key=key, reason=reason):
                self.assertNotEqual(reason, "home:leave-for-pending-withdraw")
                for direction, item in transfers(board, key, reason, home_page):
                    self.assertFalse(direction == WITHDRAW and item[1:] in kinds, item)


class RoundTripInvariant546Test(GenericVisitRules, unittest.TestCase):
    """DECLARED CONSTRUCTED: ``pack_carry.kept_units`` keeps every unit (the sides as recorded)."""

    @classmethod
    def setUpClass(cls):
        with mock.patch.object(pack_carry, "kept_units", lambda _policy, _board, _item, units: units),                 mock.patch.object(optional_stock, "carry_shortage", lambda *_args: None),                 mock.patch.object(optional_stock, "purchase_allowance", lambda *_args: None):
            cls.rows, _shelved = replay()

    def test_the_take_is_composed_as_recorded(self):
        index, recorded, _board, key, reason = self.rows[TAKE_ROW]
        self.assertEqual((key, reason), (recorded["key"], "home:atomic-withdraw"))

    def test_the_deposit_that_put_it_back_is_refused(self):
        index, recorded, board, key, reason = self.rows[DEPOSIT_ROW]
        self.assertEqual(recorded["key"], "di1\r\x1b")
        self.assertEqual(kind_count(board, RESISTANCE), CARRIED + 1)
        self.assertNotIn("di", key)
        self.assertNotIn(reason, ("home:atomic-deposit", "home:weight-overload-deposit"))


if __name__ == "__main__":
    unittest.main()
