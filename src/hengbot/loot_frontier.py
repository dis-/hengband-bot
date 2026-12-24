"""Loot the player saw with no known way to it steers the explore to the frontiers toward it.

Owner 2026-11-13 (answer to 「感知だけで見えて既知のマスから行けない品」, verbatim): 「その品の方へ探索
を寄せる。また、経路が見つからない時に周辺感知を使う処理を検討する。」.  n1-c life-205 (Angband 30F,
2026-11-12 21:10:31-21:11:55): two items at (16,147) and (19,136), remembered from the floor's
detection, had no route over the known floor; the explore went elsewhere for a minute and a half
and the floor was left with them.

The loot walk (``_normal_loot_key``) notes the board when it has candidates, no blocker and no
route (``note``).  The explore itself (``_explore_step``), when it plans a new goal, then plans
it to the reachable remembered frontier on the shortest way to such a candidate instead of the
nearest frontier (``explore_path``) once that loot has been without a route on
STEER_AFTER_BOARDS boards (the nearest frontier often opens the way first); everything that
outranks the explore (holds, chokes, rest, descent) still does, and a committed explore route is followed as before.  A frontier chosen
FRONTIER_TRIES times is spent for the floor.  The note also asks the Magic-Eater's absorbed area
mapping (me_powers trigger ``loot-unreachable``), the 周辺感知 the owner named.

Only loot that exploring can open a way to steers.  An item the known map already joins to the
player once known traps and damaging grids are crossed (``_walkable_neighbors`` with
``allow_damaging``) is closed by those hazards, which no new grid opens: n1-c life-205
(dungeon 3, 23F, 2026-11-13 08:42-09:15) had six items in a room floored with known traps,
was sent to the frontier nearest them from wherever it stood, crossed the floor every 30
seconds between x~40 and x~135 and was stopped by the floor-dwell guard.

The explore asks for a new goal each time one is done, so the choice counts the walk to the
frontier (``frontier_path`` ``by_trip``, deep-explore-efficiency-1224): the frontier of the shortest
trip through it to the loot, not the one nearest the loot from anywhere.  Exploring a side that
does not open the loot moves its frontier away from the loot, and by the distance to the loot
alone the other side was then the nearer one, so the walk crossed the floor for each new cell or
two: n1-c life-249 (Angband 95F, 2026-12-24 22:24-22:31, one item at (5,93) with no way in) went between
(5,71) and (6,114), 22 cells either side of it, and later between (22,17) and (39,24), 1,913 of the
floor's 2,798 steps on cells already walked with no new cell seen.  Owner 2026-12-11 「未探索領域を
埋めに行く動きは正常である。問題は同じ領域を無駄に何往復もすること」.  The loot still steers: of two
frontiers equally far to walk, the one nearer the loot is taken.
"""

from __future__ import annotations

from collections import deque

from hengbot.model import game_distance

FRONTIER_TRIES = 3
# The ordinary nearest-frontier explore keeps the first boards: it often opens the way itself.
# Only loot the loot walk found without a route on STEER_AFTER_BOARDS boards steers it.
STEER_AFTER_BOARDS = 20
# The note stays fresh for a few boards: the explore that plans next reads it.
NOTE_GAME_TURNS = 30
NOTE = "_loot_unreachable_note"  # (floor_key, game turn, frozenset of candidates, boards)
TRIED = "_loot_frontier_tried"  # (floor_key, {frontier: times chosen})


def note(policy, snapshot, candidates) -> None:
    """The loot walk found ``candidates`` and no route on this board: count the boards it has,
    on this floor, for the same loot (a candidate in common)."""
    floor_key = getattr(snapshot, "floor_key", None)
    if not candidates or floor_key is None:
        return
    candidates = frozenset(candidates)
    noted = getattr(policy, NOTE, None)
    boards = 1
    if noted is not None and noted[0] == snapshot.floor_key and noted[2] & candidates:
        boards = noted[3] + (1 if snapshot.turn != noted[1] else 0)
    setattr(policy, NOTE, (snapshot.floor_key, snapshot.turn, candidates, boards))


