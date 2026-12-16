"""n1-a life-550's loop-detected in town 0 (2026-12-16 20:27-20:36).

The inn leg town:cross-town-bm-tour:travel-1 stepped '1' from (22,92) to (23,91) and '9' back for
1500 decisions.  Two worthless piles (空のビン, 戦傷兵士の骨) lay on (22,93) and (22,94) in the
row-22 passage; 19 of 23 pack slots were used, so the floor-step budget refused a step onto
either (town_pack_budget ``pile_fits``).  The budget read the board alone: from (22,92) the piles
are on the board and refused, and the inn route (37,119) went round by (23,91), 32 edges; from
(23,91) the wall corner hides both cells (they are not on the board at all), the passage passed,
and the route came back by (22,92), 28 edges.

Fixed: the town keeps the piles seen on this visit until their cell is seen empty
(``observe_piles``), and every reader asks the same answer (``pile_fits``, ``floor_step_fits``,
``sealed_pile_exits``, ``native_travel_fits``).  When no route to a target avoids the refused
piles, the town map route crosses them (``admit_route_piles``).

Recorded (tests/extract_n1a_550_town_pile_memory_1216_fixture.py): all 61 decisions of the
capture's tail and their boards.  Each board goes through the policy's observation (as
``prime`` does) on a fresh policy; the leg's route is the one ``_town_teleport_key`` steps along
(``_town_teleport_route``).  The recorded keys are reproduced on main.
"""
import tests  # noqa: F401 -- runtime-file isolation

import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot.model import Position, parse_snapshot
from hengbot import town_pack_budget
from tests.support.recorded import _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-town-pile-memory-1216"
INN_LEG_TOWN = 1
INN = Position(37, 119)
PASSAGE = Position(22, 92)
CORNER = Position(23, 91)
PILES = frozenset({Position(22, 93), Position(22, 94)})
# Every way out of CORNER but the passage, and the passage's other way back.
ROUND_ABOUT = frozenset({Position(22, 90), Position(22, 91), Position(23, 90),
                         Position(24, 90), Position(24, 91)})


def _xz(name):
    return lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8")


class N1a550TownPileMemory1216Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.decisions = json.loads(_xz("decisions.json.xz"))
        cls.boards = {}
        for line in _xz("boards.jsonl.xz").splitlines():
            if line.strip():
                board = parse_snapshot(json.loads(line))
                cls.boards[board.turn] = board

    def replay(self):
        """Yield (policy, board as decided, recorded key) for every recorded decision."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), {})
        policy.prime(self.boards[self.decisions[0][0]])
        for turn, _position, reason, key in self.decisions:
            self.assertEqual(reason, "town:cross-town-bm-tour:travel-1")
            board = policy._with_grid_memory(self.boards[turn])
            policy._observe(board)
            policy._build_grid_index(board)
            yield policy, board, key

    def test_route_from_both_cells_agrees_and_reaches_the_inn(self):
        edges = {}
        for policy, board, _key in self.replay():
            position = board.player.position
            route = policy._town_teleport_route(board, INN_LEG_TOWN).route
            self.assertIsNotNone(route)
            self.assertEqual(route.target, INN)
            if position == CORNER:
                # The way back into the passage is the way the walk just left.
                self.assertNotEqual(route.first_step, PASSAGE)
                # The board shows no object there (only the remembered map's terrain).
                shown = board.grids.get(Position(22, 93))
                self.assertEqual(0 if shown is None else shown.object_count, 0)
                self.assertFalse(town_pack_budget.pile_fits(policy, board, Position(22, 93)))
            else:
                self.assertEqual(position, PASSAGE)
                self.assertEqual(route.first_step, CORNER)
            edges.setdefault(position, set()).add(route.remaining_edges)
        self.assertEqual(set(edges), {PASSAGE, CORNER})
        (passage_edges,), (corner_edges,) = edges[PASSAGE], edges[CORNER]
        self.assertEqual(corner_edges, passage_edges - 1)

    def test_piles_seen_from_the_passage_are_remembered_at_the_corner(self):
        seen = False
        for policy, board, _key in self.replay():
            seen = seen or board.player.position == PASSAGE
            self.assertEqual(set(town_pack_budget.remembered_piles(policy, board)), PILES if seen else set())

    def test_a_remembered_pile_in_the_only_way_keeps_the_route(self):
        """DECLARED CONSTRUCTED: the cells round about are vetoed (``blocked``), so the only way
        to the inn from the corner is the row-22 passage over the remembered piles."""
        for policy, board, _key in self.replay():
            route = policy._town_map_goal_route(board, INN, blocked=set(ROUND_ABOUT))
            self.assertIsNotNone(route)
            self.assertEqual(route.target, INN)
            if board.player.position == CORNER:
                self.assertEqual(route.first_step, PASSAGE)
            else:
                self.assertIn(route.first_step, PILES)
                self.assertTrue(town_pack_budget.floor_step_fits(policy, board, route.first_step))


if __name__ == "__main__":
    unittest.main()
