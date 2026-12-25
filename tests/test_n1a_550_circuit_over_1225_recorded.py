"""A supplier circuit whose ware was bought pays no further leg (n1-a life-550, 2026-12-25
13:00:54-13:03:38: ten legs to Telmora and ten back, then town:blocked:stage-deadline:home).

Recorded (tests/extract_n1a_550_circuit_over_1225_fixture.py), replayed through the public
``choose_key`` as the soak CLI ran: the circuit left Morivant for Restore Intelligence, bought it in
the Outpost and drank it (row 37), and at row 44 paid a leg to Telmora for nothing; there the Q2
return took it home (row 58), and row 74 paid the same leg again.

DECLARED CONSTRUCTED: the arrival in Telmora with intelligence still drained (``short``) and the leg
as posted (``target_town_id``).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-circuit-over-1225"
TELMORA = 1
DRANK_ROW, LEG_ROW, HOME_ROW, SECOND_LEG_ROW = 37, 44, 58, 74
LEG, HOME = "town:cross-town-shopping:travel-1", "fixedquest:q2-teleport"


def choose(policy, board):
    with contextlib.redirect_stdout(io.StringIO()):
        key = policy.choose_key(board)
    return key, policy.last_reason


# TEST_FAKERY_LINT_ALLOW: recorded-mutated: intelligence still drained (the ware still short), the control only
def short(board):
    return replace(board, player=replace(board.player, drained_stats=("int",)))


class CircuitOverTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        root = Path(directory.name)
        policy, cls.journal, steps = load(FIXTURE, root, driver=cli_driver(root))
        for row, supply in steps[:LEG_ROW]:
            choose(policy, supply())
            if row["key"]:
                policy.confirm_key_posted(row["key"])
        cls.before = policy
        cls.boards = {row: steps[row][1]() for row in (LEG_ROW, HOME_ROW)}

    def test_the_bought_ware_ends_the_circuit(self):
        self.assertEqual([self.journal[row]["reason"] for row in
                          (DRANK_ROW, LEG_ROW, HOME_ROW, SECOND_LEG_ROW)],
                         ["restore:quaff-int", LEG, HOME, LEG])
        policy, board = copy.deepcopy(self.before), self.boards[LEG_ROW]
        self.assertEqual(policy._cross_town_shopping.blocking_categories, ("stat-restore:int",))
        key, reason = choose(policy, board)
        self.assertNotIn("cross-town-shopping", reason, key)
        self.assertNotIn("town:blocked", reason, key)
        self.assertIsNone(policy._cross_town_shopping.target_town_id)

    def test_a_short_ware_holds_the_town_reached(self):
        """The control: the same arrival with the ware still short keeps the Q2 return waiting."""
        policy = copy.deepcopy(self.before)
        policy._cross_town_shopping.target_town_id = TELMORA
        telmora = short(self.boards[HOME_ROW])
        _key, reason = choose(policy, telmora)
        self.assertNotEqual(reason, HOME)
        self.assertTrue(policy._cross_town_trip_holds_town(telmora))
        self.assertIsNone(policy._cross_town_shopping.target_town_id)
        self.assertNotIn(TELMORA, policy._cross_town_shopping.tried_towns)


if __name__ == "__main__":
    unittest.main()
