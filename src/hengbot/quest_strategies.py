"""Approval-driven fixed-quest strategy profile loading."""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from hengbot import (
    quest25_plan,
    quest_alignment_split,
    quest_entry_supply,
    quest_force_rows,
    quest_lure_approach,
    quest_one_turn_kill,
    quest_summon_answer,
    quest_summoner_light,
)
from hengbot.class_roles import class_row
from hengbot.model import SV_POTION_CURE_CRITICAL, SV_POTION_HEALING, TVAL_POTION
from hengbot.monrace_knowledge import _strip_jsonc


def acceptance_dps_floor(force: dict[str, Any], class_id: int) -> float:
    """Resolve a class-specific melee floor for an acceptance tier only."""
    return float(class_row(force.get("min_expected_dps_by_class"), class_id,
                           force.get("min_expected_dps", 0)) or 0)


def acceptance_hp_floor(force: dict[str, Any], class_id: int) -> int:
    """Resolve a class-specific maximum-HP floor for an acceptance tier only."""
    return int(class_row(force.get("min_hp_by_class"), class_id, force.get("min_hp", 0)) or 0)


def torch_throw_output(force: dict[str, Any], class_id: int) -> float:
    """A reviewed class's per-action thrown lit-torch output (QUEST_1 class 16), else 0."""
    return float(class_row(force.get("torch_throw_output_by_class"), class_id, 0) or 0)


def class_throwing_items(force: dict[str, Any], class_id: int) -> dict[str, Any]:
    """Resolve a reviewed class-specific throwing plan (QUEST_1 class 16)."""
    overrides = class_row(force.get("throwing_items_by_class"), class_id)
    return dict(overrides) if overrides is not None else dict(force.get("throwing_items", {}))


# The potion a strategy's ``heal_potions`` counts: required_force
# ``heal_potion_kind`` (default Potion of Healing).  QUEST_14 names Cure
# Critical Wounds (owner 2026-10-31 「致命傷の治癒でよい」).
HEAL_POTION_KIND_SVALS = {
    "healing": SV_POTION_HEALING,
    "cure_critical": SV_POTION_CURE_CRITICAL,
}


def heal_potion_sval(force: dict[str, Any]) -> int:
    """The potion sval that counts toward ``force``'s ``heal_potions``."""
    return HEAL_POTION_KIND_SVALS[force.get("heal_potion_kind", "healing")]


def heal_potion_svals(force: dict[str, Any]) -> frozenset[int]:
    """The potion svals that count toward ``force``'s ``heal_potions``.

    A force with a healing budget (quest_entry_supply ``BUDGET``, QUEST_25) counts its Healing
    kind and every stronger one (*Healing*, Life: policy_constants ``HEAL_POTION_SVALS``), the set
    the in-quest leave counts (quest_plan_base ``healing_potion_count``; 2026-11-29, n1-b life-423
    kept three *Healing* in the Home, counted by the leave and not by the entry).  Every other
    force counts its one kind."""
    sval = heal_potion_sval(force)
    if quest_entry_supply.BUDGET in force and sval == SV_POTION_HEALING:
        from hengbot.policy_constants import HEAL_POTION_SVALS  # import cycle at load
        return HEAL_POTION_SVALS
    return frozenset({sval})


def is_heal_potion_for(item: Any, force: dict[str, Any]) -> bool:
    """Whether ``item`` (pack or shelf) is of ``force``'s heal_potions kinds."""
    return item.tval == TVAL_POTION and item.sval in heal_potion_svals(force)


# The carries a strategy may lower when the full kit cannot be afforded:
# required_force name -> where the force keeps its required count.
LOWERABLE_CARRIES = ("lit_torch", "heal_potions", "speed_potions")


def carry_floor(force: dict[str, Any], class_id: int) -> dict[str, int]:
    """The reviewed lower carry counts (QUEST_1 ``carry_floor``), class rows first."""
    floor = dict(force.get("carry_floor", {}))
    floor.update(class_row(force.get("carry_floor_by_class"), class_id, {}))
    return {name: int(value) for name, value in floor.items() if name in LOWERABLE_CARRIES}


