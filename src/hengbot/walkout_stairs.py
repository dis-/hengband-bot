"""A declared walk-out the flee rung would turn away from: the step to its up-stair when it wins the race.

n1-c life-209 (zombie Magic-Eater Lv8, Yeek cave 1F, 2026-11-15 04:52) was walking out to the
up-stair (return:seek-upstairs, ``_returning_to_town``) past a growing giant white mouse swarm
and a jackal pack.  At turn 129065, two steps from the stair with HP 133/133 and the nearest
hostile five cells from it, the threat tiers decided the leave (``threat_tiers.leave_due``) and
the combat layer's flee rung took the decision: ``_flee_step`` maximises the distance to the
hostiles, so it walked '9', away from the stair, four times; the swarm closed in the open cave
and the character died there (no healing or escape item, the Word of Recall read at HP 85 too
late).

The flee rung already keeps a declared walk-out moving toward its exit when a weak blocker
stands in the way (``_blocking_escape_melee_key``, "A declared walk-out must keep moving toward
its known exit"), and the emergency and disengage rungs route to the nearest up-stair before
their flee step; only the open route was missing.  The step is taken only when the player
reaches the stair before any visible hostile can come beside the route: for each step ``i`` of
the route, each hostile that can approach has ``ceil(i * its energy / the player's)`` moves by
then (speed-table.cpp extract_energy; a monster that cannot approach has none), and it must stay
more than one cell beyond that reach of the route's ``i``-th cell.  Otherwise the flee step
answers as before.

Breeders that would come beside the route do not refuse it while they cannot kill the player on
the way (``_breeders_walked_past``): every hostile that wins the race breeds (MULTIPLY, the threat
tiers' ``worsens_with_time``) and their p95 damage over the route's player turns, each read as
already beside the player (policy_combat ``threat_prediction`` ``contact``, its
``operational_total``: the p95 the instant-death rung reads), stays below the HP.  A flee step
away from the exit only gives the swarm time to grow; the walk ends the exposure at the stair.
n1-b life-440 (Mindflayer Magic-Eater Lv8, HP 100/104, Yeek cave 1F, 2026-12-08 19:24, turn
24557): walking out after the breeder choke ended (return:seek-upstairs,
breeder-choke-attempt-ended), five steps from the up-stair (27,67), nine giant white mice came
into view; four of them could come beside the route (p95 80 over the five turns), the race refused
it and the flee step walked '1' away.  A mouse then stood in the only opening to the stair's room
and the character was cornered beside the swarm for 40 player turns until it died.  n1-b life-439
died the same way on the same floor two lives before (the walk-out decided at HP 82).
"""
from __future__ import annotations

from math import ceil

from hengbot import goal_route
from hengbot.policy_constants import speed_energy
from hengbot.threat_projection import adjusted_speed


REASON = "flee:seek-upstairs"


def walkout_declared(policy, snapshot) -> bool:
    """The flee rung's own walk-out test (its ``_blocking_escape_melee_key`` branch)."""
    return (policy._fruitless_disengage_floor == snapshot.floor_key
            or policy._returning_to_town
            or policy._escape_state.owner in {"disengage", "return"})


def _breeders_walked_past(policy, snapshot, path, interceptors) -> bool:
    """Every hostile that wins the race breeds and together they cannot kill the player along
    ``path`` (p95 over its player turns, each beside the player)."""
    if not all(monster.can_multiply for monster in interceptors):
        return False
    projection = policy.threat_prediction(snapshot, interceptors, turns=len(path), contact=True)
    return projection["operational_total"] < snapshot.player.hp


def _intercepted(policy, snapshot, path, hostiles) -> bool:
    player_energy = speed_energy(snapshot.player.speed)
    for monster in hostiles:
        energy = speed_energy(adjusted_speed(monster))
        mobile = policy._monster_can_approach(snapshot, monster)
        for index, cell in enumerate(path, start=1):
            moves = ceil(index * energy / player_energy) if mobile else 0
            if monster.position.distance_to(cell) <= moves + 1:
                return True
    return False


def step(policy, snapshot):
    """(first step, up-stair) of the declared walk-out's route when it wins the race, else None."""
    if snapshot.in_town or not walkout_declared(policy, snapshot):
        return None
    if policy._quest_floor_exit_locked(snapshot):
        return None
    route = policy._nearest_goal_route(snapshot, policy._upstairs_goal(snapshot))
    if route is None:
        return None
    path = goal_route.committed_path(policy, policy._upstairs_goal(snapshot))
    if not path or path[0] != route.first_step or path[-1] != route.target:
        return None
    interceptors = [monster for monster in policy._physical_hostiles(snapshot)
                    if _intercepted(policy, snapshot, path, [monster])]
    if interceptors and not _breeders_walked_past(policy, snapshot, path, interceptors):
        return None
    return route.first_step, route.target
