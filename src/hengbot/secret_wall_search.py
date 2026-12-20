"""The walk to the next wall to search for a secret door (policy ``_secret_wall_search_step``).

Speed only, no decision changes (2026-12-20, the speed watch's slow-dungeon notices): every board
of the walk scanned the whole remembered floor for cells beside a wall still to search and then
flooded the whole known floor from the player, asking policy ``_walkable_neighbors`` of every cell
again.  n1-b life-464 (2026-12-20 11:40-11:50, build bot-0d4e53528) spent about 614 ms on each of
645 ``seek-secret-wall`` decisions; n1-a life-550 (10:06-10:49, Orc cave 23F, ~10,000 known cells)
about 65 % of a ``search`` decision here (_walkable_neighbors 200k calls and _undersearched_walls
100k calls over 25 decisions).  Three things answer the same as before, faster:

- ``undersearched_cells``: the scan is kept while what it reads is unchanged (the remembered floor
  and walls, the search counts of the cells and of the walls, the search limit of the board's
  skill, the floor visit's *Destruction* circles and door detections).
- ``_neighbour_lists``: the walkable neighbours of each cell (``_walkable_neighbors``, asked as
  before on a cell's first use) are kept while what that answer reads on a dungeon board is
  unchanged: the board's routing sets (``_floor_t``, ``_door_t``, ``_rubble_t``: the remembered
  map less the monsters' cells), the hazard cells (``_is_avoidable_hazard_grid`` of every board
  grid) and the explicit pickup cells.  Outside town no step is refused for the pack budget
  (town_pack_budget ``pile_fits``) or the town border (policy_town ``_on_town_border``), so
  nothing else is read; in town the lists are asked afresh.
- ``step``: the flood stops once no cell left to reach can score better than the best one found.
  The score is (walkable neighbours, distance, y, x); the flood reaches cells in order of
  distance, so once the best has the fewest walkable neighbours of any candidate (reached or not)
  no farther candidate beats it, and the flood ends with the best's own distance.  A board with
  no candidate floods nothing.  The first step of every cell reached is the one the whole flood
  gave.

Each kept answer is one entry a policy, of its current floor visit only: a new floor, or any change
of what it reads, computes it again and replaces the entry (none is kept under
``decision_caches_disabled``).
"""

from __future__ import annotations

from collections import Counter, deque
from weakref import WeakKeyDictionary

from hengbot import area_mapping, damaging_ground, door_detect_cover, search_ban
from hengbot.item_reservation import decision_caches_enabled
from hengbot.model import Position
from hengbot.town_pack_budget import explicit_pickup_cells_now

# policy -> (scalar inputs, remembered floor, remembered walls, search counts, wall search counts,
# the cells).  Not policy state: a restart computes it again.
_UNDERSEARCHED: WeakKeyDictionary = WeakKeyDictionary()
# policy -> (floor visit and pickup cells, hazard cells, floor, doors, rubble, {cell: neighbours}).
# Not policy state.
_NEIGHBOURS: WeakKeyDictionary = WeakKeyDictionary()


def _scalar_inputs(policy) -> tuple:
    """What ``_undersearched_walls`` reads besides the remembered map and the search counts."""
    wrecked = getattr(policy, area_mapping.MEMORY, None)
    covered = getattr(policy, door_detect_cover.MEMORY, None)
    return (
        getattr(policy, "_floor_key", None),
        policy._secret_search_limit(),
        None if wrecked is None else (wrecked.floor, tuple(wrecked.circles)),
        None if covered is None else (covered.floor, tuple(covered.casts)),
    )


def _scan(policy) -> frozenset[Position]:
    return frozenset(
        cell
        for y, x in policy._remembered_floor_t
        if policy._undersearched_walls(cell := Position(y, x))
    )


def undersearched_cells(policy) -> frozenset[Position]:
    """The remembered floor cells beside a wall still to search (policy ``_undersearched_walls``)."""
    if not decision_caches_enabled():
        _UNDERSEARCHED.pop(policy, None)
        return _scan(policy)
    scalars = _scalar_inputs(policy)
    entry = _UNDERSEARCHED.get(policy)
    if (entry is not None and entry[0] == scalars
            and entry[1] == policy._remembered_floor_t
            and entry[2] == policy._remembered_wall_t
            and entry[3] == policy._search_counts
            and entry[4] == policy._wall_search_counts):
        return entry[5]
    cells = _scan(policy)
    _UNDERSEARCHED[policy] = (
        scalars,
        frozenset(policy._remembered_floor_t),
        frozenset(policy._remembered_wall_t),
        Counter(policy._search_counts),
        Counter(policy._wall_search_counts),
        cells,
    )
    return cells


