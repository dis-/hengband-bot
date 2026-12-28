"""The visit whose Cure Critical is sold out goes on: other towns, then the restock wait (n1-b life-472,
2026-12-28 10:44:18 and 11:13:57, town:blocked:survival:cure_critical_ready with 1 potion of 10).

Recorded (tests/extract_n1b_472_cure_stop_1228_fixture.py): both visits from the arrival to the stop,
replayed through the public ``choose_key`` as the soak CLI ran.

* ``CircuitOfAnEarlierStayTest``: the boards as recorded.  The supplier circuit held at the arrival
  was an earlier stay's, all its towns "tried"; the visit starts its own.
* ``ShelfPastItsWindowTest``: DECLARED CONSTRUCTED, the held circuit is put back after the first board
  (a stay that tried every town itself), so the visit runs as recorded up to the stop: a Ration bought
  in the wait ended it, and neither the wait nor the route answered.  The boards after the first
  changed decision are ``Town``'s (test_n1c_250_cure_wait_1326_recorded).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import restock_wait
from hengbot.model import STORE_ALCHEMIST, STORE_TEMPLE
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from test_n1c_250_cure_wait_1326_recorded import STOP, WAIT, Town

FIXTURES = Path(__file__).with_name("fixtures")
VISITS = ("n1b-472-cure-stop-1044", "n1b-472-cure-stop-1113")
CIRCUIT = "town:cross-town-shopping:travel-1"


def first_change(case, name, *, keep_circuit):
    """(policy, board, key, reason, row, rows, the held circuit) at the first decision that differs
    from the record; the stop itself is the record's last row."""
    directory = TemporaryDirectory()
    case.addCleanup(directory.cleanup)
    root = Path(directory.name)
    policy, journal, steps = load(FIXTURES / name, root, driver=cli_driver(root))
    case.assertEqual(journal[-1]["reason"], STOP)
    held = policy._cross_town_shopping
    case.assertEqual(held.tried_towns, [1, 2, 3])
    for index, (row, supply) in enumerate(steps):
        board = supply()
        with contextlib.redirect_stdout(io.StringIO()):
            key = policy.choose_key(board)
        reason = policy.last_reason
        if index == 0 and keep_circuit:
            policy._cross_town_shopping = held
        if (key, reason) != (row["key"], row["reason"]):
            return policy, board, key, reason, index, len(steps), held
        if key:
            policy.confirm_key_posted(key)
    return policy, board, key, reason, index, len(steps), held


class CircuitOfAnEarlierStayTest(unittest.TestCase):
    def test_the_visit_starts_its_own_circuit(self):
        for name in VISITS:
            with self.subTest(name):
                policy, _board, _key, reason, row, rows, held = first_change(
                    self, name, keep_circuit=False)
                self.assertEqual(reason, CIRCUIT)
                self.assertLess(row, rows - 1)
                self.assertIsNot(policy._cross_town_shopping, held)
                self.assertEqual(policy._cross_town_shopping.tried_towns, [])
                self.assertEqual(policy._cross_town_shopping.target_town_id, 1)


class ShelfPastItsWindowTest(unittest.TestCase):
    def check(self, name):
        policy, board, key, reason, _row, _rows, held = first_change(self, name, keep_circuit=True)
        self.assertNotEqual(reason, STOP)
        self.assertIs(policy._cross_town_shopping, held)
        self.assertIn(policy._shopping_approach_store_type, (STORE_TEMPLE, STORE_ALCHEMIST))

        def town(stocked):
            made = Town(copy.deepcopy(policy), board, stocked=stocked, rest=800)
            made.policy.confirm_key_posted(key)
            made.board = made.after(key, reason)
            return made

        with self.subTest("restocked"):
            made = town(stocked=True)
            while not made.bought:
                self.assertLess(len(made.reasons), 10, made.reasons)
                self.assertNotEqual(made.step()[1], STOP, made.reasons)
            self.assertEqual(made.bought, 9)
        with self.subTest("still sold out"):
            made = town(stocked=False)
            while made.step()[1] != WAIT:
                self.assertLess(len(made.reasons), 10, made.reasons)
                self.assertNotIn(STOP, made.reasons)
            self.assertEqual(restock_wait.wait_ware(made.policy), restock_wait.CURE)

    def test_both_shops_past_their_window(self):
        self.check("n1b-472-cure-stop-1044")

    def test_the_temple_past_its_window_and_the_alchemist_known_sold_out(self):
        self.check("n1b-472-cure-stop-1113")


if __name__ == "__main__":
    unittest.main()
