"""The explore steered toward loot with no known way takes the shortest trip to it (1224).

n1-e life-026 (Magic-Eater, Angband 90F, 2026-12-24 23:40): the steered explore
(loot_frontier, owner 2026-11-13 「その品の方へ探索を寄せる」) took the frontier nearest the loot from
wherever the player stood, so each new goal could lie across the floor from the side it was
exploring and the walk went back and forth (owner 2026-12-11 「問題は同じ領域を無駄に何往復もする
こと」).  Now it takes the frontier of the shortest trip from the player through it to the loot.

- ``west-item`` (turn 4701905, the player at (17,188)): the live bot answered '9', the first step
  of a 24-step walk back to (27,173); the frontier (13,191) is 4 steps away.
- ``north-room`` (turn 4702331, the player at (36,116)): the frontier nearest the loot was (38,137),
  26 steps back the way it came; (35,114), 2 steps ahead, is where the live bot went on.

DECLARED RECONSTRUCTED: the policy starts on the floor visit's first board and is told of the live
bot's keys (tests/extract_deep_explore_trip_1224_fixture.py); the Magic-Eater's device lists (the
boards carry none): one staff row of *Destruction*, 22 charges at 95% (as
tests/test_destruction_loot_frontier_1123_recorded.py).
"""
import tests  # noqa: F401 -- isolate live runtime files

import json
import lzma
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from hengbot import loot_frontier, me_capability
from hengbot.model import SV_STAFF_DESTRUCTION, Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy, skill

FIXTURES = Path(__file__).with_name("fixtures") / "deep-explore-trip-1224"


class DeepExploreTripRecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")

    def last_answer(self, case):
        """(policy, last board, its key), the boards before it driven through choose_key."""
        rows = json.loads(lzma.decompress((FIXTURES / f"{case}.json.xz").read_bytes()))
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), dict(self.monrace))
        policy.prime(parse_snapshot(rows[0]["board"], self.monrace))
        for row in rows:
            board = parse_snapshot(row["board"], self.monrace)
            skill(policy, row["board"])
            policy._me_device_lists = {"staff": (board.turn, ({
                "name": me_capability.names("staff", SV_STAFF_DESTRUCTION)[0], "current": 22,
                "max": 22, "fail": 5, "success": 95},))}
            key = policy.choose_key(board)
            if row is not rows[-1]:
                policy.confirm_key_posted((row["live"] or [key])[0] or key)
        return policy, board, key

    def assert_goes_on(self, case, cell, key, goal):
        policy, board, answered = self.last_answer(case)
        self.assertEqual(board.player.position, cell)
        self.assertEqual((answered, policy.last_reason), (key, "explore"))
        self.assertEqual(policy._explore_goal_identity.position, goal)
        # The goal came from the steer: the loot with no known way was noted long enough.
        noted = getattr(policy, loot_frontier.NOTE)
        self.assertGreaterEqual(noted[3], loot_frontier.STEER_AFTER_BOARDS)

    def test_the_frontier_four_steps_away_is_taken_before_the_one_across_the_floor(self):
        self.assert_goes_on("west-item", Position(17, 188), "8", Position(13, 191))

    def test_the_side_being_explored_is_finished_before_the_walk_back(self):
        self.assert_goes_on("north-room", Position(36, 116), "4", Position(35, 114))


if __name__ == "__main__":
    unittest.main()
