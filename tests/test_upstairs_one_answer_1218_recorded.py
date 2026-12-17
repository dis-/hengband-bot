"""One answer to "which up stair may be taken" (policy ``_is_upstairs_target``, upstairs-one-answer-1218).

The answer refuses the up stair back to a floor an escape by stairs left (fled_floor_stairs
``leads_back``).  The recorded 70F/71F pair and the ordinary climb are
tests/test_n1c_242_climb_leads_back_1218_recorded.py.  Here:

* the last resort: the emergency ladder, every other answer spent, takes the stair back in place of
  its wait (named permission ``back_to_fled_floor``, ``emergency:stairs-back``).  Recorded: n1-c
  life-156's 10F boards (tests/test_n1c_156_blind_maze_recorded.py), hit from an unknown cell on
  the clubbed board.  DECLARED CONSTRUCTED as in that test: afraid (no blow answers, the ladders
  reach their wait) and the 12F up shaft under the player (``with_up_stair_underfoot``); and the
  stair recorded as one back to a fled floor (the fled_floor_stairs record set before each
  decision: the life fled no floor there).
* the walk's goal kind: ``_upstairs_goal`` makes a new lambda on every call, and goal_route keys a
  committed route by the predicate's code (``goal_kind``), so the commitment of one board is the
  one of the next board, refused or permitted.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import unittest

from hengbot import fled_floor_stairs, goal_route
from hengbot.model import parse_snapshot
from hengbot.policy import HengbotPolicy
from tests import test_n1c_156_blind_maze_recorded as maze
from tests import test_n1c_deaths_1101_recorded as d57


# TEST_FAKERY_LINT_ALLOW: recorded-mutated: no recorded life reaches the last rung; afraid and the up shaft are constructed (module docstring)
def drive(*, fled):
    """{turn: (key, reason)} of the afraid boards with the up shaft underfoot."""
    policy, answers = maze.new_policy(), {}
    for raw in maze.boards():
        raw = maze.with_up_stair_underfoot(raw)
        raw["player"]["status"]["afraid"] = True
        board = parse_snapshot(copy.deepcopy(raw), policy._monrace_knowledge)
        if fled:
            # DECLARED CONSTRUCTED: the stair underfoot leads back to a fled floor.
            setattr(policy, fled_floor_stairs.MEMORY, {board.floor_key: frozenset({maze.STAIR})})
        key = d57.loops.decide(policy, raw)
        answers[raw["turn"]] = (key, policy.last_reason)
        policy.confirm_key_posted(key)
        if raw["turn"] == maze.CLUBBED:
            return policy, board, answers


class LastResortTest(unittest.TestCase):
    def test_the_stair_back_goes_in_place_of_the_wait(self):
        policy, board, answers = drive(fled=True)
        self.assertTrue(fled_floor_stairs.leads_back(policy, board, maze.STAIR))
        self.assertFalse(policy._is_upstairs_target(board, board.grid_at(maze.STAIR)))
        self.assertEqual(answers[maze.CLUBBED], ("<", "emergency:stairs-back"))

    def test_an_ordinary_stair_is_taken_before_the_last_resort(self):
        policy, board, answers = drive(fled=False)
        key, reason = answers[maze.CLUBBED]
        self.assertEqual(key, "<")
        self.assertNotEqual(reason, "emergency:stairs-back")


class GoalKindTest(unittest.TestCase):
    def test_one_goal_kind_across_boards_and_permissions(self):
        policy = HengbotPolicy()
        first, second = object(), object()
        kinds = {goal_route.goal_kind(policy._upstairs_goal(first)),
                 goal_route.goal_kind(policy._upstairs_goal(second)),
                 goal_route.goal_kind(policy._upstairs_goal(second, back_to_fled_floor=True))}
        self.assertEqual(len(kinds), 1)
        self.assertIn("_upstairs_goal", kinds.pop())


if __name__ == "__main__":
    unittest.main()
