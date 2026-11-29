"""The Q34 -> Q1 opening route releases the Magic-Eater instead of stopping (n1-b life-424, 1129).

n1-b life-424 (Klackon Magic-Eater CL15) reported Q34 and picked up its Ring of Warning
(18:13, the opening route then owned the town), bought a shovel for the mining kit and found its
pack full for the kit's detection scroll (``purchase-pack-full:fundraising-detection``).  The route
stopped the Magic-Eater (``quest:blocked:opening-route``, 18:13:25 and 18:13:5x) where it released
every other class (902a0cd9dd); a route step that cannot be done is no stop either
(MAINTAINABILITY.md rule 2): the character is released and the ordinary town goes on.

Recorded (tests/extract_n1b_424_opening_route_1129_fixture.py, ``n1b-424-opening-route-1129``): the
town-arrival checkpoint of 18:13:11 and its 55 journal rows, the last the recorded stop.  Replayed
through ``choose_key`` from the restored arrival policy, each recorded key acknowledged as posted.
"""
import tests  # noqa: F401 -- isolate runtime files

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot.policy import HengbotPolicy
from hengbot.policy_opening import OPENING_Q1_RELEASED, OPENING_Q1_RELEASED_REASON
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-424-opening-route-1129"
STOP_ROW = 54


def _decide(policy, board):
    with mock.patch.object(HengbotPolicy, "_publish_character_dump", lambda *a, **k: None):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return policy.choose_key(board)


class OpeningRoute1129RecordedTest(unittest.TestCase):

    def test_the_full_pack_for_the_kit_releases_the_route_and_the_town_goes_on(self):
        with TemporaryDirectory() as scratch:
            with mock.patch.object(HengbotPolicy, "_publish_character_dump", lambda *a, **k: None):
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    policy, _journal, steps = load(FIXTURE, Path(scratch))
            decided = []
            for recorded, supply in steps:
                board = supply()
                key = _decide(policy, board)
                decided.append((recorded["row"], key, policy.last_reason))
                if recorded["key"]:
                    policy.confirm_key_posted(recorded["key"])
            self.assertEqual(steps[STOP_ROW][0]["reason"], "quest:blocked:opening-route")
            for row, key, reason in decided:
                self.assertFalse(reason.startswith("quest:blocked:"), (row, key, reason))
            row, key, reason = decided[STOP_ROW]
            self.assertTrue(key, (row, reason))
            self.assertEqual(getattr(policy, OPENING_Q1_RELEASED),
                             "purchase-pack-full:fundraising-detection")
            self.assertFalse(policy._opening_q1_active(board))
            self.assertNotEqual(reason, OPENING_Q1_RELEASED_REASON, key)


if __name__ == "__main__":
    unittest.main()
