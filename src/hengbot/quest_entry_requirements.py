"""Reviewed quest-specific relaxations of the shared preparation gate.

Profiles without an entry_requirements contract retain the ordinary checks.
These predicates affect readiness only; in-quest light and retreat stay shared.
"""
from hengbot.class_roles import class_listed, class_row


def _entry_requirements(profile) -> dict:
    # A profile without quest_id/required_force (a stand-in approved strategy) has no contract.
    if getattr(profile, "quest_id", None) not in {1, 34}:
        return {}
    return getattr(profile, "required_force", {}).get("entry_requirements", {})


def allows_overweight(profile) -> bool:
    return _entry_requirements(profile).get("allow_overweight", False) is True


def carried_torch_entry_ready(snapshot, profile) -> bool:
    minimum = _entry_requirements(profile).get("carried_torch_min_fuel")
    return bool(minimum is not None and any(
        item.is_torch and item.known and item.count > 0 and item.fuel >= minimum
        and not item.is_cursed and not item.is_broken
        for item in snapshot.inventory
    ))


def allows_overweight_travel(policy, snapshot) -> bool:
    """Whether the fixed-quest work of this town goes on while the pack is overweight.

    The report of a completed (or failed) quest at its building and the reward's pickup that
    follows are a walk in this town: the weight decides nothing there.  n1-b life-424
    (2026-11-29 17:39, Q34 completed at CL15, 1450 against the limit 1350, no legal relief): the
    overweight gate kept the report from ever being asked, the town's end then found the reward's
    hold (town_quest_reward.holds_town) and stopped on ``town:blocked:quest-reward-first``."""
    from hengbot.policy_constants import (
        QUEST_STATUS_COMPLETED, QUEST_STATUS_FAILED, QUEST_STATUS_TAKEN, QUEST_STATUS_UNTAKEN,
    )
    quest = policy._fixed_quest_head(snapshot)
    if quest is None:
        return False
    if quest.status in {QUEST_STATUS_COMPLETED, QUEST_STATUS_FAILED}:
        return True
    return bool(quest.status in {QUEST_STATUS_UNTAKEN, QUEST_STATUS_TAKEN}
                and allows_overweight(policy.approved_quest_strategy(quest.id)))


def entry_damage_ratio(profile, class_id, default) -> float:
    """Apply a reviewed class budget to the existing threat calculation."""
    plan = profile.engagement_plan if profile is not None else {}
    return float(class_row(plan.get("max_damage_ratio_by_class"), class_id,
                           plan.get("max_damage_ratio", default)))


def force_reference_ac(force) -> int:
    """The armour class every readiness DPS of a reviewed profile is measured at.

    reference_ac is the real AC of the quest's bound target (①案 2026-07-18).
    A profile without one keeps the generic reference AC.
    """
    from hengbot.warrior_equipment_evaluator import AC_REFERENCE
    return int(force.get("reference_ac", AC_REFERENCE))


def entry_melee_check(profile, class_id, telemetry, candidates, controlled):
    """Use the force gate's reference AC for a reviewed mobile-only fight.

    Controlled stationary targets are killed by the profile's throwing route;
    their HP is not a melee kill-time requirement for this class.
    """
    plan = profile.engagement_plan if profile is not None else {}
    output, hp = telemetry["melee_output"], telemetry["toughest_hp"]
    if class_listed(plan.get("force_melee_against_mobile_by_class"), class_id):
        hp = max((monster.max_hp for _, race, monster in candidates
                  if race not in controlled), default=0)
        output = telemetry["strategy_force"]["dps"]["measured"]
    return output, hp
