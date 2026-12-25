"""The Magic-Eater's staff search looks at the shelf of the town it paid the inn for (n1-e life-027,
2026-12-25 13:55:08-13:57:08: 24 legs to Morivant and 23 back, about 23,000 gold).

Recorded (tests/extract_n1e_027_staff_search_pingpong_1225_fixture.py), replayed through the public
``choose_key`` as the soak CLI ran: stage 1 (Identify and Detect Treasure) was sold out in the Outpost,
row 49 left for Morivant, and row 55 went home from there without a look at its Magic shop; row 59
left again.

DECLARED CONSTRUCTED: ``searched_towns`` holding Morivant on the second Outpost board.  Not replayed:
Morivant's Magic shop itself.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import me_staff_sequence as sequence
from hengbot.policy_constants import MORIVANT_TOWN_ID, OUTPOST_TOWN_ID
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1e-027-staff-search-pingpong-1225"
OUT_ROW, HOME_ROW, SECOND_OUT_ROW = 49, 55, 59
OUT, HOME = "me-staff:search-staff", "me-staff:return-to-shop"


class StaffSearchPingpongTest(unittest.TestCase):
    def test_the_town_reached_is_looked_at_and_not_paid_for_twice(self):
        with TemporaryDirectory() as raw:
            root = Path(raw)
            policy, journal, steps = load(FIXTURE, root, driver=cli_driver(root))
            self.assertEqual([journal[row]["reason"] for row in (OUT_ROW, HOME_ROW, SECOND_OUT_ROW)],
                             [OUT, HOME, OUT])
            reasons = {}
            for index, (row, supply) in enumerate(steps[:SECOND_OUT_ROW + 1]):
                board = supply()
                if index == SECOND_OUT_ROW:
                    self.assertEqual(policy._effective_town_id(board), OUTPOST_TOWN_ID)
                    sequence.state(policy).searched_towns[MORIVANT_TOWN_ID] = board.turn - 1
                with contextlib.redirect_stdout(io.StringIO()):
                    key = policy.choose_key(board)
                reasons[index] = policy.last_reason
                if index == HOME_ROW:
                    self.assertEqual(policy._effective_town_id(board), MORIVANT_TOWN_ID)
                    self.assertTrue(policy.last_reason.startswith("shop:"), (key, policy.last_reason))
                    self.assertIn(OUTPOST_TOWN_ID, sequence.state(policy).searched_towns)
                if row["key"]:
                    policy.confirm_key_posted(row["key"])
            self.assertEqual(reasons[OUT_ROW], OUT)
            self.assertNotIn(reasons[SECOND_OUT_ROW], (OUT, HOME))


if __name__ == "__main__":
    unittest.main()