def lower_carries(force: dict[str, Any], lowered: dict[str, int]) -> dict[str, Any]:
    """``force`` with each lowerable carry at most its ``lowered`` count."""
    force = dict(force)
    if "lit_torch" in lowered:
        throwing = dict(force.get("throwing_items", {}))
        throwing["lit_torch"] = min(int(throwing.get("lit_torch", 0)), lowered["lit_torch"])
        force["throwing_items"] = throwing
    for name in ("heal_potions", "speed_potions"):
        if name in lowered:
            force[name] = min(int(force.get(name, 0)), lowered[name])
    return force


# ``required_force.resist_alternatives``: a required ability another one stands in for.
# Telepathy is a player ability; the ESP kinds are an identified worn item's flags only
# (bot-json-output.cpp ability_sources names no ESP kind): object-enchant/tr-types.h.
ESP_ALTERNATIVE_FLAGS = {"esp_undead": 105, "esp_evil": 112}


def has_ability_or_alternative(force: dict[str, Any], name: str, abilities, equipment) -> bool:
    """``name`` (a resolved ability name) is had, or one of its reviewed alternatives.

    QUEST_25 owner 2026-11-06 「どれか1つでよい」: See Invisible, telepathy, undead ESP or
    evil ESP each lets the plan see the invisible dreadmaster."""
    if name in abilities:
        return True
    for alternative in force.get("resist_alternatives", {}).get(name, ()):
        flag = ESP_ALTERNATIVE_FLAGS.get(alternative)
        if alternative in abilities or (flag is not None and any(
                flag in item.known_flags for item in equipment)):
            return True
    return False


def valid_force_alternatives(force: dict[str, Any]) -> bool:
    """The schema of ``force_alternatives`` (quest_force_rows reads the rows)."""
    rows = force.get("force_alternatives", [])
    names = ("min_hp", "min_expected_dps", "heal_potions", "speed_potions")
    return isinstance(rows, list) and all(
        isinstance(row, dict) and all(
            isinstance(row.get(name), (int, float)) and not isinstance(row.get(name), bool)
            and row[name] >= 0 for name in names)
        for row in rows
    )


def _entry_rows(force: dict[str, Any]) -> list[dict[str, Any]]:
    """The force and every row a character can enter on: its ``force_alternatives`` merged over it,
    and each of those with the over-match's lowered counts (quest_force_rows ``_over_matched``)."""
    rows = [force, *({**force, **row} for row in force.get(quest_force_rows.ALTERNATIVES, ())
                     if isinstance(row, dict))]
    rule = force.get(quest_force_rows.OVER_MATCH)
    if isinstance(rule, dict):
        rows += [{**row, **{name: min(int(row.get(name, 0)), int(rule[name]))
                            for name in quest_force_rows.OVER_MATCH_LOWERS if name in rule}}
                 for row in list(rows)]
    return rows


@dataclass(frozen=True)
class StrategyProfile:
    quest_id: int
    name: dict[str, str]
    approved: bool
    approved_note: str
    engagement_plan: dict[str, Any]
    priority_targets: tuple[int, ...]
    consumable_plan: dict[str, Any]
    abort_conditions: dict[str, Any]
    required_force: dict[str, Any]
    generated_by: str
    generated_at: str

    @property
    def execution_eligible(self) -> bool:
        return self.approved


