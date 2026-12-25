"""A supply sold out in this town goes to the supplier circuit where no 1F set opens, also in a
restarted process (n1-c life-250, 2026-12-25 09:38:06, town:blocked:departure-unsatisfiable).

Recorded (tests/extract_n1c_250_tried_towns_stale_1225_fixture.py): the restarted process's whole
visit, replayed through the public ``choose_key`` as the soak CLI ran.  Magic-Eater Lv37, 58,518
gold, recall depth 53F, Cure Critical 1 of 10; the Temple, the Alchemist and the Black Market
had none, and the process had seen no price of it.  Row 30 stopped: the stock-out mining owner, asked
before the circuit, named the stop where the one rule dives instead of opening its set.

Not replayed: the inn, the other towns' shops, and the end with every town sold out.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-250-tried-towns-stale-1225"
STOP_ROW = 30
TELMORA = 1


class N1c250TriedTownsStaleTest(unittest.TestCase):
    def test_the_sold_out_supply_takes_the_circuit(self):
        with TemporaryDirectory() as raw:
            root = Path(raw)
            policy, journal, steps = load(FIXTURE, root, driver=cli_driver(root))
            self.assertEqual(journal[STOP_ROW]["reason"], "town:blocked:departure-unsatisfiable")
            for row, supply in steps[:STOP_ROW]:
                with contextlib.redirect_stdout(io.StringIO()):
                    policy.choose_key(supply())
                if row["key"]:
                    policy.confirm_key_posted(row["key"])
            self.assertIsNone(policy._cross_town_shopping)
            self.assertNotIn("cure-critical", policy._observed_departure_prices)
            board = steps[STOP_ROW][1]()
            with contextlib.redirect_stdout(io.StringIO()):
                key = policy.choose_key(board)
            self.assertEqual(policy.last_reason, f"town:cross-town-shopping:travel-{TELMORA}", key)
            circuit = policy._cross_town_shopping
            self.assertEqual((circuit.blocking_categories, circuit.tried_towns,
                              circuit.target_town_id), (("cure-critical",), [], TELMORA))


if __name__ == "__main__":
    unittest.main()
