"""An approved quest's offence row met by an absorbed attack power (``required_force.absorbed_attack``).

Owner 2026-11-29 (verbatim): 「魔道具術師は開始直後にマジックミサイルを取り込むだけでQ34をクリアできる。
後回しにする理由は薄い。」  This narrows the 2026-10-29 decision (the Magic-Eater's Q34 rows count no
device: 「魔道具の威力は数えない」) for the quest whose profile names the row.

The row ``{"race": <r_idx>, "uses": <n>}``: a character holding absorbed attack uses that hurt
``race`` (me_device_attacks.held_powers / devices_against: the board's own lists, any class that
absorbs) meets the offence floor by the absorbed attack's expected damage per action against that
race, as its blows would (attack_expectation.devices_against), while those uses number at least
``uses``.  Short of them the blows alone are measured, as before.

QUEST_34 (strategy/quests/QUEST_34.jsonc): the offence floor is the melee row against the mobile
Killer bee (r_idx 174, lib/edit/MonraceDefinitions.jsonc: hit_point 2d4, at most 8); the
stationary death swords and cloaker are the plan's thrown torches' (or its
quest-strategy:ranged-fire:magic-eater shots').  Magic Missile (src/cmd-item/cmd-zapwand.cpp:202-203,
``Dice::roll(2 + lev / 10, 6)``: 2d6 at CL1-9, at least 2 a hit) kills the bee in ceil(8 / 2) = 4
uses at worst.  The Magic-Eater's birth outfit carries a Wand of Magic Missile
(src/birth/initial-equipments-table.cpp:135-139) with 9-17 charges (BaseitemDefinitions.jsonc:10005
parameter_value 17, src/object-enchant/others/apply-magic-others.cpp:83-87 pval/2 + 1d((pval+1)/2)),
which the first town decision absorbs (``magic-eater:absorb``); the Magic shop sells the wand too
(src/store/articles-on-sale.cpp:427, base cost 200, BaseitemDefinitions.jsonc:10008).  Absorbed
wand charges come back with game time (me_device_attacks.restorable_powers).

The row is kept at the fight too, not only at the acceptance (one question, one answer): beside
the row's race the quest's melee rung weighs the absorbed Magic Missile with the blows
(``counts``, me_ranged_first ``quest_floor``), and before the plan's final target is gone after a
Magic-Eater short of the row's uses rests them back (``final_target_recharge_key``, owner
2026-11-25 「休憩して魔法道具の使用回数を戻せる場合はその限りではない」).  n1-b life-434 (Mindflayer
Magic-Eater CL6, 2026-12-07 14:33): the stands' missiles emptied the 17 uses (the last 'mBp2'
answered empty at 1620 and a torch was thrown), the bee room was opened at HP 62/92 with none
back, and the quest's melee rung swung at the bee (AC 34: 1.76 expected damage an action, then
0.10 once its LOSE_STR stings took STR 12 to 3 and the 20 torches slowed the player to -4) until
it died at turn 2037; the missile was never weighed beside it.
"""

from __future__ import annotations

from hengbot import attack_expectation, me_device_attacks
from hengbot.model import Position
from hengbot.q34_recharge import REST_KEY as RECHARGE_REST_KEY
from hengbot.quest_final_room import final_door_open

RECHARGE_REASON = "quest-strategy:final-target-recharge"
RECHARGE_WALK_REASON = "quest-strategy:final-target-recharge-walk"
# The counted rests (``R100``, 100 player turns at the rest's doubled regeneration) one floor gives
# the row's uses.  hpmp/hp-mp-regenerator.cpp regenmagic: a resting tick adds
# 2 x PY_REGEN_NORMAL (197) x (30 + adj_mag_mana[INT]) x (count + 13) / 240 of EATER_CHARGE
# (0x10000) to an absorbed wand; at the least INT bonus (adj 0) and the least count a wand absorbs
# (5) that is 887 a tick, 74 ticks a use, so 4 uses take 296 ticks, three rests.  Twice that and
# two over for a rest a moving monster cuts short.
RECHARGE_REST_LIMIT = 8
_FED = frozenset({"normal", "full", "gorged"})


def requirement(force) -> dict | None:
    row = force.get("absorbed_attack") if isinstance(force, dict) else None
    return row if isinstance(row, dict) else None


