"""Who owns movement on a fixed quest floor with a hold and a placement sweep: the hold or the sweep.

The hold is for enemies that come: it stands on a choke cell and lets the wave walk into the player's
attacks one at a time.  Once the hold has served that wait, what is left either comes later (the hold
takes it again) or does not come at all (the sweep goes to it).  This module is the one answer
(``may_leave``) every placement-sweep plan reads; policy_quest reads it for the sweep's steps
(``sweep-engage-mobile``, ``placement-sweep``) and for the retake of the hold (``retake-hold``).

By kind of plan and phase:

 ============================  ===========================================  ==========================
 plan                          phase                                         owner
 ============================  ===========================================  ==========================
 hold, no sweep (Q1 Q2 Q14     every phase                                   the hold
 Q18 Q28)
 sweep, no hold (Q34)          after its opening                             the sweep; the board's
                                                                             verdict alone (no hold to
                                                                             go back to)
 hold and sweep (Q22 Q31 Q32)  the opening hold (``initial_hold_turns``      the hold
                               quiet turns not yet counted)
                               after it, before the post-wave light          the sweep, unless an enemy
                               (Q32 always: it has no light phase; Q22       that may still come
                               up to 2 steps; Q31 none)                      denies it (``_verdict``)
                               after the post-wave light (Q22, Q31)          the sweep
 room sweep (Q25 Q33)          every phase                                   the room sweep: its stops
                                                                             wait (``meet_turns``); a
                                                                             walk with no step ends in
                                                                             its own patrol and give-up
                                                                             (quest_room_sweep
                                                                             ``no_walk_key``), never the
                                                                             plan's ``hold_position``
 ============================  ===========================================  ==========================

QUEST_33 has a ``hold_position`` ([13,39], the entry stair, where the sweep's first stop waits); the
general plan's retake and wait there were reached whenever the room sweep answered None, and nothing
on the floor ended that wait (``hold_owns_after_walk``; n1-b life-460, Quest 33, 2026-12-18 10:19:43:
46 boards of retake-hold, then 2,000 of hold with nothing in view, until ``quest:blocked:hold``).

The verdict between the opening hold and the light (``_verdict``) keeps the player at the hold for an
awake hostile that may come (not fleeing, not a distant never-mover, not a race the plan walks to) or
one that shoots, summons or breeds, and for any threat on the 3-turn prediction; the verdict is kept
over the boards for the hostiles it named (quest_sweep_target ``hold_kept``: until they are gone).
A hostile the hold has waited out -- kept for, then gone from that verdict by the retreat veto's
lifetime (not shown for UNSEEN_GAME_TURNS) while the player stood on the hold -- did not come; it is
``served`` (quest_sweep_target ``served``).  Seen again, it is no reason to hold: the sweep attacks it,
and only what the cell itself gives (the 3-turn prediction over 0) takes the hold again.

n1-e life-017 (Quest 32, 2026-12-17 16:26:25-16:26:44, build bot-708463167): a 馬 and a 黒豹 awake in
the north room were in view from the exit cell [19,2] only, 17 rows away, prediction 0.  The verdict
denied leaving on them five times; the hold waited them out (about 100 boards) and the sweep stepped
to [19,2] again.  The post-wave light phase that ends the same pair in Q31 (n1-e life-015) never begins
on QUEST_32 (it has no ``post_wave_light_steps``).  The phase that differs: after the post-wave light
the sweep owns movement whatever the board shows, as the light is read once the wave has come and what
is left is placed to be walked to (Q31's TELE_TO フオルン, prediction 103, never comes).
"""

from __future__ import annotations

from hengbot import quest_sweep_target


def hold_owns_after_walk(policy, snapshot) -> bool:
    """The general plan's hold and sweep may answer once the floor plans' walks gave none: not on a
    room sweep's floor (the table's last row), where that walk's own end answers."""
    from hengbot import quest_room_sweep  # it reads policy_quest's helpers through the policy

    return not quest_room_sweep.owns_floor(policy, snapshot)


def may_leave(policy, snapshot, profile, hostiles, *, hold, initial_hold_complete: bool,
              post_wave_phase_started: bool) -> bool:
    """The sweep owns movement (module docstring's table); False keeps it with the hold."""
    if not (profile.engagement_plan.get("placement_sweep") and initial_hold_complete):
        return False
    if post_wave_phase_started:
        return True
    return _verdict(policy, snapshot, profile, hostiles, kept=hold is not None,
                    at_hold=hold is not None and snapshot.player.position == hold)


def _verdict(policy, snapshot, profile, hostiles, *, kept: bool, at_hold: bool) -> bool:
    """Between the opening hold and the light: no hostile that may come, and nothing predicted."""
    never_move_races = policy._quest_never_move_races(profile)
    engaged = set(profile.engagement_plan.get("engage_never_move_races", ()))
    awake = [
        monster for monster in hostiles
        # A sleeper is no reason to hold (owner 2026-11-09 「眠る敵では戻らない」) unless strong.
        if (not monster.asleep or policy._material_melee_fight(snapshot, monster))
        and monster.race_id not in engaged
    ]
    served = quest_sweep_target.served(policy, snapshot) if kept else frozenset()
    coming = [monster for monster in awake if (monster.index, monster.race_id) not in served]
    board_allows = bool(
        all(
            (
                monster.fearful
                or (
                    monster.race_id in never_move_races
                    and snapshot.player.position.distance_to(monster.position) > 1
                )
            )
            and monster.max_ranged_damage <= 0
            and not monster.can_summon
            and not monster.can_multiply
            for monster in coming
        )
        and policy.threat_prediction(snapshot, awake, turns=3)["operational_total"] == 0
    )
    if not kept:
        return board_allows
    held = quest_sweep_target.hold_kept(
        policy, snapshot,
        denying=() if board_allows else awake,
        allowed=awake if board_allows else (),
        at_hold=at_hold,
    )
    return board_allows and not held
