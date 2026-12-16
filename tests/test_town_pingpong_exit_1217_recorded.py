"""A town walk that alternates between the same cells changes its route, then gives its goal up.

n1-a life-550 (2026-12-16 20:27-20:36, town 0): the inn leg town:cross-town-bm-tour:travel-1
stepped '1' (22,92) -> (23,91) and '9' back for 1500 decisions until the town-residence stop.  The
cause of that walk (two worthless piles the budget refused only while they were in view) is fixed
by the pile memory (town-pile-memory-1216).  What stayed: the ping-pong guard read the round from
the fourth step and escalated every fourth, and nothing changed.  In town its escalation's leave
answers nothing, and the town map route never read the cell it left.  Now the town map route asks
the guard (pingpong_guard ``town_route``): it keeps off the left cell while another way exists,
and an escalation in town gives the walk's goal up for the visit.

Recorded: the capture's 61 decisions and their boards
(tests/fixtures/n1a-550-town-pile-memory-1216, extracted by
tests/extract_n1a_550_town_pile_memory_1216_fixture.py).  **The pile memory is switched off in
these tests** (``town_pack_budget.observe_piles`` does nothing): that recreates the alternation on
today's main.  Each recorded board goes through the policy's observation and the guard's
observation (as ``choose_key`` orders them), then the leg's own route (``_town_teleport_route``,
the route ``_town_teleport_key`` steps along) decides the step, and the guard is told the step
(``note_emitted``).  ``choose_key`` itself is not run: a fresh policy has no bm tour record and
the capture's policy state is a summary, not a checkpoint.  The walk is open loop: the recorded
boards follow the recorded alternation, so the replay stops at the first step that leaves it.
"""
import tests  # noqa: F401 -- runtime-file isolation

import contextlib
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import bm_tour, pingpong_guard, town_pack_budget
from hengbot.model import Position, parse_snapshot
from hengbot.policy_constants import DIRECTION_KEYS
from support.town_arrival_fixture import load
from tests.support.recorded import _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-town-pile-memory-1216"
REASON = "town:cross-town-bm-tour:travel-1"
INN_LEG_TOWN = 1
INN = Position(37, 119)
PASSAGE = Position(22, 92)
CORNER = Position(23, 91)
ALTERNATION = frozenset({PASSAGE, CORNER})
# The corner's ways out other than the passage (the pile-memory test's ROUND_ABOUT).
ROUND_ABOUT = frozenset({Position(22, 90), Position(22, 91), Position(23, 90),
                         Position(24, 90), Position(24, 91)})
# The guard reads a round of two moves repeated ROUND_TRIPS times; the first board has no
# previous move, so the round is read on board 2 * ROUND_TRIPS and its refusal steers the board
# after it.  The give-up needs the same round once more.
ROUTE_BOUND = 2 * pingpong_guard.ROUND_TRIPS + 1
GOAL_BOUND = ROUTE_BOUND + 2 * pingpong_guard.ROUND_TRIPS
# A normal town visit (n1-c life-220, 2026-11-22 06:26:42: the recorded town-arrival checkpoint
# and its first 12 journal rows, shop travel and purchases).
NORMAL_VISIT = Path(__file__).with_name("fixtures") / "n1c-220-katana-visit-1122"


def _xz(name):
    return lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8")


def _step(board, key):
    """The cell ``key`` steps to from the board's cell, None for no step."""
    offset = {value: offset for offset, value in DIRECTION_KEYS.items()}.get((key or "")[:1])
    here = board.player.position
    return None if offset is None else Position(here.y + offset[0], here.x + offset[1])


