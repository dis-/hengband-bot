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

A kept hostile (``hold_kept``) ends when a board's list (the verdict's hostiles, those in view) shows it
and allows leaving, or when it is gone (the retreat veto's lifetime: not shown for UNSEEN_GAME_TURNS,
and a detection's showing renews it).  One the board shows by telepathy or a detection only is on no
list, so neither ends it while it stays sensed.  Such a one is released when, by the game's own moves,
it does not come to the hold (quest_wait_placement ``will_come``, the one entry of "does it come?";
owner 2026-11-19 「地形と敵の位置、敵のアルゴリズムを確認して有効な場所で待つ」): waiting for it on the hold
never ends.  What it can do to the hold from where it is, is the 3-turn prediction's, and seen again it
is judged by the board's list as before.  ``served`` ends a kept one that dropped out of view; this
ends one that stays sensed and does not come.  n1-b life-461 (Golem Magic-Eater Lv38,
HP 708/708, Quest 32, 2026-12-19 13:42-13:48:58, build bot-04309ce5d): a summoned ファイア・ハウンド
(race 307: FRIENDS, ANIMAL, BR_FIRE, index 32), kept by the verdict on an earlier board, went (17,3) <->
(17,4) behind the granite [18,3..5] for all 140 recorded boards, out of view but sensed by telepathy on
every one: no board's list named it to release it, and its lifetime never ended, so the kept verdict
held (``_quest_hold_threats`` (32, 307)) and the hold waited until ``quest:blocked:hold`` stopped the
bot.  The game: a pack
animal within 10 by the flow hides while the open cells round the player are fewer than
8 x (HP + SP) / (max HP + max SP) (monster-sweep-grid.cpp:477-480, HidingMoveGridDecider :188-227,
before the ranged decider :488); the hold [19,4] has two ([19,3], [19,5]) against 8 at full HP, so
it hid there as long as the player stood on it.
"""

from __future__ import annotations

from hengbot import quest_sweep_target, quest_wait_placement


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
    return _verdict(policy, snapshot, profile, hostiles, hold=hold)


def _comes_to_hold(policy, snapshot, profile, monster, hold) -> bool:
    """Whether ``monster`` comes to a player on ``hold`` by the game's moves (module docstring:
    quest_wait_placement ``will_come``), on the floor's navigator as policy_quest makes it.  With no
    quest map (``battlefield``) the board cannot say: it may come."""
    from hengbot.quest_navigator import QuestFloorNavigator

    info = policy._quest_knowledge.get(profile.quest_id)
    battlefield = info.battlefield if info is not None else None
    if battlefield is None:
        return True
    navigator = policy._quest_navigators.setdefault(
        profile.quest_id, QuestFloorNavigator(profile.quest_id, battlefield))
    return bool(quest_wait_placement.will_come(
        policy, snapshot, navigator, monster.race_id, (monster.position.y, monster.position.x),
        ((hold.y, hold.x),), monster, first=True))


def _sensed_not_coming(policy, snapshot, profile, hostiles, hold) -> list:
    """The kept hostiles the board shows by telepathy or a detection only (on no list of the verdict)
    that do not come to the hold (module docstring)."""
    listed = {(monster.index, monster.race_id) for monster in hostiles}
    named = quest_sweep_target.kept(policy, snapshot) - listed
    return [monster for monster in snapshot.detected_monsters
            if monster.hostile and (monster.index, monster.race_id) in named
            and not _comes_to_hold(policy, snapshot, profile, monster, hold)]


def _verdict(policy, snapshot, profile, hostiles, *, hold) -> bool:
    """Between the opening hold and the light: no hostile that may come, and nothing predicted."""
    kept = hold is not None
    at_hold = kept and snapshot.player.position == hold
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
        allowed=(*(awake if board_allows else ()),
                 *_sensed_not_coming(policy, snapshot, profile, hostiles, hold)),
        at_hold=at_hold,
    )
    return board_allows and not held
