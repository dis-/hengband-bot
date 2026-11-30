"""n1-a life-546: the mining kit's shovel the weight refused was taken, and its weight stopped town.

n1-a life-546 (Amberite Rogue CL44, build bot-abb87f815) stopped in town on 2026-11-30 08:51:41
under town:blocked:survival:inventory_weight_ready.  The town end opened its 1F mining cycle on
row 23 (town:end-mining-cycle) for cure_critical_ready: 7 of 10 Cure Critical Wounds, out of stock
at the Temple and the Alchemist (a purchase gap by the owner's 2026-11-02 「品切れも採掘に回す」;
28449 gold).  The open set (prepare) had no digger.  The General Store's digger purchase asked Home
first (policy_shop ``_purchase_home_gate``) and queued Home's 12.0 lb 穴掘りのドワーフのシャベル
although the take's one answer (policy_home ``_home_digger_takeable``) refused it for the weight
(166.1 + 12.0 of a 175.0 lb limit); row 28 took it.  At 178.1 lb the weight relief named a Home
deposit of the 16 spare arrows (3.2 lb), but the Home page re-weighed the pack without the shovel
(home_round_trip: a stack taken out this visit is not put back), found 166.1 lb, not over, offered
no deposit (home:route-claim-unfulfilled, rows 31 and 34), Home was settled for the visit, and the
town end stopped on row 36.

Fixture ``n1a-546-weight-ready-1130`` (tests/extract_n1a_546_weight_ready_1130_fixture.py): the
town-arrival checkpoint and the visit's 37 decisions, replayed through the public ``choose_key``
with the live CLI's rewrites (replay_town_arrival.cli_driver), each row posting the recorded key.

- The fix: the digger purchase's Home gate asks the take's one answer
  (``_home_digger_untakeable``), so the shovel the weight refuses is not queued; the weight deposit
  on the Home page reads the whole pack and holds the refused stacks in its candidates
  (``_weight_deposit_holds``, home_round_trip ``HOLD``), the same function the relief's route reads.
- DECLARED CONSTRUCTED (the Home gate queues the shovel as before the fix): the recorded take is
  composed on row 28, and the Home page then composes the relief's weight deposit.
- DECLARED CONSTRUCTED (the mining set ended in town after the take): the shovel's purpose is
  moot, so it is a weight deposit candidate again (home_round_trip ``purpose_moot``).

Both runs hold the generic rule over the window: no town:blocked:* decision while the pack holds an
item taken out of Home this visit whose deposit would clear the stated cause (here the weight).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import home_round_trip
from hengbot.model import TVAL_DIGGING
from hengbot.policy import HengbotPolicy, staged_prompt_chain_matches
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-weight-ready-1130"
MINING_CYCLE_ROW = 23
SHOVEL_TAKE_ROW = 28
HALT_ROW = 36
WITHDRAW_REASON = "home:atomic-withdraw"
WEIGHT_DEPOSIT_REASON = "home:weight-overload-deposit"
BLOCKED_PREFIX = "town:blocked:"
# The blocked reasons whose stated cause is the pack's weight.
WEIGHT_CAUSES = ("inventory_weight_ready", "overweight")


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def replay(stop_at=None, on_board=None):
    """[(row, recorded, board, key, reason, pending)], each row posting the recorded key."""
    rows = []
    with TemporaryDirectory() as scratch:
        driver = cli_driver(Path(scratch))
        policy, _journal, steps = load(FIXTURE, Path(scratch), driver=driver)
        for index, (recorded, supply) in enumerate(steps):
            board = supply()
            if index == stop_at:
                return on_board(policy, board)
            with contextlib.redirect_stdout(io.StringIO()):
                key = driver(policy, board, policy.choose_key(board))
            rows.append((index, recorded, board, key, policy.last_reason,
                         policy._home_pending_item))
            post(policy, recorded["key"])
    return rows


def identity(item):
    return (item.name, item.tval, item.sval)


def withdrawn_this_visit(rows):
    """{row: the pack stacks taken out of Home this visit, as carried on that row's board}.

    Read from the recorded boards: a stack new in the pack on the board after a recorded Home
    take."""
    taken = set()
    carried = {}
    for (index, recorded, board, *_rest), following in zip(rows, rows[1:] + [None]):
        carried[index] = [item for item in board.inventory if identity(item) in taken]
        if recorded["reason"] == WITHDRAW_REASON and following is not None:
            before = {identity(item) for item in board.inventory}
            taken |= {identity(item) for item in following[2].inventory} - before
    return carried


def weight_cause(reason):
    return any(cause in reason for cause in WEIGHT_CAUSES)


class GenericTakenItemRule:
    """No town:blocked:* while a stack taken out this visit would clear the stated cause."""

    rows: list
    policy_weights: dict

    def test_no_block_while_a_taken_stack_would_clear_the_cause(self):
        carried = withdrawn_this_visit(self.rows)
        for index, _recorded, board, key, reason, _pending in self.rows:
            if not reason.startswith(BLOCKED_PREFIX) or not weight_cause(reason):
                continue
            weight, limit = self.policy_weights[index]
            clearing = [identity(item) for item in carried[index]
                        if weight - item.weight * item.count <= limit]
            with self.subTest(row=index, key=key):
                self.assertEqual(clearing, [], reason)


def replay_with_weights():
    rows = []
    weights = {}
    with TemporaryDirectory() as scratch:
        driver = cli_driver(Path(scratch))
        policy, _journal, steps = load(FIXTURE, Path(scratch), driver=driver)
        for index, (recorded, supply) in enumerate(steps):
            board = supply()
            weights[index] = (policy._inventory_weight(board), policy._inventory_weight_limit(board))
            with contextlib.redirect_stdout(io.StringIO()):
                key = driver(policy, board, policy.choose_key(board))
            rows.append((index, recorded, board, key, policy.last_reason,
                         policy._home_pending_item))
            post(policy, recorded["key"])
    return rows, weights


class Fixed546Test(GenericTakenItemRule, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.policy_weights = replay_with_weights()

    def test_the_recorded_window_is_the_stop(self):
        self.assertEqual(self.rows[MINING_CYCLE_ROW][1]["reason"], "town:end-mining-cycle")
        self.assertEqual(self.rows[SHOVEL_TAKE_ROW][1]["reason"], WITHDRAW_REASON)
        self.assertEqual(self.rows[HALT_ROW][1]["reason"],
                         "town:blocked:survival:inventory_weight_ready")
        weight, limit = self.policy_weights[HALT_ROW]
        self.assertGreater(weight, limit)

    def test_the_shovel_the_weight_refuses_is_not_queued(self):
        for index, _recorded, _board, key, _reason, pending in self.rows[MINING_CYCLE_ROW:]:
            with self.subTest(row=index, key=key):
                self.assertFalse(pending is not None and pending[1] == TVAL_DIGGING, pending)

    def test_no_town_block_in_the_window(self):
        for index, _recorded, _board, key, reason, _pending in self.rows:
            with self.subTest(row=index, key=key):
                self.assertFalse(reason.startswith(BLOCKED_PREFIX), reason)


class GateQueuesShovel546Test(GenericTakenItemRule, unittest.TestCase):
    """DECLARED CONSTRUCTED: the digger purchase's Home gate queues Home's shovel (before the fix)."""

    @classmethod
    def setUpClass(cls):
        with mock.patch.object(HengbotPolicy, "_home_digger_untakeable",
                               lambda *_args, **_kwargs: False):
            cls.rows, cls.policy_weights = replay_with_weights()

    def test_the_shovel_is_taken_as_recorded(self):
        index, recorded, _board, key, reason, _pending = self.rows[SHOVEL_TAKE_ROW]
        self.assertEqual((key, reason), (recorded["key"], WITHDRAW_REASON))

    def test_the_home_page_composes_the_weight_deposit(self):
        reasons = [reason for _index, _recorded, _board, _key, reason, _pending
                   in self.rows[SHOVEL_TAKE_ROW + 1:]]
        self.assertIn(WEIGHT_DEPOSIT_REASON, reasons)
        self.assertNotIn("home:route-claim-unfulfilled", reasons)


class MootKit546Test(unittest.TestCase):
    """DECLARED CONSTRUCTED: the mining set ended in town after the recorded shovel take."""

    def test_the_abandoned_kit_is_a_weight_deposit_again(self):
        def on_board(policy, board):
            shovel = next(item for item in board.inventory if item.is_digging_tool)
            refused_open = home_round_trip.deposit_refused(policy, shovel, board)
            policy._fundraising_mode = None
            relief = policy._weight_relief_selection(board)
            return (refused_open, home_round_trip.deposit_refused(policy, shovel, board),
                    [item.slot for item in relief.deposits], shovel.slot)

        with mock.patch.object(HengbotPolicy, "_home_digger_untakeable",
                               lambda *_args, **_kwargs: False):
            refused_open, refused_moot, deposits, slot = replay(SHOVEL_TAKE_ROW + 3, on_board)
        self.assertTrue(refused_open)
        self.assertFalse(refused_moot)
        self.assertIn(slot, deposits)


if __name__ == "__main__":
    unittest.main()