def _fresh(policy, snapshot, game_turns: int):
    noted = getattr(policy, NOTE, None)
    if (noted is not None and noted[0] == snapshot.floor_key
            and 0 <= snapshot.turn - noted[1] <= game_turns):
        return noted[2]
    return None


def unreachable_recently(policy, snapshot, game_turns: int) -> bool:
    """Whether the loot walk found candidates without a route within ``game_turns``."""
    return bool(_fresh(policy, snapshot, game_turns))


def _hazard_closed(policy, snapshot, candidates, closed) -> frozenset:
    """The ``candidates`` the known map joins to the player across known hazards."""
    start = snapshot.player.position
    seen = {start}
    queue = deque([start])
    while queue:
        position = queue.popleft()
        for neighbor in policy._walkable_neighbors(snapshot, position, allow_damaging=True):
            if neighbor not in seen and neighbor not in closed:
                seen.add(neighbor)
                queue.append(neighbor)
    return frozenset(candidates) & frozenset(seen)


def explore_path(policy, snapshot, avoided) -> list:
    """[first step, ..., frontier] toward the noted loot, or [] (the explore's own plan)."""
    candidates = _fresh(policy, snapshot, NOTE_GAME_TURNS)
    if not candidates or getattr(policy, NOTE)[3] < STEER_AFTER_BOARDS:
        return []
    tried = getattr(policy, TRIED, None)
    if tried is None or tried[0] != snapshot.floor_key:
        tried = (snapshot.floor_key, {})
    counts = tried[1]
    closed = set(avoided) | set(policy._walk_veto(snapshot))
    candidates = candidates - _hazard_closed(policy, snapshot, candidates, closed)
    if not candidates:
        return []
    path = frontier_path(policy, snapshot, candidates, closed=closed, by_trip=True,
                         spent={cell for cell, times in counts.items() if times >= FRONTIER_TRIES})
    if not path:
        return []
    goal = path[-1]
    counts[goal] = counts.get(goal, 0) + 1
    setattr(policy, TRIED, tried)
    return path


def frontier_path(policy, snapshot, candidates, *, closed=(), spent=(), by_trip=False) -> list:
    """[first step, ..., frontier]: the walk to a reachable remembered frontier chosen for
    ``candidates``, none of ``spent``, off ``closed``; [] with none.  Shared by ``explore_path`` and
    destruction_loot's fetch of a pile no known way leads to.

    The fetch asks for the frontier nearest the candidates (ties by cell) and keeps it until it is
    stood on.  ``by_trip`` (the explore, which asks again at every new goal): the frontier of the
    shortest trip from the player through it to a candidate, its walk over the known floor plus the
    least steps left from it (ties by the walk, then by cell; the module docstring)."""
    start = snapshot.player.position
    parent = {start: None}
    walk = {start: 0}
    queue = deque([start])
    frontiers = []
    while queue:
        position = queue.popleft()
        if (position != start and position not in spent
                and policy._is_remembered_frontier(snapshot, position)):
            frontiers.append(position)
        for neighbor in policy._walkable_neighbors(snapshot, position):
            if neighbor in parent or neighbor in closed:
                continue
            parent[neighbor] = position
            walk[neighbor] = walk[position] + 1
            queue.append(neighbor)
    if not frontiers:
        return []

    def order(cell):
        if by_trip:
            left = min(cell.distance_to(loot) for loot in candidates)
            return walk[cell] + left, walk[cell], cell.y, cell.x
        return min(game_distance(cell, loot) for loot in candidates), cell.y, cell.x

    path = []
    cell = min(frontiers, key=order)
    while cell != start:
        path.append(cell)
        cell = parent[cell]
    return list(reversed(path))
