"""Bounded recharge at Q34's approved, isolated throwing stands.

While a torch is carried (the plan's weapon, owner 2026-10-30/31) an emptied Magic Missile list
gets one rest a fixed target, at full HP (2026-10-29, #47).  Once the stand has nothing else to
fire -- no torch carried, none on the stand (policy_quest ``_quest_stand_torch_pickup_key``) and
the list observed empty -- the rest is the stand's answer (owner 2026-11-25 「休憩して魔法道具の
使用回数を戻せる場合はその限りではない」): the floor's counted rests
(quest_absorbed_attack ``RECHARGE_REST_LIMIT``, the same count the final target's rests draw on),
taken below full HP too, since the rest is what restores it.  Past them the stand gives the quest
up (magic_eater ``planned_throw_key``).

A realm caster rests its mana back at the stand by the same count (``mana_rest_key``, n1-b lives 473
and 474, 2026-12-28).

n1-b life-453 (Mindflayer Magic-Eater CL6, 2026-12-11 05:09:43): the 17 uses spent on the cloaker
and two death swords and the 20 torches thrown at the second (IM_FIRE, AC 40: one hit), HP 67/86
on [9,9] with the sword wounded at [11,9]; the single rest waited for full HP and never came, the
stand fell through to quest:blocked:fixed-target-not-visible three times in 18 seconds.
"""

from hengbot import safety_watch
from hengbot.model import Position


REST_KEY = "R100\r"


@safety_watch.watched("q34_recharge.safe_to_recharge")  # record only (owner 2026-11-15 Q9)
def safe_to_recharge(policy, snapshot, profile, target, *, full_hp=True):
    player = snapshot.player
    if ((full_hp and player.hp < player.max_hp) or player.hungry or player.blind
            or player.confused or player.poisoned or player.cut or player.stunned
            or player.paralyzed or player.hallucinated or player.afraid):
        return False
    plans = profile.engagement_plan.get("throwing_points", ())
    if not any(player.position == Position(*plan["stand"])
               and target.position == Position(*plan["target"])
               and target.race_id == plan["race_id"] for plan in plans):
        return False
    cleared = policy._quest_strategy_cleared_targets.get(34, set())
    if any((plan["race_id"], *plan["target"]) not in cleared
           and player.position.distance_to(Position(*plan["target"])) <= 1
           for plan in plans):
        return False
    # The approved stands are outside the bee's sealed upper room. Any mobile
    # hostile observed outside that room invalidates this isolation assumption.
    stationary = policy._quest_never_move_races(profile)
    return not any(
        monster.hostile and (
            player.position.distance_to(monster.position) <= 1
            or (monster.race_id not in stationary
                and not (monster.race_id == 174 and 2 <= monster.position.y <= 3
                         and 13 <= monster.position.x <= 18)))
        for monster in snapshot.visible_monsters)


def recharge_decision(policy, snapshot, profile, target, *, armed=True):
    """Return (rest key, follow-up).  ``armed`` (a torch carried): at most one R100 per fixed
    target/life, at full HP.  Not armed: the floor's counted rests (module docstring)."""
    pending = getattr(policy, "_q34_recharge_pending", None)
    if pending is not None:
        policy._q34_recharge_pending = None
        if not armed:
            # Nothing else to fire: the list itself answers whether the rest gave a use back
            # (an empty 'mBp' takes no game time, cmd-magiceat.cpp:409-412).
            return None, "recheck"
        turn, messages = pending
        # A refusal or immediate visible-monster disturbance never provides
        # two regeneration ticks. Messages (cancellation, hunger, damage) also
        # force the torch path; the charge is still read from the actual list.
        recheck = (snapshot.turn - turn >= 20
                   and not set(snapshot.messages).difference(messages)
                   and safe_to_recharge(policy, snapshot, profile, target))
        return None, "recheck" if recheck else "fallback"
    if snapshot.magic_eater_wand_charges != 0:
        return None, ""
    if not armed:
        return _counted_rest(policy, snapshot, profile, target), ""
    identity = (snapshot.floor_key, target.race_id, target.position)
    attempted = getattr(policy, "_q34_recharge_attempted", set())
    if identity in attempted or not safe_to_recharge(policy, snapshot, profile, target):
        return None, ""
    policy._q34_recharge_attempted = attempted | {identity}
    policy._q34_recharge_pending = (snapshot.turn, frozenset(snapshot.messages))
    return REST_KEY, ""


def _counted_rest(policy, snapshot, profile, target):
    """The counted rest (``_take_rest``) that gives the absorbed wands their uses back, else None."""
    from hengbot import me_device_attacks

    if not _take_rest(policy, snapshot, profile, target):
        return None
    policy._q34_recharge_pending = (snapshot.turn, frozenset(snapshot.messages))
    me_device_attacks.mark_stale(policy, {"wand"})
    return REST_KEY


def mana_rest_key(policy, snapshot, profile, target):
    """The counted rest of a caster whose attack spells answer ``target`` but for the mana now
    (realm_attack_spells ``mana_short``), else None."""
    from hengbot import realm_attack_spells
    from hengbot.quest_absorbed_attack import RECHARGE_REASON

    if (not realm_attack_spells.mana_short(policy, snapshot, target)
            or not _take_rest(policy, snapshot, profile, target)):
        return None
    policy.last_reason = RECHARGE_REASON
    return REST_KEY


def _take_rest(policy, snapshot, profile, target) -> bool:
    """Count one of the floor's rests for a stand with nothing else to fire; False when they are
    spent or the board does not let one be taken."""
    from hengbot.quest_absorbed_attack import RECHARGE_REST_LIMIT

    rests = dict(getattr(policy, "_final_target_recharge_rests", None) or {})
    count = rests.get(snapshot.floor_key, 0)
    if count >= RECHARGE_REST_LIMIT or not safe_to_recharge(
            policy, snapshot, profile, target, full_hp=False):
        return False
    rests[snapshot.floor_key] = count + 1
    policy._final_target_recharge_rests = rests
    return True
