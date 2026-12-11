"""The 50F+ stuck walk keeps the goal it walks to outside the LEAVE verdict too (deep_teleport
``stuck_key`` / ``_tour_step``, 2026-12-11; owner 「問題は同じ領域を無駄に何往復もすること」).

DECLARED CONSTRUCTED: two frontier goals A (5,20) and B (5,2) of a floor, no staircase, no T1
verdict.  From (5,13) A is the nearer (7 against 11); on the next board the player stands at
(5,8), where B is the nearer (6 against 12).  Before
the change the walk outside the leave asked the nearest goal on every board and turned for B;
now it keeps A while A is still a goal with a route.  The route search is the fake
``_nearest_goal_step`` below (the step is the goal itself, the committed path ends there).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import unittest
from types import SimpleNamespace
from unittest import mock

from hengbot import deep_t1_verdict, deep_teleport, goal_route
from hengbot.model import Position

A, B = Position(5, 20), Position(5, 2)
FLOOR = (1, 95, 0)


class FakePolicy:
    def __init__(self):
        self.last_reason = None
        self._stuck_escape_streak = 0
        self.picked = None

    def _nearest_goal_step(self, snapshot, predicate):
        here = snapshot.player.position
        goals = [cell for cell in (A, B) if predicate(SimpleNamespace(position=cell))]
        if not goals:
            return None
        self.picked = min(goals, key=here.distance_to)
        return self.picked

    def _step_toward(self, snapshot, step):
        return step


def board(position, turn):
    return SimpleNamespace(player=SimpleNamespace(recalling=False, position=position),
                           floor_key=FLOOR, turn=turn)


class StuckWalkKeepsGoalTest(unittest.TestCase):
    def test_the_goal_picked_first_is_kept_when_another_comes_nearer(self):
        policy = FakePolicy()
        with mock.patch.object(deep_t1_verdict, "committed_walk_key", return_value=None), \
                mock.patch.object(deep_t1_verdict, "verdict", return_value=None), \
                mock.patch.object(deep_teleport, "_stuck_goals", return_value=(set(), {A, B})), \
                mock.patch.object(goal_route, "committed_path", lambda policy, predicate: [policy.picked]):
            first = deep_teleport.stuck_key(policy, board(Position(5, 13), 100))
            second = deep_teleport.stuck_key(policy, board(Position(5, 8), 104))
        self.assertEqual(first, A)
        self.assertEqual(second, A)
        self.assertEqual(policy.last_reason, deep_teleport.STUCK_WALK_REASON)
        memory = getattr(policy, deep_teleport.LEAVE_TOUR_MEMORY)
        self.assertEqual((memory[0], memory[1], memory[3]), (FLOOR, 0, A))


if __name__ == "__main__":
    unittest.main()