def counts(force, race_id: int) -> bool:
    """Whether ``force``'s absorbed_attack row names ``race_id``: the plan counts the absorbed
    attack against it, so the fight weighs it too (me_ranged_first ``quest_floor``)."""
    row = requirement(force)
    return row is not None and int(row["race"]) == race_id


def _refillable(policy, snapshot, race_id: int) -> list:
    """The held absorbed attack powers that hurt ``race_id`` (as ``uses`` counts them) and hold
    fewer uses than their count: a rest adds to each (regenmagic)."""
    flags = me_device_attacks.race_id_flags(policy, race_id)
    level = snapshot.player.level
    return [power for power, row in me_device_attacks.held_powers(policy)
            if not (power.group_only or power.shape == "sight")
            and me_device_attacks.expected_damage(power, level, flags) > 0
            and not me_device_attacks.row_full(power, row)]


def short(policy, snapshot, force) -> bool:
    """The row's race is hurt by fewer held uses than the row asks, and a rest restores some."""
    row = requirement(force)
    if row is None:
        return False
    race_id = int(row["race"])
    return (uses(policy, snapshot, race_id) < int(row["uses"])
            and bool(_refillable(policy, snapshot, race_id)))


def _rest_cell(plan):
    """The plan's last throwing stand: the cell it stood on before the final door (QUEST_34's
    [9,9], out of the final room's sight)."""
    points = plan.get("throwing_points") or ()
    return None if not points else tuple(points[-1]["stand"])


def final_target_recharge_key(policy, snapshot, profile, adjacent) -> str | None:
    """Before the final target is gone after: the counted rest that brings the absorbed attack
    back to the row's uses (``short``), else None.

    Nothing beside the player (a monster beside him is fought).  With an awake hostile in view
    and the final room still shut (quest_final_room ``final_door_open``: the target cannot open a
    door), a step back to the plan's last stand first (``_rest_cell``), so the rest is not cut by
    it moving in view; with the room open, the fight.  At most ``RECHARGE_REST_LIMIT`` rests a
    floor: past them the plan goes on as before.  The rested kinds' lists are read again before
    the next decision (me_device_attacks ``mark_stale``, me_powers_refresh ``resume_read_key``)."""
    force = policy._strategy_force_for_snapshot(snapshot, profile)
    if adjacent or not short(policy, snapshot, force):
        return None
    player = snapshot.player
    if player.confused or player.poisoned or player.cut or player.food_state not in _FED:
        return None
    rests = dict(getattr(policy, "_final_target_recharge_rests", None) or {})
    count = rests.get(snapshot.floor_key, 0)
    if count >= RECHARGE_REST_LIMIT:
        return None
    if any(monster.hostile and not monster.asleep for monster in snapshot.visible_monsters):
        plan = profile.engagement_plan
        cell = _rest_cell(plan)
        if final_door_open(snapshot, plan) or cell is None or player.position == cell:
            return None
        goal = Position(*cell)
        step = policy._quest_strategy_route_step(snapshot, profile, goal)
        if step is None:
            return None
        policy.last_reason = RECHARGE_WALK_REASON
        policy._declare_reach(goal)
        return policy._step_toward(snapshot, step)
    race_id = int(requirement(force)["race"])
    me_device_attacks.mark_stale(policy, {power.kind for power in _refillable(policy, snapshot, race_id)})
    rests[snapshot.floor_key] = count + 1
    policy._final_target_recharge_rests = rests
    policy.last_reason = RECHARGE_REASON
    return RECHARGE_REST_KEY


def uses(policy, snapshot, race_id: int) -> int:
    """The charged absorbed attack uses that hurt ``race_id`` (rods count one when ready)."""
    flags = me_device_attacks.race_id_flags(policy, race_id)
    level, total = snapshot.player.level, 0
    for power, row in me_device_attacks.held_powers(policy):
        if (power.group_only or power.shape == "sight"
                or me_device_attacks.expected_damage(power, level, flags) <= 0):
            continue
        if power.kind == "rod":
            total += int(me_device_attacks._available(power, row))
        elif isinstance(row.get("current"), int):
            total += max(0, row["current"])
    return total


def per_action(policy, snapshot, force) -> float:
    """The absorbed attack's expected damage per action against the row's race, when the uses
    held reach the row (else 0: the blows alone are measured)."""
    row = requirement(force)
    if row is None:
        return 0.0
    race_id = int(row["race"])
    if uses(policy, snapshot, race_id) < int(row["uses"]):
        return 0.0
    return attack_expectation.devices_against(policy, snapshot, race_id)
