"""n1-e life-011, Angband 95F, 2026-12-14: the explore walked its own *Destruction* circles again and again.

Owner 2026-12-14: 「80F以降探索の効率化を進める必要がある。安全を損なわないことが前提だが、無駄な移動を
省き、報酬の良いモンスターを可能な限り倒し、アイテムの回収率を高めなければならない。」; 2026-12-11:
「未探索領域を埋めに行く動きは正常である。問題は同じ領域を無駄に何往復もすること」「特に破壊済の領域を歩く
時は岩石溶解をうまくつかって効率化して」.

The floor (tests/extract_destroyed_circle_rewalk_1214_fixture.py): 13 flashes of the player's own
*Destruction*; from 03:35:49 the live bot stepped 1272 times, 730 onto cells already stood on;
of its 1095 explore steps 722 landed on a revisited cell and showed nothing.  destroy_area forgets
the circle's map (spell-kind/spells-floor.cpp), the bot forgets it too (destruction_use
``forget_circle``), and every floor cell beside the forgotten grids read as a frontier again.

DECLARED REPLAY (open loop): a fresh policy (tests.support.recorded ``_policy``) is given every
recorded board of the visit in order (``_with_grid_memory``, ``prime``).  A flash on a board is
observed as destruction_use ``observe`` does (the destroyed radius read off the board, the circle
forgotten, area_mapping noted at the previous board's cell: the replay did not send the use, so
the pending use is not there to settle).  A map-area cast of the live bot (its decision turns) is
noted as the floor ledger's disc of radius 30 at the caster's cell, unless the next board names
the failed cast.  On each board the live bot decided ``explore`` on, the explore producer
(``_explore_step``) is asked and its goal read.  The player is moved by the record, not by the
answer: this counts goals, not steps saved.

Measured on the fixture (destroyed radius as destroyed_ground ``certain_radius`` reads it):
before the change (destroyed_ground ``cells`` empty: neither the explored marks, the crossing nor
the window's exclusion) 154 of the 1102 explore decisions chose a goal inside a destroyed disc
with no unexplored neighbour outside every disc, 948 one inside a disc beside unexplored ground
beyond it, 0 a goal outside; after, 0 / 271 / 831.  Read with the worst radius 17 for every circle
(the measurement of 12-14), before the change all 1102 goals lay inside a circle with every
unknown neighbour inside one.  The visit's known map grew by 276 cells over the last 301 explore
decisions, 241 of them destroyed ground; the window counts 35 now (still above 0.5% of 4244).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import json
import lzma
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from hengbot import area_mapping, destroyed_ground, destruction_use, explored_floor
from hengbot.model import TVAL_POTION as POTION_TVAL, Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "destroyed-circle-rewalk-1214" / "boards.json.xz"
CASE = json.loads(lzma.decompress(FIXTURE.read_bytes()).decode("utf-8", "surrogateescape"))
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
FLASH = destruction_use.FLASH
MAP_RADIUS = 30
# The live bot's own failed-cast line for the absorbed map power (area_mapping FAILED).
FAILED = area_mapping.FAILED
# The fixture's last flash, at (7, 16).
LAST_FLASH_TURN = 7837757


def _unexplored_outside(policy, snapshot, destroyed, cell) -> int:
    """The neighbours of ``cell`` that are unexplored ground outside every destroyed disc."""
    count = 0
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            key = (cell[0] + dy, cell[1] + dx)
            if ((dy or dx) and key not in destroyed and key not in policy._marked_t
                    and key not in policy._blocked_unknown
                    and 0 <= key[0] < snapshot.height and 0 <= key[1] < snapshot.width):
                count += 1
    return count


class Replay:
    """The replayed policy, its last board (raw and merged), the explore goals
    [(turn, goal, inside a destroyed disc, unexplored neighbours outside every disc)] and, at each
    explore decision, the size of every cell the visit's map has shown (destroyed ground too)."""

    def __init__(self, policy, raw, snapshot, goals, shown):
        self.policy, self.raw, self.snapshot, self.goals, self.shown = policy, raw, snapshot, goals, shown


DIRECTORIES = []


def decide(policy, raw):
    snapshot = policy._with_grid_memory(parse_snapshot(raw, MONRACE))
    policy._begin_map_predicate_cache(snapshot)
    policy.prime(snapshot)
    return snapshot


def replay(*, stop_turn=None) -> Replay:
    directory = tempfile.TemporaryDirectory()
    DIRECTORIES.append(directory)
    policy = _policy(Path(directory.name), MONRACE)
    policy._skill_exp_request_inflight = True
    explore = set(CASE["explore_turns"])
    mapped = set(CASE["mapped_turns"])
    goals, shown, union = [], [], set()
    previous = snapshot = last = None
    for raw in CASE["boards"]:
        if stop_turn is not None and raw["turn"] > stop_turn:
            break
        board = parse_snapshot(raw, MONRACE)
        if previous is not None and any(message in FLASH for message in board.messages):
            centre = previous.player.position
            radius = destroyed_ground.certain_radius(
                policy, board, centre, destruction_use.GUARANTEED_RADIUS, destruction_use.WORST_RADIUS)
            destruction_use.forget_circle(policy, centre)
            area_mapping.note_destruction(policy, board, centre, destruction_use.WORST_RADIUS,
                                          destruction_use.GUARANTEED_RADIUS, radius)
        if (previous is not None and previous.turn in mapped
                and not any(message in FAILED for message in board.messages)
                and policy._exploration_ledger.floor_key == board.floor_key):
            here = previous.player.position
            policy._exploration_ledger.note_mapped_areas([(here.y, here.x, MAP_RADIUS)])
        snapshot = decide(policy, raw)
        last = raw
        if raw["turn"] in explore:
            step = policy._explore_step(snapshot)
            explored_floor.note_explore(policy, snapshot)
            union |= policy._remembered_known_t
            shown.append(len(union))
            identity = policy._explore_goal_identity
            if step is not None and identity is not None:
                goal = (identity.position.y, identity.position.x)
                destroyed = destroyed_ground.cells(policy, snapshot)
                goals.append((raw["turn"], goal, goal in destroyed,
                              _unexplored_outside(policy, snapshot, destroyed, goal)))
        previous = board
    return Replay(policy, last, snapshot, goals, shown)


