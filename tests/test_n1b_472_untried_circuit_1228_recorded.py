"""A supplier circuit with a town still to ask outlives the forced departure (n1-b life-472, 2026-12-28).

Recorded (tests/extract_n1b_472_untried_circuit_1228_fixture.py): the visit 20:57:38-21:00:11, 0 Cure
Critical of 10 and 2,658 gold.  It asked no other town and left for Angband 95F with none.

DECLARED CONSTRUCTED: the circuit put back before the first board is the one the decision row of
20:54:54 shows (opened for one Cure Critical, no town tried).  The first town board of 20:55:47 forgot
it, before this checkpoint.  The boards are as recorded.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot.policy_types import CrossTownShoppingExpedition
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-472-untried-circuit-2057"
DEPARTURE = "town:repetition-depart:recall"
LEG = "town:cross-town-shopping:travel-"


def visit(case, tried):
    """(policy, reason, row, rows, held) at the first decision that differs from the record, or at
    the record's last row, the departure."""
    directory = TemporaryDirectory()
    case.addCleanup(directory.cleanup)
    root = Path(directory.name)
    policy, journal, steps = load(FIXTURE, root, driver=cli_driver(root))
    case.assertEqual(journal[-1]["reason"], DEPARTURE)
    held = CrossTownShoppingExpedition(
        trigger_town_id=0, blocking_categories=("cure-critical",), shortage_costs={"cure-critical": 115},
        reserve=1000, required_gold=1115, candidate_order=(1, 2, 3), tried_towns=list(tried))
    policy._cross_town_shopping = held
    for index, (row, supply) in enumerate(steps):
        board = supply()
        with contextlib.redirect_stdout(io.StringIO()):
            key = policy.choose_key(board)
        if (key, policy.last_reason) != (row["key"], row["reason"]):
            break
        if key:
            policy.confirm_key_posted(key)
    return policy, policy.last_reason, index, len(steps), held


class UntriedCircuitTest(unittest.TestCase):
    def test_the_visit_asks_the_town_not_tried_yet(self):
        policy, reason, row, rows, held = visit(self, tried=())
        self.assertTrue(reason.startswith(LEG), (reason, row, rows))
        self.assertLess(row, rows - 1)
        self.assertIs(policy._cross_town_shopping, held)

    def test_a_circuit_that_asked_every_town_is_forgotten(self):
        policy, _reason, _row, _rows, held = visit(self, tried=(1, 2, 3))
        self.assertIsNot(policy._cross_town_shopping, held)


if __name__ == "__main__":
    unittest.main()