def _neighbour_lists(policy, snapshot) -> dict[Position, list[Position]]:
    """The kept ``_walkable_neighbors`` answers of this board's dungeon map (filled as asked)."""
    if snapshot.in_town or not decision_caches_enabled():
        _NEIGHBOURS.pop(policy, None)
        return {}
    scalars = (getattr(policy, "_floor_key", None), explicit_pickup_cells_now())
    hazards = frozenset(
        position for position, grid in snapshot.grids.items()
        if policy._is_avoidable_hazard_grid(grid))
    entry = _NEIGHBOURS.get(policy)
    if (entry is not None and entry[0] == scalars and entry[1] == hazards
            and entry[2] == policy._floor_t
            and entry[3] == policy._door_t
            and entry[4] == policy._rubble_t):
        return entry[5]
    lists: dict[Position, list[Position]] = {}
    _NEIGHBOURS[policy] = (
        scalars, hazards, frozenset(policy._floor_t), frozenset(policy._door_t),
        frozenset(policy._rubble_t), lists,
    )
    return lists


def step(policy, snapshot) -> Position | None:
    """The first step toward the wall cell to search next, else None.  An armed claim capture
    (``_claim_target_capture``) receives the chosen cell (None when there is none)."""
    if search_ban.banned(snapshot):
        # 99F/100F: no walk to a wall to search it (search_ban, owner 2026-11-23 「サーチ禁止」).
        capture = policy.__dict__.get("_claim_target_capture")
        if capture is not None:
            capture.append(None)
        return None
    # Every walker's one veto (policy _walk_veto, owner 2026-11-09 「退却・逃げ・狩り以外を揃える」).
    walk_veto = policy._walk_veto(snapshot)
    candidates = {
        cell for cell in undersearched_cells(policy)
        # Its search would be replaced by the step off (damaging_ground).
        if not damaging_ground.hurts_at(policy, snapshot, cell)
    }
    best = _nearest(policy, snapshot, candidates, walk_veto) if candidates else None
    # For the town hold (rev 9.3 R2): the chosen wall cell is in the score
    # (``pos.y, pos.x``); an armed claim site receives it.
    capture = policy.__dict__.get("_claim_target_capture")
    if capture is not None:
        capture.append(Position(best[0][2], best[0][3]) if best is not None else None)
    return best[1] if best is not None else None


def _nearest(policy, snapshot, candidates: set[Position], walk_veto) -> tuple | None:
    """The best (score, first step) of the flood from the player over the known floor."""
    walkable = _neighbour_lists(policy, snapshot)

    def neighbors(pos: Position) -> list[Position]:
        found = walkable.get(pos)
        if found is None:
            found = walkable[pos] = policy._walkable_neighbors(snapshot, pos)
        return found

    # No candidate has fewer walkable neighbours than this: one with as few ends the flood.
    fewest = min(len(neighbors(cell)) for cell in candidates)
    start = snapshot.player.position
    seen = {start}
    queue: deque[tuple[Position, Position | None, int]] = deque([(start, None, 0)])
    best: tuple[tuple[int, int, int, int], Position] | None = None
    while queue:
        pos, first_step, distance = queue.popleft()
        if best is not None and best[0][0] == fewest and distance > best[0][1]:
            break
        if pos != start and pos in candidates and first_step is not None:
            # Secret exits are most likely at corridor ends. Prefer fewer
            # walkable neighbors before path distance so large room
            # perimeters do not consume the no-progress budget first.
            score = (len(neighbors(pos)), distance, pos.y, pos.x)
            if best is None or score < best[0]:
                best = (score, first_step)
        for neighbor in neighbors(pos):
            if (neighbor in seen or neighbor in walk_veto
                    # Owner 2026-10-19: nothing in the direction retreated from.
                    or policy._in_unseen_attack_area(snapshot, neighbor)):
                continue
            seen.add(neighbor)
            queue.append((neighbor, neighbor if first_step is None else first_step, distance + 1))
    return best