class DestroyedCircleRewalk1214Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.replayed = replay()
        cls.policy, cls.snapshot, cls.goals = cls.replayed.policy, cls.replayed.snapshot, cls.replayed.goals

    def test_no_explore_goal_is_destroyed_ground_bordering_only_destroyed_ground(self):
        wasted = [entry for entry in self.goals if entry[2] and entry[3] == 0]
        self.assertGreater(len(self.goals), 1000)
        self.assertEqual(wasted, [], wasted[:5])

    def test_a_frontier_outside_every_circle_is_still_chosen(self):
        outside = [entry for entry in self.goals if not entry[2]]
        self.assertGreater(len(outside), 500, len(outside))
        # Each is a frontier: unexplored ground outside every circle beside it.
        self.assertTrue(all(entry[3] > 0 for entry in outside), [e for e in outside if not e[3]][:5])

    def test_the_flash_board_proves_more_than_the_sure_radius_on_some_circles(self):
        discs = area_mapping.destroyed_discs(self.policy, self.snapshot)
        self.assertEqual(len(discs), 13)
        radii = [radius for _, radius in discs]
        self.assertTrue(all(destruction_use.GUARANTEED_RADIUS <= radius <= destruction_use.WORST_RADIUS
                            for radius in radii), radii)
        self.assertGreater(max(radii), destruction_use.GUARANTEED_RADIUS)

    def test_destroyed_ground_is_no_growth_of_the_explored_window(self):
        counts = (getattr(self.policy, explored_floor.MEMORY, None) or {}).get("counts") or ()
        self.assertEqual(len(counts), explored_floor.WINDOW + 1)
        window = counts[-1] - counts[0]
        shown = self.replayed.shown[-1] - self.replayed.shown[-(explored_floor.WINDOW + 1)]
        # The map showed 276 cells over the last window, 241 of them destroyed ground; the window
        # counts the rest only.
        self.assertGreaterEqual(shown - window, 200, (shown, window))
        self.assertLess(window, 50, window)


class DestroyedCircleObject1214Test(unittest.TestCase):
    """On a board after the last flash: an item inside the circle is the loot walk's."""

    def test_an_object_inside_a_circle_is_still_walked_to(self):
        run = replay(stop_turn=LAST_FLASH_TURN + 40)
        policy, snapshot = run.policy, run.snapshot
        destroyed = destroyed_ground.cells(policy, snapshot)
        here = snapshot.player.position
        shown = {(position.y, position.x) for position, grid in parse_snapshot(run.raw, MONRACE).grids.items()
                 if grid.known and grid.passable}
        reach, frontier = {(here.y, here.x)}, [here]
        while frontier:
            cell = frontier.pop()
            for neighbour in policy._walkable_neighbors(snapshot, cell):
                if (neighbour.y, neighbour.x) not in reach:
                    reach.add((neighbour.y, neighbour.x))
                    frontier.append(neighbour)
        # A floor cell of the circle the board shows, two or more steps away, that the walk reaches.
        targets = sorted((max(abs(key[0] - here.y), abs(key[1] - here.x)), key)
                         for key in reach & destroyed & shown
                         if max(abs(key[0] - here.y), abs(key[1] - here.x)) >= 2)
        self.assertTrue(targets)
        item = targets[0][1]
        raw = copy.deepcopy(run.raw)
        raw["turn"] += 1
        raw["messages"] = []
        raw["grid_map"]["cells"] = [*raw["grid_map"].get("cells", []),
                                    {"o": 1, "t": [POTION_TVAL], "y": item[0], "x": item[1]}]
        snapshot = decide(policy, raw)
        with mock.patch.object(policy, "_floor_pile_is_junk", lambda *args, **kwargs: False):
            step = policy._loot_step(snapshot)
        self.assertIsNotNone(step)
        self.assertEqual(policy._loot_target, Position(*item))


class DestroyedCircleStairs1214Test(unittest.TestCase):
    def test_a_remembered_stair_inside_the_circle_is_kept(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), MONRACE)
        centre = Position(20, 30)
        stair, loot, far = Position(20, 33), Position(21, 33), Position(20, 60)
        policy._remembered_downstairs.update({stair, far})
        policy._known_loot.add(loot)
        destruction_use.forget_circle(policy, centre)
        self.assertEqual(policy._remembered_downstairs, {stair, far})
        self.assertNotIn(loot, policy._known_loot)


if __name__ == "__main__":
    unittest.main()
