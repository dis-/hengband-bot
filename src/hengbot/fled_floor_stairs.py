"""The stair that leads back to the floor an escape by stairs left.

Owner 2026-10-31 (the escape descent cooldown, ``_defer_descent``): 「逃げた階に戻らないための
決定」.  The cooldown counts decisions, and the floor it keeps the bot off is still there when it
ends: Hengband saves the floors of a dive (floor/floor-leaver.cpp set_grid_by_leaving_floor: a
stair's ``grid.special`` keeps the id of the floor it leads to; floor-changer.cpp update_floor
loads that saved floor, its monsters where they were).  The up stair the escape took lands the
player on the down stair of the saved floor above whose ``special`` is the floor it fled, and that
stair, taken again, is the same fled floor.

n1-b life-405 (Magic-Eater Lv42, Castle, 2026-11-15 23:28-23:5x; the owner's 「現にn1-bは同じ範囲を
ループしている」): 50F's arrival stair stood two cells from a sleeping 年経たマグマのエレメンタル and
three more sleepers (T1, ``emergency:stairs``), 49F was explored for the 200 decisions of the
cooldown, ``seek-downstairs`` walked back to the stair it had arrived on and ``descend`` loaded the
same 50F: the same four sleepers at the same cells, about every 30 seconds.

``note_flight`` (from ``_defer_descent``, which every up-stair escape calls before it sends '<')
remembers the floor left; on the next floor change ``observe_floor_change`` records the down stair
the player stands on, when the change went up from that floor.  The descent owners do not take a
recorded stair on that floor (``leads_back``): ``_is_descent_target`` and ``_usable_downstairs``.
Another down stair of the floor is a new floor (``special`` 0: get_unused_floor_id), as is every
stair after the town.

n1-a life-535 (Warrior Lv50, Castle, 2026-11-24 09:39): the same holds down.  40F's arrival stair
(a down stair) stood three cells from キリス・ウンゴルの番人 (never moves, summons); with Recall read
and the watcher awake, the emergency ladder's last escape went down the stair underfoot
(``emergency:stairs-down``), and on the 42F it landed on, the return owner took the up stair
underfoot (``return:ascend``), which loaded the same saved 40F beside the same watcher: 19 round
trips until the loop detector stopped it.  A down-stair escape (``_down_stairs_underfoot_key``,
the immobile summoner's ``summoner:stairs-down``) notes the flight too, the up stair it lands on is
recorded the same way, and the return owner does not take it (``leads_back``): with Recall read
it waits for it; else it reads Recall or walks to another up stair (a new floor).

The record holds while the saved floor can be the one the bot stands on: it is forgotten in town
(a dungeon entered again is generated anew) and for a floor key reached any other way than up
or down by stairs from the fled floor (a recall, a level teleport, a trap door: a floor the game
may have generated anew).

The quiet way back (coordinator 2026-12-17, deep-drained-con-arrival-1217).  The same connected
stair is also the one escape that cannot land badly: every stair leaves a stair back under the
arrival (floor-changer.cpp set_stairs, unless the leave was NO_RETURN), and that stair loads the
saved floor just left with its monsters where they were (floor-changer.cpp allocate_loaded_floor:
uniques and the absence's few new monsters aside).  ``note_leave`` (policy ``choose_key``'s last
word, every '<' and '>' sent on a dungeon floor) reads whether the leave board was quiet -- no
hostile seen or sensed with a one-turn damage (``threat_prediction`` operational, turns 1) -- and
``observe_floor_change`` keeps the arrival cell of a quiet leave (``QUIET``).  ``quiet_way_back``
holds while the player stands on it; the escape by stairs (policy ``_escape_by_stairs``) takes
that stair down as it takes an up stair, before *Destruction* and the teleport (the stair has no
failure rate and no landing).  n1-b life-459 (Golem Magic-Eater Lv48, 2026-12-17 13:13:54): the
stuck ascent left 89F with nothing in view (prediction 0) by an up shaft, landed on 87F on the
down shaft back with 57 hostiles in view and 23 in fire (next action p95 1848, HP 498), read
Teleportation twice and died; the shaft underfoot led back to that 89F.
A floor reached by a quiet way back has its up stair recorded as one back to a fled floor
(``_escape_by_stairs`` notes the flight), and neither the stuck ascent (ladder_idle
``leaves_floor_by``, deep_stairs), the escape by stairs, nor the climbs by choice (ladder_descent
``climb_key``, deep_climb ``key``) take it (policy_town ``_is_return_upstairs``, its walk
predicate ``_return_upstairs_goal``), so the bot does not go up again into the same pack.
n1-c life-242 (Magic-Eater Lv40, 2026-12-18 01:27, Angband 71F/70F over the ceiling 69): the
climb read ``_is_upstairs_target`` and took 71F's up stair onto 70F's down stair beside a
sleeping Greater Balrog; the emergency took that quiet way back, and the climb took the same up
stair again: 39 round trips in 40 seconds.  The other owners that take an up stair still read
``_is_upstairs_target`` (the emergency escapes among them; upstairs-one-answer-1218).
"""

