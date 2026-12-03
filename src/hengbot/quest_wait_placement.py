"""Where a quest plan waits: only where the monsters it waits for will come.

Owner 2026-11-19 (verbatim): 「待ち方をもっと効率化する必要がある」, and how: 「地形と敵の位置、敵の
アルゴリズムを確認して有効な場所で待つ」.

A room-sweep plan (quest_room_sweep) waits at its ``stands`` for ``meet_turns``, and for a coming
enemy in view up to ``enemy_wait_turns``; after a disengage (quest_summon_answer) it waits for what
acts on the player.  Fixed cells and fixed counts wasted those waits: n1-c life-217 (2026-11-19)
walked Quest 33's 段1 stands round and round because the Dagons it waited for at [15,38] never
came, and after 段1 waited at [14,47] for the Queen Ants, which never came either.  This reader
judges from the board and the game's monster AI whether each awaited monster will come to a cell.

The game (C:/hengband/src):

* It acts at all (``acts``): ``sweep_monster_process`` processes a monster only while
  ``decide_process_continue`` holds (monster/monster-processor.cpp:672, 701-722):
  the player within its ``aaf`` (the race's ``vision``), or within MAX_PLAYER_SIGHT (20) with its
  grid in the player's view, or while it holds a target.  The sleep counter falls by the same two
  conditions only (monster/monster-status.cpp:122-131), so a sleeper out of them never wakes.
  (quest_summon_answer._acts is this test; the target branch is not read: the board shows none.)
* It moves toward the player one step at a time, and ``walks`` follows those steps as the game makes
  them (n1-c life-217, 2026-11-19 23:13: the acting Gachapin went (23,57) <-> (23,56) for 200 holds
  of the player on [20,48], with the flow reaching it 15 steps away; the old reading of "a way and the
  flow" said it came).  ``create_deciders`` (monster-floor/monster-sweep-grid.cpp:452-505):
  ``RangedAttackMoveGridDecider`` (:298-357) first for a monster with ranged attacks within 19 of
  the player: with a line to him it stays and casts (that counts as come), else the neighbour no
  farther by the flow from which it has one; then, for one not going straight (PASS_WALL,
  KILL_WALL) that the player cannot see, ``NoiseTrackingMoveGridDecider`` (:363-404): the
  neighbour of the least flow (distance for a door-opener, cost else), looked at in
  ``directions_8_reverse`` order, NOT as the cell to step to but as the point 16 grids past the
  player in that direction (``p_pos + d.vec() * 16``); else the player's own cell (``evalute_deciders``'
  default).  ``get_moves_val`` (monster/monster-processor-util.cpp:83-160) turns the way to that
  point into five directions, and ``process_monster_movement`` takes the first it can step to.  The
  flow is ``update_flow``'s (grid/grid.cpp:806-913): a breadth-first walk from the player over the
  grids with MOVE (CAN_FLY too for a flyer, monrace-definition.cpp:398) and closed doors (3 more to
  the cost), up to ``monster_flow_depth`` 32.  Far from the player the point past him is not where
  the flow leads, and a monster can go back and forth between two cells for ever: a walk that comes
  back to a cell, or finds all five directions refused, does not come.
* Its own steps (monster-floor/monster-move.cpp ``process_monster_movement``:377-440, monster/
  monster-info.cpp ``monster_can_cross_terrain``:42-118): pits only flying (DARK_PIT has no MOVE),
  deep water flying, swimming or AQUATIC, lava flying or IM_FIRE, a closed or locked door with
  OPEN_DOOR or BASH_DOOR (process_door) or PASS_WALL (doors have CAN_PASS), a non-permanent wall
  with PASS_WALL or KILL_WALL, an AQUATIC one only on water; NEVER_MOVE never steps.  Another
  monster in the way is passed only by KILL_BODY with a greater ``mexp * level`` or MOVE_BODY with
  a greater ``mexp`` (monster-attack/monster-attack-processor.cpp:120-150); one that does not act
  where the player waits never steps aside, so it blocks (the Dagons, 2026-11-19).
* It does not come when it runs (``mon_will_run``, monster-sweep-grid.cpp:35-72, ``_runs``): afraid,
  or from 6 to 25 grids away by its level + 25 + (its index & 8) against the player's level and
  both HP (the ボーシン, level 10, run from n1-c at Lv44: they went away along the tree band), and a
  pack animal (FRIENDS,
  ANIMAL, not through walls) that sees the player or is within 10 by the flow hides
  (``HidingMoveGridDecider``, :186-226) while the walkable cells around the player are fewer than
  8 x (HP + SP) / (max HP + max SP), less 2 for a race with no spells (the ROOM flag's other 2 is
  not on the quest map: not read).

What is awaited (``awaited``): every hostile awake monster on the board, seen or sensed, that the
plan does not leave alone; and, on a plan with ``alignment_split``, each tracked race's placements
the kill lines and the board do not account for (quest_alignment_split ``living``), on their placed
cells, beyond the player's telepathy for a race it shows -- their sleep is unknown, and a sleeper
within reach wakes (above).

The choice (``choose``): around a stand, the cells a walk reaches within ``SEARCH_STEPS`` (the stand
itself always), of plain floor, not taken by a monster, out of the plan's ``line_races`` lines, not
refused by a weapon warning or by an owner (left_cells), and, on a plan with ``alignment_split``, not
a cell where a GOOD and an EVIL summoner both act (the plan's own refusal by vision, and the line
within 20 as ``acts`` reads it), nor one to which a coming monster with a side passes on its way (the
flow's) through the line of a living summoner of the other side (``_passes_the_other_side``).  The
plan's order of phases: a tracked race of an ``alignment_split`` plan is waited for only around a
stand one of its members acts on.  The best is the cell most awaited monsters come to; on a tie the
stand itself, then (for monsters a wait has been spent on, below) the nearest to them, then the
fewest steps from the stand, then the one with a line to the most of them (the shot as they come),
then the narrowest (fewest open cells around: a choke).  None when no cell brings any.

A wait that ran out with nothing come (``spend``) is the board's evidence that the reading was wrong
for those monsters from that distance (n1-c life-217: the Queens did not come to [14,47], within
their vision and the flow's depth): each is from then on counted only at a cell nearer to it than
that (``_unspent``), and the nearest goes first, which also wakes a sleeper faster
(monster-status.cpp:152, the waking is MAX_MONSTER_SENSING / distance a notice).  So the waits for
the same monsters never repeat, and a sweep whose stops bring nothing ends (quest_room_sweep
``_nothing_comes``: the sleepers it may not walk up to woken, else the quest given up, quest_sweep_end)
instead of walking its round again.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, replace

from hengbot import quest_alignment_split, quest_detect_remaining, quest_exposure, quest_plan_base
from hengbot.item_reservation import decision_memo
from hengbot.hunt_target import TELEPATHY_UNSENSED_MINDS
from hengbot.model import Position

FLOW_DEPTH = 32  # grid.cpp update_flow monster_flow_depth
SEARCH_STEPS = 24  # the walk from a stand within which another waiting cell is looked for
MAX_PLAYER_SIGHT = 20
WAIT_KINDS = quest_exposure.STAND_KINDS
_FLOW_KINDS = quest_exposure.FLOW_KINDS
_WALK_KINDS = quest_exposure.MONSTER_WALK_KINDS
_NEIGHBOURS = tuple((dy, dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dy or dx)


@dataclass(frozen=True)
class Awaited:
    key: tuple
    race: int
    cell: tuple[int, int]
    knowledge: object
    monster: object = None  # the board's MonsterState; None for a placement not on the board


@dataclass(frozen=True)
class Choice:
    cell: tuple[int, int]
    keys: frozenset
    closeness: float  # mean game distance to the monsters that come


def _cell(position) -> tuple[int, int]:
    return position.y, position.x


def _flags(awaited: Awaited) -> frozenset:
    return frozenset(getattr(awaited.knowledge, "flags", frozenset()))


# -- what is awaited ---------------------------------------------------------------------


def _known(snapshot) -> list:
    return [monster for monster in (*snapshot.visible_monsters, *snapshot.detected_monsters) if monster.hostile]


def _telepathy(policy, snapshot) -> int:
    from hengbot import search_coverage

    return 0 if snapshot.player.hallucinated else search_coverage.walk_radius(policy, snapshot)


def awaited(policy, snapshot, navigator, plan, left_alone=frozenset()) -> tuple[Awaited, ...]:
    def compute():
        rows = []
        known = _known(snapshot)
        for monster in known:
            knowledge = policy._monrace_knowledge.get(monster.race_id)
            if knowledge is None or monster.asleep or monster.race_id in left_alone:
                continue
            rows.append(Awaited(("seen", monster.index), monster.race_id, _cell(monster.position), knowledge, monster))
        split = quest_alignment_split.split_of(plan)
        if split is not None:
            here = _cell(snapshot.player.position)
            reach = _telepathy(policy, snapshot)
            for race in split["tracked_races"]:
                knowledge = policy._monrace_knowledge.get(race)
                if knowledge is None or race in left_alone:
                    continue
                shown = not (TELEPATHY_UNSENSED_MINDS & set(knowledge.flags))
                on_board = sum(1 for monster in known if monster.race_id == race)
                # The cells kept from earlier boards (a detection's, quest_detect_remaining), fresh.
                kept = [(index, entry) for index, entry in quest_detect_remaining.kept_rows(
                    policy, snapshot, navigator, plan).items() if entry[0] == race]
                rows.extend(Awaited(("seen", index), race, entry[1], knowledge) for index, entry in kept)
                left = quest_alignment_split.living(policy, snapshot, navigator, plan, race) - on_board - len(kept)
                cells = [cell for cell, placed in navigator.battlefield.monster_placements if placed == race
                         and not (shown and quest_exposure.game_distance(here, cell) <= reach)]
                rows.extend(Awaited(("placed", race, cell), race, cell, knowledge) for cell in cells[:max(0, left)])
        return tuple(rows)

    return decision_memo(policy, "quest_wait_placement.awaited", snapshot,
                         (navigator.quest_id, tuple(sorted(navigator.split_kills.items())), left_alone,
                          tuple(sorted(navigator.remain_seen.items()))), compute)


# -- the game's movement ------------------------------------------------------------------


def _permanent(snapshot, cell) -> bool:
    grid = snapshot.grid_at(Position(*cell))
    return grid is None or not grid.known or bool(getattr(grid, "permanent", True))


def _crosses(snapshot, terrain, flags, cell) -> bool:
    """monster_can_cross_terrain over the quest map's kinds, with process_door's doors."""
    kind = terrain.get(cell)
    fly, aquatic = "CAN_FLY" in flags, "AQUATIC" in flags
    if kind is None:
        return False
    if kind in quest_exposure.WALL_OR_RUBBLE_KINDS:
        return bool({"PASS_WALL", "KILL_WALL"} & flags) and not _permanent(snapshot, cell)
    if kind == "door":
        return bool({"OPEN_DOOR", "BASH_DOOR", "PASS_WALL"} & flags) or not _closed(snapshot, cell)
    if fly:
        return True
    if kind == "pit":
        return False
    if kind == "deep_water":
        return "CAN_SWIM" in flags or aquatic
    if kind == "shallow_water":
        return True
    if aquatic:
        return False
    if kind == "lava":
        return bool({"IM_FIRE", "RES_ALL"} & flags)
    return kind in _WALK_KINDS


def _closed(snapshot, cell) -> bool:
    grid = snapshot.grid_at(Position(*cell))
    return grid is None or not grid.known or grid.is_closed_door


def _flow_from(terrain, start, fly: bool) -> dict:
    """update_flow's distances, walked from the monster's cell (the grid graph is undirected)."""
    kinds = _FLOW_KINDS | (quest_exposure.PIT_KINDS if fly else frozenset())
    dist = {start: 0}
    pending = deque([start])
    while pending:
        cell = pending.popleft()
        if dist[cell] >= FLOW_DEPTH:
            continue
        for dy, dx in _NEIGHBOURS:
            nxt = (cell[0] + dy, cell[1] + dx)
            if nxt not in dist and terrain.get(nxt) in kinds:
                dist[nxt] = dist[cell] + 1
                pending.append(nxt)
    return dist


# monster-processor-util.cpp get_moves_val / floor/geometry.h: direction numbers, their vectors and
# their order round the circle (cdir, south first, counter-clockwise).
_DIR_VEC = {1: (1, -1), 2: (1, 0), 3: (1, 1), 4: (0, -1), 6: (0, 1), 7: (-1, -1), 8: (-1, 0), 9: (-1, 1)}
_CDIR = (2, 3, 6, 9, 8, 7, 4, 1)
# Direction::directions_8_reverse(): the order NoiseTrackingMoveGridDecider and
# RangedAttackMoveGridDecider look round a monster.
_REVERSE_8 = (7, 9, 1, 3, 4, 6, 8, 2)
STEP_LIMIT = 64  # the steps a monster's walk is followed (a longer one is no wait's)


def _rotated(direction: int, delta: int) -> int:
    return _CDIR[(_CDIR.index(direction) + delta) & 7]


def _moves_val(vec) -> list:
    """get_moves_val (monster/monster-processor-util.cpp:83-160): the five directions a monster tries,
    for ``vec`` = its cell less the cell it heads for."""
    vy, vx = vec
    if (vy, vx) == (0, 0):
        return []
    ay, ax = abs(vy), abs(vx)
    move_val = (8 if vy < 0 else 0) + (4 if vx > 0 else 0)
    if ay > (ax << 1):
        move_val += 2
    elif ax > (ay << 1):
        move_val += 1
    table = {0: (9, ay > ax), 1: (6, vy >= 0), 9: (6, vy >= 0), 2: (8, vx >= 0), 6: (8, vx >= 0),
             4: (7, ay <= ax), 5: (4, vy < 0), 13: (4, vy < 0), 8: (3, ay <= ax),
             10: (2, vx < 0), 14: (2, vx < 0), 12: (1, ay > ax)}
    if move_val not in table:
        return []
    direction, left = table[move_val]
    sign = 1 if left else -1
    return [direction, _rotated(direction, sign), _rotated(direction, -sign),
            _rotated(direction, 2 * sign), _rotated(direction, -2 * sign)]


def _flow_maps(snapshot, terrain, spot, fly: bool) -> tuple[dict, dict]:
    """update_flow (grid/grid.cpp:806-913) from a player on ``spot``: (distance, cost) per cell, a closed
    door costing 3 more; absent where the walk of 32 does not reach (the game's 0)."""
    kinds = _FLOW_KINDS | (quest_exposure.PIT_KINDS if fly else frozenset())
    dist, cost = {spot: 0}, {spot: 0}
    pending = deque([spot])
    while pending:
        cell = pending.popleft()
        for dy, dx in _NEIGHBOURS:
            nxt = (cell[0] + dy, cell[1] + dx)
            if nxt == spot or terrain.get(nxt) not in kinds:
                continue
            step = cost[cell] + 1 + (3 if terrain.get(nxt) == "door" and _closed(snapshot, nxt) else 0)
            if nxt in dist and dist[nxt] <= dist[cell] + 1 and cost[nxt] <= step:
                continue
            dist[nxt] = min(dist.get(nxt, 10 ** 6), dist[cell] + 1)
            cost[nxt] = min(cost.get(nxt, 10 ** 6), step)
            if dist[nxt] < FLOW_DEPTH:
                pending.append(nxt)
    dist.pop(spot)
    cost.pop(spot)
    return dist, cost


def _passes(mover: Awaited, other) -> bool:
    """process_monster_attack_to_monster: KILL_BODY or MOVE_BODY over a lesser monster."""
    flags = _flags(mover)
    mine, theirs = mover.knowledge, other.knowledge
    if mine is None or theirs is None:
        return False
    if "KILL_BODY" in flags and "NEVER_BLOW" not in flags and mine.experience * mine.level > theirs.experience * theirs.level:
        return True
    return "MOVE_BODY" in flags and not quest_plan_base.flags_never_move(flags) and mine.experience > theirs.experience


def hide_line(snapshot) -> int:
    """HidingMoveGridDecider's line (monster-sweep-grid.cpp:186-226): an animal pack hides while the
    walkable cells round the player (less 2 for a race with no spell) are fewer than
    8 x (HP + SP) / (max HP + max SP), in integers as the game divides."""
    player = snapshot.player
    return (8 * (player.hp + player.mp)) // max(1, player.max_hp + player.max_mp)


class _Reader:
    """One board's readings, cached across the cells weighed."""

    def __init__(self, policy, snapshot, navigator, plan, rows):
        from hengbot import quest_summon_answer as answer

        self.policy, self.snapshot, self.navigator, self.plan = policy, snapshot, navigator, plan
        self.rows = rows
        self.terrain = quest_alignment_split.board_terrain(navigator, snapshot)
        self.open_cells = answer._open_cells(navigator, snapshot)
        self.flows: dict = {}
        self.steps: dict = {}
        player = snapshot.player
        self.hide_line = hide_line(snapshot)
        self.level = int(getattr(player, "level", 0) or 0)
        self.summoners = quest_alignment_split.summoners(policy, snapshot, navigator, plan)

    def acts(self, row: Awaited, spot) -> bool:
        """decide_process_continue; a monster the player sees from where he stands is in his view
        (``has_los_at``), whatever the map remembers of the cells between (a tree burnt out of
        memory: GRASS has no REMEMBER)."""
        from hengbot import quest_summon_answer as answer

        monster = row.monster
        if (monster is not None and monster.perception != "detected" and spot == _cell(self.snapshot.player.position)
                and quest_exposure.game_distance(row.cell, spot) <= MAX_PLAYER_SIGHT):
            return True
        return answer._acts(self.open_cells, row.cell, int(getattr(row.knowledge, "vision", 0) or 0), spot)

    def _flow(self, row: Awaited) -> dict:
        fly = "CAN_FLY" in _flags(row)
        if (row.cell, fly) not in self.flows:
            self.flows[(row.cell, fly)] = _flow_from(self.terrain, row.cell, fly)
        return self.flows[(row.cell, fly)]

    def flow_to(self, spot, fly: bool) -> dict:
        """update_flow's distances from a player on ``spot``."""
        if (spot, fly, "to") not in self.flows:
            self.flows[(spot, fly, "to")] = _flow_from(self.terrain, spot, fly)
        return self.flows[(spot, fly, "to")]

    def _runs(self, row: Awaited, spot) -> bool:
        """mon_will_run (monster-sweep-grid.cpp:35-72) for a player on ``spot``: afraid; else from 6 to
        25 grids away, its level + 25 + (its index & 8) against the player's: more than 4 above, it
        stays; 4 or more below, it runs; between, it runs when the player's level x max HP + 4 x HP,
        against its own, weighs more (both over their max HP).  A placement not on the board has no
        index: only the sure case (+8) is read for it."""
        monster = row.monster
        if monster is not None and monster.fearful:
            return True
        distance = quest_exposure.game_distance(row.cell, spot)
        if not 5 < distance <= MAX_PLAYER_SIGHT + 5:
            return False
        level = int(getattr(row.knowledge, "level", 0) or 0)
        if monster is None:
            return level + 25 + 8 + 4 <= self.level
        m_lev = level + (int(monster.index) & 0x08) + 25
        if m_lev > self.level + 4:
            return False
        if m_lev + 4 <= self.level:
            return True
        player = self.snapshot.player
        m_mhp, m_chp = max(1, int(monster.max_hp)), max(0, int(monster.hp))
        p_val = self.level * int(player.max_hp) + (int(player.hp) << 2)
        m_val = m_lev * m_mhp + (m_chp << 2)
        return p_val * m_mhp > m_val * int(player.max_hp)

    def _hides(self, row: Awaited, spot, flow_distance) -> bool:
        flags = _flags(row)
        if not ({"FRIENDS", "ANIMAL"} <= flags) or {"PASS_WALL", "KILL_WALL"} & flags:
            return False
        if flow_distance is None or flow_distance >= MAX_PLAYER_SIGHT // 2:
            if not quest_exposure.projectable(self.open_terrain(), row.cell, spot):
                return False
        room = sum(1 for dy, dx in _NEIGHBOURS
                   if _crosses(self.snapshot, self.terrain, flags, (spot[0] + dy, spot[1] + dx)))
        if not getattr(row.knowledge, "abilities", ()):
            room -= 2
        return room < self.hide_line

    def open_terrain(self) -> dict:
        if not hasattr(self, "_open_terrain"):
            self._open_terrain = {cell: ("floor" if cell in self.open_cells else "wall") for cell in self.terrain}
        return self._open_terrain

    def _blocked(self, row: Awaited, spot) -> frozenset:
        """The cells of the board's monsters that stay where they are while the player waits on
        ``spot`` (asleep, NEVER_MOVE, or not acting there) and that ``row`` cannot pass."""
        cells = set()
        for other in self.rows_on_board:
            if other.key == row.key or _passes(row, other):
                continue
            monster = other.monster
            if (monster.asleep or quest_plan_base.flags_never_move(_flags(other)) or not self.acts(other, spot)):
                cells.add(other.cell)
        return frozenset(cells)

    @property
    def rows_on_board(self) -> list:
        if not hasattr(self, "_board_rows"):
            rows = []
            for monster in _known(self.snapshot):
                knowledge = self.policy._monrace_knowledge.get(monster.race_id)
                rows.append(Awaited(("seen", monster.index), monster.race_id, _cell(monster.position), knowledge, monster))
            self._board_rows = rows
        return self._board_rows

    def comes(self, row: Awaited, spot) -> bool:
        """``row`` acts on a player on ``spot`` and will come to him (module docstring).  A breeder on
        a floor every hostile must die on is never awaited (breeder_quest ``hunted``, supervisor
        2026-12-03): read as coming to no cell, it is closed on (quest_summon_answer
        ``breeder_hunt_key``) instead of held for while it multiplies (n1-a life-546)."""
        from hengbot import breeder_quest

        flags = _flags(row)
        if row.knowledge is None or quest_plan_base.flags_never_move(flags) or not self.acts(row, spot):
            return False
        if breeder_quest.hunted(self.policy, self.snapshot, row.race):
            return False
        if self._runs(row, spot):
            return False
        if self._hides(row, spot, self._flow(row).get(spot)):
            return False
        blocked = self._blocked(row, spot) - {spot}
        key = (row.key, spot, blocked)
        if key not in self.steps:
            self.steps[key] = self.walks(row, spot, blocked)
        return self.steps[key]

    def flow_maps(self, spot, fly: bool) -> tuple[dict, dict]:
        if (spot, fly, "maps") not in self.flows:
            self.flows[(spot, fly, "maps")] = _flow_maps(self.snapshot, self.terrain, spot, fly)
        return self.flows[(spot, fly, "maps")]

    def _projects(self, source, target) -> bool:
        return quest_exposure.projectable(self.open_terrain(), source, target)

    def _ranged_step(self, cell, spot, gauge, flags, doors):
        """RangedAttackMoveGridDecider (monster-sweep-grid.cpp:298-357): with a line to the player it
        stays and casts (True); else the neighbour no farther by the flow from which it has one, or None."""
        if self._projects(cell, spot):
            return True
        passes = bool({"PASS_WALL", "KILL_WALL"} & flags)
        now = gauge.get(cell, 0) or 999
        best, pick = 999, None
        for direction in _REVERSE_8:
            dy, dx = _DIR_VEC[direction]
            nxt = (cell[0] + dy, cell[1] + dx)
            if nxt == spot:
                return None
            here = gauge.get(nxt, 0)
            if not passes:
                if here == 0:
                    continue
                if not doors and self.terrain.get(nxt) == "door" and _closed(self.snapshot, nxt):
                    continue
            here = here or 998
            if now < here or best < here or not self._projects(nxt, spot):
                continue
            best, pick = here, nxt
        return pick

    def _heading(self, row, cell, spot, gauge, flags, doors):
        """The cell the monster heads for on this move (create_deciders, monster-sweep-grid.cpp:452-505;
        ``evalute_deciders`` falls back on the player's cell), or True when it casts from where it is."""
        knowledge = row.knowledge
        if (int(getattr(knowledge, "max_ranged_damage", 0) or 0) > 0
                and quest_exposure.game_distance(cell, spot) <= quest_exposure.MAX_SPELL_RANGE + 1):
            ranged = self._ranged_step(cell, spot, gauge, flags, doors)
            if ranged is not None:
                return ranged
        straight = bool({"PASS_WALL", "KILL_WALL"} & flags)
        visible = self._projects(spot, cell)
        circumventing = (quest_exposure.game_distance(cell, spot) > 1
                         and int(getattr(knowledge, "spell_frequency", 0) or 0) == 0
                         and gauge.get(cell, 0) <= 5)
        if not straight and (not visible or circumventing) and gauge.get(cell, 0) > 0:
            # NoiseTrackingMoveGridDecider (:363-404): the neighbour of the least flow, as a point 16
            # grids past the player in that direction (``p_pos + d.vec() * 16``).
            best, chosen = 999, None
            for direction in _REVERSE_8:
                dy, dx = _DIR_VEC[direction]
                here = gauge.get((cell[0] + dy, cell[1] + dx), 0)
                if here == 0 or best < here:
                    continue
                best, chosen = here, (dy, dx)
            if chosen is not None:
                return (spot[0] + 16 * chosen[0], spot[1] + 16 * chosen[1])
        return spot

    def walks(self, row: Awaited, spot, blocked) -> bool:
        """The monster's moves toward a player on ``spot`` as the game makes them, one by one
        (MonsterSweepGrid::get_movable_grid, get_moves_val, process_monster_movement): True when it
        comes beside him or casts at him from where it is; False when it stops (each of its five
        directions refused: a wall, a door it cannot open, a monster it cannot pass) or goes round."""
        flags = _flags(row)
        doors = bool({"OPEN_DOOR", "BASH_DOOR"} & flags)
        fly = "CAN_FLY" in flags
        distances, costs = self.flow_maps(spot, fly)
        gauge = distances if doors else costs
        cell, seen = row.cell, set()
        # The cells each move headed for first, and the five of the move that found none free:
        # what an opening of the way may clear (quest_lure_approach ``_openings``).
        self.last_headed, self.last_refused = [], []
        for _ in range(STEP_LIMIT):
            if max(abs(cell[0] - spot[0]), abs(cell[1] - spot[1])) <= 1:
                return True
            if cell in seen:
                return False
            seen.add(cell)
            # An animal pack hides on every move it makes (HidingMoveGridDecider is asked each turn
            # while it sees the player or is near him), not only from where it starts: one that
            # reaches the hiding range on the way stops coming (n1-a life-537, Quest 33,
            # 2026-11-25 13:18, the 巨大火アリ by the tree columns).
            if cell != row.cell and self._hides(replace(row, cell=cell), spot, self.flow_to(spot, fly).get(cell)):
                return False
            target = self._heading(row, cell, spot, gauge, flags, doors)
            if target is True:
                return True
            tried = []
            for direction in _moves_val((cell[0] - target[0], cell[1] - target[1])):
                dy, dx = _DIR_VEC[direction]
                nxt = (cell[0] + dy, cell[1] + dx)
                tried.append(nxt)
                if nxt == spot:
                    return True
                if nxt in blocked or not _crosses(self.snapshot, self.terrain, flags, nxt):
                    continue
                self.last_headed.append(tried[0])
                cell = nxt
                break
            else:
                self.last_refused = tried
                return False
        return False

    def with_opened(self, cells) -> "_Reader":
        """This board's reader on the map with ``cells`` opened (a tree burnt, a wall melted)."""
        import copy

        clone = copy.copy(self)
        clone.terrain = {**self.terrain, **{cell: "floor" for cell in cells}}
        clone.open_cells = frozenset(self.open_cells) | frozenset(cells)
        clone.flows, clone.steps = {}, {}
        if hasattr(clone, "_open_terrain"):
            del clone._open_terrain
        return clone

    def comers(self, spot) -> frozenset:
        return frozenset(row.key for row in self.rows if self.comes(row, spot))

    def both_sides_act(self, spot) -> bool:
        sides = {mark for mark, cell, vision in self.summoners if self.acts_at(cell, vision, spot)}
        return {quest_alignment_split.GOOD, quest_alignment_split.EVIL} <= sides

    def acts_at(self, cell, vision, spot) -> bool:
        from hengbot import quest_summon_answer as answer

        return answer._acts(self.open_cells, cell, vision, spot)


def reader(policy, snapshot, navigator, plan, left_alone=frozenset()) -> _Reader:
    return decision_memo(policy, "quest_wait_placement.reader", snapshot,
                         (navigator.quest_id, tuple(sorted(navigator.split_kills.items())), left_alone),
                         lambda: _Reader(policy, snapshot, navigator, plan,
                                         awaited(policy, snapshot, navigator, plan, left_alone)))


def comers_at(policy, snapshot, navigator, plan, spot, left_alone=frozenset()) -> frozenset:
    """The keys of the awaited monsters that come to a player on ``spot``."""
    return reader(policy, snapshot, navigator, plan, left_alone).comers(spot)


def come_cells(policy, snapshot, navigator, race: int, cell, spots, monster=None, *, first: bool = False) -> tuple:
    """Of ``spots`` (in their order), those a player on which the one monster of ``race`` on
    ``cell`` acts on and comes to (``_Reader.comes``): the board's monster when ``monster`` is
    given, else the map's placement.  Its own sleep is not read (a sleeper within reach wakes,
    and the board's mark of a sensed one is not its state: n1-b life-413's spectral tyrannosaur
    went back and forth marked asleep).  ``first``: only the first such spot.  A plan with fixed
    waiting cells weighs its own candidates with this (quest25_battle's dreadmaster, owner
    2026-11-22 「敵の行動アルゴリズムを確認して待つ場所を精査する」)."""
    knowledge = policy._monrace_knowledge.get(race)
    if knowledge is None:
        return ()
    cell = tuple(cell)
    key = ("seen", monster.index) if monster is not None else ("placed", race, cell)
    row = Awaited(key, race, cell, knowledge, monster)
    read = _Reader(policy, snapshot, navigator, {}, (row,))
    found = []
    for spot in spots:
        if read.comes(row, tuple(spot)):
            found.append(tuple(spot))
            if first:
                break
    return tuple(found)


def will_come(policy, snapshot, navigator, race: int, cell, spots, monster=None, *, first: bool = False,
              plan=None) -> tuple:
    """The one entry of "does it come?" (contradiction audit 2026-11-25 (a)-2): of ``spots`` (in
    their order), those a player on which the one monster of ``race`` on ``cell`` acts on and comes
    to (``_Reader.comes``; ``first``: only the first).  ``plan`` given: read with the board's shared
    reader (``reader``, cached over the board's readings, the plan's fight and the steps after a
    disengage); else with a reader of that monster alone (``come_cells``: a member's verdict,
    quest_summon_answer ``never_comes``, and the fixed waiting cells of quest25_battle_rooms).  The
    two read the same game rule (``_Reader.comes`` reads no plan).  scripts/cross_rule_lint.py
    fails on a module that builds a reader or calls ``come_cells`` itself."""
    if plan is None:
        return come_cells(policy, snapshot, navigator, race, cell, spots, monster, first=first)
    knowledge = policy._monrace_knowledge.get(race)
    cell = tuple(cell)
    key = ("seen", monster.index) if monster is not None else ("placed", race, cell)
    row = Awaited(key, race, cell, knowledge, monster)
    read = reader(policy, snapshot, navigator, plan)
    found = []
    for spot in spots:
        if read.comes(row, tuple(spot)):
            found.append(tuple(spot))
            if first:
                break
    return tuple(found)


def comes_here(policy, snapshot, navigator, plan, monster) -> bool:
    """``will_come`` of a board monster to where the player stands, with the board's reader."""
    here = _cell(snapshot.player.position)
    return bool(will_come(policy, snapshot, navigator, monster.race_id, _cell(monster.position), (here,),
                          monster, first=True, plan=plan))


# -- the choice -----------------------------------------------------------------------------


def _closeness(rows_by_key, spot, keys) -> float:
    return sum(quest_exposure.game_distance(spot, rows_by_key[key].cell) for key in keys) / max(1, len(keys))


def _spent(navigator) -> dict:
    """Monster key -> the distance at which a wait for it ran out with nothing come (the least)."""
    spent: dict = {}
    for key, distance in navigator.wait_spent:
        spent[key] = min(distance, spent.get(key, distance))
    return spent


def _unspent(rows_by_key, spent, spot, keys) -> frozenset:
    """``keys`` less those a spent wait waited for from as far or farther (``spend``)."""
    return frozenset(key for key in keys
                     if quest_exposure.game_distance(spot, rows_by_key[key].cell) < spent.get(key, 10 ** 6))


def _candidates(policy, snapshot, navigator, plan, stand, taken) -> dict:
    """Cell -> steps from ``stand`` over the plan's walking map, within SEARCH_STEPS."""
    terrain = quest_plan_base._terrain_of(navigator, snapshot, water=False)
    walkable = quest_exposure.DRY_WALK_KINDS  # quest_exposure's walk (no trees)
    steps = {stand: 0}
    pending = deque([stand])
    while pending:
        cell = pending.popleft()
        if steps[cell] >= SEARCH_STEPS:
            continue
        for dy, dx in _NEIGHBOURS:
            nxt = (cell[0] + dy, cell[1] + dx)
            if nxt not in steps and nxt not in taken and terrain.get(nxt) in walkable:
                steps[nxt] = steps[cell] + 1
                pending.append(nxt)
    kinds = navigator.battlefield.terrain
    return {cell: count for cell, count in steps.items() if cell == stand or kinds.get(cell) in WAIT_KINDS}


def _taken(policy, snapshot, navigator, plan) -> frozenset:
    """The cells no wait is chosen on: the plan's own refusals (quest_room_sweep._path's)."""
    from hengbot import left_cells, quest_room_sweep

    refused = {_cell(cell) for cell in quest_room_sweep._refused_cells(policy, snapshot, navigator)}
    lines = set(quest_room_sweep._lines(navigator, plan, snapshot).pull)
    occupied = {_cell(monster.position) for monster in (*snapshot.visible_monsters, *snapshot.detected_monsters)}
    return frozenset(refused | lines | occupied | set(left_cells.refused_yx(policy, snapshot))
                     | set(quest_alignment_split.refused_cells(policy, snapshot, navigator, plan)))


def choose(policy, snapshot, navigator, plan, stand, left_alone=frozenset()) -> Choice | None:
    """The best waiting cell around ``stand`` (module docstring), or None."""
    stand = tuple(stand)

    def compute():
        read = reader(policy, snapshot, navigator, plan, left_alone)
        if not read.rows:
            return None
        rows_by_key = {row.key: row for row in read.rows}
        taken = _taken(policy, snapshot, navigator, plan)
        split = quest_alignment_split.split_of(plan) is not None
        spent = _spent(navigator)
        # The plan's order of phases: a tracked race (the summoners the plan orders) is waited for
        # only at a stop one of its members acts on; another cell does not bring a later phase's summoners.
        tracked = frozenset((quest_alignment_split.split_of(plan) or {}).get("tracked_races", ()))
        present = frozenset(row.race for row in read.rows if row.race in tracked and read.acts(row, stand))
        foreign = frozenset(row.key for row in read.rows if row.race in tracked and row.race not in present)
        scored = []
        for spot, steps in _candidates(policy, snapshot, navigator, plan, stand, taken - {stand}).items():
            if spot != stand and spot in taken:
                continue
            if split and read.both_sides_act(spot):
                continue
            keys = _unspent(rows_by_key, spent, spot, read.comers(spot) - foreign)
            if not keys:
                continue
            closeness = _closeness(rows_by_key, spot, keys)
            lines = sum(1 for key in keys if quest_exposure.projectable(read.open_terrain(), spot, rows_by_key[key].cell))
            room = sum(1 for dy, dx in _NEIGHBOURS
                       if navigator.battlefield.terrain.get((spot[0] + dy, spot[1] + dx)) in _WALK_KINDS)
            near = closeness if keys & spent.keys() else 0
            scored.append(((-len(keys), spot != stand, near, steps, -lines, room, spot), Choice(spot, keys, closeness)))
        scored.sort(key=lambda item: item[0])
        return tuple(choice for _, choice in scored)

    ranked = decision_memo(policy, "quest_wait_placement.choose", snapshot,
                           (navigator.quest_id, stand, tuple(sorted(navigator.split_kills.items())),
                            left_alone, navigator.wait_spent), compute)
    return _reachable(policy, snapshot, navigator, plan, ranked or (), left_alone)


def _route(read, flags, start, spot) -> list:
    """The way the flow leads ``start`` to a player on ``spot``: each step to a neighbour of the
    least flow distance (NoiseTrackingMoveGridDecider), until beside him; [] past the flow."""
    dist = read.flow_to(spot, "CAN_FLY" in flags)
    if start not in dist:
        return []
    route, cell = [start], start
    while dist[cell] > 1:
        cell = min(((cell[0] + dy, cell[1] + dx) for dy, dx in _NEIGHBOURS
                    if (cell[0] + dy, cell[1] + dx) in dist), key=lambda nxt: dist[nxt])
        route.append(cell)
    return route


def _passes_the_other_side(policy, navigator, plan, read, choice) -> bool:
    """On a plan with ``alignment_split``: a comer with a side whose way to the player crosses the
    line of a living summoner of the other side within its spell range (melee-spell.cpp
    ``monst_spell_monst``: a monster casts at a hostile-aligned one it can ``projectable`` to,
    and the coming one, acting, casts at it as well).  The plan's own care (QUEST_33's [14,47]:
    the Queens' flight goes north by the pits, not past the Gachapins' mouth)."""
    from hengbot import quest_summon_answer as answer

    split = quest_alignment_split.split_of(plan)
    if split is None:
        return False
    rows = {row.key: row for row in read.rows}
    sight = read.open_terrain()
    for key in choice.keys:
        row = rows[key]
        mark = answer._side_of(policy, row.race, split)
        if mark is None:
            continue
        others = [cell for side, cell, _vision in read.summoners if side != mark]
        if not others:
            continue
        for cell in _route(read, _flags(row), row.cell, choice.cell):
            if any(quest_exposure.game_distance(cell, other) <= quest_exposure.MAX_SPELL_RANGE
                   and quest_exposure.projectable(sight, other, cell) for other in others):
                return True
    return False


def _reachable(policy, snapshot, navigator, plan, ranked, left_alone=frozenset()) -> Choice | None:
    """The first of ``ranked`` a walk of the plan reaches (quest_room_sweep._path) and none of
    whose comers passes the other side (``_passes_the_other_side``)."""
    from hengbot import quest_room_sweep

    here = _cell(snapshot.player.position)
    read = reader(policy, snapshot, navigator, plan, left_alone)
    for choice in ranked[:200]:
        if _passes_the_other_side(policy, navigator, plan, read, choice):
            continue
        if choice.cell == here or quest_room_sweep._path(policy, navigator, plan, snapshot, {Position(*choice.cell)}):
            return choice
    return None


def still_comes(policy, snapshot, navigator, plan, choice: Choice, left_alone=frozenset()) -> bool:
    """A chosen cell kept: monsters it was chosen for, not spent, still come there, and it is not
    now refused (the plan's refusals, both sides acting)."""
    read = reader(policy, snapshot, navigator, plan, left_alone)
    rows_by_key = {row.key: row for row in read.rows}
    if choice.cell in _taken(policy, snapshot, navigator, plan) - {_cell(snapshot.player.position)}:
        return False
    if quest_alignment_split.split_of(plan) is not None and read.both_sides_act(choice.cell):
        return False
    return bool(_unspent(rows_by_key, _spent(navigator), choice.cell, read.comers(choice.cell)))


def spend(policy, snapshot, navigator, plan, choice: Choice, left_alone=frozenset()) -> None:
    """A wait on ``choice`` ran out with nothing come: each monster it waited for is from now on
    waited for only nearer than it was (``_unspent``).  ``navigator.wait_spent`` is replaced whole."""
    rows_by_key = {row.key: row for row in reader(policy, snapshot, navigator, plan, left_alone).rows}
    navigator.wait_spent = (*navigator.wait_spent, *(
        (key, quest_exposure.game_distance(choice.cell, rows_by_key[key].cell))
        for key in sorted(choice.keys) if key in rows_by_key))
