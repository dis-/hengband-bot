"""Hengband-source-compatible Warrior melee arithmetic.

This module is intentionally a formula layer, not a policy heuristic.  It ports
the integer operations used by Hengband for stats, blows, hit chance, and normal
weapon criticals.  Encounter weighting and survival are added by the caller;
until those inputs are complete this module must not drive equipment changes.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Mapping

from hengbot.equipment_optimizer import (
    Loadout,
    OwnedEquipment,
    SLOT_MAIN_HAND,
    SLOT_MAIN_RING,
    SLOT_BOW,
    SLOT_SUB_HAND,
    SLOT_SUB_RING,
)
from hengbot.equipment_encounters import (
    BRANDS, ArmourMix, EncounterTarget, armour_mix, melee_multiplier,
)


TR_STR = 0
TR_DEX = 3
TR_BLOWS = 13
TR_IMPACT = 151
TR_SUPPORTIVE = 147

# The one target armour of a caller asking about a single target with no encounter mix
# (evaluate_warrior_melee without encounters, the policy's hand readers).  The loadout search
# reads the encounters' armour (equipment_encounters.armour_mix) instead (2026-12-11).
AC_REFERENCE = 100
BEGINNER_WEAPON_EXP = 4000

ADJ_STR_BLOW = (
    3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 20, 30,
    40, 50, 60, 70, 80, 90, 100, 110, 120, 130, 140, 150, 160,
    170, 180, 190, 200, 210, 220, 230, 240,
)
ADJ_DEX_BLOW = (
    0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3,
    4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12,
    12, 13,
)
BLOWS_TABLE = (
    (1, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 4),
    (1, 1, 1, 2, 2, 2, 3, 3, 3, 4, 4, 4),
    (1, 1, 2, 2, 3, 3, 4, 4, 4, 5, 5, 5),
    (1, 1, 2, 3, 3, 4, 4, 4, 5, 5, 5, 5),
    (1, 1, 2, 3, 3, 4, 4, 5, 5, 5, 5, 5),
    (1, 1, 2, 3, 4, 4, 4, 5, 5, 5, 5, 6),
    (1, 1, 2, 3, 4, 4, 4, 5, 5, 5, 5, 6),
    (1, 2, 2, 3, 4, 4, 4, 5, 5, 5, 5, 6),
    (1, 2, 3, 3, 4, 4, 4, 5, 5, 5, 6, 6),
    (1, 2, 3, 4, 4, 4, 5, 5, 5, 5, 6, 6),
    (2, 2, 3, 4, 4, 4, 5, 5, 5, 6, 6, 6),
    (2, 2, 3, 4, 4, 4, 5, 5, 6, 6, 6, 6),
)
ADJ_STR_TO_D = (
    -2, -2, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 2, 2, 2, 3,
    3, 3, 3, 3, 4, 5, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16,
    18, 20,
)
ADJ_DEX_TO_H = (
    -3, -2, -2, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 1, 2, 3, 3, 3,
    3, 3, 4, 4, 4, 4, 5, 6, 7, 8, 9, 9, 10, 11, 12, 13, 14, 15,
    15, 16,
)
ADJ_STR_TO_H = (
    -3, -2, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1,
    1, 1, 1, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15,
    15, 16,
)
ADJ_STR_HOLD = (
    4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19,
    20, 21, 22, 23, 24, 25, 26, 27, 28, 30, 31, 32, 33, 34, 35,
    37, 40, 44, 48, 50, 50, 50,
)


@dataclass(frozen=True)
class WarriorCombatInputs:
    level: int
    natural_str: int
    natural_dex: int
    melee_skill: int
    shooting_skill: int = 0
    two_weapon_skill: int = 0
    valour_hit_bonus: int = 0
    lazy_personality: bool = False
    intrinsic_str: int = 0
    intrinsic_dex: int = 0
    class_id: int = 0


@dataclass(frozen=True)
class HandMeleeResult:
    blows: int
    to_hit: int
    to_damage: int
    hit_reliability: int
    # The hit chance at the evaluated armour: the encounter mix's (armour_mix) when the
    # evaluation has encounters, else the one ``target_ac``.
    hit_chance: float
    expected_damage_per_hit: float

    @property
    def expected_damage_per_round(self) -> float:
        return self.blows * self.hit_chance * self.expected_damage_per_hit


@dataclass(frozen=True)
class WarriorMeleeResult:
    stat_str: int
    stat_dex: int
    stat_str_index: int
    stat_dex_index: int
    hands: tuple[HandMeleeResult, ...]
    weighted_average_target_hp: float = 0.0

    @property
    def expected_dps(self) -> float:
        return sum(hand.expected_damage_per_round for hand in self.hands)

    @property
    def expected_kill_turns(self) -> float:
        if self.expected_dps <= 0 or self.weighted_average_target_hp <= 0:
            return float("inf")
        return self.weighted_average_target_hp / self.expected_dps


def trunc_div(value: int, divisor: int) -> int:
    """C++ integer division (truncate toward zero), including negative values."""
    return abs(value) // abs(divisor) * (-1 if (value < 0) != (divisor < 0) else 1)


def prospective_weapon_proficiency(weapon_exp: int) -> int:
    """The proficiency a melee weapon is rated at (owner decision 2026-10-31, D50).

    Owner 「不慣れな武器を見込みで評価」: an Unskilled weapon kind (below
    Beginner, player-skill.cpp WEAPON_EXP_BEGINNER) gains 80 exp per qualifying
    hit while wielded (gain_melee_weapon_exp), so it is rated as if it already
    had Beginner proficiency.  Otherwise the worn kind's growing proficiency
    (calc_to_hit: (exp - 4000) / 200) locked every unused kind out at the then reference
    AC 100 (the loadout search reads the encounters' armour since 2026-12-11).
    """
    return max(weapon_exp, BEGINNER_WEAPON_EXP)


def proficiency_to_hit(weapon_exp: int) -> int:
    """calc_to_hit's weapon-experience term (player-status.cpp: (exp - 4000) / 200, C division):
    the melee evaluation's only reading of the proficiency."""
    return trunc_div(weapon_exp - BEGINNER_WEAPON_EXP, 200)


def modify_stat_value(value: int, amount: int) -> int:
    """Port of player-status.cpp modify_stat_value()."""
    for _ in range(abs(amount)):
        if amount > 0:
            value = value + 1 if value < 18 else value + 10
        elif value >= 28:
            value -= 10
        elif value > 18:
            value = 18
        elif value > 3:
            value -= 1
    return value


def stat_index(value: int) -> int:
    if value <= 18:
        return max(0, value - 3)
    if value <= 237:
        return 15 + (value - 18) // 10
    return 37


def hit_chance(reliability: int, ac: int = AC_REFERENCE, *, lazy: bool = False) -> float:
    """Port of hit_chance(); returns a probability rather than an integer percent."""
    if reliability <= 0:
        return 0.05
    chance_left = 90
    if lazy:
        chance_left = (chance_left * 19 + 9) // 20
    chance = 5 + (100 - (ac * 75) // reliability) * chance_left // 100
    return max(5, chance) / 100.0


def mixed_hit_chance(reliability: int, armour: ArmourMix, *, lazy: bool = False) -> float:
    """``hit_chance`` averaged over ``armour`` ((AC, weight share) pairs, armour_mix)."""
    return sum(weight * hit_chance(reliability, ac, lazy=lazy) for ac, weight in armour)


def displayed_melee_hit_chance(melee_skill: int, total_to_h: int, ac: int = AC_REFERENCE) -> float:
    """Use the visible total once, retaining the visible skill's rounding remainder.

    calc_displayed_melee_bonus includes skill_thn / 3 (C truncation) and
    the known weapon bonus. Neither component may be added a second time.
    melee_skill is already derived from the numeric visible fighting rating.
    """
    quotient = abs(melee_skill) // 3 * (-1 if melee_skill < 0 else 1)
    return hit_chance(total_to_h * 3 + melee_skill - quotient * 3, ac)


def melee_hit_chance(
    melee_skill: int,
    hand_to_h: int,
    weapon_to_h: int,
    ac: int = AC_REFERENCE,
    *,
    lazy: bool = False,
) -> float:
    """Return the source-compatible chance for one displayed melee hand."""
    reliability = melee_skill + (hand_to_h + weapon_to_h) * 3
    return hit_chance(reliability, ac, lazy=lazy)


def _critical_damage(k: int, damage: int) -> int:
    if k < 400:
        return 2 * damage + 5
    if k < 700:
        return 2 * damage + 10
    if k < 900:
        return 3 * damage + 15
    if k < 1300:
        return 3 * damage + 20
    return trunc_div(7 * damage, 2) + 25


def expected_critical_damage(
    *, weight: int, weapon_to_h: int, hand_to_h: int, melee_skill: int,
    base_damage: int, impact: bool = False,
) -> float:
    """Expected normal critical damage using the source's exact trigger odds."""
    power = 2500 if impact else 5000
    critical_power = weight + hand_to_h * 3 + weapon_to_h * 5 + melee_skill
    probability = max(0.0, min(1.0, critical_power / power))
    return base_damage * (1.0 - probability) + _critical_mean(
        weight, base_damage, impact) * probability


@lru_cache(maxsize=None)
def _critical_mean(weight: int, base_damage: int, impact: bool) -> float:
    """A critical's mean damage over its 650 power rolls (two with ``impact``).  Kept: the
    loadout search asks one weapon's dice again for every to-hit its sets give (n1-d life-035
    2027-01-02, a tenth of a search)."""
    if not impact:
        return sum(_critical_damage(weight + roll, base_damage) for roll in range(1, 651)) / 650
    total = 0.0
    for roll in range(2, 1301):
        count = roll - 1 if roll <= 651 else 1301 - roll
        total += _critical_damage(weight + roll, base_damage) * count
    return total / (650 * 650)


def _dice_distribution(number: int, sides: int) -> dict[int, int]:
    distribution = {0: 1}
    for _ in range(number):
        next_distribution: dict[int, int] = {}
        for subtotal, count in distribution.items():
            for roll in range(1, sides + 1):
                next_distribution[subtotal + roll] = (
                    next_distribution.get(subtotal + roll, 0) + count
                )
        distribution = next_distribution
    return distribution


@lru_cache(maxsize=None)
def expected_weapon_dice_damage(
    *, number: int, sides: int, weight: int, weapon_to_h: int,
    hand_to_h: int, melee_skill: int, impact: bool = False,
    slay_multiplier: int = 10,
) -> float:
    """Average critical-adjusted damage over every result of the weapon dice."""
    distribution = _dice_distribution(number, sides)
    outcomes = sides**number
    return sum(
        expected_critical_damage(
            weight=weight,
            weapon_to_h=weapon_to_h,
            hand_to_h=hand_to_h,
            melee_skill=melee_skill,
            base_damage=damage * slay_multiplier // 10,
            impact=impact,
        )
        * count
        for damage, count in distribution.items()
    ) / outcomes


def _pval_total(loadout: Loadout, flag: int) -> int:
    return loadout.pval_total(flag)


def _distributed_bonus(loadout: Loadout, hand_slot: str, attribute: str) -> int:
    """Port Warrior to-hit/to-damage equipment distribution between hands."""
    dual = loadout.hand_mode == "dual_wield"
    result = 0
    for slot, owned in loadout.slots:
        if slot in {SLOT_MAIN_HAND, SLOT_SUB_HAND, SLOT_BOW}:
            continue
        value = int(getattr(owned.item, attribute))
        if loadout.hand_mode == "two_handed":
            if hand_slot == SLOT_MAIN_HAND:
                result += value
            continue
        if not dual:
            if hand_slot == SLOT_MAIN_HAND and slot != SLOT_SUB_RING:
                result += value
            elif hand_slot == SLOT_SUB_HAND and slot != SLOT_MAIN_RING:
                result += value
            continue
        if hand_slot == SLOT_MAIN_HAND:
            if slot == SLOT_MAIN_RING:
                result += value
            elif slot != SLOT_SUB_RING:
                result += (value + 1) // 2 if value > 0 else value
        elif slot == SLOT_SUB_RING:
            result += value
        elif slot != SLOT_MAIN_RING:
            result += value // 2 if value > 0 else value
    return result


def _warrior_blows(
    weapon: OwnedEquipment, *, str_idx: int, dex_idx: int, level: int,
    two_hand_bonus: bool, extra_blows: int, class_id: int = 0,
) -> int:
    if ADJ_STR_HOLD[str_idx] < weapon.item.weight // 10:
        return 1
    from hengbot.equipment_class_profile import EQUIPMENT_CLASS_PROFILES, class_extra_blows

    profile = EQUIPMENT_CLASS_PROFILES[class_id]
    strength_index = (ADJ_STR_BLOW[str_idx] * profile.strength_multiplier
                      // max(profile.minimum_weapon_weight, weapon.item.weight))
    if two_hand_bonus:
        strength_index += level // 23 + 1 if profile.warrior_bonuses else 1
    strength_index = min(11, strength_index)
    dexterity_index = min(11, ADJ_DEX_BLOW[dex_idx])
    blows = min(profile.max_blows, BLOWS_TABLE[strength_index][dexterity_index])
    return max(1, blows + extra_blows + class_extra_blows(
        class_id, level=level, weapon_weight=weapon.item.weight, dex_idx=dex_idx))


def _extra_blows(loadout: Loadout, hand_slot: str) -> int:
    total = 0
    two_handed = loadout.hand_mode == "two_handed"
    for slot, owned in loadout.slots:
        if TR_BLOWS not in owned.flags:
            continue
        if two_handed:
            total += owned.item.pval
        elif slot in {SLOT_MAIN_HAND, SLOT_MAIN_RING}:
            if hand_slot == SLOT_MAIN_HAND:
                total += owned.item.pval
        elif slot in {SLOT_SUB_HAND, SLOT_SUB_RING}:
            if hand_slot == SLOT_SUB_HAND:
                total += owned.item.pval
        else:
            total += owned.item.pval
    return total


def _dual_wield_penalty(
    inputs: WarriorCombatInputs,
    weapon: OwnedEquipment,
    sub: OwnedEquipment,
) -> int:
    penalty = (100 - inputs.two_weapon_skill // 160) - trunc_div(130 - weapon.item.weight, 8)
    if TR_SUPPORTIVE in sub.flags:
        penalty = max(0, penalty - 10)
    if weapon.item.tval == 22:  # ItemKindType::POLEARM
        penalty += 10
    return penalty


def warrior_melee_signature(loadout: Loadout) -> tuple[object, ...]:
    """Return every loadout-dependent input consumed by melee evaluation.

    The item id is the player-visible catalog identity, which deliberately
    omits the weapon proficiency (it grows while the same weapon is used).
    The proficiency is a melee input (to-hit, player-status.cpp calc_to_hit),
    so it is part of the key: otherwise a cached result computed before the
    weapon gained experience survives under the same id while the same weapon
    seen under another origin (Home) is evaluated fresh (D40).
    """
    main = loadout.item_at(SLOT_MAIN_HAND)
    sub = loadout.item_at(SLOT_SUB_HAND)
    return (
        loadout.hand_mode,
        main.id if main is not None else None,
        sub.id if sub is not None else None,
        _pval_total(loadout, TR_STR),
        _pval_total(loadout, TR_DEX),
        _distributed_bonus(loadout, SLOT_MAIN_HAND, "to_h"),
        _distributed_bonus(loadout, SLOT_MAIN_HAND, "to_d"),
        _distributed_bonus(loadout, SLOT_SUB_HAND, "to_h"),
        _distributed_bonus(loadout, SLOT_SUB_HAND, "to_d"),
        _extra_blows(loadout, SLOT_MAIN_HAND),
        _extra_blows(loadout, SLOT_SUB_HAND),
        prospective_weapon_proficiency(main.item.weapon_proficiency) if main is not None else None,
        prospective_weapon_proficiency(sub.item.weapon_proficiency) if sub is not None else None,
    )


def evaluate_warrior_melee(
    loadout: Loadout,
    inputs: WarriorCombatInputs,
    encounters: tuple[EncounterTarget, ...] = (),
    *,
    multiplier_weights_by_item: Mapping[
        str, tuple[tuple[int, float], ...]
    ] | None = None,
    average_target_hp: float | None = None,
    target_ac: int = AC_REFERENCE,
    neutral_target_brands: bool = False,
    current_proficiency: bool = False,
    armour: ArmourMix | None = None,
) -> WarriorMeleeResult:
    """Evaluate source-compatible melee damage.

    The hit chance is read at the armour of ``encounters`` (armour_mix, weighted as the slay
    multipliers; ``armour`` passes it precomputed), so the two-weapon penalty and a weak
    hand's to-hit count at the monsters the loadout is valued against (supervisor 2026-12-11,
    replacing the owner's 2026-10-31 / 11-01 「AC100 で比べる」).  Without encounters it is
    read at ``target_ac`` (a caller asking about one target).
    Weapons are rated at ``prospective_weapon_proficiency`` (D50); pass
    ``current_proficiency`` to score what the worn weapon does right now.
    """
    if armour is None:
        armour = armour_mix(encounters) if encounters else ()
    if not armour:
        armour = ((target_ac, 1.0),)
    strength = modify_stat_value(inputs.natural_str, inputs.intrinsic_str + _pval_total(loadout, TR_STR))
    dexterity = modify_stat_value(inputs.natural_dex, inputs.intrinsic_dex + _pval_total(loadout, TR_DEX))
    str_idx = stat_index(strength)
    dex_idx = stat_index(dexterity)
    main = loadout.item_at(SLOT_MAIN_HAND)
    sub = loadout.item_at(SLOT_SUB_HAND)
    hands: list[HandMeleeResult] = []
    for hand_slot, weapon in ((SLOT_MAIN_HAND, main), (SLOT_SUB_HAND, sub)):
        if weapon is None or weapon.item.tval not in {20, 21, 22, 23}:
            continue
        two_handed = loadout.hand_mode == "two_handed"
        two_hand_bonus = (
            two_handed
            and ADJ_STR_HOLD[str_idx] * 2 >= weapon.item.weight // 5
        )
        extra_blows = _extra_blows(loadout, hand_slot)
        blows = _warrior_blows(
            weapon, str_idx=str_idx, dex_idx=dex_idx, level=inputs.level,
            two_hand_bonus=two_hand_bonus, extra_blows=extra_blows, class_id=inputs.class_id,
        )
        to_hit = ADJ_DEX_TO_H[dex_idx] + ADJ_STR_TO_H[str_idx]
        to_damage = ADJ_STR_TO_D[str_idx]
        if hand_slot == SLOT_MAIN_HAND and two_hand_bonus:
            two_hand_bonus = ADJ_STR_TO_H[str_idx] + ADJ_DEX_TO_H[dex_idx]
            to_hit += max(two_hand_bonus, 1)
            to_damage += max(trunc_div(ADJ_STR_TO_D[str_idx], 2), 1)
        proficiency = weapon.item.weapon_proficiency
        if not current_proficiency:
            proficiency = prospective_weapon_proficiency(proficiency)
        to_hit += proficiency_to_hit(proficiency)
        if ADJ_STR_HOLD[str_idx] < weapon.item.weight // 10:
            to_hit += 2 * (ADJ_STR_HOLD[str_idx] - weapon.item.weight // 10)
        to_hit += _distributed_bonus(loadout, hand_slot, "to_h")
        to_damage += _distributed_bonus(loadout, hand_slot, "to_d")
        if loadout.hand_mode == "dual_wield" and sub is not None:
            to_hit -= _dual_wield_penalty(inputs, weapon, sub)
        reliability = (
            inputs.melee_skill
            + (to_hit + weapon.item.to_h) * 3
            + inputs.valour_hit_bonus
        )
        # melee_hit_chance's reliability: the valour bonus is part of the skill.
        chance = mixed_hit_chance(reliability, armour, lazy=inputs.lazy_personality)
        damage_arguments = {
            "number": weapon.item.damage_dice_num,
            "sides": weapon.item.damage_dice_sides,
            "weight": weapon.item.weight,
            "weapon_to_h": weapon.item.to_h,
            "hand_to_h": to_hit,
            "melee_skill": inputs.melee_skill,
            "impact": TR_IMPACT in weapon.flags,
        }
        if encounters:
            precomputed = (
                multiplier_weights_by_item.get(weapon.id)
                if multiplier_weights_by_item is not None
                else None
            )
            if precomputed is None:
                multiplier_weights: dict[int, float] = {}
                for encounter in encounters:
                    multiplier = melee_multiplier(weapon.flags, encounter.knowledge)
                    multiplier_weights[multiplier] = (
                        multiplier_weights.get(multiplier, 0.0) + encounter.weight
                    )
                weighted_multipliers = tuple(multiplier_weights.items())
            else:
                weighted_multipliers = precomputed
            damage = sum(
                weight
                * expected_weapon_dice_damage(
                    **damage_arguments,
                    slay_multiplier=multiplier,
                )
                for multiplier, weight in weighted_multipliers
            )
        else:
            neutral_multiplier = (
                25
                if neutral_target_brands
                and any(flag in weapon.flags for flag, _, _ in BRANDS)
                else 10
            )
            damage = expected_weapon_dice_damage(
                **damage_arguments, slay_multiplier=neutral_multiplier
            )
        damage += weapon.item.to_d + to_damage
        hands.append(
            HandMeleeResult(
                blows,
                to_hit,
                to_damage,
                reliability,
                chance,
                max(0.0, damage),
            )
        )
    average_hp = (
        average_target_hp
        if average_target_hp is not None
        else sum(
            encounter.weight * encounter.knowledge.average_hp
            for encounter in encounters
        )
    )
    return WarriorMeleeResult(
        strength,
        dexterity,
        str_idx,
        dex_idx,
        tuple(hands),
        average_hp,
    )
