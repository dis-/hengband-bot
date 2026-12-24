"""The ground the player's own *Destruction* destroyed on this floor is no ground to explore.

Owner 2026-12-11: 「問題なのはアイテムを拾うでもなく、敵を倒すでもなく、無駄に歩き続けること」
「未探索領域を埋めに行く動きは正常である。問題は同じ領域を無駄に何往復もすること」; 2026-12-14:
「80F以降探索の効率化を進める必要がある。…無駄な移動を省き…」.

Game (C:/hengband/src/spell-kind/spells-floor.cpp destroy_area): every grid within the radius
``r`` (13 + randint0(5), destruction_use GUARANTEED_RADIUS..WORST_RADIUS) loses CAVE_MARK,
CAVE_GLOW and CAVE_KNOWN, its items and monsters are deleted, and every grid that is not
PERMANENT gets a new random granite, quartz, magma (half) or floor (half) terrain.  So the
circle is a fresh unlit maze with nothing in it, and the map no longer knows it.  The bot forgets
it too (destruction_use ``forget_circle``), and the frontier test (policy ``_borders_unexplored``)
read every floor cell beside the forgotten grids as a frontier again: n1-e life-011, Angband 95F,
2026-12-14 03:35-03:44, 13 flashes, 1102 explore decisions (the recorded boards replayed through
the explore, tests/test_destroyed_circle_rewalk_1214.py) all chose a goal inside a circle whose
unknown neighbours were all inside a circle; 730 of the floor's 1272 steps were on cells already
stood on, a corridor stood on 8 times a cell.

The rule (``cells``): the grids within the *destroyed radius* of each *Destruction* of this floor
visit count as explored ground.  A frontier there or beside it is one only for a neighbour outside
every circle (genuinely unexplored ground), and a destroyed floor cell is owed no visit.  The
destroyed radius (``certain_radius``) is what the flash board proves: the guaranteed 13, widened
one distance at a time while a grid the game had marked at that distance is gone from the board,
and never to a distance where a marked grid survived.  Unexplored ground in the ring beyond it,
which the use may have spared, stays unexplored.  Stairs
are PERMANENT (lib/edit/TerrainDefinitions.jsonc) and survive; a known item is the loot owner's
(its walk does not read this module), so neither is hidden by it.

Crossing (``crossing``): to reach a frontier beyond a circle the explore may plan through the
circle's grids the map does not know (policy_navigation ``_plan_explore_path``): the light shows
each grid before the step onto it, and a wall shown ends that route and the next plan goes round.
The grids next to the player are never in it (they are shown, or the player is blind and the
crossing is off).  The 50F+ stuck escape walks across them too (``crossing_step``, deep_teleport
``stuck_key``): with the circle's frontiers gone, its goals outside the circle had no route over
known grids and Recall was read at the centre of a fresh circle (2026-12-14, n1-c life-237 and
n1-b life-458: 5 of the 11 recorded ``stuck:deep-recall`` reads followed the flash at once).
"""

from __future__ import annotations

from collections import deque
from weakref import WeakKeyDictionary

from hengbot import area_mapping, mapped_area
from hengbot.model import Position, Snapshot, game_distance

_CELLS: WeakKeyDictionary = WeakKeyDictionary()


def certain_radius(policy, snapshot: Snapshot, centre: Position, sure: int, worst: int) -> int:
    """The radius the flash board proves destroyed, before the circle is forgotten: ``sure``, or
    the distance up to which every grid the map had marked (``_remembered_grids``) beyond ``sure``
    is gone from the board, stopping below the first distance where a marked grid survived."""
    vanished = set()
    survived = worst + 1
    for position, grid in getattr(policy, "_remembered_grids", {}).items():
        if not grid.marked:
            continue
        distance = game_distance(centre, position)
        if not sure < distance <= worst:
            continue
        shown = snapshot.grids.get(position)
        if shown is not None and shown.known:
            survived = min(survived, distance)
        else:
            vanished.add(distance)
    radius = sure
    for distance in range(sure + 1, survived):
        if distance not in vanished:
            break
        radius = distance
    return radius


