"""The 50F+ stuck escape walks to the far edge of the player's own *Destruction* circle (1224).

Owner 2026-12-14: 「…無駄な移動を省き、報酬の良いモンスターを可能な限り倒し、アイテムの回収率を高め
なければならない。」.  The ring between the circle's proven radius and the radius the game drew is
unknown and no crossing, so no known staircase or frontier beyond it had a route, and under the
deep verdict's leave Recall was read (``stuck:deep-recall``) with the explore's own goal there, the
circle's far edge (destroyed_ground ``edge``, 2026-12-17), a few steps off.

Recorded: two floors of n1-c life-249 (Magic-Eater, Angband 80F+, 2026-12-24), each from its
first-board policy checkpoint through the public ``choose_key``
(tests/extract_stuck_circle_edge_1224_fixture.py); every board before the last answers as the live
bot did, and on the last the live bot read Recall:

- ``no-goal`` (21:05, turn 8101776): the player at (23,170), HP 956/974, no staircase and no
  frontier known, an edge at (14,178);
- ``no-route`` (22:32, turn 8263586): the player at (12,33), HP 1043/1114, two staircases and 31
  frontiers known with no route, an edge at (1,23).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from hengbot import deep_t1_verdict, deep_teleport, destroyed_ground
from hengbot.model import Position
from support.town_arrival_fixture import load

FIXTURES = Path(__file__).with_name("fixtures") / "stuck-circle-edge-1224"


class StuckCircleEdgeRecordedTest(unittest.TestCase):
    def last_answer(self, case, last=contextlib.nullcontext):
        """(policy, last board, its key, the recorded row): the boards before it answered as live;
        ``last``: a context for the last answer."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy, _journal, steps = load(FIXTURES / case, Path(directory.name))
        policy._in_store_ops_enabled = True
        for recorded, supply in steps:
            final = recorded is steps[-1][0]
            with contextlib.redirect_stdout(io.StringIO()), (last() if final else contextlib.nullcontext()):
                board = supply()
                key = policy.choose_key(board)
            if final:
                return policy, board, key, recorded
            self.assertEqual((key, policy.last_reason), (recorded["key"], recorded["reason"]))
            if key:
                policy.confirm_key_posted(key)

    def assert_walks_to_the_edge(self, case, cell, key, goal):
        policy, board, answered, recorded = self.last_answer(case)
        self.assertEqual(recorded["reason"], deep_teleport.STUCK_RECALL_REASON)
        self.assertEqual(board.player.position, cell)
        self.assertEqual((answered, policy.last_reason), (key, deep_teleport.STUCK_WALK_REASON))
        self.assertEqual(getattr(policy, deep_teleport.LEAVE_TOUR_MEMORY)[3], goal)
        self.assertTrue(destroyed_ground.edge(policy, board, goal))

    def test_with_no_goal_known_the_edge_is_walked_to(self):
        self.assert_walks_to_the_edge("no-goal", Position(23, 170), "8", Position(14, 178))

    def test_with_no_route_to_the_known_goals_the_edge_is_walked_to(self):
        self.assert_walks_to_the_edge("no-route", Position(12, 33), "8", Position(1, 23))

    def test_outside_the_leave_the_edge_is_no_goal(self):
        """Only ``LEAVE_FRONTIER_STEPS`` bounds the walk to an edge, so without the leave the board
        reads Recall.  DECLARED: the stuck escape is told there is no deep verdict; every recorded
        case was under the leave."""
        original = deep_teleport.stuck_key

        def outside(policy, snapshot, **kwargs):
            with mock.patch.object(deep_t1_verdict, "verdict", return_value=None):
                return original(policy, snapshot, **kwargs)
        for case in ("no-goal", "no-route"):
            with self.subTest(case):
                policy, _board, key, recorded = self.last_answer(
                    case, lambda: mock.patch.object(deep_teleport, "stuck_key", outside))
                self.assertEqual((key, policy.last_reason), (recorded["key"], recorded["reason"]))


if __name__ == "__main__":
    unittest.main()
