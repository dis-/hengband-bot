"""n1-a life-546: the weight relief left the weight to a Home deposit Home's page never composed.

n1-a life-546 (Amberite Rogue CL47, HP 1070, 14645 gold, build e835e262a) stopped in town on
2026-12-01 03:38:54 under town:blocked:survival:inventory_weight_ready.  It arrived at 189.1 lb of
a 180.0 lb limit (no speed lost: the tolerated weight is 215.9 lb, player-speed.cpp:43-51) and
bought two Scrolls of Word of Recall (row 4, 1.0 lb) to 190.1 lb.  The relief's route
(policy_home ``_weight_relief_selection``) was ``deposit`` (the spare 30.0 lb lance would clear
the 10.1 lb excess, Home had room), so the weight's answer (overweight_departure
``relief_spent_key``) left the weight to Home's deposit owner.  Home's page composed no deposit:
the cap tidy of town 2 (a full-Home relief, ``relief_of``) waits for its own town and hides every
Home deposit while it waits (policy_home ``_find_home_deposit_on``), so the Home page left with
policy:none-store-exit (rows 1 and 9).  The town end's stop survival:inventory_weight_ready (row
13) was not a cause the relief chain answered (``blocked_relief``), and the bot halted.

Fixture ``n1a-546-weight-halt-1201`` (tests/extract_n1a_546_weight_halt_1201_fixture.py): the
town-arrival checkpoint and the visit's 14 decisions, replayed through the public ``choose_key``
with the live CLI's rewrites (replay_town_arrival.cli_driver), each row posting the recorded key.

- The fix: Home's routes are spent when Home's page composes no deposit (overweight_departure
  ``home_deposit_composes``, the composer's own answer); the relief then sells the surplus, and
  with no walk to a buyer gives way at the tolerated weight (2026-11-27); the town end departs on
  row 7 instead of opening the optional mining cycle.  The town end's weight leaf is a cause of
  the relief ladder (``relief_cause``), whose halt is only its last step.
- DECLARED CONSTRUCTED (the relief trusts the route as before the fix: ``home_deposit_composes``
  answers True): the visit reaches the recorded stop on row 13, where the halt's ladder
  (``blocked_relief``, every other owner spent) gives way and the next decision departs.

The generic rule over every run: no town:blocked:* decision names the weight while the load
costs no speed (``overweight_departure.tolerated``).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import overweight_departure
from hengbot.policy import staged_prompt_chain_matches
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-weight-halt-1201"
BUY_ROW = 4
MINING_CYCLE_ROW = 7
HALT_ROW = 13
HALT_REASON = "town:blocked:survival:inventory_weight_ready"
# The blocked reasons whose stated cause is the pack's weight.
WEIGHT_CAUSES = ("inventory_weight_ready", "overweight")
DEPARTURE_REASONS = ("town:repetition-depart", "town:depart", "town:visit-depart",
                     "town:end-depart", "town:recall")


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def replay(*, repeats_at_end=0):
    """[(row, recorded, weight, limit, tolerated, key, reason)]; then the last board decided
    ``repeats_at_end`` more times, each posting its own key."""
    rows = []
    with TemporaryDirectory() as scratch:
        driver = cli_driver(Path(scratch))
        policy, _journal, steps = load(FIXTURE, Path(scratch), driver=driver)
        board = None
        for index, (recorded, supply) in enumerate(steps):
            board = supply()
            weight = policy._inventory_weight(board)
            limit = policy._inventory_weight_limit(board)
            tolerated = overweight_departure.tolerated(policy, board)
            with contextlib.redirect_stdout(io.StringIO()):
                key = driver(policy, board, policy.choose_key(board))
            rows.append((index, recorded, weight, limit, tolerated, key, policy.last_reason))
            post(policy, recorded["key"])
        for _ in range(repeats_at_end):
            with contextlib.redirect_stdout(io.StringIO()):
                key = driver(policy, board, policy.choose_key(board))
            rows.append((len(rows), None, policy._inventory_weight(board),
                         policy._inventory_weight_limit(board),
                         overweight_departure.tolerated(policy, board), key, policy.last_reason))
            post(policy, key)
    return rows


def departs(reason):
    return reason.startswith(DEPARTURE_REASONS)


class GenericToleratedWeightRule:
    """No town:blocked:* naming the weight while the load costs no speed."""

    rows: list

    def test_no_weight_halt_while_the_load_costs_no_speed(self):
        for index, _recorded, _weight, _limit, tolerated, key, reason in self.rows:
            with self.subTest(row=index, key=key):
                self.assertFalse(
                    tolerated and reason.startswith("town:blocked:")
                    and any(cause in reason for cause in WEIGHT_CAUSES), reason)


class Fixed546Test(GenericToleratedWeightRule, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = replay()

    def test_the_recorded_window_is_the_stop(self):
        self.assertEqual(self.rows[BUY_ROW][1]["reason"], "shop:in-store-buy")
        self.assertEqual(self.rows[MINING_CYCLE_ROW][1]["reason"], "town:end-mining-cycle")
        self.assertEqual(self.rows[HALT_ROW][1]["reason"], HALT_REASON)
        # 189.1 lb on arrival, 190.1 lb after the recall scrolls; 180.0 lb limit, no speed lost.
        self.assertEqual(self.rows[0][2:5], (1891, 1800, True))
        self.assertEqual(self.rows[HALT_ROW][2:5], (1901, 1800, True))
        self.assertEqual(overweight_departure.tolerated_weight(1800), 2159)

    def test_the_rows_before_the_town_end_are_unchanged(self):
        for index, recorded, *_rest, key, reason in self.rows[:MINING_CYCLE_ROW]:
            with self.subTest(row=index):
                self.assertEqual((key, reason), (recorded["key"], recorded["reason"]))

    def test_the_town_end_departs_by_the_ladder(self):
        key, reason = self.rows[MINING_CYCLE_ROW][5:7]
        self.assertTrue(departs(reason), (key, reason))
        self.assertNotIn(HALT_REASON, [row[6] for row in self.rows])


class ConstructedTrustedRouteTest(GenericToleratedWeightRule, unittest.TestCase):
    """DECLARED CONSTRUCTED: Home's composer is read as composing the deposit (the route trusted,
    as before the fix), so the visit reaches the recorded stop and the halt's ladder answers."""

    @classmethod
    def setUpClass(cls):
        with mock.patch.object(overweight_departure, "home_deposit_composes",
                               lambda policy, board: True):
            cls.rows = replay(repeats_at_end=2)

    def test_the_recorded_visit_reaches_the_town_end_stop(self):
        for index, recorded, *_rest, key, reason in self.rows[:HALT_ROW]:
            with self.subTest(row=index):
                self.assertEqual((key, reason), (recorded["key"], recorded["reason"]))

    def test_the_halt_gives_way_and_the_visit_departs(self):
        self.assertNotEqual(self.rows[HALT_ROW][6], HALT_REASON)
        self.assertFalse(self.rows[HALT_ROW][6].startswith("town:blocked:"))
        self.assertTrue(any(departs(row[6]) for row in self.rows[HALT_ROW:]),
                        [row[5:7] for row in self.rows[HALT_ROW:]])


if __name__ == "__main__":
    unittest.main()
