"""A frontier goal stood on without its unknown neighbour showing is written off on arrival
(unrevealed_frontier, 2026-12-11; owner 「未探索領域を埋めに行く動きは正常である。問題は同じ領域を
無駄に何往復もすること」).

DECLARED CONSTRUCTED: a corridor (row 5, x 5..12, walled, every cell marked) whose wall cell
(4,12) the boards never send, so (5,11) and (5,12) border unknown ground on every board.  The
player walks the explore's own steps (the board moves the player to the step).  Before the change
the walk went between the two frontiers until each had been stood on FRONTIER_EXHAUST_VISITS (8)
times; now each is written off on its first arrival and the explore ends.  An incapable arrival
(blind) writes nothing; a later board that shows (4,12) from afar (known, unmarked, out of the
light) brings the frontiers back.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import unittest

from hengbot import unrevealed_frontier
from hengbot.model import Position, Snapshot
from hengbot.policy import FRONTIER_EXHAUST_VISITS, HengbotPolicy
from policy_fixtures import grid, player

ROW = 5
FLOOR_X = range(5, 13)
HIDDEN = (4, 12)
FLOOR_KEY = (1, 95, 0)


def board(position, turn, *, blind=False, light=1, hidden_shown=False):
    cells = {}
    for x in range(4, 14):
        for y in (ROW - 1, ROW, ROW + 1):
            if (y, x) == HIDDEN:
                continue
            floor = y == ROW and x in FLOOR_X
            cells[Position(y, x)] = grid(y, x, passable=floor, terrain_id=1 if floor else 56)
    if hidden_shown:
        cells[Position(*HIDDEN)] = grid(*HIDDEN, passable=True, terrain_id=1, marked=False)
    return Snapshot(player(position.y, position.x, blind=blind), cells, [], turn=turn,
                    floor_key=FLOOR_KEY, width=40, height=20, light_radius=light)


def walk(policy, start, count, **kwargs):
    """The explore's steps from ``start``: [(cell, step)], the player moved to each step."""
    rows, cell = [], start
    for index in range(count):
        snapshot = board(cell, 100 + 10 * index, **kwargs)
        policy._begin_map_predicate_cache(snapshot)
        policy.prime(snapshot)
        step = policy._explore_step(snapshot)
        rows.append((cell, step))
        if step is None:
            break
        cell = step
    return rows


class UnrevealedFrontierTest(unittest.TestCase):
    def test_each_frontier_is_written_off_on_its_first_arrival(self):
        policy = HengbotPolicy()
        rows = walk(policy, Position(ROW, 5), 60)
        stood = [cell for cell, _ in rows]
        self.assertIsNone(rows[-1][1], rows)
        self.assertEqual(stood.count(Position(ROW, 11)), 1, stood)
        self.assertEqual(stood.count(Position(ROW, 12)), 1, stood)
        self.assertLess(len(rows), 12, stood)
        causes = policy._exploration_ledger.writeoffs
        self.assertEqual(causes.get((ROW, 11), ("",))[0], unrevealed_frontier.CAUSE)
        self.assertEqual(causes.get((ROW, 12), ("",))[0], unrevealed_frontier.CAUSE)

    def test_an_incapable_arrival_writes_nothing(self):
        policy = HengbotPolicy()
        rows = walk(policy, Position(ROW, 5), 3 * FRONTIER_EXHAUST_VISITS, blind=True)
        stood = [cell for cell, _ in rows]
        self.assertIn(Position(ROW, 11), stood)
        self.assertFalse(unrevealed_frontier.written_off(policy, board(Position(ROW, 5), 999),
                                                         Position(ROW, 11)))

    def test_a_written_off_cell_out_of_the_board_stays_written_off(self):
        """policy ``_is_remembered_frontier`` on a remembered cell the board does not send
        (unmarked dark floor out of view is not sent) reads the same write-off."""
        policy = HengbotPolicy()
        walk(policy, Position(ROW, 5), 60)
        here = board(Position(ROW, 5), 4000)
        del here.grids[Position(ROW, 11)]
        policy._begin_map_predicate_cache(here)
        policy.prime(here)
        self.assertIsNone(here.grid_at(Position(ROW, 11)))
        self.assertFalse(policy._is_remembered_frontier(here, Position(ROW, 11)))

    def test_the_quest_search_does_not_walk_to_a_written_off_opening(self):
        """quest_target_search ``_opening_toward`` reads the same write-off (one rule)."""
        from hengbot import quest_target_search

        policy = HengbotPolicy()
        walk(policy, Position(ROW, 5), 60)
        here = board(Position(ROW, 5), 3000)
        policy._begin_map_predicate_cache(here)
        policy.prime(here)
        routes = {Position(ROW, 11): (6, None), Position(ROW, 12): (7, None)}
        opening = quest_target_search._opening_toward(
            policy, here, routes, {Position(2, 12)}, {Position(*HIDDEN)})
        self.assertIsNone(opening)

    def test_a_changed_neighbour_brings_the_frontier_back(self):
        policy = HengbotPolicy()
        walk(policy, Position(ROW, 5), 60)
        far = board(Position(ROW, 5), 2000, hidden_shown=True)
        policy._begin_map_predicate_cache(far)
        policy.prime(far)
        self.assertFalse(unrevealed_frontier.written_off(policy, far, Position(ROW, 11)))
        self.assertTrue(policy._is_remembered_frontier(far, Position(ROW, 11)))
        step = policy._explore_step(far)
        self.assertEqual(step, Position(ROW, 6))


if __name__ == "__main__":
    unittest.main()