class N1a550TownAlternationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.decisions = json.loads(_xz("decisions.json.xz"))
        boards = [parse_snapshot(json.loads(line))
                  for line in _xz("boards.jsonl.xz").splitlines() if line.strip()]
        cls.boards = {board.turn: board for board in boards}

    def setUp(self):
        patch = mock.patch.object(town_pack_budget, "observe_piles", lambda _policy, _board: None)
        patch.start()
        self.addCleanup(patch.stop)

    def walk(self, policy):
        """Yield (index, board, route result) along the recorded alternation (module docstring)."""
        policy.prime(self.boards[self.decisions[0][0]])
        for index, (turn, _position, reason, _key) in enumerate(self.decisions):
            self.assertEqual(reason, REASON)
            board = policy._with_grid_memory(self.boards[turn])
            policy._observe(board)
            policy._build_grid_index(board)
            policy._decision_entry_reason = reason if index else ""
            policy._decision_sequence = index + 1
            pingpong_guard.observe(policy, board)
            result = policy._town_teleport_route(board, INN_LEG_TOWN)
            yield index, board, result
            policy.last_reason = reason
            pingpong_guard.note_emitted(policy, board, result.key)

    def fresh(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        return _policy(Path(directory.name), {})

    def test_the_route_leaves_the_two_cells_within_the_bound(self):
        """On main the leg steps between the passage and the corner on all 61 boards."""
        left_at = None
        for index, board, result in self.walk(self.fresh()):
            self.assertIn(board.player.position, ALTERNATION)
            step = _step(board, result.key)
            if step not in ALTERNATION:
                left_at = (index, board.player.position, step, result.route)
                break
        self.assertIsNotNone(left_at, "the walk stayed on (22,92)/(23,91) on every recorded board")
        index, position, step, route = left_at
        self.assertLessEqual(index, ROUTE_BOUND)
        # The route changed, the goal did not: the corner's way round, still to the inn.
        self.assertEqual(position, CORNER)
        self.assertIn(step, ROUND_ABOUT)
        self.assertEqual(route.target, INN)

    def test_with_no_way_round_the_goal_is_given_up_and_the_visit_goes_on(self):
        """DECLARED CONSTRUCTED: on the boards that stand on the corner, the corner's other ways
        out (ROUND_ABOUT) are closed (``_walkable_neighbors``), as the hidden piles were open
        there: the corner's only way to the inn is back into the passage, so keeping off the
        left cell finds no route.  The same round again gives the inn up for this visit; the Black
        Market tour's leg then has no step, the tour closes and its read goes on."""
        policy = self.fresh()
        neighbours = policy._walkable_neighbors

        def closed_round_about(board, position):
            cells = neighbours(board, position)
            if board.player.position == CORNER:
                return [cell for cell in cells if cell not in ROUND_ABOUT]
            return cells

        policy._walkable_neighbors = closed_round_about
        given_up = None
        for index, board, result in self.walk(policy):
            if result.key is None:
                given_up = (index, board)
                break
            self.assertIn(_step(board, result.key), ALTERNATION)
        self.assertIsNotNone(given_up, "the leg kept stepping between the two cells")
        index, board = given_up
        self.assertLessEqual(index, GOAL_BOUND)
        self.assertEqual(result.failure, "no-legal-path")
        self.assertTrue(pingpong_guard.town_route(policy, board, INN)[1])
        # The tour's leg (bm_tour ``town_key`` -> ``_town_teleport_key``) answers None and the
        # tour closes; the town's read (the departure) goes on.
        policy._bm_tour = bm_tour.BmTour(return_turn=board.turn, armed=True, origin=0, seen=[0],
                                         why="gold")
        with mock.patch.object(policy, "_cross_town_candidate_order", return_value=[1, 2, 3]), \
                mock.patch.object(bm_tour, "_market_unrestocked", return_value=False):
            self.assertIsNone(bm_tour.town_key(policy, board))
        self.assertEqual(policy._bm_tour.closed, "travel-refused-1")
        # Other walks of the visit keep their routes (the passage's way to the inn's west).
        self.assertIsNotNone(policy._town_map_goal_route(board, Position(22, 80)))


class NormalTownVisitUnchangedTest(unittest.TestCase):
    """A recorded normal town visit (n1-c life-220, tests/fixtures/n1c-220-katana-visit-1122): every decision
    gives the recorded key, and the guard reads no round."""

    def test_key_for_key(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        policy, _journal, steps = load(NORMAL_VISIT, Path(scratch.name) / NORMAL_VISIT.name)
        self.addCleanup(policy._home_disposal.history_path.unlink, missing_ok=True)
        for row, (recorded, supply) in enumerate(steps):
            board = supply()
            with contextlib.redirect_stdout(io.StringIO()):
                key = policy.choose_key(board)
            if key:
                policy.confirm_key_posted(key)
            self.assertEqual((row, key), (row, recorded["key"]), recorded["reason"])
            self.assertIsNone(pingpong_guard.report(policy), row)


if __name__ == "__main__":
    unittest.main()
