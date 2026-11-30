"""n1-a life-546: a shop page left without a sale settles the shop; the sell stage closes, never stops.

n1-a life-546 (Rogue CL47, HP 1070/1070, 204713 gold, 20 of 23 pack slots) stopped at
town:blocked:stage-deadline:sell on 2026-12-01 00:53:56 (build a29197ba4, turn 9632839).  The
weight relief (policy_home ``_overweight_surplus_sale_key``: 176.8 lb of a 175.0 lb limit, no
speed lost below 209.9 lb) chose to sell 6 of the 69 plain crossbow bolts at the Weaponsmith
(store 2).  The bolts are the full Home's parked deposit (item_reservation ``home-full-retry``),
so the page's sale gate refused them (town_terminal ``verdict_store_sale``: sale-item-unavailable,
``_commit_store_sale``) and left with ``shop:unsellable-leave`` (row 32), writing nothing; the
relief's next walk stepped off the entrance ('7') and back on ('3') under the stale reason, six
rounds (rows 32-49), until the sell stage's deadline (six counted leaves) stopped the visit (row 50).

Fixture ``n1a-546-unsellable-leave-1201`` (tests/extract_n1a_546_unsellable_leave_1201_fixture.py):
the town-arrival checkpoint of 00:53:29 and all 51 decisions of the visit, replayed through the
public ``choose_key`` with the live CLI's rewrites (replay_town_arrival.cli_driver), each row
posting the recorded key.

- The fix (``SettledOnLeave546Test``): the leave of row 32 settles the Weaponsmith for selling at
  this gold and pack and the bolts for selling at every shop this visit (store_settlement); on the
  next outside board (row 33, on the Weaponsmith's entrance) no walk goes back into store 2, the
  weight relief gives way (the load costs no speed) and the visit goes on to the town plan's next
  stop.  The replay stops at row 33: the recorded boards after it follow the old key.
- DECLARED CONSTRUCTED (``SellStageClosure546Test``): with the settlement's readers switched off
  (``store_settlement.settled`` answers False, ``open_sale_stores`` keeps every buyer), the six
  rounds replay as recorded, and the sell stage's deadline on row 50 closes the stage instead of
  stopping: the page is left under ``town:sell-stage-closed`` and the Weaponsmith is settled.  The
  board after it is constructed: row 33's outside board (the entrance, the same pack and gold)
  ten game turns after row 50; its decision is no stop and no walk back into store 2.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import stage_closure, store_settlement
from hengbot.model import STORE_WEAPON
from hengbot.policy import staged_prompt_chain_matches
from hengbot.policy_constants import DIRECTION_DELTAS, LEAVE_STORE_KEY
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-unsellable-leave-1201"
FIRST_LEAVE_ROW, NEXT_OUTSIDE_ROW, DEADLINE_ROW = 32, 33, 50
# The Weaponsmith's entrance on this town's map, and its travel macro's symbol.
WEAPONSMITH_ENTRANCE = (42, 129)
WEAPONSMITH_TRAVEL = "`n#"
BOLTS = (18, 1)  # TVAL_BOLT, SV_AMMO_NORMAL: the plain crossbow bolts


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def decide(driver, policy, board):
    with contextlib.redirect_stdout(io.StringIO()):
        return driver(policy, board, policy.choose_key(board))


def replay(last_row, after=None):
    """[(row, recorded, board, key, reason)] up to ``last_row``, each row posting the recorded
    key; ``after(policy, driver, boards)`` runs on the policy once they are replayed."""
    rows, boards = [], []
    with TemporaryDirectory() as scratch:
        driver = cli_driver(Path(scratch))
        policy, _journal, steps = load(FIXTURE, Path(scratch), driver=driver)
        for index, (recorded, supply) in enumerate(steps[:last_row + 1]):
            board = supply()
            boards.append(board)
            key = decide(driver, policy, board)
            rows.append((index, recorded, board, key, policy.last_reason))
            post(policy, recorded["key"])
        extra = after(policy, driver, boards) if after is not None else None
    return rows, extra


def walks_into_weaponsmith(board, key):
    if not key:
        return False
    if WEAPONSMITH_TRAVEL in key:
        return True
    delta = DIRECTION_DELTAS.get(key)
    if delta is None or board.store is not None:
        return False
    position = board.player.position
    return (position.y + delta[0], position.x + delta[1]) == WEAPONSMITH_ENTRANCE


def ledger_facts(policy, board):
    ledger = policy._town_visit_ledger
    bolts = next(item for item in board.inventory if (item.tval, item.sval) == BOLTS)
    return ((STORE_WEAPON, store_settlement.SELL) in ledger.settled_purposes,
            store_settlement.item_settled(policy, store_settlement.SELL,
                                          policy._sale_item_identity(bolts)))


class SettledOnLeave546Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        def after(policy, _driver, boards):
            return (ledger_facts(policy, boards[NEXT_OUTSIDE_ROW]),
                    policy._store_observed_unavailable(
                        STORE_WEAPON, "shop-sell", False, boards[NEXT_OUTSIDE_ROW]),
                    policy._overweight_surplus_disposal,
                    getattr(policy, "_overweight_departure_waiver", None))
        cls.rows, cls.after = replay(NEXT_OUTSIDE_ROW, after)

    def test_the_visit_replays_as_recorded_to_the_weaponsmith_leave(self):
        for index, recorded, _board, key, reason in self.rows[:FIRST_LEAVE_ROW + 1]:
            with self.subTest(row=index):
                self.assertEqual((key, reason), (recorded["key"], recorded["reason"]))
        _index, _recorded, board, key, reason = self.rows[FIRST_LEAVE_ROW]
        self.assertEqual(board.store.store_type, STORE_WEAPON)
        self.assertEqual((key, reason), (LEAVE_STORE_KEY, "shop:unsellable-leave"))

    def test_the_leave_settles_the_weaponsmith_and_the_bolts(self):
        (store_settled, bolts_settled), observed_unavailable, _disposal, _waiver = self.after
        self.assertTrue(store_settled)
        self.assertTrue(bolts_settled)
        self.assertTrue(observed_unavailable)

    def test_the_next_board_does_not_walk_back_into_the_weaponsmith(self):
        index, recorded, board, key, reason = self.rows[NEXT_OUTSIDE_ROW]
        self.assertIsNone(board.store)
        self.assertEqual((board.player.position.y, board.player.position.x), WEAPONSMITH_ENTRANCE)
        self.assertEqual(recorded["key"], "7")
        self.assertFalse(walks_into_weaponsmith(board, key), (key, reason))
        self.assertFalse(reason.startswith("town:blocked"), reason)
        self.assertNotEqual(reason, "shop:unsellable-leave")

    def test_the_weight_relief_gives_way(self):
        _ledger, _observed, disposal, waiver = self.after
        self.assertIsNone(disposal)
        self.assertIsNotNone(waiver)
        self.assertEqual(waiver["cause"], "sale-stores-settled")

    def test_no_decision_halts_the_town(self):
        for index, _recorded, _board, key, reason in self.rows:
            with self.subTest(row=index, key=key):
                self.assertFalse(reason.startswith("town:blocked"), reason)


class SellStageClosure546Test(unittest.TestCase):
    """DECLARED CONSTRUCTED: the settlement's readers off; the board after row 50 constructed."""

    @classmethod
    def setUpClass(cls):
        def after(policy, driver, boards):
            facts = ledger_facts(policy, boards[NEXT_OUTSIDE_ROW])
            outside = replace(boards[NEXT_OUTSIDE_ROW], turn=boards[DEADLINE_ROW].turn + 10)
            key = decide(driver, policy, outside)
            return facts, outside, key, policy.last_reason
        with mock.patch.object(store_settlement, "settled", lambda *_args, **_kwargs: False), \
                mock.patch.object(store_settlement, "open_sale_stores",
                                  lambda _policy, _board, _item, stores: stores):
            cls.rows, cls.after = replay(DEADLINE_ROW, after)

    def test_the_six_rounds_replay_as_recorded(self):
        for index, recorded, _board, key, reason in self.rows[:DEADLINE_ROW]:
            with self.subTest(row=index):
                self.assertEqual((key, reason), (recorded["key"], recorded["reason"]))

    def test_the_sell_stage_deadline_closes_the_stage(self):
        _index, recorded, board, key, reason = self.rows[DEADLINE_ROW]
        self.assertEqual(recorded["reason"], "town:blocked:stage-deadline:sell")
        self.assertEqual(board.store.store_type, STORE_WEAPON)
        self.assertEqual((key, reason), (LEAVE_STORE_KEY, stage_closure.CLOSED_REASON))
        (store_settled, _bolts), _outside, _key, _reason = self.after
        self.assertTrue(store_settled)

    def test_the_visit_goes_on_after_the_closure(self):
        _facts, outside, key, reason = self.after
        self.assertFalse(reason.startswith("town:blocked"), reason)
        self.assertFalse(walks_into_weaponsmith(outside, key), (key, reason))


if __name__ == "__main__":
    unittest.main()