def cells(policy, snapshot: Snapshot) -> frozenset:
    """(y, x) of every grid within a destroyed radius of this floor visit's *Destruction*s."""
    discs = area_mapping.destroyed_discs(policy, snapshot)
    if not discs:
        return frozenset()
    key = (snapshot.floor_key, snapshot.height, snapshot.width, discs)
    cached = _CELLS.get(policy)
    if cached is not None and cached[0] == key:
        return cached[1]
    found = set()
    for centre, radius in discs:
        found |= mapped_area.disc_cells(snapshot, centre, radius)
    result = frozenset(found)
    _CELLS[policy] = (key, result)
    return result


def crossing(policy, snapshot: Snapshot) -> frozenset:
    """The destroyed grids the map does not know that the explore may plan through, else empty
    (blind or without light: the step could not be seen first)."""
    destroyed = cells(policy, snapshot)
    player = snapshot.player
    if (not destroyed or player.blind or snapshot.light_radius is None
            or snapshot.light_radius < 1):
        return frozenset()
    here = player.position
    return frozenset(
        key for key in destroyed - policy._remembered_known_t - policy._blocked_unknown
        if max(abs(key[0] - here.y), abs(key[1] - here.x)) > 1)


def edge(policy, snapshot: Snapshot, position: Position, through: frozenset | None = None) -> bool:
    """``position`` is a grid of ``crossing`` (``through``, when the caller holds it) beside
    unexplored ground outside every circle (policy ``_borders_unexplored``: every destroyed grid
    counts as explored): the circle's far edge, the explore's frontier goal there.

    The ring between the proven radius (``certain_radius``) and the radius the game drew
    (13 + randint0(5)) was forgotten by the game too, but it is no destroyed ground here, so it
    stays unexplored and its unknown grids are no crossing.  The known floor beyond the ring kept
    its frontiers, but no walk over known or crossing grids reached them, and the explore found no
    goal.  n1-a life-550 (Angband 57F, 2026-12-17 00:30:54-00:31:07, turns 6955497-6955761): in a
    pocket of its own circles, 60 frontiers and the up staircase (39,122) all lay beyond such a
    ring 2-3 grids wide, the wander walked the pocket 60 times and Recall was read at full HP."""
    key = (position.y, position.x)
    cells_through = crossing(policy, snapshot) if through is None else through
    return key in cells_through and policy._borders_unexplored(snapshot, position)


def crossing_blocker(policy, snapshot: Snapshot, goals, *, edges: bool = False) -> str:
    """Why ``crossing_step`` gave no step toward ``goals`` (or with ``edges`` an ``edge``), record
    only (deep_teleport ``exit_facts``): ``no-goal`` (with ``edges``: nor a grid to cross),
    ``no-destroyed-ground`` (no grid the circles forgot to cross), ``no-neighbouring-step`` (no
    cell beside the player to start on), else ``no-route``."""
    through = crossing(policy, snapshot)
    if not goals and not (edges and through):
        return "no-goal"
    if not through:
        return "no-destroyed-ground"
    if not policy._walkable_neighbors(snapshot, snapshot.player.position, allow_damaging=True,
                                      through=through):
        return "no-neighbouring-step"
    return "no-route"


def crossing_step(policy, snapshot: Snapshot, goals, *, edges: bool = False) -> tuple:
    """(first step, goal) of the shortest walk to the nearest of ``goals`` that may cross the
    destroyed grids the map does not know (``crossing``), else (None, None).  With ``edges`` a grid
    of the circles' far edge is a goal too (``edge``, the explore's frontier goal there).  The
    50F+ stuck escape's walk out of the player's own circle (deep_teleport ``stuck_key``): every
    walker's one veto (policy ``_walk_veto``) holds, the safe pass first, and the first step is a
    grid the map shows (``crossing`` leaves out the grids next to the player)."""
    through = crossing(policy, snapshot)
    if not through or not (goals or edges):
        return None, None
    veto = policy._walk_veto(snapshot)
    start = snapshot.player.position
    for allow_damaging in (False, True):
        seen = {start}
        queue = deque([(start, None)])
        while queue:
            position, first = queue.popleft()
            if first is not None and (position in goals or edges and edge(
                    policy, snapshot, position, through)):
                return first, position
            for neighbour in policy._walkable_neighbors(
                    snapshot, position, allow_damaging=allow_damaging, through=through):
                if neighbour in seen or neighbour in veto:
                    continue
                seen.add(neighbour)
                queue.append((neighbour, neighbour if first is None else first))
    return None, None
