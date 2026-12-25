"""The staff sequence's way home waits for the ordinary supplier circuit, as it does for the Word of
Recall circuit and the Black Market tours (n1-c life-250, 2026-12-25 04:43:12-04:43:25).

Recorded (tests/extract_n1c_250_cure_critical_trip_1225_fixture.py): the town-arrival checkpoint of
n1-c life-250 (Magic-Eater Lv37), replayed through the public ``choose_key`` as the soak CLI ran.
Row 57 pays the inn to Telmora for the Cure Critical the Outpost lacks; row 58 is the arrival, where
the staff sequence (phase "return") walked back to the inn ('7',
``me-staff:return-outpost-step-off``).  Morivant and Angwil went the same way, every town was then
marked tried without a shop seen, and the visit stopped as
``town:blocked:survival:cure_critical_ready``.

Without the fix row 58 answers the recorded way home.  Not replayed: Telmora's shop itself (the
recording never entered one).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-250-cure-critical-trip-1225"
LEG_ROW, ARRIVAL_ROW = 57, 58
TELMORA = 1


class N1c250CureCriticalTripTest(unittest.TestCase):
    def test_the_arrival_shops_instead_of_going_home(self):
        with TemporaryDirectory() as raw:
            root = Path(raw)
            policy, journal, steps = load(FIXTURE, root, driver=cli_driver(root))
            self.assertEqual((journal[LEG_ROW]["key"], journal[LEG_ROW]["reason"]),
                             ("3mb", "town:cross-town-shopping:travel-1"))
            self.assertEqual(journal[ARRIVAL_ROW]["reason"], "me-staff:return-outpost-step-off")
            for row, supply in steps[:ARRIVAL_ROW]:
                with contextlib.redirect_stdout(io.StringIO()):
                    policy.choose_key(supply())
                if row["key"]:
                    policy.confirm_key_posted(row["key"])
            board = steps[ARRIVAL_ROW][1]()
            with contextlib.redirect_stdout(io.StringIO()):
                key = policy.choose_key(board)
            self.assertEqual(policy._effective_town_id(board), TELMORA)
            self.assertEqual(policy._cross_town_shopping.blocking_categories, ("cure-critical",))
            self.assertTrue(policy._cross_town_trip_holds_town(board))
            # No shelf of Telmora seen: the arrival alone does not try it (n1c-250-tried-towns).
            self.assertEqual(policy._cross_town_shopping.tried_towns, [])
            self.assertFalse(policy.last_reason.startswith("me-staff:"), policy.last_reason)
            self.assertEqual(policy.last_reason, "shop:travel", key)


if __name__ == "__main__":
    unittest.main()
