"""A frontier goal the player stood on without its unknown neighbours showing is written off.

A frontier is a known floor cell with a neighbour outside the explored ground (policy
``_borders_unexplored``).  The explore walks to the nearest one, and its goal is done when the cell
stops being a frontier (policy_navigation ``_explore_goal_is_complete``).  A capable arrival (not
blind, the own light lit: ``light_radius`` >= 1) shows every adjacent grid the game will show from
there (update_lite lights all eight neighbours, specific-object/torch.cpp; the emitter sends every
perceivable grid, bot-json-output.cpp), so a neighbour still unknown on the arrival's board is one
the game does not send from that cell.  Before this the cell stayed a frontier until it had been
stood on FRONTIER_EXHAUST_VISITS (8) times: on arrival the goal was retired, the planner skips the
player's own cell, the next nearest frontier was walked to, and the walk came back to this one,
so the same ground was walked again and again (owner 2026-12-11 「未探索領域を埋めに行く動きは正常で
ある。問題は同じ領域を無駄に何往復もすること」; n1-c life-235, Angband 95F, 2026-12-11 20:37-20:48:
2317 steps, 1084 of them on cells already walked, 986 of those by the explore).

So the arrival writes the goal off (cause ``arrived-unrevealed`` in the floor's ledger) with the
state of its unknown neighbours (whether each is explored ground, and its grid's signature as the
explore's goal identity reads it, policy_navigation ``_explore_goal_signature``).  When any of
them changes on a later board (a detection or a mapping shows it, a door opens) the record is
dropped and the cell is a frontier again if it still borders unknown ground, as the explore's
unenterable goals return (policy ``_observe_one_step_explore``).  An incapable arrival (blind, no
light) writes nothing: the frontier stays for a later capable visit (policy_combat
``_breeder_breakthrough_frontier_step``).  A frontier that arriving does reveal stops being one by
itself and never reaches this module.

The memory is one floor visit's (floor_visit_memory): (floor_key, {cell: neighbour state}).
"""
from __future__ import annotations

from hengbot.model import Position, Snapshot

ATTR = "_unrevealed_frontiers"
CAUSE = "arrived-unrevealed"
NEIGHBOR_OFFSETS = ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1))


def _records(policy, snapshot: Snapshot) -> dict:
    memory = getattr(policy, ATTR, None)
    if memory is None or memory[0] != snapshot.floor_key:
        memory = (snapshot.floor_key, {})
        setattr(policy, ATTR, memory)
    return memory[1]


def _unknown_neighbours(policy, snapshot: Snapshot, cell: Position) -> tuple:
    """The in-bounds neighbours of ``cell`` that are not explored ground, as the frontier test
    reads them (policy ``_borders_unexplored``)."""
    marked, blocked = policy._marked_t, policy._blocked_unknown
    bounded = snapshot.width > 0 and snapshot.height > 0
    return tuple(
        (cell.y + dy, cell.x + dx) for dy, dx in NEIGHBOR_OFFSETS
        if (cell.y + dy, cell.x + dx) not in marked and (cell.y + dy, cell.x + dx) not in blocked
        and (not bounded or (0 <= cell.y + dy < snapshot.height and 0 <= cell.x + dx < snapshot.width)))


def _state(policy, snapshot: Snapshot, cells) -> tuple:
    return tuple(
        (key, key in policy._marked_t,
         policy._explore_goal_signature(snapshot.grid_at(Position(*key))))
        for key in cells)


def capable(snapshot: Snapshot) -> bool:
    """Standing here shows the neighbours: not blind and the own light lit."""
    return (not snapshot.player.blind and snapshot.light_radius is not None
            and snapshot.light_radius >= 1)


def note_arrival(policy, snapshot: Snapshot, goal: Position) -> bool:
    """On the board the player stands on the frontier goal ``goal``: write it off when the
    arrival is capable and some neighbour is still unknown.  True when written off."""
    if snapshot.player.position != goal or not capable(snapshot):
        return False
    unknown = _unknown_neighbours(policy, snapshot, goal)
    if not unknown:
        return False
    _records(policy, snapshot)[goal] = _state(policy, snapshot, unknown)
    policy._note_writeoff(snapshot, goal, CAUSE)
    return True


def written_off(policy, snapshot: Snapshot, cell: Position) -> bool:
    """``cell`` was written off on arrival and none of its unknown neighbours changed since; a
    change drops the record (the cell is asked as a frontier again)."""
    memory = getattr(policy, ATTR, None)
    if memory is None or memory[0] != snapshot.floor_key:
        return False
    records = memory[1]
    stored = records.get(cell)
    if stored is None:
        return False
    if _state(policy, snapshot, (key for key, _marked, _sig in stored)) == stored:
        return True
    del records[cell]
    return False
