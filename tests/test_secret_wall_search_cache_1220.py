"""The secret-wall search's kept scan answers what a fresh scan answers, and only for its floor visit.

Speed watch 2026-12-20 (n1-b life-464 ``seek-secret-wall`` ~614 ms a decision, n1-a life-550
``search`` ~362 ms): secret_wall_search ``undersearched_cells`` keeps the scan of the remembered
floor for the cells beside a wall still to search, and ``_neighbour_lists`` the walk's neighbour
lists, while what they read is unchanged.  Each must be dropped on a new floor visit and computed
again when a fact it reads changes (a wall searched, a monster on a cell of the map), and must hold
one entry a policy.

CONSTRUCTED: 9x9 dungeon rooms (outer ring wall, plain floor inside); the floor visit is the
policy's ``_floor_key`` as the floor change sets it.
"""
import tests  # noqa: F401 -- isolate runtime files

import unittest

from hengbot import secret_wall_search
from hengbot.item_reservation import decision_caches_disabled
from hengbot.model import Position, Snapshot
from hengbot.policy import HengbotPolicy
from policy_fixtures import grid, player

FLOOR_A = (1, 5, 0)
FLOOR_B = (1, 6, 0)


def room(floor_key, size: int) -> Snapshot:
    grids = {}
    for y in range(size):
        for x in range(size):
            edge = y in (0, size - 1) or x in (0, size - 1)
            grids[Position(y, x)] = grid(y, x, passable=not edge)
    return Snapshot(
        player=player(size // 2, size // 2), grids=grids, visible_monsters=[],
        width=size, height=size, floor_key=floor_key,
    )


def visit(policy: HengbotPolicy, snapshot: Snapshot) -> None:
    """The board's floor visit and remembered map, as a decision's start sets them."""
    if policy._floor_key != snapshot.floor_key:
        policy._forget_left_town_terrain()  # a new floor remembers nothing of the last one
        policy._search_counts.clear()
        policy._wall_search_counts.clear()
        policy._floor_key = snapshot.floor_key
    policy._begin_map_predicate_cache(snapshot)
    policy._build_grid_index(snapshot)


def fresh_scan(policy: HengbotPolicy) -> frozenset:
    """The scan itself, every remembered floor cell asked again (no kept answer)."""
    return secret_wall_search._scan(policy)


class UndersearchedCellsCacheTest(unittest.TestCase):
    def test_kept_while_unchanged_and_answers_the_fresh_scan(self):
        policy = HengbotPolicy()
        visit(policy, room(FLOOR_A, 9))
        first = secret_wall_search.undersearched_cells(policy)
        self.assertEqual(first, fresh_scan(policy))
        self.assertIn(Position(1, 1), first)      # a corner cell beside the ring
        self.assertNotIn(Position(4, 4), first)   # the centre touches no wall
        # The same facts on the next board: the kept answer itself.
        visit(policy, room(FLOOR_A, 9))
        self.assertIs(secret_wall_search.undersearched_cells(policy), first)

    def test_a_searched_wall_computes_it_again(self):
        policy = HengbotPolicy()
        visit(policy, room(FLOOR_A, 9))
        before = secret_wall_search.undersearched_cells(policy)
        corner = Position(1, 1)
        for _ in range(policy._secret_search_limit()):
            policy._record_wall_search(corner)
        after = secret_wall_search.undersearched_cells(policy)
        self.assertNotIn(corner, after)
        self.assertIn(corner, before)
        self.assertEqual(after, fresh_scan(policy))

    def test_a_new_floor_drops_the_kept_scan(self):
        policy = HengbotPolicy()
        visit(policy, room(FLOOR_A, 9))
        on_a = secret_wall_search.undersearched_cells(policy)
        self.assertEqual(secret_wall_search._UNDERSEARCHED[policy][0][0], FLOOR_A)
        visit(policy, room(FLOOR_B, 5))
        on_b = secret_wall_search.undersearched_cells(policy)
        self.assertEqual(on_b, fresh_scan(policy))
        self.assertNotEqual(on_b, on_a)
        self.assertNotIn(Position(7, 7), on_b)   # a cell of floor A only
        # One entry a policy, of the new floor visit only.
        entry = secret_wall_search._UNDERSEARCHED[policy]
        self.assertEqual(entry[0][0], FLOOR_B)
        self.assertEqual(entry[1], frozenset(policy._remembered_floor_t))
        self.assertNotIn((7, 7), entry[1])

    def test_neighbour_lists_follow_the_board_and_the_floor(self):
        policy = HengbotPolicy()
        first = room(FLOOR_A, 9)
        visit(policy, first)
        lists = secret_wall_search._neighbour_lists(policy, first)
        lists[Position(4, 4)] = policy._walkable_neighbors(first, Position(4, 4))
        # The same map on the next board: the kept lists.
        again = room(FLOOR_A, 9)
        visit(policy, again)
        self.assertIs(secret_wall_search._neighbour_lists(policy, again), lists)
        # A monster on (4, 5) takes its cell out of the routing floor: asked afresh.
        occupied = room(FLOOR_A, 9)
        occupied.grids[Position(4, 5)] = grid(4, 5, monster=True)
        visit(policy, occupied)
        fresh = secret_wall_search._neighbour_lists(policy, occupied)
        self.assertIsNot(fresh, lists)
        self.assertEqual(fresh, {})
        self.assertNotIn(Position(4, 5), policy._walkable_neighbors(occupied, Position(4, 4)))
        # A new floor: the entry is of the new visit only.
        other = room(FLOOR_B, 5)
        visit(policy, other)
        secret_wall_search._neighbour_lists(policy, other)
        entry = secret_wall_search._NEIGHBOURS[policy]
        self.assertEqual(entry[0][0], FLOOR_B)
        self.assertEqual(entry[2], frozenset(policy._floor_t))
        self.assertEqual(entry[5], {})

    def test_off_when_decision_caches_are_disabled(self):
        policy = HengbotPolicy()
        visit(policy, room(FLOOR_A, 9))
        secret_wall_search.undersearched_cells(policy)
        secret_wall_search._neighbour_lists(policy, room(FLOOR_A, 9))
        with decision_caches_disabled():
            secret_wall_search.undersearched_cells(policy)
            self.assertNotIn(policy, secret_wall_search._UNDERSEARCHED)
            secret_wall_search._neighbour_lists(policy, room(FLOOR_A, 9))
            self.assertNotIn(policy, secret_wall_search._NEIGHBOURS)


if __name__ == "__main__":
    unittest.main()