from __future__ import annotations

PENDING = "_fled_floor_pending"
MEMORY = "_fled_floor_stairs"
LEAVE = "_fled_floor_leave"     # (floor key, quiet) of the board that sent a stair key
QUIET = "_fled_floor_quiet"     # {floor key: the arrival cell of a quiet stair leave}
STAIR_KEYS = ("<", ">")        # policy_constants UP_STAIRS_KEY / DOWN_STAIRS_KEY


def _quiet(policy, snapshot) -> bool:
    """No hostile seen or sensed could hurt the player in one turn on this board."""
    hostiles = policy._perceived_hostiles(snapshot)
    if not hostiles:
        return True
    return policy._predicted_damage(snapshot, hostiles, turns=1) <= 0


def note_leave(policy, snapshot, key) -> None:
    """The decision's key (policy ``choose_key``): a stair key on a dungeon floor keeps whether
    this board was quiet; any other key drops it."""
    if key in STAIR_KEYS and not snapshot.in_town and snapshot.dungeon_level > 0:
        setattr(policy, LEAVE, (snapshot.floor_key, _quiet(policy, snapshot)))
    elif getattr(policy, LEAVE, None) is not None:
        setattr(policy, LEAVE, None)


def quiet_way_back(policy, snapshot) -> bool:
    """The player stands on the stair back to a floor it left quietly by stairs."""
    quiet = getattr(policy, QUIET, None)
    return bool(quiet) and quiet.get(snapshot.floor_key) == snapshot.player.position


def note_flight(policy, snapshot) -> None:
    """An escape by stairs from this floor is about to be sent."""
    if snapshot.dungeon_level > 0:
        setattr(policy, PENDING, (snapshot.floor_key, snapshot.dungeon_level))


def _memory(policy) -> dict:
    memory = getattr(policy, MEMORY, None)
    if memory is None:
        memory = {}
        setattr(policy, MEMORY, memory)
    return memory


def observe_floor_change(policy, snapshot, previous_floor) -> None:
    """The floor changed: record the stair back to a fled floor, forget what no longer holds."""
    pending = getattr(policy, PENDING, None)
    setattr(policy, PENDING, None)
    leave = getattr(policy, LEAVE, None)
    setattr(policy, LEAVE, None)
    memory = _memory(policy)
    quiet = getattr(policy, QUIET, None)
    if quiet is None:
        quiet = {}
        setattr(policy, QUIET, quiet)
    quiet.pop(snapshot.floor_key, None)
    if snapshot.in_town or snapshot.dungeon_level <= 0:
        memory.clear()
        quiet.clear()
        return
    same_dungeon = previous_floor is not None and previous_floor[0] == snapshot.floor_key[0]
    here = snapshot.grid_at(snapshot.player.position)
    # Up by stairs lands on the down stair back; down by stairs on the up stair back (n1-a
    # life-535: the down-stair escape from the summoner's 40F).
    on_stair_back = here is not None and same_dungeon and (
        previous_floor[1] > snapshot.dungeon_level and here.has_down_stairs
        or previous_floor[1] < snapshot.dungeon_level and here.has_up_stairs)
    if not on_stair_back:
        memory.pop(snapshot.floor_key, None)
        return
    if leave is not None and leave[0] == previous_floor and leave[1]:
        quiet[snapshot.floor_key] = snapshot.player.position
    if pending is not None and pending[0] == previous_floor:
        memory[snapshot.floor_key] = memory.get(snapshot.floor_key, frozenset()) | {
            snapshot.player.position}


def leads_back(policy, snapshot, position) -> bool:
    """The stair at ``position`` of this floor leads back to a floor an escape left."""
    memory = getattr(policy, MEMORY, None)
    return bool(memory) and position in memory.get(snapshot.floor_key, ())
