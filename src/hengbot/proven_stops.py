"""The unknown grids the player's own casts proved closed on this floor visit.

The player's bolt path (line_of_fire ``player_path``) reads a grid the board does not show as open.
In a dark room that is wrong when the grid is a wall: the game shows a monster whose grid is in view
(CAVE_VIEW), but the view is wider than projectable() (floor/line-of-sight.cpp: 「you can see someone,
target them, and then fire a bolt at them, but the bolt may hit a wall, not them」), and an unlit wall
is not drawn.  Every cast then stops on the wall and the next board asks the same cast again.

Recorded, 2026-12-30:

- n1-b life-476 (Yeek cave 1F, turn 10779305 on): from (14,92) at a グレイ・モルド on (13,86), 1286
  casts of Zap, 37 of them failed (the 3% the list shows), no line about the target, health unhurt.
  Unknown on the path: (13,88), (13,87).  A beam (about one cast in eight, beam_chance - 10) passes
  every monster, so it was no unseen body that stopped them all.
- n1-a life-550 (Orc cave 21F, turn 37974838 on): from (16,117) at a 魔法おばけキノコ on (15,126), 594
  casts of Magic Missile, 21 failed (the list shows 3%).  Unknown: (15,122), (15,123), (15,124).

The proof: a cast aimed at a cell spent game time, the board after it prints nothing at all, and the
target is in view on its cell with its health as before.  A cast that arrives always prints a line for
a monster in view (effect-monster.cpp, MonsterPainDescriber: even no damage has its line), as a failed
one does, so a silent board says that nothing was reached.  ``PROOF_CASTS`` of them close the path's
unknown grids before the target: at least one of them stops the player's projection.

``cut`` ends a path that passes every grid of such a set which the board still does not show, from
whatever cell it starts: line_of_fire ``player_path`` reads it, so the spells, the absorbed powers, the
offset arrows and Stone to Mud share the one belief, and a path through other grids (the offset aim
past the target, policy ``_offset_fire_aim``) stays open until it is proved closed in its turn.  A set
is void once the board shows a grid of it that stops the projection (that was the wall) or shows them
all.  An arrow proves nothing here: a miss is silent too, and the arrow rungs bound theirs
(policy_combat ``_ranged_target_attempts``).  A silent cast along a path the board shows whole teaches
nothing either: the known terrain is read wrong then, and the driver's cell guard reports it.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from hengbot.model import Position
from hengbot.policy_constants import RANGED_TARGET_FAILURE_LIMIT

MEMORY = "_proven_stops"
# One silent cast is proof by the game's source; the allowance the offset arrows have covers a line
# the board lost.
PROOF_CASTS = RANGED_TARGET_FAILURE_LIMIT


@dataclass(frozen=True)
class Aimed:
    """The last cast sent at a target's cell, or past it."""
    turn: int
    reason: str
    index: int
    cell: Position
    hp: int
    unknown: frozenset   # the grids before the target the board did not show


@dataclass
class Memory:
    floor: tuple
    aimed: Aimed | None = None
    silent: Counter = field(default_factory=Counter)   # unknown grids -> silent casts through them
    closed: set = field(default_factory=set)           # the sets proved closed


def _shown(snapshot, position: Position) -> bool:
    grid = snapshot.grid_at(position)
    return grid is not None and grid.known


def forget_floor_visit(policy) -> None:
    """The player's own *Destruction* makes the terrain anew (monster_memory ``DESTRUCTION_FORGETS``)."""
    setattr(policy, MEMORY, None)


def aimed(policy, snapshot, target, path) -> None:
    """The decision casts at ``target`` along ``path`` (its grids up to the target are read)."""
    memory = getattr(policy, MEMORY, None)
    if memory is None or memory.floor != snapshot.floor_key:
        memory = Memory(snapshot.floor_key)
        setattr(policy, MEMORY, memory)
    before = path[:path.index(target.position)] if target.position in path else ()
    memory.aimed = Aimed(snapshot.turn, policy.last_reason, target.index, target.position, target.hp,
                         frozenset(cell for cell in before if not _shown(snapshot, cell)))


def observe(policy, snapshot) -> None:
    """Read the board after the last cast, at the head of a decision (``last_reason`` is still the
    previous decision's: an aim weighed but not sent is dropped)."""
    memory = getattr(policy, MEMORY, None)
    if memory is None or memory.aimed is None:
        return
    cast, memory.aimed = memory.aimed, None
    if (memory.floor != snapshot.floor_key or policy.last_reason != cast.reason
            or snapshot.turn <= cast.turn or not cast.unknown):
        return
    target = next((each for each in snapshot.visible_monsters if each.index == cast.index), None)
    if target is None or target.position != cast.cell:
        return
    if target.hp < cast.hp:
        memory.silent.pop(cast.unknown, None)
        return
    if snapshot.messages:
        return
    memory.silent[cast.unknown] += 1
    if memory.silent[cast.unknown] >= PROOF_CASTS:
        del memory.silent[cast.unknown]
        memory.closed.add(cast.unknown)


def cut(policy, snapshot, path: list) -> list:
    """``path`` ended on the last grid of a proved set it passes whole, else ``path``."""
    memory = getattr(policy, MEMORY, None)
    if memory is None or memory.floor != snapshot.floor_key:
        return path
    for cells in memory.closed:
        shown = {cell for cell in cells if _shown(snapshot, cell)}
        unknown = cells - shown
        if (unknown and unknown <= set(path)
                and not any(policy._stops_player_projection(snapshot, cell) for cell in shown)):
            path = path[:max(map(path.index, unknown)) + 1]
    return path