def _profile(data: dict[str, Any]) -> StrategyProfile:
    required = ("quest_id", "name", "engagement_plan", "priority_targets",
                "consumable_plan", "abort_conditions", "required_force",
                "generated_by", "generated_at")
    missing = [key for key in required if key not in data]
    if missing:
        raise ValueError(f"missing fields: {', '.join(missing)}")
    name = data["name"]
    if not isinstance(name, dict) or not {"ja", "en"} <= name.keys():
        raise ValueError("name must contain ja and en")
    if "approved" in data and not isinstance(data["approved"], bool):
        raise ValueError("approved must be a boolean")
    force = data["required_force"]
    if not isinstance(force, dict):
        raise ValueError("required_force must be an object")
    launcher = force.get("launcher")
    if launcher is not None and (
        not isinstance(launcher, dict)
        or launcher.get("ammo") not in {"shot", "arrow", "bolt", "equipped"}
        or launcher.get("equipped", True) is not True
    ):
        raise ValueError(
            "launcher must require an equipped shot/arrow/bolt launcher "
            "or the currently equipped launcher"
        )
    if isinstance(launcher, dict):
        min_average_damage = launcher.get("min_average_damage", 0)
        if (
            not isinstance(min_average_damage, (int, float))
            or isinstance(min_average_damage, bool)
            or min_average_damage < 0
        ):
            raise ValueError(
                "launcher min_average_damage must be a non-negative number"
            )
    devices = force.get("launcher_devices")
    if devices is not None and not (
        isinstance(launcher, dict) and isinstance(devices, dict)
        and all(isinstance(devices.get(key), list) and devices[key]
                and all(isinstance(v, int) and not isinstance(v, bool) for v in devices[key])
                for key in ("device_classes", "reference_races"))
    ):
        raise ValueError("launcher_devices must give device_classes and reference_races "
                         "as integer lists beside a launcher (quest_ranged_force)")
    alternatives = force.get("resist_alternatives", {})
    if not isinstance(alternatives, dict) or not all(
            isinstance(names, list) and all(isinstance(name, str) for name in names)
            for names in alternatives.values()):
        raise ValueError("resist_alternatives must map an ability to a list of ability names")
    if not valid_force_alternatives(force):
        raise ValueError("force_alternatives rows must give min_hp, min_expected_dps, "
                         "heal_potions and speed_potions as non-negative numbers")
    if not quest_force_rows.valid_over_match(force):
        raise ValueError("over_match must give min_hp and min_expected_dps and the lowered counts "
                         "as non-negative numbers (quest_force_rows)")
    if not quest_entry_supply.valid_budget(force, _entry_rows(force)):
        raise ValueError("healing_budget must give floor and drinks as non-negative integers, and every "
                         "row (force_alternatives, over_match) must ask at least floor + drinks "
                         "heal_potions (quest_entry_supply)")
    if not quest_force_rows.valid_teleport_scrolls(force):
        raise ValueError("teleport_scrolls_without_absorbed must be a non-negative integer (quest_force_rows)")
    if quest_one_turn_kill.FIELD in force and not quest_one_turn_kill.valid(force[quest_one_turn_kill.FIELD]):
        raise ValueError("one_turn_kill must give race and hit_points as positive integers "
                         "and device_classes as an integer list (quest_one_turn_kill)")
    engaged = data["engagement_plan"].get("engage_never_move_races", []) if isinstance(
        data["engagement_plan"], dict) else []
    if not isinstance(engaged, list) or not all(
            isinstance(value, int) and not isinstance(value, bool) for value in engaged):
        raise ValueError("engage_never_move_races must be an integer list")
    plan = data["engagement_plan"] if isinstance(data["engagement_plan"], dict) else {}
    if quest_summoner_light.FIELD in plan and not quest_summoner_light.valid(
            plan[quest_summoner_light.FIELD], plan.get("light_areas")):
        raise ValueError("summoner_light must give race as a positive integer and area as the name "
                         "of a light_areas row (quest_summoner_light)")
    sweep = data["engagement_plan"].get("room_sweep") if isinstance(data["engagement_plan"], dict) else None
    if isinstance(sweep, dict) and "alignment_split" in sweep and not (
            quest_alignment_split.valid(sweep["alignment_split"]) and quest_alignment_split.valid_stops(sweep)):
        raise ValueError("room_sweep.alignment_split must give tracked_races as positive integers, "
                         "facing_casts_to_abort (if given) as a positive integer, good_summons_symbols as "
                         "one-character strings and each stop's after_races_dead among the tracked "
                         "races (quest_alignment_split)")
    if isinstance(sweep, dict) and quest_lure_approach.FIELD in sweep and not quest_lure_approach.valid(
            sweep[quest_lure_approach.FIELD]):
        raise ValueError("room_sweep.lure_approach must give lure_races and approach_races as non-empty "
                         "lists of positive integers (quest_lure_approach)")
    if isinstance(sweep, dict) and quest_summon_answer.FIELD in sweep and not quest_summon_answer.valid(
            sweep[quest_summon_answer.FIELD]):
        raise ValueError(f"room_sweep.summon_answer must be {quest_summon_answer.KILL_OR_DISENGAGE!r} "
                         "(quest_summon_answer)")
    carry_names = {
        "throwing_items": {
            "lit_torch", "shot", "arrow", "bolt", "launcher_ammo",
        },
        "required_scrolls": {"light", "teleport"},
        "required_potions": {"restore_exp", "restore_str"},
        "utility_tools": {"wall_breach"},
    }
    if force.get("heal_potion_kind", "healing") not in HEAL_POTION_KIND_SVALS:
        raise ValueError(
            "heal_potion_kind must be one of: "
            + ", ".join(sorted(HEAL_POTION_KIND_SVALS))
        )
    floors = [force.get("carry_floor", {}), *force.get("carry_floor_by_class", {}).values()]
    if not all(isinstance(floor, dict) and set(floor) <= set(LOWERABLE_CARRIES)
               and all(isinstance(v, int) and not isinstance(v, bool) and v >= 0
                       for v in floor.values()) for floor in floors):
        raise ValueError("carry_floor must map lowerable carries to non-negative integers")
    by_class = force.get("throwing_items_by_class", {})
    if not isinstance(by_class, dict) or not all(isinstance(v, dict) for v in by_class.values()):
        raise ValueError("throwing_items_by_class must map class ids to objects")
    groups = [(group, force.get(group, {}), allowed) for group, allowed in carry_names.items()]
    groups += [("throwing_items", values, carry_names["throwing_items"]) for values in by_class.values()]
    for group, values, allowed in groups:
        if not isinstance(values, dict):
            raise ValueError(f"{group} must be an object")
        if set(values) - allowed:
            raise ValueError(f"unknown {group}: {', '.join(sorted(set(values) - allowed))}")
        if any(
            not isinstance(value, int) or isinstance(value, bool) or value < 0
            for value in values.values()
        ):
            raise ValueError(f"{group} quantities must be non-negative integers")
    quest25_plan.check_profile(data)
    return StrategyProfile(
        quest_id=int(data["quest_id"]), name={"ja": str(name["ja"]), "en": str(name["en"])},
        approved=bool(data.get("approved", False)), approved_note=str(data.get("approved_note", "")),
        engagement_plan=dict(data["engagement_plan"]),
        priority_targets=tuple(int(value) for value in data["priority_targets"]),
        consumable_plan=dict(data["consumable_plan"]), abort_conditions=dict(data["abort_conditions"]),
        required_force=dict(force), generated_by=str(data["generated_by"]),
        generated_at=str(data["generated_at"]),
    )


def load_quest_strategies(directory: Path) -> dict[int, StrategyProfile]:
    """Load all profiles; malformed files warn and do not disable good ones."""
    if not directory.is_dir():
        return {}
    result: dict[int, StrategyProfile] = {}
    for path in sorted(directory.glob("QUEST_*.jsonc")):
        try:
            data = json.loads(_strip_jsonc(path.read_text(encoding="utf-8")))
            profile = _profile(data)
        except (OSError, TypeError, ValueError, json.JSONDecodeError) as exc:
            print(f"could not load quest strategy ({path}): {exc}", file=sys.stderr)
            continue
        result[profile.quest_id] = profile
    return result


def find_quest_strategies(state_file: Path, override: Path | None = None) -> Path | None:
    if override is not None:
        return override
    configured = os.environ.get("HENGBAND_QUEST_STRATEGIES")
    if configured:
        return Path(configured)
    for root in [Path.cwd(), *state_file.resolve().parents]:
        candidate = root / "strategy" / "quests"
        if candidate.is_dir():
            return candidate
    return None
