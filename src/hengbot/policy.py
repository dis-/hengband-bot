from __future__ import annotations
from hengbot.home_full_relief import relief_of
from hengbot import ability_sources, action_count, class_roles, game_messages, home_take_admission, item_need
from hengbot import best_case_gear, equipment_target, food_supply, home_route_projection, quest_entry_supply, quest_value
from hengbot import angband_finale, haste_sustain, healing_reserve, me_deep_launcher, upkeep_substitute
from hengbot import anti_magic_watch, casting_stat_drain, magic_absorption, melee_finale_battle, strategy_profile, surplus_artifact_sale
from hengbot import approach_answer, fundraising_route, restock_wait, return_start
from hengbot import me_power_success, ongoing_damage, safety_watch
from hengbot import angband_cap, angband_hold, equipment_rules, item_identity
from hengbot import holder_walk, home_full_dive, suppression_take
from hengbot.item_identity import MemorySignatureList, MemorySignatures, same_memory
from hengbot.item_reservation import reserved_item_command, reservation_verdict
from hengbot.item_reservation import purchase_funded, reservation_decision, item_available
from hengbot.item_reservation import (
    claim_candidate_memo, decision_memo, decision_caches_enabled,
)
from hengbot.town_work import town_work_decision
from hengbot.town_pack_budget import explicit_pickup_cells_now, floor_step_fits, identify_staff_take_room, permits
from hengbot import stage_closure, store_settlement, t1_spell_range, town_blocked_carry, town_visit_plan, unseen_area_seal, unrevealed_frontier
from hengbot import cross_rules, deep_admission, deep_climb, deep_fall_guard, dive_floor, escape_count, fallback_depth_floor, fled_floor_stairs, material_threat, walk_vetoes
from hengbot import ladder_above_emergency, ladder_combat, ladder_descent, ladder_emergency, ladder_floor_avoidance, ladder_global_map, ladder_idle, ladder_light, ladder_objectives, ladder_opening, ladder_plan_above_survival, ladder_plan_approved_quest, ladder_pre_combat, ladder_rest, ladder_safe_now, ladder_summoner_shots, warning_cell_record
from hengbot.dungeon_ladder import PASS
from hengbot import anaguma, combat_answer, damaging_ground, deep_teleport, heroism_potion, engagement_avoid_seal, lamp_fuel, left_cells, line_of_fire, mining_loadout, mining_oil_sale, oneshot_breath, paralyzer_contact, pingpong_guard, random_quest_hold, retreat_enclosure, retreat_veto_life, return_yield, sent_away_t1, sleeper_reach_memory, slot_lending, town_pack_headroom, walkout_dig, wall_digger_sound
from hengbot.stair_destination import down_destination, surface_dungeon
from hengbot.summoner_wait import hold_key, summoner_wait_decision, unfit_hold_point
from hengbot import recall_stairs, refused_step, resist_alternatives, summoner_wait
from hengbot import map_memory_record
from hengbot import area_mapping, arena, deep_detection_rod, door_detect_cover, guardian_landing, armor_smith, ability_gear, bm_destruction_fund, consumable_policy, destruction_use, disenchant_avoid, dungeon_shop, status_cure, equipment_pack_loss, goal_route, once_quest_recall, proven_stops, quest25_battle, quest25_battle_record, quest_plan_record, quest_sweep_record, quest_find_exit, quest_force_rows, quest_no_teleport, finale_prep, quest_optional_carry, quest_one_turn_kill, quest_ranged_force, quest_room_sweep, quest_summoner_light, quest_target_search, recall_stockout_travel, resist_potion, sealed_loot, sealed_pocket, haste_read, hunt_target, immobile_ranged_kill, immobile_threat_memory, junk_destroy_now, magic_eater, meal, mapped_area, me_capability, me_powerful_activation, me_powers, me_ranged_first, me_staff_sequence, melee_effect, spare_gear, speed_dose, torch_release, summon_response, survival_preemption, teleport_follower, threat_tier_memory, threat_tiers, worsens_kill, town_last_stand, town_travel, trap_warning, tunnel_feasibility, unseen_strike, wilderness_exit, zul_trip, wand_tower_recharge
from hengbot import amberite_curse, curse_cure, equipment_visit_journal, home_cap, home_cash_sale, home_claim_settlement, floor_identify, me_capped_pickup, me_inn_refill

from collections import Counter, deque
import random
from dataclasses import dataclass, field, replace
from functools import partial
from heapq import heappop, heappush
from itertools import count
from math import ceil
import json
import re
import sys
from enum import Enum
from typing import Callable, Iterable, Literal, Mapping
from pathlib import Path
from weakref import WeakKeyDictionary


_map_offer_cache: WeakKeyDictionary = WeakKeyDictionary()
# Maintainability review 2026-11-23 (a)-6: _walkable_neighbors asked floor_step_fits and
# _on_town_border of the same cell ~1,600 times a decision; both read only the board asked and
# the explicit pickup cells.  policy -> (decision board, {id(board): (board, {explicit pickup
# cells: {Position: refused}})}): a fresh table at every _begin_map_predicate_cache, read only
# while that decision board is the policy's (so nothing carries to another decision) and for
# the very board asked (it is held, so its identity is not reused).  Off under
# decision_caches_disabled.  Not policy state.
_walk_step_memo: WeakKeyDictionary = WeakKeyDictionary()


def _fixed_quest_offers_from_grids(grids):
    return frozenset(
        grid.building_special
        for grid in grids.values()
        if grid.building_special
    )


from hengbot.latch_onset_capture import (
    CAPTURE_DECISIONS_AFTER_ONSET,
    assignment_provenance,
    checkpoint as latch_capture_checkpoint,
    decision_record as latch_capture_decision_record,
    write_window as write_latch_capture_window,
)

from hengbot.town_maps import TownMap
from hengbot.baseitem_knowledge import item_base_cost
from hengbot.ammo_carry import ammo_carry_plan
from hengbot.wilderness_map import WildernessMap
from hengbot.dungeon_knowledge import WILDERNESS_DUNGEON_ID, DungeonInfo
from hengbot.equipment_optimizer import (
    AMMUNITION_TVALS,
    FIXED_SLOTS,
    SLOT_BODY,
    SLOT_MAIN_HAND,
    SLOT_MAIN_RING,
    SLOT_SUB_HAND,
    SLOT_SUB_RING,
    TR_TELEPORT,
    Loadout,
    OwnedEquipment,
    OwnedEquipmentCatalog,
    average_feeling_trusted,
    current_loadout,
    divable_depth,
    equipment_identity,
    equipment_move_identity,
    operational_equipment_candidate,
    optimizer_item_projection,
    random_teleport_is_suppressed,
    slot_for,
)
from hengbot.equipment_route_handoff import release_suspended_home_route
from hengbot.equipment_transaction_session import (
    EquipmentTransactionObservation,
    EquipmentTransactionSession,
    observe_equipment_transactions,
    planned_item,
)
from hengbot.equipment_transaction_planner import (
    PHASE_EQUIP,
    PHASE_HOME_PREPARE,
    EquipmentTransaction,
    EquipmentTransactionPlan,
    _EQUIP_ORDER as EQUIP_ORDER,
    plan_equipment_transactions,
)
from hengbot.monrace_knowledge import NON_HP_DAMAGE_BLOW_EFFECTS, MonraceKnowledge
from hengbot.navigation import NavigationLedger
from hengbot.exploration_ledger import ExplorationLedger
from hengbot.loop_detection import LOOP_MAX_DISTINCT
from hengbot.home_disposal import HomeDisposalCandidate, HomeDisposalState
from hengbot.home_errand import (
    HomeErrandExecutor,
    HomeErrandRequest,
    HomeErrandState,
)
from hengbot.home_visit import (
    HomeVisitExecutor,
    HomeVisitKind,
    HomeVisitRequest as PhysicalHomeVisitRequest,
    HomeVisitState,
)
from hengbot.equipment_mutation import (
    EquipmentMutationExecutor,
    EquipmentMutationResult,
    EquipmentMutationState,
)
from hengbot.town_arbiter import (
    CLAIM_OWNER_ATTRIBUTE,
    ClaimOwner,
    claims,
)
from hengbot.policy_types import (
    in_flight_clause,
    EXPECTATION_POP_SATISFIED,
    OWNER_EXPECTATION_MAX_TURNS,
    DecisionCandidate,
    DecisionContext,
    TownTravelProgress,
    StoreVisitPhase,
    StoreVisit,
    EmissionState,
    OwnerProgressCore,
    OwnerExpectation,
    OwnerExpectationRegistry,
    TownNeed,
    NeedSpec,
    TownVisitLedger,
    CrossTownShoppingExpedition,
    MorivantFullIdentifyExpedition,
    EscapeState,
    ChokeEngagementPlan,
    CrossDecisionLatch,
    SupplyStatus,
    TownErrandPlan,
    ProcurementHomeGate,
)
from hengbot.policy_constants import (
    PROJECTILE_REASON_PREFIXES,
    ADJ_STR_WEIGHT_LIMIT,
    AMMO_CARRY_TARGET,
    DESCEND_MIN_HP_RATIO,
    EMERGENCY_RETURN_HP_RATIO,
    REST_TARGET_HP_RATIO,
    HOME_VISIT_LIMIT,
    CALIBRATION_HOME_VISIT_LIMIT,
    DEEP_FLOOR_DEPTH,
    DESTRUCTION_GATE_LABEL,
    FUNDRAISING_START_GOLD,
    SPEED_GATE_DEPTH,
    SPEED_GATE_LABEL,
    SPEED_GATE_LABELS,
    MAX_HP_GATE_LABEL,
    SPEED_GATE_MINIMUM,
    WEAPON_BLOCK_LIMIT,
    required_depth_gates,
    COMBAT_OUTCOME_WINDOW,
    COMBAT_REASON_PREFIXES,
    EMERGENCY_RETURN_COUNT,
    ENGAGEMENT_AVOID_DAMAGE_RATIO,
    FIRE_KEY,
    FIXED_QUEST_HEAL_HP_RATIO,
    FLEE_HP_RATIO,
    HEAL_HP_RATIO,
    LOW_HP_WALK_MARGIN,
    LOW_HP_WALK_RATIO,
    HEAL_POTION_SVALS,
    HUNT_HP_RATIO,
    HUNT_MAX_HOSTILES,
    HUNT_RANGE,
    QUAFF_KEY,
    RANGED_SLEEPER_MAX_DISTANCE,
    RANGED_TARGET_FAILURE_LIMIT,
    OPPOSITION_ABILITY,
    RESIST_FLAG_BY_ABILITY,
    SUMMONER_EXPOSED_NEIGHBORS,
    SUMMONER_RANGED_KILL_SHOTS,
    SWARM_COUNT,
    SWARM_LOOKAHEAD,
    THREAT_PREDICTION_MEMO_LIMIT,
    THROW_KEY,
    TORCH_THROW_MAX_DEPTH,
    TOWN_IDS_WITH_HOME,
    UNIQUE_COMBAT_HP_RESERVE_RATIO,
    ZUL_TOWN_ID,
    BARREN_FLOOR_SKIP_THRESHOLD,
    BREEDER_CONTAINMENT_WINDOW,
    DETECTED_THREAT_HOLD_MAX_GAME_TURNS,
    FRUITLESS_DISENGAGE_LIMIT,
    UNPROFITABLE_UNIQUE_FRUITLESS_REASON,
    CURE_CRITICAL_REQUIRED_DEPTH,
    FOOD_STOCK_TARGET,
    IDENTIFY_CHARGE_FLOOR,
    LANTERN_REFILL_FUEL,
    MANA_FOOD_DEVICE_TARGET,
    OIL_TARGET,
    QUEST_STATUS_UNTAKEN,
    STAFF_IDENTIFY_MAX_COUNT,
    STAFF_IDENTIFY_MIN_CHARGES,
    STAFF_IDENTIFY_MIN_DEPTH,
    SUMMONER_CHOKE_NEIGHBORS,
    SUPPLY_STORES,
    TELEPORT_REQUIRED_DEPTH,
    TELEPORT_RETURN_THRESHOLD,
    TORCH_REFILL_FUEL,
    BUY_KEY,
    BUY_CONFIRM_SUFFIX,
    CARDINAL_OFFSETS,
    CHARACTER_DUMP_MACRO,
    HOME_CHARACTER_DUMP_MACRO,
    HOME_KNOWLEDGE_MACRO,
    SKILL_KNOWLEDGE_MACRO,
    CHEST_COLLECT_BUDGET,
    CHEST_DISARM_BUDGET,
    CHEST_DISARM_KEY,
    CHEST_DROP_KEY,
    CHEST_OPEN_BUDGET,
    CHEST_OPEN_KEY,
    CHEST_SEARCH_BUDGET,
    CHEST_SEARCH_KEY,
    DIRECTION_KEYS,
    DOWN_STAIRS_KEY,
    DOWN_STAIRS_LAST_RESORT_REASON,
    DESTROY_COMMAND,
    EMERGENCY_ESCAPE_REASONS,
    EMERGENCY_POTION_CARRY_TARGET,
    EMPTY_DIVE_LIMIT,
    EQUIPMENT_TRANSACTION_CONFIRMATION_LIMIT,
    EQUIPMENT_TRANSACTION_FINAL_STOP_REASONS,
    ENTER_DUNGEON_MACRO,
    EAT_KEY,
    ExplorationPathOutcome,
    FOOD_MIN_SVAL,
    FOOD_TYPE_RATION,
    FOOD_TYPE_MANA,
    HEAVY_CURSE_TAG,
    HOME_PLAN_OWNED_PROCESSING_REASONS,
    INN_BUILDING_TYPE,
    INSCRIBE_KEY,
    FULL_IDENTIFY_DISMISS_SUFFIX,
    FUNDRAISING_GOLD_TARGET,
    FUNDRAISING_DETECTION_BASE_PRICE,
    FUNDRAISING_DIGGER_BASE_PRICE,
    FUNDRAISING_KIT_MARGIN,
    FUNDRAISING_KIT_RESERVE,
    IDENTIFY_FAIL_LIMIT,
    IDENTIFY_PURCHASE_MAX,
    DETECTION_SCROLL_BUFFER,
    IDENTIFY_PRESSURE_FREE_SLOTS,
    LEAVE_STORE_KEY,
    LANTERN_MIN_GOLD,
    LOOT_DEFER_BLOCKERS,
    LOOT_THREAT_DAMAGE_RATIO,
    DIGGER_WIELD_LIMIT,
    MINING_COMBAT_CONTACT_LIMIT,
    MINING_DETECTION_RADIUS,
    MINING_NAVIGATION_REVISIT_LIMIT,
    MINING_OSCILLATION_RETARGET_LIMIT,
    MINING_ROUTE_REVISIT_LIMIT,
    MINING_STALL_LIMIT,
    MINING_SWEEP_HARD_LIMIT,
    MINING_SWEEP_NO_PROGRESS_LIMIT,
    MINING_THREAT_FREE_LIMIT,
    MINING_RUNS_PER_SET,
    MIN_TERMINAL_FREE_PACK_SLOTS,
    MONSTER_SPELL_MAX_RANGE,
    MOVE_REASONS,
    NEIGHBOR_OFFSETS,
    NO_DEPTH_PROGRESS_DIVE_LIMIT,
    OVEREXTEND_EMERGENCY_MIN,
    OVEREXTEND_LOOT_MAX,
    PACK_CAPACITY,
    PICKUP_REASONS,
    HOME_BATCH_RESERVED_SLOTS,
    PLAYER_CLASS_BERSERKER,
    PROBE_LIMIT,
    RANGED_MAX_DISTANCE,
    READ_KEY,
    RECALL_ISSUE_CONFIRM_TURNS,
    RECALL_MIN_DEPTH,
    REFILL_KEY,
    SEARCH_KEY,
    SEARCH_LIMIT,
    SELL_KEY,
    SELL_ATTEMPT_LIMIT,
    STAFF_IDENTIFY_MIN_SUCCESS,
    STORE_RESTOCK_WAIT_TURNS,
    STORE_RESTOCK_REASON_NAMES,
    STORE_RESTOCK_REST_GAME_TURNS,
    STORE_ACCEPTED_TVALS,
    STORE_RETRY_TURNS,
    STORE_STUCK_LIMIT,
    STUCK_FAMILY_REASONS,
    STUCK_NEUTRAL_REASONS,
    RESTOCK_WAIT_MACRO,
    RUMOR_COST,
    RUMOR_GOLD_RESERVE,
    RUMOR_KEY,
    RUMOR_READ_KEY,
    RUMOR_READS_PER_VISIT,
    STUCK_ESCAPE_LIMIT,
    TERMINAL_NUDGE_LIMIT,
    TORCH_THROW_TARGET,
    TOWN_TRAVEL_STORE_SYMBOLS,
    TOWN_CLAIM_ADVANCING_MOVE_REASONS,
    CROSS_TOWN_SHOPPING_RESERVE,
    TOWN_CYCLE_IGNORED_REASONS,
    TOWN_CYCLE_MAX_DISTINCT,
    TOWN_CYCLE_WINDOW,
    TOWN_FAST_TRAVEL_MAX_POSITIONS,
    TOWN_FAST_TRAVEL_MIN_ROWS,
    TOWN_FAST_TRAVEL_WINDOW,
    TOWN_NO_PROGRESS_LIMIT,
    TOWN_STOP_PASS_LIMIT,
    TOWN_TELEPORT_BUILDING_TYPES,
    TOWN_TRAVEL_MIN_DISTANCE,
    TOWN_CYCLE_BREAK_LIMIT,
    TOWN_TRAVEL_STALL_LIMIT,
    TOWN_TRAVEL_TURN_STALL_LIMIT,
    TOWN_WANDER_LIMIT,
    TOWN_WANDER_REASONS,
    STAIR_OBSERVATION_WAIT_LIMIT,
    SHOP_APPROACH_STUCK_LIMIT,
    ALTER_KEY,
    OPEN_KEY,
    VISIT_PENALTY,
    BACKTRACK_PENALTY,
    DOOR_OPEN_LIMIT,
    RUBBLE_REJECT_LIMIT,
    NAV_ESCAPE_STEP_LIMIT,
    STUCK_WINDOW,
    EXTENDED_STUCK_WINDOW,
    TUNNEL_KEY,
    UP_STAIRS_KEY,
    UNUSED_DIVE_LIMIT,
    USE_STAFF_KEY,
    WAIT_KEY,
    WALK_OUT_MAX_DEPTH,
    SPEED_ENERGY_90,
    ZAP_ROD_KEY,
)
from hengbot.policy_constants import (
    UNSEEN_REVERSE_REASON,
    WALK_IN_DEPARTURE_REASONS,
    AIM_WAND_KEY,
    EQUIPMENT_SLOT_KEY,
    EXECUTABLE_QUEST_STRATEGY_IDS,
    FIXED_QUEST_ALLOWLIST,
    FIXED_QUEST_ALWAYS_OFFERED,
    FIXED_QUEST_CURE_CRITICAL_HP,
    FIXED_QUEST_MAX_DAMAGE_RATIO,
    FIXED_QUEST_REWARD_POSITIONS,
    FIXED_QUEST_SIMULTANEOUS_MONSTERS,
    FIXED_QUEST_THREAT_TURNS,
    FIXED_QUEST_TOUGHEST_KILL_TURNS,
    FIXED_QUEST_TOWNS,
    HEALING_POTION_HP,
    MIN_FREE_PACK_SLOTS,
    MORIVANT_FULL_IDENTIFY_COST,
    MORIVANT_FULL_IDENTIFY_THRESHOLD,
    MORIVANT_LIBRARY_BUILDING_TYPE,
    MORIVANT_TOWN_ID,
    PANIC_HP_RATIO,
    Q2_BLUE_CONFIRM_POSITION,
    Q2_BREACH_ATTEMPT_LIMIT,
    Q2_BREACH_CORRIDOR,
    Q2_BREACH_MIN_DIGGING,
    Q2_BREACH_POSITION,
    Q2_BREACH_STANDING,
    Q2_BREEDER_RACES,
    Q2_POST_BLUE_SEQUENCE,
    Q2_RESIDUAL_SWEEP_RACES,
    Q2_WERERAT_RACE,
    Q2_WHITE_CROCODILE_RACE,
    QUEST_AMMO_TVALS,
    QUEST_ID_THIEF,
    QUEST_SCROLL_SVALS,
    QUEST_STATUS_COMPLETED,
    QUEST_STATUS_FINISHED,
    QUEST_STATUS_REWARDED,
    QUEST_STATUS_TAKEN,
    REST_MACRO,
    SPEED_POTION_BONUS,
    TOWN_TELEPORT_COST,
    OUTPOST_TOWN_ID,
    UNIQUE_COMBAT_MAX_ATTACKS,
    WIN_QUEST_IDS,
)
from hengbot.town_terminal import (
    gather_identify_device,
    identification_ready_in_pack,
    NOT_APPLICABLE,
    commit_refusal,
    gather_quest_work,
    may_take_board,
    rung_terminal,
    terminal_admission,
    town_end_key,
    verdict_quest_work,
    rung_family as town_rung_family,
)
from hengbot.town_end_mining import closed_unfinishable, release_home_for_kit
from hengbot.town_visit import TownVisit, TownVisitAttributes
from hengbot.reasons import is_survival as claim_is_survival
from hengbot.town_hold import (
    # Old checkpoints pickled the delegation records as hengbot.policy's.
    ExecutionDelegation,
    TownHold,
    claim_family_of as town_claim_family_of,
    errand_hold as town_errand_hold,
    home_route_opened_for as town_home_route_opened_for,
    descent_walk_held_by_own_route as town_descent_walk_held_by_own_route,
    home_catalogue_sequence_enforced as town_home_catalogue_sequence_enforced,
    home_catalogue_work_holder as town_home_catalogue_work_holder,
    home_hold_board as town_home_hold_board,
    home_sequence_has_holder as town_home_sequence_has_holder,
    advance_hold as town_advance_hold,
    hold_claims as town_hold_claims,
    hold_delegations as town_hold_delegations,
    offer_buffer as town_offer_buffer,
    offered_steps as town_offered_steps,
    open_offers as town_open_offers,
    standing_claim as town_standing_claim,
    take_offers as town_take_offers,
    BAR_ERRAND as CLAIM_BAR_ERRAND,
    Bar as ClaimBar,
    Goal,
    observe_goal as claim_observe,
    reach_goal as claim_reach,
    reach_monster_goal as claim_reach_monster,
    reach_place_goal as claim_reach_place,
    GOAL_OBSERVE as CLAIM_GOAL_OBSERVE,
    GOAL_REACH as CLAIM_GOAL_REACH,
    STORE_OPERATION as CLAIM_OBSERVE_STORE_OPERATION,
    STORE_ENTRY as CLAIM_OBSERVE_STORE_ENTRY,
    KNOWLEDGE as CLAIM_OBSERVE_KNOWLEDGE,
    ENTRANCE_OWNERS as CLAIM_ENTRANCE_OWNERS,
    STORE_OPERATION_OWNERS as CLAIM_STORE_OPERATION_OWNERS,
    TELEPORT_WALK_NOTE as CLAIM_TELEPORT_WALK_NOTE,
    HOME_EFFECT_OWNERS as CLAIM_HOME_EFFECT_OWNERS,
    HOME_EFFECT_SOURCES as CLAIM_HOME_EFFECT_SOURCES,
    LOOT_OWNERS as CLAIM_LOOT_OWNERS,
    EXPLORE_GOAL_OWNERS as CLAIM_EXPLORE_GOAL_OWNERS,
    MONSTER_CHASE_OWNERS as CLAIM_MONSTER_CHASE_OWNERS,
    rung_of as claim_rung_of,
    CLAIM_ANY_CELL,
    cancel_unbound_execution_delegations as town_cancel_unbound_execution_delegations,
    claim_bar_after as town_claim_bar_after,
    claim_bar_for as town_claim_bar_for,
    claim_errand_clearance as town_claim_errand_clearance,
    claim_exit_completion as town_claim_exit_completion,
    close_claim as town_close_claim,
    visit_exit_family as town_visit_exit_family,
)
from hengbot.town_arbiter import (
    UNREGISTERED_FAMILY,
    TownArbiterMixin,
    _new_town_turn_arbiter,
    reason_owner_family,
)
from hengbot.policy_calibration import CalibrationMixin
from hengbot.policy_identification import IdentificationMixin
from hengbot.policy_fundraising import (
    FundraisingMixin, FundraisingPurpose, FundraisingPurposeRecord,
)
from hengbot.policy_supply import SupplyMixin
from hengbot.policy_helpers import PolicyHelpersMixin
from hengbot.quest_entry_requirements import force_reference_ac
from hengbot import quest_absorbed_attack
from hengbot.quest_knowledge import (
    QUEST_FLAG_ONCE,
    QUEST_FLAG_SILENT,
    QUEST_TYPE_KILL_LEVEL,
    QUEST_TYPE_KILL_NUMBER,
    QUEST_TYPE_RANDOM,
    QuestInfo,
)
from hengbot.permanent_max_hp import permanent_max_hp
from hengbot.quest_strategies import (
    StrategyProfile, acceptance_dps_floor, acceptance_hp_floor,
    heal_potion_sval, torch_throw_output,
)
from hengbot.quest_navigator import PICKUP_KEY, QuestFloorNavigator
from hengbot.monster_ranged_evaluator import (
    BREATH,
    SpellSelectionContext,
    aggregate_ranged_damage_percentile,
    ability_selection_probabilities,
    cause_damage_percentile,
    evaluate_ability_effect,
    expected_ability_hp_damage,
    maximum_ability_hp_damage,
)
from hengbot.projection_path import projection_path
from hengbot.protocol import ProtocolSchemaError
from hengbot.warrior_optimization import (
    INCREMENTAL_SEARCH_CATALOG_THRESHOLD,
    CharacterCalibration,
    ConfirmedLoadoutRecord,
    WarriorEvaluatorCache,
    WarriorOptimizationPreparation,
    blocker_leaves_no_target,
    calibrate_character_constants,
    character_intrinsic_flags,
    confirmed_loadout_record,
    load_character_calibration,
    load_confirmed_loadout,
    prepare_warrior_optimization,
    save_character_calibration,
    save_confirmed_loadout,
    warrior_optimizer_input_key,
    warrior_optimizer_knowledge_key,
    weapon_expected_dps,
    # warrior_optimization owns the per-source supersede rule; policy consumes it.
    _effective_intrinsic_abilities,
)
from hengbot.launcher_damage import (
    LAUNCHER_PROPERTIES,
    STORE_AMMO_AVERAGE_DAMAGE,
)
from hengbot.warrior_loadout_search import (
    _item_dominance_parts,
    _loadout_value_signature,
    disposable_dominated_item_ids,
)
from hengbot.warrior_equipment_evaluator import melee_hit_chance
from hengbot.model import STORE_FULL_SALE_MESSAGES
from hengbot.model import (
    DUNGEON_ANGBAND,
    DUNGEON_CHAMELEON_CAVE,
    DUNGEON_YEEK_CAVE,
    PLAYER_CLASS_WARRIOR,
    STORE_ALCHEMIST,
    STORE_ARMOURY,
    STORE_BLACK,
    STORE_GENERAL,
    STORE_HOME,
    STORE_MAGIC,
    STORE_TEMPLE,
    STORE_WEAPON,
    SV_LITE_LANTERN,
    SV_LITE_FEANOR,
    SV_LITE_TORCH,
    lights_nothing,
    SV_POTION_SLEEP,
    SV_POTION_SPEED,
    SV_POTION_CURE_CRITICAL,
    SV_POTION_HEALING,
    SV_POTION_RESIST_COLD,
    SV_SCROLL_PHASE_DOOR,
    SV_SCROLL_TELEPORT,
    SV_SCROLL_TELEPORT_LEVEL,
    RESTORE_POTION_SVAL_BY_STAT,
    SELF_KNOWLEDGE_POTION_SVALS,
    STAT_GAIN_POTION_SVALS,
    SV_ROD_IDENTIFY,
    SV_ROD_LITE,
    SV_SCROLL_IDENTIFY,
    SV_SCROLL_DETECT_INVISIBLE,
    SV_SCROLL_DETECT_TRAP,
    SV_SCROLL_DETECT_ITEM,
    SV_SCROLL_DETECT_DOOR,
    SV_SCROLL_DETECT_TREASURE,
    SV_SCROLL_LIGHT,
    SV_SCROLL_BLESSING,
    SV_SCROLL_HOLY_CHANT,
    SV_SCROLL_STAR_IDENTIFY,
    SV_SCROLL_REMOVE_CURSE,
    SV_SCROLL_STAR_REMOVE_CURSE,
    SV_SCROLL_ENCHANT_WEAPON_TO_HIT,
    SV_SCROLL_ENCHANT_WEAPON_TO_DAM,
    SV_SCROLL_STAR_DESTRUCTION,
    SV_SCROLL_WORD_OF_RECALL,
    SV_STAFF_DESTRUCTION,
    SV_STAFF_IDENTIFY,
    SV_WAND_STONE_TO_MUD,
    SV_WAND_TELEPORT_AWAY,
    SV_HAFTED_WIZSTAFF,
    SPELLBOOK_TVALS,
    TVAL_AMULET,
    TVAL_ARROW,
    TVAL_BOLT,
    TVAL_BOW,
    TVAL_BOOTS,
    TVAL_CROWN,
    TVAL_CLOAK,
    TVAL_SOFT_ARMOR,
    TVAL_HARD_ARMOR,
    TVAL_DRAG_ARMOR,
    TVAL_GLOVES,
    TVAL_HELM,
    TVAL_SHIELD,
    TVAL_DIGGING,
    TVAL_FLASK,
    TVAL_FOOD,
    TVAL_LITE,
    TVAL_LIFE_BOOK,
    TVAL_CRUSADE_BOOK,
    TVAL_HISSATSU_BOOK,
    TVAL_POTION,
    TVAL_RING,
    TVAL_ROD,
    TVAL_SCROLL,
    TVAL_SHOT,
    TVAL_STAFF,
    TVAL_WAND,
    StoreState,
    TVAL_HAFTED,
    TVAL_POLEARM,
    TVAL_SWORD,
    TVAL_WHISTLE,
    TVAL_SPIKE,
    TVAL_FIGURINE,
    TVAL_STATUE,
    TVAL_CAPTURE,
    TVAL_CARD,
    TVAL_BOTTLE,
    TVAL_CHEST,
    GridState,
    InventoryItem,
    MonsterState,
    Position,
    QuestState,
    Snapshot,
    StoreItem,
    item_requires_full_identification,
)


def _persistent_grid_signature(grid: GridState) -> tuple:
    """All terrain/player-memory fields, deliberately excluding transients."""
    return (
        grid.position,
        grid.known,
        grid.passable,
        grid.wall,
        grid.has_down_stairs,
        grid.has_up_stairs,
        grid.unsafe,
        grid.terrain_id,
        grid.is_closed_door,
        grid.is_door,
        grid.trap,
        grid.has_entrance,
        grid.store_number,
        grid.can_dig,
        grid.tunnel,
        grid.permanent,
        grid.has_gold,
        grid.entrance_dungeon_id,
        grid.building_type,
        grid.has_quest_enter,
        grid.has_quest_exit,
        grid.quest_id,
        grid.building_special,
        grid.allows_los,
        grid.marked,
        grid.glow,
        grid.mnlt,
        grid.mndk,
        grid.visibility_flags_present,
    )

# ``-o`` forces Hengband's original command set. In its travel-point selector,
# the displayed store landmarks 1-8 are selected with their shifted number-row
# symbols (roguelike mode uses the bare digits instead).
# Travel-selector macro for the surface walk to the dungeon entrance: ` opens
# travel, n declines a possible "continue previous travel?" prompt (point
# selection ignores it otherwise), > jumps the cursor to the nearest known
# STAIRS+DOWN_STAIRS grid — the wilderness dungeon entrance carries BOTH flags
# (TerrainDefinitions ENTRANCE, id 193) — and . confirms. The bot never accepts
# castle quests, so > cannot land on a quest entrance; the user allows this
# shortcut exactly on that condition.
# Escape first clears a pending -more-/prompt and is a no-op at the command loop,
# ensuring the following backtick reaches the travel selector.
ENTRANCE_TRAVEL_MACRO = "\x1b`n>."
# Adjacent-ish goals are cheaper on foot than a travel round-trip.
# Consecutive travel issues without getting closer before giving the goal back
# to BFS walking (an unknown approach makes the game reject the route).
# Positive page-state observations after a posted Home SPACE.
# store-key-processor.cpp:90-106: when the whole stock fits one page, SPACE
# prints this message and does NOT redraw — the observation is current and the
# page really is the entire inventory (a recurrence is a legitimate wrap).
HOME_PAGE_SINGLE_PAGE_MESSAGES = (
    "これで全部です。",
    "Entire inventory is shown.",
)
STORE_INVEN_MAX = 24
# The depth from which a standing unseen hit ends the calm of the Recall wait's pickup
# (``_loot_before_recall_calm``; supervisor 2026-12-10, n1-e life-007).
UNSEEN_HIT_CALM_DEPTH = 80
# Derived from store.cpp/store.h and cmd-store.cpp, not a tuning cap: Home has
# 24 slots, or 24 * 10 with powerup_home, and at least 12 displayed slots.
# Twenty pages cover every reachable Home; one more SPACE guarantees a wrap.
# Store entry calls disturb(), and the live flush_disturb option makes the
# first store inkey() discard every character queued after the entry key.
# Enter separately; subsequent decisions advance one observed page at a time.
# The exported message text carries at most two decorations, both fixed in
# source: a save-persisted cheat_turn option prepends `T:<turn> - `
# (display-messages.cpp:289-291, format "T:%d - %s"; registered at
# option-types-table.cpp:368 and restored from the save at
# option-loader.cpp:58, so "assume it is off" is not an available invariant),
# and a repeated message appends the repeat mark (game_messages ``line_text`` strips it).
# Matching therefore happens on the NORMALIZED body — decorations stripped,
# then an exact match for the single-page message and a prefix match for the
# version banner.
_HOME_PAGE_MESSAGE_DECORATION = re.compile(
    r"^(?:T:\d+ - )?(?P<body>.*)$",
    re.DOTALL,
)


def home_page_message_body(message: str) -> str:
    """Strip the two registered game message decorations before matching."""
    match = _HOME_PAGE_MESSAGE_DECORATION.match(game_messages.line_text(message))
    return match.group("body") if match else message


def staged_prompt_chain_matches(chain: dict, key) -> bool:
    """Whether ``key`` is the command a staged prompt chain gates.

    The sender releases a chain's tail at the gate offsets it staged, so the
    emitted key must keep the staged command byte and length; only a read
    rebind (``validate_read_key``) may change the selected letters.
    """
    chain_key = str(chain.get("key", ""))
    key = str(key) if key is not None else ""
    return bool(key and chain_key) and key[0] == chain_key[0] and len(key) == len(
        chain_key
    )


# A TR_WARNING item's forecast (object/warning.cpp:504-516, damage over half of
# current HP) and its trap forecast (:528-538) both end in the same
# input_check(「本当にこのまま進むか？」/"Really want to go ahead? ").
# input_check appends "[y/n]" to the prompt before message_add records it
# (core/asking-player.cpp:226-248), so the exported message carries that
# suffix; recognition therefore matches the prompt as a PREFIX of the
# normalized body (both registered decorations stripped first).  Matching the
# prompt covers both call sites — the handler answers the prompt, not one
# forecast.
WARNING_PROMPT_MESSAGE_PREFIXES = (
    "本当にこのまま進むか？",
    "Really want to go ahead?",
)

# Word of Recall asks this only when the current floor is shallower than the
# dungeon's saved recall destination. Refusing preserves the deepest floor;
# the executor answers it for every operation (only recall_player asks it):
# y only at the Angband cap (angband_cap.reset_recall_depth, owner 2026-11-19).
RECALL_DEPTH_PROMPT_MESSAGE_PREFIXES = (
    "ここは最深到達階より浅い階です。この階に戻って来ますか？",
    "Reset recall depth?",
)

# spells-teleport.cpp teleport_away_followable asks this during a MONSTER's
# turn when a visible monster within MAX_PLAYER_SIGHT teleports away and the
# player can follow (VTELEPORT mutation, Imitator, or an uncursed wielded
# TR_TELEPORT item).  input_check_strict appends "[y/n]" (or, with the
# roguelike keyset only, "[(O)k/(C)ancel]"), so the prompt is matched as a
# prefix.  Owner decision 2026-11-06: answer n whoever's input raised it.
FOLLOW_TELEPORT_PROMPT_MESSAGE_PREFIXES = (
    "ついていきますか？",
    "Do you follow it?",
)

# grid-selector.cpp tgt_pt: the point selector of native travel (`).  Under
# hallucination tgt_pt_prepare offers only the player's own grid, so neither a
# landmark symbol nor '.' can select anything and the prompt stays open.
POINT_SELECTOR_PROMPTS = (
    "場所を選んでスペースキーを押して下さい。",
    "Select a point and press space.",
)

# それならば一旦多少の非効率は許容する。訪問回数の最大値を300回まで緩和することを許可するのでまずは処理を
# 完遂させること。効率化はその後。
# Cash retained after buying every departure-blocking shortage on a cross-town
# shopping expedition, covering the user-specified round trip.


# R300 costs about 300 player turns at roughly 10 game turns per rest.
# Use that measured game-turn cost when crediting one rest command; the stock
# turnover interval is a separate clock and is not a valid charge clamp.
# A store visited once and found to have nothing to buy/sell latches into
# _town_store_attempted for the rest of the town stay (see that field), which
# is normally fine — the fresh-town reset re-arms it on the next visit. But a
# town stay that never departs (a stuck/blocked bot pacing for hours, as in the
# 2026-07-15 incident) never gets that reset, so a store latched early while
# genuinely out of stock stays skipped even after it would have restocked and
# supplies keep draining (oil, teleport scrolls...) with no re-attempt ever
# firing. Expire each latch after this many GAME turns (not decisions) so an
# abnormally long town stay still periodically re-checks every store. At
# normal speed a town step is roughly 100 game turns, so this is about 50
# moves between retries per store — cheap insurance against supplies quietly
# running out forever, and far looser than STORE_RESTOCK_WAIT_TURNS's
# deliberate short wait for a store the bot is actively depending on.
# Oberon and the Serpent are factual game constants: fixed WIN quests that are
# TAKEN from birth and are never completable by the bot's fixed-quest machinery.
# This is executor capability, not strategy approval or a tuning threshold.
# These quest offers are unconditional once their quest state is exported.
# Other fixed quests are conditional chains and only become candidates when a
# live town building actually advertises them.
# Building 0 is the Outpost inn/castle.  The ordinary inns in Telmora,
# Morivant, and Angwil are building 4.  Zul's tavern does not offer town
# teleportation, so it is intentionally absent.
# The static town maps 01-04 each contain exactly one Home (`8`).  Zul's
# 05_Zul map contains none.  A negative runtime route is not evidence that a
# Home-bearing town lacks a Home; it is a visible bot defect instead.
# lib/edit/towns/03_Morivant.txt advertises building action 1 for 1300 gold;
# every eligible Inn advertises action 42 for 500.  Building service prices are
# not present in bot JSON, so these factual data-file values cannot be learned
# from a runtime snapshot.
# Fixed quest maps are one-shot commitments.  Quest 25 and 28 are open rooms,
# so model the eight most dangerous placed monsters occupying every adjacent
# grid. Acceptance requires operational three-turn damage to be strictly below
# half the HP available from full health plus the healing that can actually be
# quaffed during that window, and enough AC-100 melee output to kill the
# toughest placed monster within ten player turns.
# A closed door does not open just by walking into it (that depends on game
# options and fails on locked doors); explicitly open it with 'o' + direction.
# Descending a wilderness/town dungeon *entrance*: the FIRST time you enter a
# given dungeon the game msg_print()s an entrance line ("ここには〜の入り口があ
# ります") — a '-more-' prompt — BEFORE the "本当にこのダンジョンに入りますか？"
# [y/n] check (see cmd-move.cpp:272). So we must dismiss the -more- (Return) and
# THEN confirm (y): a bare ">y" has its 'y' eaten by the -more-, leaving the
# [y/n] unanswered until the stall-nudge Escape cancels it — an infinite
# >y/<esc> loop at the entrance. Return dismisses the -more- (Escape would answer
# the [y/n] as "no"); on later entrances there is no message and the extra keys
# are harmless no-ops.
# Write a character dump before diving, for the human to inspect the full sheet
# (stats, resistances, equipment). C = character screen, f = file dump, Return
# accepts the default filename, y confirms an overwrite, and two Escapes return to
# the command loop (so the next snapshot is emitted). Spare Escapes are harmless.
# Rest until HP/SP recover or we are disturbed. The rest prompt defaults to "&"
# (rest as needed); we type it explicitly and confirm with Return.

# Exploration
# Extra cost for stepping straight back to where we just came from, so open
# areas are swept in one direction instead of oscillating between two tiles.
# The pathfinder only walks KNOWN tiles, so it can circle frontiers whose unknown
# side never comes into view. When stuck, step directly into an adjacent unknown
# tile to reveal it; give up on a direction after this many bumps (it is a wall).
# 'o' attempts to open (and pick the lock of) a closed door. After three tries
# it is treated as impassable (jammed / too hard) and routed around.
# BOT_PLAY is launched with ``-o``, so tunnelling is always the raw original
# command. Prefixing it with the keymap-bypass command can leave the Windows
# build waiting at an intermediate command prompt instead of consuming the
# direction key.
# 's' searches the adjacent tiles for SECRET doors/passages, which are invisible
# until found. When stuck at a dead-end we search this many times per tile before
# giving up on it — a hidden corridor often caps an otherwise-unreachable frontier.
# A floor tile counts as a frontier because a neighbour is unknown. Some
# neighbours are *unrevealable* from that tile — a dark-room floor cell shows only
# while you stand next to it (is_view) and is not remembered (is_mark) once you
# step away, so the frontier flickers back and the bot is drawn to the same tile
# forever (observed: 776 visits oscillating between two cells while a real door
# frontier sat unreached). After standing on a would-be frontier this many times
# without it ceasing to be one, treat it as exhausted (not a frontier).
FRONTIER_EXHAUST_VISITS = 8

# Combat / survival thresholds
# ...but the bot flees it only when those hostiles could carve off a big share of
# HP over the next few turns. Judging by predicted damage (not a raw count or
# sleep state) stops a full-HP character fleeing weak sleepers: a low-stealth
# character wakes them at once anyway, and _predicted_damage already assumes they
# attack, so "asleep" is deliberately not a factor.
SWARM_FLEE_DAMAGE_RATIO = 0.6  # flee a swarm only if it could take this share of HP
# Consecutive "stuck" turns on one dungeon floor (searching for secret ways,
# breaking out of a visited pocket, or plain wandering — never actually exploring
# a frontier or fighting) before we give up and Word-of-Recall out. A level whose
# down-stairs are walled off otherwise traps the bot forever: supplies stay fine,
# so the town-return never fires, and it just searches/wanders in place.
# Floor upkeep that a stuck bot still does between searches (relight, heal, eat).
# These must neither grow the stuck streak nor RESET it — otherwise a relight
# every few turns keeps the streak pinned near zero and the escape never fires.
# Only genuine progress (exploring a frontier, fighting, descending) resets it.
# Mode-independent navigation invariant (R1 redesign): a dungeon decision makes
# "progress" only when it grows remembered map coverage, improves a committed
# navigation target's best distance, changes gold/pack/equipment, fights, or
# waits out a recall. This many consecutive decisions with NONE of those means
# every navigation mode is livelocked no matter how varied its reasons look —
# the incident this replaces cycled three modes over 41 cells for 1600+
# decisions while each individual detector saw "progress". Big enough that a
# legitimate secret-door hunt (SEARCH_LIMIT per tile across a handful of
# dead-ends) finishes well under it. Accepted tradeoff: a pathological
# 400+-decision stretch of pure backtracking (an extreme serpentine return
# over fully-visited ground) ends in a VISIBLE stop rather than a silent
# loop — per the operating rule, stopping for investigation beats guessing.
NAV_NO_PROGRESS_LIMIT = 400
# Once the invariant trips, the escape route (recall/up-stairs) gets its own
# bounded budget so a broken escape cannot itself loop forever: past it, the
# policy reports livelock:exhausted and the CLI stops the bot visibly.
# A fight may legitimately hold one area for a while, but combat is not progress
# forever merely because attack keys keep being issued.  Retain one extra sample
# so a full window has both endpoints to compare.
# Experience gain is not proof that a breeder swarm is being contained: a
# kill-and-reproduce equilibrium can award XP forever without clearing a route.
# This MUST stay below cli's MULTIPLIER_COMBAT_LOOP_WINDOW (80): a full-HP
# character surrounded by a harmless multiplying swarm (e.g. giant white lice)
# never trips the damage-gated swarm flee, so the graceful "disengage to town"
# below has to arm before the position loop guard hard-stops the bot.  At 120 it
# never did, and the multiplier-combat loop guard stopped the bot instead.
WEAK_BREEDER_MAX_DAMAGE_RATIO = 0.05
# FRUITLESS_DISENGAGE_LIMIT lives in policy_constants (stationary_bounds reads it too).
# WAIT terminals which are deliberately allowed to outlive the CLI's positional
# guard.  Each entry names an existing policy bound; cli imports this registry
# rather than maintaining a broader reason-prefix exemption.
ESCAPE_BUDGETED_WAIT_LIMITS = {
    "status-threat:wait": NAV_ESCAPE_STEP_LIMIT,
    "flee:wait": NAV_ESCAPE_STEP_LIMIT,
    "return:wait": NAV_ESCAPE_STEP_LIMIT,
    "combat:disengage-wait": FRUITLESS_DISENGAGE_LIMIT,
    "emergency:wait": NAV_ESCAPE_STEP_LIMIT,
    "town:blocked:repetition": NAV_ESCAPE_STEP_LIMIT,
}
# Town circuit breaker: unlike a dungeon floor, town positions vary across most of
# the map, so cli's position-based loop guard never fires on wandering alone — a
# live logic deadlock (Home identification stuck behind an equipment-optimizer
# blocker) paced town for 2 real hours (11,617 stuck:wander decisions) before
# anyone noticed. Count consecutive in-town decisions that are non-productive
# wandering; TOWN_WANDER_LIMIT is several times larger than any legitimate town
# traverse (so real shopping/travel never trips it) yet small enough to bound a
# future deadlock to roughly a minute of wall-clock play instead of hours.

# Generic town-repetition detector (user directive: auto-detect and repair this
# CLASS). Every observed shape — Home-door bounce, store-to-store travel
# ping-pong — is a short cycle of (reason, position) signatures with no
# progress, and each one evaded the cell-based loop guard (store snapshots
# reset it; travel keeps the position changing). A window of town decisions
# whose signatures collapse to a handful of distinct values while gold, pack
# and equipment all stay unchanged IS such a cycle, whatever subsystem drives
# it. Waits are excluded (deliberate stationary states), and any progress
# resets the window.
# Native town travel is comparatively slow, so the generic 48-decision window
# can represent many minutes.  A route that emits at least eight travel rows
# while collapsing to three cells is not a legitimate cross-town traverse.
# d309c2a lowered this fallback only to beat cli.py's 40-decision cell guard in
# town.  1e46bb5 removed that guard from town entirely, so that race no longer
# exists and the tighter bound only adds false positives: on a first visit,
# native travel may reject an unknown approach and leave a long per-tile walking
# leg (roughly one recorded locomotion decision per tile) while the progress
# marker remains frozen until the first transaction.  The original 96-decision
# bound is safe for every known legitimate shape: Home scans are page-bounded,
# and purchases reset the marker per transaction.
# Over-extension: this many dives into the recall-target dungeon that collect ZERO
# loot means it is too deep for the character (a clvl-24 warrior in Angband, whose
# recommended level is 30, grabs one trivial item, burns escape scrolls on repeated
# emergency teleports, and returns when its kit runs low). After a run of such dives
# recall into a level-appropriate dungeon it has already unlocked.
#
# A dive is judged "over-extended" (not merely unlucky) when it collected almost
# nothing AND the character had to bail out under fire more than once — the escape
# spam is what drains the kit, so counting escapes captures the kit-depletion the
# user pointed to. A quiet zero-loot dive (just found nothing, no danger) does NOT
# count; an over-deep dive is defined by the danger, not the empty pack alone.

# Authoritative depth-requirement table (bot-client/AGENTS.md "Authoritative depth
# requirements"). Each (min_depth, max_depth, required abilities) band lists the
# mandatory resistances/abilities to survive that depth; the bot never descends into
# a band whose abilities the character lacks. Keys match the emitter's player.abilities.
# "*Destruction*" and the 91F speed gate are handled outside this resistance table.

# tr_type flag index (object-enchant/tr-types.h) that grants each ability. An item's
# known_flags carries these indices, so an item confers ability X exactly when
# RESIST_FLAG_BY_ABILITY[X] is among its known_flags — used to prefer resistance gear
# for a depth requirement the character is missing.

# object-enchant/tr-types.h. This disables the emergency teleport scrolls that
# the survival policy relies on, so it is disqualifying on exploration gear.
TR_NO_TELE = 68




# AGENTS.md's two mandatory gates that are NOT player.abilities flags: from 50F a
# usable *Destruction* method (scroll or charged staff in the pack), and from 91F
# speed +25. They join the resistance table in every depth-requirement check.




# threat_prediction memo entries kept before the (per-snapshot) cache is reset;
# a decision needs at most a few (turns=1 and turns=3 variants).

# Value-keyed aggregate-p95 results kept ACROSS decisions — a dive meets at most
# a few hundred distinct (race, actions, distance, player-profile) combinations,
# and every input is part of the key, so entries can never go stale.
AGGREGATE_RANGED_CACHE_LIMIT = 4096
# Bailing out under fire: teleport/phase away, recall out, or run for the stairs.
# Being forced into these repeatedly is the signature of a too-deep floor.

# Descending / healing: DESCEND_MIN_HP_RATIO and REST_TARGET_HP_RATIO (policy_constants).
# REST_CAP bounds consecutive rest commands as a safety valve (the rest layer, ladder_rest).
from hengbot.ladder_rest import REST_CAP  # noqa: E402

# Hunting (opportunistic XP while no downstairs is known)

# Anti-stuck
# A six-cell frontier cycle needs a longer sample than the tight 2-4 cell
# detector so one ordinary pass through a small room is not treated as stuck.
# If a pathing move is re-issued this many times without the player actually
# moving, treat it as a rejected move (e.g. a locked door) and break out.
LIVELOCK_LIMIT = 4
# Reasons whose keys are ordinary "walk toward something" moves; only these are
# watched for livelock (melee/flee/rest deliberately keep us in place). "pickup"
# is included so a stuck ``g`` on an un-grabbable pile forces us to move on.

# Consumable use (item command + inventory letter, sent as a macro).
# Ranged attack: prefer fire (f) / throw (v) + item slot + a direction digit.
# get_aim_dir resolves a direction key immediately with no targeting UI, so
# the bot only shoots RAY-ALIGNED targets (8 directions) it can verify a clear
# known path to — no target_set cursor session, snapshot-safe as a macro.
# Fire range is 13+tmul/80 (shoot.cpp:531) ≈ 15 for a sling; the bot stays
# conservative because every ray tile must be KNOWN passable to fire at all.
# Don't wake distant sleepers with a shot — approach quietly instead (the
# existing hunt path); close sleepers get softened before they act anyway.
# A full launcher stack is operationally useful and user-approved, but duplicate
# stacks beyond it must not impose an inventory-speed penalty.
# Different enchantments do not combine, so floor recovery can otherwise turn
# one 99-shot supply target into most of the pack.  Keep two dense stacks; Home
# owns every additional compatible stack.
# The standard Hengband main term displays 12 store entries per page
# (src/store/cmd-store.cpp MIN_STOCK). Bot JSON exposes the complete stock with
# absolute letters, while the store command prompt selects within this page.
# User directive (2026-07-16): potions are never thrown (weak), and on early
# floors the bot actively throws CHEAP TORCHES instead — a thrown light
# survives 50% (object-broken.cpp) and costs ~1g at the General Store, so it
# is near-free ranged pressure while the launcher has no matching ammo.
# Speed and Healing are valuable emergency supplies, but carrying an unlimited
# Black Market stockpile can impose a speed penalty.  Keep a useful field stock
# while shelving everything above the user-approved per-kind limit at Home.
# Source: player-status-table.cpp adj_str_wgt.  Values become internal
# decipounds after multiplication by 50 in calc_weight_limit().
# Chest processing (user-specified procedure): drop the carried chest, step
# to an adjacent tile, `s` to discover its trap (search() marks adjacent
# trapped chests known — player-move.cpp discover_hidden_things), `D` to
# disarm, `o` to open (repeats pick a lock). Search chances are skill_srh% per
# press, so the presses come from the skill (chest_search_presses); the chest is
# opened only on a disarm press's answer (owner 2026-11-26 「外せない罠は開けない」,
# policy_identification._chest_processing_key); a locked chest needs several picks.
UNINSCRIBE_KEY = "}"
# BOT_PLAY is launched with -o, which forces Hengband's original command set.
# Keep item commands aligned with that contract: use staff = u, zap rod = z,
# destroy = k, and numeric direction keys.
# The "0<count>" prefix sets command_arg, putting
# select_destroying_item in force mode (skipping the "Really destroy?" prompt —
# whose y/n answers can otherwise leak) and is reused by input_quantity (no
# quantity prompt), so the whole stack is destroyed with no stray keys leaking.
# Consecutive destroy attempts that leave the pack unchanged before we give up on
# an item and mark it undestroyable (e.g. an artifact the game refuses to break).
DESTROY_FAIL_LIMIT = 3
# Hengband's normal-light dim warning threshold
# (src/object/lite-processor.cpp:73).

# Shopping. In a store, 'p' is the (rewritten-to-'g') Purchase command. It
# consumes an item letter, a quantity plus Return for stacked wares, and one
# [Y/n] confirmation key. DEFAULT_Y makes Return itself the affirmative key.
# Leaving the store is Escape. See the store-subsystem notes.
# A one-count ware skips input_quantity, so only its confirmation Return follows.
# Live economy records show that stacked purchases consume the quantity Return
# and one DEFAULT_Y confirmation Return; no intervening -more- is present.
# *Identify* always opens screen_object(); equipment with many attributes can
# add several ``-- more --`` pages before the final continue prompt.  Escape
# closes each page and is harmless after control returns to the command loop.
SELL_CONFIRM_SUFFIX = "\r"
# Mirrors store/service-checker.cpp's per-store tval switches.  The policy's
# sale paths only need these ordinary, unconditional cases; the Temple's
# blessed-weapon/figurine exceptions and the General/Magic special svals are
# deliberately not claimed from tval alone.
# Fuel flasks to stock for the lantern. We only walk to the shop if we have at
# least a little gold; true affordability is re-checked against the live price in
# the store (and if we can't afford it there we give up rather than loop).
# If the same purchase is re-issued this many times with no effect (gold
# unchanged, item still on the shelf — a buy that never registers), give up and
# leave the store. The store re-emits a snapshot every loop with no loop-detector
# or stall exit, so without this the bot would hammer the buy macro forever.
# Posted equipment commands get the reviewed store no-progress budget.  The
# observation count remains diagnostic: exhaustion releases the session as a
# visible failure and never substitutes for the action's physical postcondition.
# Oscillating store-approach turns (while _is_oscillating) tolerated before giving
# up an unreachable store and diving with what we have. Above STUCK_WINDOW so a
# reachable store one tile on is still pursued; below the cli loop guard's window
# so we abandon BEFORE it stops the bot.
# Backstop only: the digging-tool wield normally takes at once (answering the
# "Equip which hand?" prompt when both hands are full). If it still keeps not taking
# this many times, the main weapon is genuinely stuck/cursed — abandon the mining run.
# Two adjacent observations distinguish persisted contact from one transient
# redraw without spending seven rounds fighting with mining tools. No existing
# 2--3 decision hysteresis constant describes this combat transition.
# Eight quiet observations cover four complete two-contact combat windows.  This
# is deliberately a mining readiness window, independent of terminal recovery.
# Consecutive turns spent tunnelling toward a walled-off vein before giving up on it
# and ascending. Digging holds the player on one tile, so `fundraise:tunnel-to-treasure`
# is EXEMPT from the harness loop guard (reasons.STATIONARY_ROWS) — this leash, not the
# 40-decision window, is what bounds a dig, so it can run long: a vein 3-4 rock tiles deep
# needs ~30 turns per granite tile. Reaching a vein (mine-treasure) resets it, so a
# productive floor mines indefinitely; only an unreachably-deep vein burns the full leash.
# Never spends a Teleport/Recall scroll. (Pure oscillation with nothing diggable gives up
# at once instead — that path is NOT harness-exempt, so it must not linger.)
# Decision-log trip analysis (2026-07-28) found a sharp yield cliff:
# mining.detected_total ≤10 → 27–142 g/min; detected_total ≥12 → 2,100–6,000 g/min.
# Target selection may churn across a large Treasure Detection result and clear
# the per-target route counter.  This floor-route counter survives retargeting so
# a two-cell approach/explore bounce still terminates before the harness guard.

# Consecutive in-town decisions tolerated with only a digging tool (pickaxe) wielded
# before the pre-recall weapon check gives up and dives anyway. The check normally clears
# in one Home round-trip (withdraw the real weapon, wield it); this backstop only fires if
# the character genuinely owns no combat weapon, so it must never hang the bot in town.

# PlayerRaceFoodType::MANA — undead/construct races (Zombie, ...) restore hunger
# by eating wand/staff CHARGES rather than food. bot-test (a Zombie) starved to
# death next to a 20-charge staff it could have eaten.

# Return to town before supplies become fatal, or as soon as every normal pack
# slot is occupied. INVEN_PACK_SLOTS contains slots 0..22; slot 23 is only the
# temporary overflow slot and is not emitted in bot snapshots.
# Home identification works in batches but keeps enough space for purchases,
# swapped-out equipment, and an emergency floor pickup while town work continues.
# Rations to keep stocked; the General Store sells them, and a town return that
# restocks nothing just bounces straight back down and returns again.
# MANA races may eat their identification workhorse, but ordinary hunger must
# leave enough charges for the staff to remain functional. Weakness/fainting
# overrides this reserve because survival is the device's final purpose.
# Five slots is the normal loot-space target.  Four remains a usable terminal
# fallback when every safe town route for freeing another slot is exhausted.
TELEPORT_SCROLL_TARGET = 3
# Deep runs (10F+) escape far more often, so carry a big teleport buffer and only
# head back to restock once it is drawn down to the low reserve.
TELEPORT_SCROLL_DEEP_TARGET = 15
# Once the character has reached this dungeon depth, returning to the dungeon
# from town uses Word of Recall (which lands at the deepest level reached) rather
# than walking to the wilderness entrance and re-descending from level 1.
RECALL_RETURN_THRESHOLD = 3
# The Word of Recall read that leaves town (the ledger's ``required_departure`` adds the same one,
# user 2026-09-20 "buy target + the one read at departure").
RECALL_DEPARTURE_READS = 1
# BaseitemDefinitions.jsonc id 354 (the Rod of Recall): level 30, for its use chance.
RECALL_ROD_LEVEL = 30
# Below this floor every ledger item is a convenience: if its suppliers are
# exhausted (or the item is unaffordable), walking out is safer than bouncing.
# Safe floor items remain worthwhile around distant weak monsters, but not when
# the visible group can remove a substantial share of current HP in three turns.
# Pre-engagement navigation should tolerate ordinary attrition. The loot gate
# may conservatively defer an optional pickup at 25%, but retreating from a
# route needs a substantially material threat; otherwise weak monsters create
# avoidance loops while the player is healthy.
# Once a route to remembered loot reveals one of these threats, leave that loot
# for the rest of the floor.  Otherwise stepping just outside line of sight makes
# the blocker disappear and immediately sends the bot back across the same edge.
# An ordinary supply return may make a short detour for realised value. Critical
# returns (food/light/pack/emergency) never wait for loot (the objectives layer reads these).
from hengbot.ladder_objectives import (  # noqa: E402
    RETURN_LOOT_SWEEP_MAX_DISTANCE,
    RETURN_LOOT_SWEEP_TRIGGERS,
)
# escape-kit-empty deliberately skips the loot sweep: reaching town before the
# last escape method is spent is more important than an optional detour.
# loot-before-recall (user 2026-09-23) needs no trigger of its own here: it
# collects only inside the recall countdown, which no trigger can shorten, so
# the critical returns keep this set exactly as it is.
CURE_CRITICAL_TARGET = 3
CURE_CRITICAL_DEEP_DEPTH = 10
CURE_CRITICAL_DEEP_TARGET = 10
CURE_CRITICAL_DEEP_RETURN_THRESHOLD = 1
# From this depth the loot stream is dense enough that carrying a Staff of
# Identify pays for itself.  The same 10F boundary selects deep teleport stock.
# The complete supply policy lives here.  Values are (minimum floor, minimum
# carried stock); the ledger selects the last applicable band.  Departure uses
# the expedition target while return uses the reserve.  Supplier assignments
# match store/articles-on-sale.cpp (Recall additionally uses the Alchemist's
# random-stock precedent established by dc216f8).
SUPPLY_THRESHOLDS: dict[str, dict[str, tuple[tuple[int, int], ...]]] = {
    "teleport": {
        "return": ((1, 0), (TELEPORT_REQUIRED_DEPTH, TELEPORT_SCROLL_TARGET), (STAFF_IDENTIFY_MIN_DEPTH, TELEPORT_RETURN_THRESHOLD + 1)),
        "departure": ((1, 1), (TELEPORT_REQUIRED_DEPTH, TELEPORT_SCROLL_TARGET + 1), (STAFF_IDENTIFY_MIN_DEPTH, TELEPORT_SCROLL_DEEP_TARGET)),
    },
    "cure": {
        "return": ((1, 0), (CURE_CRITICAL_REQUIRED_DEPTH, CURE_CRITICAL_TARGET), (CURE_CRITICAL_DEEP_DEPTH, CURE_CRITICAL_DEEP_RETURN_THRESHOLD + 1)),
        "departure": ((1, 1), (CURE_CRITICAL_REQUIRED_DEPTH, CURE_CRITICAL_TARGET + 1), (CURE_CRITICAL_DEEP_DEPTH, CURE_CRITICAL_DEEP_TARGET)),
    },
    "oil": {"return": ((1, 0),), "departure": ((1, OIL_TARGET),)},
    "food": {"return": ((1, 0),), "departure": ((1, FOOD_STOCK_TARGET),)},
}
# Unique fights may justify spending rare Black Market potions, but only when
# the 95% operational damage model says the whole fight can be finished with a
# real HP reserve.  Keeping the attack cap below the minimum Speed duration also
# avoids assuming that one dose lasts through an arbitrarily long battle.
# Cure Critical Wounds heals 6d8 in Hengband: use its 27 HP mean in the
# readiness pool.  Healing uses its documented flat 300 HP value above.
# From this depth the loot stream is dense enough that carrying a Staff of Identify
# (rechargeable, unlike scrolls) pays for itself: unknowns get resolved in the
# dungeon so junk can be shed instead of hoarded. Required in the departure kit.
# ...and carry enough total identify charges (across staves) to last a deep run.
# Keep a useful reserve without accumulating every charged staff found.
# Identify unknowns once the pack has only this many free slots left, so the
# disposal/sale logic can judge them before they crowd out genuine loot.
# Consecutive pack-pressure identify attempts that leave the pack's unknown count
# unchanged before we give up on a target (the device use did not land) — stops
# a stalled identify from looping forever.
# Staff of Identify ("Perception", BaseitemDefinitions id 326) base level and the
# device-use minimum from gamevalue.h (USE_DEVICE).  They model the staff
# activation success rate per use-execution.cpp: chance = device_skill - level,
# and the use fails when randint1(chance) < USE_DEVICE, so success is
# (chance - 2) / chance.  Below STAFF_IDENTIFY_MIN_SUCCESS the town identify
# errand stays on scrolls, because a staff misfire leaks the pending target key
# onto the town map (the shop-underfoot identify/leave loop).
# A single Identify/*Identify* purchase covers the whole outstanding tier (see
# _outstanding_identification_count) instead of one scroll per store trip, but
# is capped so one unusually large Home batch cannot empty the wallet in a
# single transaction.
# User-approved standing float: it enables the strict spare-scroll barren-floor
# clause and is consumed only by incidental losses such as fire, acid, or theft.
# Mining has substantial fixed overhead: town processing, two wilderness crossings
# for shallow runs, and one Treasure Detection scroll per fresh floor.  Build a
# useful reserve in one batch instead of restarting fundraising after every dive.
# Outpost base prices are about 20g for the General Store's cheapest Shovel and
# 15g for one Alchemist Treasure Detection scroll.  Keep a deliberately round
# 100g reserve to cover charisma/store-price variation and a useful margin.
# When either missing component is visible in the live store snapshot, its
# observed price replaces that component's base price for the reserve decision.
HUNTER_OFFICE_BUILDING_TYPE = 13
# Unlocking destinations can take many medium ("u") rumors. Keep each visit
# bounded so PostMessage input finishes well below the CLI's stalled-send
# diagnostic, then re-read exported progress before spending more gold.
# Gold kept in reserve so a rumor batch never spends the character dry; the batch
# size adapts to whatever is affordable above it. Below this, top up by mining.
# A descent block from one bad landing must not ratchet the bot upward forever:
# besides clearing on a level-up, it expires after this many decisions.
DESCENT_BLOCK_DECISIONS = 200
# A reconnect can begin on the downstairs because the one-shot launcher and
# long-lived follower hand off at a waiting turn.  It should step away before
# reusing that stair, but must re-arm well before cli.py's confined-cell loop
# fail-safe (40 decisions).  Hazardous landings still use the full cooldown.
RESUME_DESCENT_BLOCK_DECISIONS = 16

# Expected raw HP restored by the HP-recovery potions (HEAL_POTION_SVALS).
# Healing and *Healing* are fixed in quaff-effects.cpp; Life restores to full
# and is therefore capped dynamically by the current missing HP.  Cure Light
# and Cure Serious Wounds are no HP recovery (owner 2026-11-07, OQ-7).  Cure
# Critical Wounds (6d8) is none either (owner 2026-11-03) except where an
# approved quest strategy names it as its heal potion (QUEST_14,
# _quest_floor_heal_svals): only that path ever offers sval 36 here.
HEAL_POTION_EXPECTED_HP = {36: FIXED_QUEST_CURE_CRITICAL_HP, 37: 300, 38: 1200}
TELEPORT_SCROLL_SVALS = frozenset({9, 10})  # teleport, teleport level
# The scrolls a worn NO_TELE piece makes the game refuse (phase door, teleport,
# teleport level): _anti_teleport_takeoff_key.
RELOCATION_SCROLL_SVALS = frozenset({SV_SCROLL_PHASE_DOOR, *TELEPORT_SCROLL_SVALS})
ANTI_TELEPORT_TAKEOFF_GOAL = "escape-anti-teleport-takeoff"
ANTI_TELEPORT_TAKEOFF_REASON = "escape:take-off-anti-teleport"


# Food svals that actually nourish (rations/biscuits/…); lower svals are mushrooms.


class ExplorationGoalKind(str, Enum):
    VISIT = "VISIT"
    FRONTIER = "FRONTIER"
    WINDOW_EDGE = "WINDOW_EDGE"




@dataclass(frozen=True)
class ExplorationGoalIdentity:
    kind: ExplorationGoalKind
    position: Position
    evidence_signature: tuple[int, bool, bool, bool, int]


from hengbot.policy_navigation import NavigationMixin
from hengbot.policy_combat import CombatMixin
from hengbot.policy_quest import QuestMixin
from hengbot.policy_equipment import EquipmentMixin
from .policy_home import HomeMixin
from .policy_shop import ShopMixin
from .policy_town import OBSERVE_AND_LEAVE_REASON, TownMixin, _town_fact_views
from .policy_observation import ObservationMixin



def _finale_forbids_rest(policy, snapshot) -> bool:
    """angband_finale_battle.forbids_rest (imported at call time: an import cycle)."""
    from hengbot import angband_finale_battle
    return angband_finale_battle.forbids_rest(policy, snapshot)

def skill_exp_training_worn(snapshot: Snapshot) -> tuple[bool, bool]:
    """(a weapon in each hand, a shield in a hand): what makes the two-weapon / shield
    skill_exp grow (cmd-attack.cpp, MonsterAttackPlayer::gain_armor_exp)."""
    hands = [item for item in snapshot.equipment if item.slot in ("main_hand", "sub_hand")]
    two_weapons = len(hands) == 2 and all(
        TVAL_DIGGING <= item.tval <= TVAL_SWORD for item in hands)
    return two_weapons, any(item.tval == TVAL_SHIELD for item in hands)


class HengbotPolicy(TownVisitAttributes, ObservationMixin, TownMixin, TownArbiterMixin, ShopMixin, HomeMixin, EquipmentMixin, QuestMixin, PolicyHelpersMixin, CombatMixin, NavigationMixin, SupplyMixin, FundraisingMixin, IdentificationMixin, CalibrationMixin):
    """Goal-seeking policy: survive, gain levels, and keep descending.

    Every decision resolves to a single, side-effect-safe key (a movement
    digit, ``>``/``<`` while standing on stairs, or a wait). None of them opens
    a sub-prompt, so the snapshot/keypress lockstep is never broken.
    """

    def __init__(
        self,
        town_map: "TownMap | None" = None,
        town_maps: "dict[int, TownMap] | None" = None,
        wilderness_map: "WildernessMap | None" = None,
        dungeon_knowledge: "dict[int, DungeonInfo] | None" = None,
        monrace_knowledge: "dict[int, MonraceKnowledge] | None" = None,
        damaging_terrain_ids: frozenset[int] | None = None,
        damaging_terrain_elements: dict[int, str] | None = None,
        deep_damaging_terrain_ids: frozenset[int] | None = None,
        los_only_terrain_ids: frozenset[int] | None = None,
        stone_terrain_ids: frozenset[int] | None = None,
        walkable_unprojectable_terrain_ids: frozenset[int] | None = None,
        quest_knowledge: "dict[int, QuestInfo] | None" = None,
        quest_strategies: "dict[int, StrategyProfile] | None" = None,
        home_disposal_state: HomeDisposalState | None = None,
        exploration_ledger_path: Path | None = None,
        baseitem_costs: dict[tuple[int, int], int] | None = None,
    ) -> None:
        # A pre-loaded static town layout (lib/edit/towns) the bot may know in
        # advance, like a returning player — used to route across a dark town to a
        # store without the emitter revealing anything the player cannot see.
        self._town_map = town_map
        self._town_maps = dict(town_maps or {})
        self._wilderness_map = wilderness_map
        if town_map is not None:
            self._town_maps.setdefault(0, town_map)
        # Static dungeon depth/level facts (lib/edit/DungeonDefinitions), also prior
        # knowledge — used to recall into a level-appropriate dungeon when the main
        # one is too deep to loot. See _pick_alternate_dungeon.
        self._dungeon_knowledge = dungeon_knowledge or {}
        self._monrace_knowledge = monrace_knowledge or {}
        self._damaging_terrain_ids = damaging_terrain_ids or frozenset()
        self._damaging_terrain_elements = damaging_terrain_elements or {}
        self._deep_damaging_terrain_ids = deep_damaging_terrain_ids or frozenset()
        # Seen through but stopping a projection (glass): the player's own reach.
        self._los_only_terrain_ids = los_only_terrain_ids or frozenset()
        # What Stone to Mud melts (sealed_pocket ``melts``), and the walkable terrain the
        # player's own projection stops on (a tree: ``_stops_player_projection``).
        self._stone_terrain_ids = stone_terrain_ids or frozenset()
        self._walkable_unprojectable_terrain_ids = walkable_unprojectable_terrain_ids or frozenset()
        self._quest_knowledge = quest_knowledge or {}
        self._quest_strategies = quest_strategies or {}
        # The instance's strategy profile (strategy_profile.for_run, set by cli): read-only
        # configuration, e.g. the fixed quests this instance skips.
        self._instance_profile = strategy_profile.policy_default()
        self._baseitem_costs = dict(baseitem_costs or {})
        self._look_floor_items: dict[Position, tuple[InventoryItem, ...]] = {}
        self._look_floor_object_counts: dict[Position, int] = {}
        self._look_floor_key: tuple[int, int, int] | None = None
        self._look_probe_inflight = False
        self._posting_refusal_probe: tuple[str, OwnerProgressCore] | None = None
        self._last_policy_progress_core: OwnerProgressCore | None = None
        self._quest_navigators: dict[int, QuestFloorNavigator] = {}
        self._quest_strategy_visible_never_move: dict[int, set[int]] = {}
        self._quest_strategy_defeated_never_move: dict[int, set[int]] = {}
        self._quest_strategy_visible_targets: dict[
            int, set[tuple[int, int, int]]
        ] = {}
        self._quest_strategy_cleared_targets: dict[
            int, set[tuple[int, int, int]]
        ] = {}
        self._quest_strategy_pending_recovery: dict[int, dict[str, object]] = {}
        self._q34_opening_door_attempts = 0
        self._q34_final_door_attempts = 0
        self._q34_sequence_door_attempts: dict[Position, int] = {}
        self._quest_final_target_last_seen: dict[int, Position] = {}
        self._quest_strategy_visible_target_names: dict[int, dict[tuple[int, int, int], str]] = {}
        self._quest_strategy_throw_exp: dict[int, tuple[tuple[int, int, int], int]] = {}
        self._quest_strategy_recovery_claims: dict[
            int, set[tuple[object, ...]]
        ] = {}
        self._quest_strategy_recovery_pickup_prepared: tuple[
            int, Position, tuple[int, tuple[int, ...]]
        ] | None = None
        self._quest_strategy_recovery_pickup_prepared_key: str | None = None
        self._quest_strategy_recovery_pickup_posted: tuple[
            int, Position, tuple[int, tuple[int, ...]]
        ] | None = None
        self._q2_blue_recovery_perceived: set[Position] = set()
        self._quest_strategy_initial_hold_turns: dict[int, int] = {}
        self._quest_strategy_surveyed_placements: dict[int, set[Position]] = {}
        self._quest_strategy_sweep_rounds: dict[int, int] = {}
        self._quest_strategy_opening_phase: dict[int, int] = {}
        self._quest_strategy_hold_positions: dict[int, Position] = {}
        self._quest_strategy_post_wave_light_attempted: set[int] = set()
        self._quest_light_attempted: set[tuple[tuple[int, int, int], Position]] = set()
        self._q2_phase_light_attempted: set[tuple[object, ...]] = set()
        self._quest_light_areas_read: set[tuple[tuple[int, int, int], str]] = set()
        self._q2_phase_visited_goals: set[
            tuple[tuple[int, int, int], int, Position, Position]
        ] = set()
        self._q2_phase_route_targets: dict[
            tuple[tuple[int, int, int], int, Position], Position
        ] = {}
        self._q2_phase_last_move: tuple[
            tuple[int, int, int], int, Position, Position
        ] | None = None
        self._q2_phase_step_failures: Counter[
            tuple[tuple[int, int, int], int, Position, Position]
        ] = Counter()
        self._q2_phase_blocked_steps: dict[
            tuple[tuple[int, int, int], int], set[Position]
        ] = {}
        self._q2_speed_attempted: set[int] = set()
        self._q2_surveyed_placements: set[Position] = set()
        self._q2_residual_surveyed_races: set[int] = set()
        self._q2_final_patrol_visited: set[Position] = set()
        self._q2_final_patrol_target: Position | None = None
        self._q2_breeder_last_seen: Position | None = None
        self._q2_breeder_last_seen_floor: tuple[int, int, int] | None = None
        self._q2_cleared_races: set[int] = set()
        self._q2_breach_attempts = 0
        self._q2_breach_complete = False
        self._q2_blue_recovery_complete = False
        self._q2_ammo_recovery_floor: tuple[int, int, int] | None = None
        # Map-based Q2 progress reconstruction is valid only when the first
        # observation of this policy process is already on Q2.  A normal
        # town-to-quest transition sees the fixed quest map as known too, so
        # applying reconnect recovery there would skip the opening/light and
        # gremlin phases.
        self._q2_reconnect_recovery_floor: tuple[int, int, int] | None = None
        self._home_disposal = home_disposal_state or HomeDisposalState.in_repo()
        self._home_disposal_pass = False
        self._home_disposal_seen_pages: set[tuple[tuple[str, str, int, int], ...]] = set()
        self._home_disposal_candidates: dict[tuple[str, int, int], HomeDisposalCandidate] = {}
        self._home_capacity_observation = None
        self._home_full_relief = None
        self._home_full_refused = False
        self._home_full_retry_deposits = None
        self._home_history_inflight: tuple[str, tuple[str, int, int], int, int] | None = None
        self._saw_dungeon_recall = False
        self._dive_dungeon: int | None = None  # dungeon id of the dive in progress
        self._dive_start_recall_depth: int | None = None
        self._dive_loot = 0  # acquisitions of the current dive (dive_haul)
        self._dive_kept_loot = 0  # the last judged dive's kept acquisitions (dive_haul)
        self._alternate_dive_floor = None  # dive_floor: (dungeon, target depth) of the switch
        self._dive_start_units = None  # dive_haul: carried units by kind at the dive's start
        self._dive_pack_units = None  # dive_haul: carried units by kind on the board before
        self._dive_acquisitions = Counter()  # dive_haul: kind -> boards it rose on
        self._dive_start_stacks = None  # dive_haul: pack stacks by kind at the dive's start
        self._dive_emergencies = 0  # escapes counted on the current floor (escape_count)
        self._dive_escapes_total = 0  # escapes counted on the current dive (over_extension)
        self._floor_escape_causes: list[dict] = []  # each counted escape's causes (escape_count)
        self._floor_unjudged_escapes = 0  # this floor's escapes on a climb floor (escape_count)
        self._escape_cause_board: dict = {}  # the causes of the board being decided
        self._target_empty_dives = 0  # consecutive over-extended dives of the target
        # How many dives of that streak were guardian-kit-insufficient bounces.
        # Restored checkpoints predating it read 0 (getattr), i.e. the streak is
        # judged as ordinary over-extension.
        self._guardian_bounce_dives = 0
        # Whether the current dive's return began on a blocked guardian floor
        # (restored checkpoints read False through getattr: not counted).
        self._dive_guardian_return = False
        # Whether the depth gate let the worn kit onto the floor below the dive's landing on a
        # board of the current dive (the no-depth-progress count, coordinator 2026-11-30).
        self._dive_next_floor_allowed = True
        # Loot is useful, but it is not dungeon progression.  Keep a separate
        # leash for repeated Recall expeditions that never raise that dungeon's
        # saved landing depth; otherwise a few trivial pickups can keep the bot
        # farming the same blocked floor forever.
        self._no_depth_progress_dives = 0
        self._alternate_lease = 0  # dives the over-extension switch lasts (alternate_lease)
        self._alternate_dives = 0  # finished dives of the leased switch so far
        # Whether the depth gate may have made the leased switch (alternate_lease.GATED).
        self._alternate_lease_gated: bool | None = False
        self._last_overextended_depth = 0  # recall depth we could not loot at
        self._alternate_dungeon: int | None = None  # switched-to level-fit dungeon
        # Display-only (spectator, #47): why _alternate_dungeon was switched to.
        # Set at every assignment of the alternate; no decision reads it.
        self._alternate_dungeon_reason: str | None = None
        # The switch's restart record (alternate_dungeon_record); the CLI
        # points the path beside the decision log.
        self._alternate_dungeon_record_path = None
        self._alternate_dungeon_record = None
        # _pending_recall_dungeon_id lives in town_visit.FloorHolds (stage 3-2b).
        # Owner 2026-11-08: a refused global map walks off the wilderness
        # tile's edge (_wilderness_survival_key / _wilderness_edge_key).
        self._wilderness_global_refused = False
        self._wilderness_edge_last_position: Position | None = None
        self._wilderness_edge_tries: dict = {}
        # destination, command turn, and pre-read stack count.  JSON snapshots
        # can redraw several times at the same game turn before ``recalling`` is
        # exported; without an issue watch each stale redraw consumes another
        # Word of Recall scroll.  The watch lives in town_visit.FloorHolds.
        # The Rod of Recall the armed town read zapped (None: a scroll was read).
        self._town_recall_issue_rod: InventoryItem | None = None
        # Whether this town visit already cancelled a recall as unready (the
        # read/cancel class bound) lives in town_visit.FloorHolds.
        # A repetition fallback recall is the sole sanctioned exception to
        # ordinary town departure readiness.  Keep its ownership explicit so
        # the readiness cancel path cannot fight the cycle breaker's read.
        self._emergency_recall_sanctioned = False
        # floor, command turn, and pre-read stack count.  Dungeon recalls can
        # produce the same stale/interleaved recalling=False snapshots as town
        # recalls.  Without a transaction watch the latched return reads a new
        # scroll on each redraw, repeatedly restarting/cancelling the command
        # until the process loop detector stops the bot.
        self._dungeon_recall_issue_watch: tuple[
            tuple[int, int, int], int, int
        ] | None = None
        # Emergency scroll commands can be followed by an exact stale snapshot
        # after the CLI's duplicate retry interval.  Reissuing the same read on
        # that board spends a second escape scroll and also double-counts one
        # hazard as two emergencies.  Track the command until turn/item/position
        # state proves whether Hengband accepted it.
        self._emergency_consumable_issue_watch: tuple[
            tuple[int, int, int], int, Position, tuple[str, int, int], int, str
        ] | None = None
        # A fresh policy process can attach while a town recall is already
        # active. Its empty Home/equipment catalog is not evidence that the
        # established recall became unsafe; preserve that engine-owned action.
        self._startup_town_recall = False
        # Idle-item tracking: an item carried but never used (consumed or wielded)
        # across several dives is dead weight to stash at home. See UNUSED_DIVE_LIMIT.
        self._item_idle_dives: dict[tuple[str, int, int], int] = {}
        self._dive_used_sigs: set[tuple[str, int, int]] = set()
        self._prev_inv_counts: dict[tuple[str, int, int], int] = {}
        self._char_dump_done_this_visit = False  # wrote a pre-dive character dump?
        # The pre-dive dump is for the human; --dump-interval-seconds 0 turns it off
        # with the periodic dumps (headless soak games do not answer its file prompt).
        self._departure_dump_enabled = True
        # An unidentified lantern hides its fuel. Refill it exactly once before
        # departure, then let the ordinary oil ledger replace the spent flask.
        self._unknown_lantern_departure_refilled = False
        self._periodic_dump_requested = False
        self._periodic_save_requested = False
        self._shopping_stuck = False  # gave up an unreachable store approach this visit
        self._shop_approach_stuck_count = 0  # oscillating-approach turns without arriving
        self._shop_approach_stuck_store = None
        self._shop_approach_previous_origin = None
        self._staged_shop_approach = None
        self._pending_shop_approach = None
        # Town stores are fixed landmarks.  Try Hengband's native travel command
        # once per approach; if it stops short, retain that goal here and finish
        # with the existing one-step pathfinder instead of retrying forever.
        # One deliberate store trip has one owner and lifecycle.  Compatibility
        # accessors below expose the old diagnostic names without retaining
        # independent ownership facts.
        # The arbiter owns the store visit; the mixin exposes compatibility
        # accessors for the policy's existing lifecycle producers.
        self._cross_decision_latches: dict[str, CrossDecisionLatch] = {
            "_store_visit": CrossDecisionLatch(
                "store-router",
                "_release_invalid_store_visit",
                release_sites=("_close_store_visit",),
            )
        }
        self._store_visit_last_closed: StoreVisit | None = None
        self._store_visit_pending_goal: Position | None = None
        self._store_entry_failed_owner: int | None = None
        self._store_entry_wait_owner: int | None = None
        self._store_entry_wait_key: str | None = None
        self._store_entry_wait_turn: int | None = None
        self._store_entrance_step_off: tuple[int, int, Position] | None = None
        # A store-entry command becomes outstanding only after the CLI confirms
        # that it was posted.  The next snapshot observes its result;
        # store=None is a failed entry, including at the unchanged entrance.
        # Shared progress tracker for every native-travel leg (stores, Home and
        # the dungeon entrance): the current goal, the best distance seen for
        # it, and how many issues brought no progress. See _town_travel_key.
        self._descent_target_goal: Position | None = None
        # _town_travel_state, _town_travel_fallback, _town_hunt_target and the
        # other town hold flags live in town_visit.TownHolds (stage 3-2a).
        self._digger_wield_attempts = 0  # consecutive un-taking digging-tool wields
        # Consecutive mining runs that left their floor without the digger (unwieldable_digger).
        self._unwieldable_digger_runs = 0
        # (floor, asker's reason) of a digger swap whose combat hand is stripped and whose digger
        # is not worn yet (mining_loadout.swap_in_progress)
        self._digger_swap: tuple | None = None
        self._equipment_mutation = EquipmentMutationExecutor()
        self._equipment_mutation_result = EquipmentMutationResult(None)
        self._equipment_mutation_observed_changes = 0
        self._equipment_mutation_post_commit: tuple[str, str] | None = None
        self._pending_mutation_report: str | None = None
        # The board the equipment executor's fruitless count last saw.
        self._equipment_mutation_counted_board = None
        self._hunt_progress_floor: tuple[int, int, int] | None = None
        self._hunt_progress: dict[tuple[int, int, Position], dict[str, int]] = {}
        self._hunt_target_identities: dict[int, tuple[int, int, Position]] = {}
        self._hunt_cooled_targets: set[tuple[int, int, Position]] = set()
        self._hunt_cooling_exempt_targets: set[tuple[int, int, Position]] = set()
        self._pending_hunt_report: str | None = None
        self._mining_combat_contact_streak = 0
        self._mining_threat_free_streak = 0
        self._swarm_distance_floor: tuple[int, int, int] | None = None
        self._swarm_previous_distances: dict[int, tuple[int, Position]] = {}
        # Consecutive in-town decisions spent wielding only a digging tool (no combat
        # weapon). The pre-recall weapon check blocks a dive until this clears (weapon
        # re-armed) or hits WEAPON_BLOCK_LIMIT (own no weapon → dive anyway).
        self._weapon_block_streak = 0
        # Page signatures already inspected while searching the Home for a
        # combat weapon. Home only exposes its current page in each snapshot;
        # Space advances a page and seeing a signature twice means we wrapped.
        self._home_rearm_seen_pages: set[tuple[tuple[str, str, int, int], ...]] = set()
        self._home_digger_seen_pages: set[
            tuple[tuple[str, str, int, int], ...]
        ] = set()
        self._home_quest_launcher_seen_pages: set[
            tuple[tuple[str, str, int, int], ...]
        ] = set()
        # Normal Home processing has the same paged view. Do not treat an empty
        # current page as completion and recall while later pages still contain
        # equipment that needs identification or comparison.
        self._home_processing_seen_pages: set[
            tuple[tuple[str, str, int, int], ...]
        ] = set()
        self._visit_counts: Counter[Position] = Counter()
        self._exploration_ledger = ExplorationLedger(exploration_ledger_path)
        self._probed_frontiers: set[Position] = set()
        self._floor_key: tuple[int, int, int] | None = None
        # Hengband does not mark dark floor permanently, so walked corridors can
        # disappear from later nearby_grids snapshots. Retain the last terrain
        # observation for this floor visit; dynamic occupancy is stripped below.
        self._remembered_grid_region: (
            tuple[int, int, int, int, int, int, bool] | None
        ) = None
        self._remembered_grids: dict[Position, GridState] = {}
        self._remembered_grid_signatures: dict[Position, tuple] = {}
        self._remembered_grid_sources: dict[Position, GridState] = {}
        # How many merges changed the map memory (map_memory_record's write mark).
        self._remembered_grid_revision = 0
        # The last known town id the routing terrain was learned in (see
        # _with_grid_memory); None until a board of a known town arrives.
        self._terrain_town_id: int | None = None
        # Region-local town facts are updated from emitted cells. Missing cells
        # retain their last known value, which is essential for unlit towns.
        self._town_fact_region: tuple[int, int, int, int, int, int, bool] | None = None
        self._town_store_positions: dict[int, set[Position]] = {}
        self._town_emitted_entrances: set[Position] = set()
        # Shape metadata can flicker between interleaved surface snapshots.
        # Retain disclosed entrance cells independently until the town visit
        # actually ends, so that flicker cannot authorize a stay on a door.
        self._town_visit_entrances: set[Position] = set()
        self._town_entrance_cache: frozenset[Position] | None = None
        self._town_fact_snapshot: Snapshot | None = None
        # Predicate results are valid only for one merged decision snapshot.
        self._map_predicate_snapshot: Snapshot | None = None
        self._decision_input_snapshot: Snapshot | None = None
        self._fixed_quest_offers: frozenset[int] = frozenset()
        # Derived only for the current public decision.  Each identity entry
        # holds its Snapshot reference so a recycled id can never hit.
        self._fixed_quest_offer_cache: dict[
            int, tuple[Snapshot, frozenset[int]]
        ] = {}
        self._fixed_quest_head_cache: dict[
            int, tuple[Snapshot, QuestState | None]
        ] = {}
        self._equipment_departure_cache_token: tuple[int, int] | None = None
        self._equipment_departure_cache_value = False
        # (decision_sequence, board, preparation): the decision's one read.
        self._equipment_departure_preparation_memo = None
        # (decision_sequence, board, needs) of the last claims evaluation.
        self._decision_claim_needs = None
        self._hazard_cache: dict[Position, bool] = {}
        self._town_border_cache: dict[Position, bool] = {}
        self._last_position: Position | None = None
        self._recent: deque[Position] = deque(maxlen=EXTENDED_STUCK_WINDOW)
        self._osc_positions: deque[Position] = deque(
            maxlen=EXTENDED_STUCK_WINDOW
        )
        self._explore_path: list[Position] = []
        # Stage 2 observational state: selectors do not read either field.
        self._explore_goal_identity: ExplorationGoalIdentity | None = None
        self._explore_path_outcome: ExplorationPathOutcome | None = None
        # A one-step explore route is consumed before the next snapshot can
        # confirm arrival. Remember its origin until then; failures from several
        # different adjacent cells retire a goal without pretending it was
        # visited. Terrain/occupancy changes revive the coordinate.
        self._pending_one_step_explore: (
            tuple[Position, Position, tuple[int, bool, bool, bool, int]] | None
        ) = None
        self._one_step_explore_failures: dict[Position, set[Position]] = {}
        self._one_step_explore_signatures: dict[
            Position, tuple[int, bool, bool, bool, int]
        ] = {}
        self._unenterable_explore_goals: dict[
            Position, tuple[int, bool, bool, bool, int]
        ] = {}
        # Cells from which the material-engagement gate deliberately retreated.
        # Generic exploration/hunting must not immediately route back onto them.
        # Two owners contribute members: the engagement/status-threat retreat
        # logic (via _claim_engagement_avoid_cells, tracked in
        # _engagement_owned_avoid_cells) and the warning-grid latch below.
        # Only the warning owner ever withdraws cells, and it may never remove
        # another owner's claim (see _refresh_warning_avoidance).
        self._engagement_avoid_cells: set[Position] = set()
        self._engagement_owned_avoid_cells: set[Position] = set()
        # The threat tiers' decided side per monster for this floor visit (owner 2026-11-08
        # 「境に余裕を持たせる」, threat_tiers.decided); created on the first reading.
        self._threat_tier_memory = None
        # The rest slot's ESP tier decided first on this floor (esp_tier_hold).
        self._esp_tier_hold = None
        # Floor-visit memory for monsters whose blows can paralyze. Both
        # stationary and moving threats retain their last observed cell while
        # unseen, and observation of that cell without the monster retires it.
        self._paralyzer_avoid_cells: set[Position] = set()
        self._remembered_paralyzers: dict[
            Position, bool | tuple[bool, int]
        ] = {}
        # Grids whose entry a TR_WARNING prompt refused (this floor).  Injected
        # into _engagement_avoid_cells every decision — the same hard weight as
        # a lethal-danger cell — until the supply ledger is entirely exhausted,
        # at which point the user-sanctioned forced walk (direction key + 'y')
        # is the only remaining way off the situation.
        self._warning_refused_cells: set[Position] = set()
        # The single walk issued by the previous decision, so the warning
        # prompt reported by the NEXT snapshot can be attributed to the grid
        # that was being entered: (decision_sequence, floor_key, origin, step).
        self._warning_step_pending: (
            tuple[int, tuple[int, int, int], Position, Position] | None
        ) = None
        # Grids warned for a trap, with the searches spent on each (this floor;
        # trap_warning).
        self._trap_warning_cells: dict[Position, int] = {}
        # Both collections' restart record (warning_cell_record); the CLI
        # points the path beside the decision log.
        self._warning_cell_record_path = None
        self._warning_cell_record = None
        self._warning_cell_record_read = False
        self._warning_prompt_stops_decision = False
        # Per-decision grid indexes (y, x) tuples: floor we can walk onto,
        # closed doors we can open, and all currently-known tiles. Rebuilt each
        # decision so the hot BFS loops use set lookups instead of dict access
        # and Position allocation (the full-map snapshot is ~10k tiles).
        self._floor_t: set[tuple[int, int]] = set()
        self._door_t: set[tuple[int, int]] = set()
        self._rubble_t: set[tuple[int, int]] = set()
        self._marked_t: set[tuple[int, int]] = set()
        self._remembered_floor_t: set[tuple[int, int]] = set()
        self._remembered_door_t: set[tuple[int, int]] = set()
        self._remembered_rubble_t: set[tuple[int, int]] = set()
        self._remembered_wall_t: set[tuple[int, int]] = set()
        self._remembered_known_t: set[tuple[int, int]] = set()
        self._remembered_marked_t: set[tuple[int, int]] = set()
        self._emitted_t: frozenset[tuple[int, int]] = frozenset()
        self._window_edge_goals: set[Position] = set()
        self._window_edge_fallback_pending = False
        self._remembered_downstairs: set[Position] = set()
        self._remembered_upstairs: set[Position] = set()
        self._remembered_entrances: set[Position] = set()
        # Diagnostic only: the latest predicate that declined a remembered
        # descent. It is surfaced by the flight recorder and never read by play.
        self._descent_refusal_reason: str | None = None
        # Diagnostic only: evidence from the latest in-store selector pass.
        # Gameplay never reads this field.
        self._shop_selector_diagnostics: dict[str, object] = {}
        # Result-level town procurement invariant.  This is diagnostic state,
        # but unlike the older in-store selector record it is written at the
        # public decision seam and therefore also covers approach/entry pages.
        self._town_progress_invariant_defect: dict[str, object] = {}
        # Result-level progress is measured across decisions, not inferred from
        # one step alone.  Reusing the established town-cycle window keeps a
        # returned walk productive only while its durable state is net-new.
        self._town_progress_fingerprint_history: deque[tuple[object, ...]] = deque(
            maxlen=TOWN_CYCLE_WINDOW
        )
        self._town_progress_last_fingerprint: tuple[object, ...] | None = None
        # The town visit owns its per-arrival state (structure stage 3-1); the
        # former attribute names forward to it (town_visit.TownVisitAttributes).
        self._town_visit = TownVisit()
        # A stair command is verified by the following snapshot. Hengband rejects
        # a stair key without spending a turn, which gives stronger evidence than
        # ordinary navigation stalls that remembered terrain is a phantom.
        self._pending_stair_command: (
            tuple[str, tuple[int, int, int], Position, int, Snapshot] | None
        ) = None
        self._stair_observation_waits = 0
        self._stair_rejection_strikes: Counter[tuple[str, Position]] = Counter()
        self._unverified_stairs: set[tuple[str, Position]] = set()
        self._known_treasure: set[Position] = set()
        self._treasure_target: Position | None = None
        # Bumping an unseen wall marks it so Hengband will accept the following
        # tunnel command. Bound stale-emitter retries with DIGGER_WIELD_LIMIT.
        self._mining_mark_bumps: Counter[Position] = Counter()
        self._mining_unmarkable_grids: set[Position] = set()
        # Consecutive stalled (oscillating) turns while mining. Digging toward a
        # walled-off vein keeps the player on one tile, so this bounds how long we
        # claw at an unreachable vein before giving up and ascending — WITHOUT ever
        # spending a scarce Teleport/Recall scroll to relocate (survival escapes are
        # handled upstream). Kept below the harness loop window so we self-abort first.
        self._mining_stall_turns = 0
        self._mining_route_visits: Counter[Position] = Counter()
        self._mining_navigation_visits: Counter[Position] = Counter()
        self._mining_oscillation_retargets = 0
        # Two-phase mining (user design): after each detection read, SWEEP the
        # detected area first (explore -> approaches become walkable), then
        # collect every distance-1 vein until none qualify. Veins whose walk
        # keeps failing go into the dropped set — _observe re-adds any grid that
        # still shows gold on every observation, so without this persistent
        # exclusion "skip to the next vein" silently retries the same one until
        # a revisit limit ends the whole floor with most treasure uncollected.
        self._mining_sweep_done = False
        self._mining_viability_pending_floor: tuple[int, int, int] | None = None
        self._mining_sweep_steps = 0
        self._mining_sweep_no_progress = 0
        self._mining_sweep_revealed_grids = 0
        self._mining_sweep_goal: Position | None = None
        self._mining_sweep_goal_distance: int | None = None
        self._mining_sweep_escape_pairs: deque[
            tuple[Position, Position]
        ] = deque(maxlen=3)
        self._mining_swept_dead_targets: set[Position] = set()
        # Chest pipeline: position of the dropped chest and the per-phase key
        # budgets already spent (search/disarm/open). None = no chest placed.
        self._chest_position: Position | None = None
        self._chest_phase_counts: dict[str, int] = {}
        self._chest_drop_origin: Position | None = None
        self._chest_drop_chest_count: int | None = None
        # (decision sequence, game turn, key) of the posted drop, and the drops
        # that never reached the game on this floor (policy_identification).
        self._chest_drop_posting: tuple[int, int, str | None] | None = None
        self._chest_drop_unconfirmed = 0
        self._chest_collecting = False
        self._chest_preopen_objects: dict[Position, tuple[int, int]] | None = None
        self._processed_chest_positions: set[Position] = set()
        # Known-grid high-water mark at the moment the sweep latched done. A
        # tapped-out RESUME must show the map grew past this (mining exposed
        # new floor); resuming on mere frontier existence re-runs the exact
        # sweep that just dead-ended (live: a done→resume macro-cycle bounced
        # a junction until the loop guard killed the bot). 0 = no evidence
        # recorded (fresh process/floor) → resume stays permitted.
        self._mining_grids_at_sweep_done = 0
        self._mining_dropped_veins: set[Position] = set()
        self._mining_veins_collected = 0
        self._mining_veins_dropped = 0
        self._mining_target_distance: int | None = None
        self._mining_target_revealed_grids = 0
        self._mining_target_collected = 0
        # Gold when scavenge mode was last entered — the scavenge->prepare
        # transition re-checks latched stores only if gold actually rose.
        self._scavenge_entry_gold = 0
        # The town-repetition detector state (TOWN_CYCLE_WINDOW) lives in
        # town_visit.TownHolds.
        self._town_visit_ledger = TownVisitLedger()
        # Terminal admission (town_terminal): the per-decision verdict memo
        # and the admission rows of the current decision.
        self._terminal_admission_memo = None
        self._terminal_town_travel = None
        self._terminal_town_recall_read = False
        self._terminal_store_sale = None
        self._terminal_home_take = None
        self._terminal_equipment_command = None
        self._terminal_item_command = None
        self._terminal_blocked_recall = None
        self._decision_terminal_admissions = []
        # The maximum existing Home bound is installed once per town epoch.
        # Ordinary route bounds may stop earlier; no optimizer/session rebuild
        # can replenish this physical-visit budget.
        self._home_visit = HomeVisitExecutor(HOME_VISIT_LIMIT)
        self._pending_home_visit_report: str | None = None
        self._home_route_refusal: dict[str, object] | None = None
        self._home_route_refusal_sequence: int | None = None
        self._town_was_in_town = False
        self._town_visit_epoch: int | None = None
        self._observed_town_id: int | None = None
        # The town cycle, the departure commitment, the restock suppression,
        # the errand plan and the terminal four-slot pack certificate (accepted
        # only after the productive town pipeline declined every action for
        # that exact inventory) live in town_visit.TownHolds (stage 3-2a).
        self._known_loot: set[Position] = set()
        self._loot_target: Position | None = None
        self._deferred_loot: set[Position] = set()
        self._unseen_deferred_loot: set[Position] = set()
        self._unseen_last_hit_floor: tuple[int, int, int] | None = None
        self._unseen_last_hit_turn: int | None = None
        self._unseen_loot_direction: tuple[int, int] | None = None
        self._safety_deferred_loot: set[Position] = set()
        # Of the deferred positions, the ones the navigation ledger expired
        # (blocker "navigation-ledger:loot"), and positions that already used
        # their one relocation/recall rearm budget. Both are per floor visit.
        self._nav_ledger_deferred_loot: set[Position] = set()
        self._loot_ledger_rearmed: set[Position] = set()
        self._loot_safety_rearmed: set[Position] = set()
        # The loot target this decision's own loot walk stepped toward (_loot_step): the
        # navigation ledger charges a committed loot goal only on the board after its walk.
        self._loot_walked_target: Position | None = None
        self._loot_defer_blocker: str | None = None
        self._pending_loot_pickup: tuple[tuple[int, int, int], Position, int] | None = None
        self._multiplier_target: Position | None = None
        self._multiplier_target_grace = 0
        self._probe_counts: Counter[tuple[int, int]] = Counter()
        self._dark_goal_counts: Counter[tuple[int, int]] = Counter()
        self._dark_route: list[Position] = []
        self._dark_route_goal: Position | None = None
        self._dark_route_expected: Position | None = None
        self._floor_trap_disarm_attempts: Counter[tuple[int, int]] = Counter()
        self._door_attempts: Counter[tuple[int, int]] = Counter()
        self._fundraising_upstairs_door_attempts: Counter[tuple[int, int]] = Counter()
        self._blocked_doors: set[tuple[int, int]] = set()
        self._last_dig_signature: tuple[tuple[int, int], int] | None = None
        self._rejected_dig_attempts = 0
        self._blocked_rubble: set[tuple[int, int]] = set()
        self._search_counts: Counter[tuple[int, int]] = Counter()
        self._wall_search_counts: Counter[tuple[int, int]] = Counter()
        # Unknown tiles we probed to the limit and concluded are unrevealable
        # walls; they must stop counting as "unexplored neighbour" or the floor
        # tile beside them stays a permanent frontier and we oscillate toward it.
        self._blocked_unknown: set[tuple[int, int]] = set()
        self._rest_count = 0
        # Last detected-threat rest tiering (esp-threat-rest); diagnostic only,
        # rewritten before every read.
        self._esp_threat_assessment: dict | None = None
        # Committed STRONG-tier hunt (floor, indices, floor_hp, speed plan)
        # and the cause that last ended one.
        self._esp_threat_hunt: dict | None = None
        self._esp_threat_hunt_end: str | None = None
        self._last_move_key: str | None = None
        self._last_move_pos: Position | None = None
        self._move_repeat = 0
        self._position_changed = False
        # HP last decision, to notice damage from an attacker we cannot see
        # (a monster in the dark / invisible) — resting through that is fatal.
        self._last_hp: int | None = None
        self._took_damage = False
        self._took_curse_damage = False
        self._took_trap_or_terrain_damage = False
        # A store redraw can repeat the exact pre-purchase state after Hengband
        # has accepted the command.  Do not issue another buy until inventory or
        # gold confirms the first one, or a bounded wait proves it was rejected.
        self._store_buy_inflight: tuple[
            int, tuple[str, int, int], int, int, int, int
        ] | None = None
        # Latest authoritative normal-shop page, consumed only while outside.
        self._shop_observation: tuple[StoreState, int] | None = None
        # In-store shop operations and shelf evidence
        # (SOL-DESIGN-store-reentry-20261003, policy_instore.py).  The switch
        # is the CLI's ``--in-store-shop-ops``; the breaker survives restarts
        # through its sidecar file.
        self._in_store_ops_enabled = False
        self._in_store_breaker: tuple[str, int | None] | None = None
        self._in_store_breaker_path: Path | None = None
        self._in_store_entry_ledger: dict | None = None
        self._in_store_screen_verified: bool | None = None
        self._in_store_shop_fallback: dict | None = None
        self._in_store_shadow_last: dict[int, dict] = {}
        self._in_store_telemetry: dict | None = None
        self._shelf_evidence: dict = {}
        self._shelf_evidence_cache: dict = {}
        self._plan_shadow_pending: dict = {}
        self._plan_shadow_visits: dict = {}
        # Store actions share the decision sequence as a monotonic correctness
        # generation.  A leave owns older store snapshots until the feed shows
        # either the surface or a non-older in-store action generation.
        # A Home entry may dispatch exactly one deposit or withdrawal.  Keep
        # this latched across interleaved surface records until an Escape-owned
        # outside snapshot proves that the visit ended; otherwise a redraw
        # while an item chooser is open can turn a repeated command letter into
        # an unintended pack selection.
        self._emission_occurrences: dict[
            EmissionState, tuple[int, int, str]
        ] = {}
        self._emission_previous_state: EmissionState | None = None
        # Ordinary Home deposits are posted while standing on the entrance tile
        # as one stay/deposit/exit string.  This identifies that special visit
        # until the next outside observation; withdrawals and transaction
        # commands retain their existing in-store prepare/post/observe path.
        # (identity, count before posting, posting turn, newer unchanged pages).
        # A same-turn surface record is part of the composed entry/deposit/exit
        # command, not a negative observation of its effect.
        self._home_atomic_deposit_pending: tuple[
            tuple[tuple[tuple[str, int, int], int, int], ...], None, int, int
        ] | None = None
        self._descent_blocked = False
        self._descent_block_countdown = 0
        self._returning_to_town = False
        # Rev 9.2 (S): the trigger the *running* return began with, set where
        # a return starts and cleared where it ends.  Only the town hold's
        # survival test (``reasons.is_survival``) reads it.
        self._survival_return_trigger: str | None = None
        self._last_return_trigger: str | None = None  # why the last town return began
        self._escape_state = EscapeState()
        self._decision_sequence = 0
        self._departure_block_sequence: int | None = None
        self._acquire_store_visit_attempt: dict[str, object] = {
            "acquire_store_visit_called": False,
            "requested_owner": None,
            "requested_store": None,
            "acquire_result": None,
        }
        self._decision_context: DecisionContext | None = None
        self.decision_attribution = "unregistered"
        # S1 attribution: the register records who owns each decision and the
        # goal it declared.  Setting it to None disables recording entirely,
        # which is how the neutrality pin replays the same boards without it.
        self._town_hold = TownHold.fresh()
        # A restored checkpoint may predate this attribute; readers use
        # getattr(..., False) until its first decision.
        self._crossarea_fundraising_enforced = False
        self._owner_expectations = OwnerExpectationRegistry()
        self._town_turn_arbiter = _new_town_turn_arbiter()
        self._town_inn_accounting = None
        self._unviable_quest_floor: tuple[int, int, int] | None = None
        self._escape_sustain_floor: tuple[int, int, int] | None = None
        self._escape_sustain_active = False
        self._escape_sustain_non_escape_decisions = 0
        self._escape_speed_baseline: int | None = None
        self._escape_speed_attempted = False
        self._escape_haste_seen = False
        self._escape_start_on_threat = False
        self._last_damage_amount = 0
        self._unseen_recall_damage_streak = 0
        self._unseen_retreat_floor: tuple[int, int, int] | None = None
        self._unseen_retreat_direction: tuple[int, int] | None = None
        self._unseen_retreat_target: Position | None = None
        self._unseen_choke_position: Position | None = None
        self._unseen_choke_started_turn: int | None = None
        self._unseen_attack_evidence: str | None = None
        self._unexplained_damage_streak = 0
        # Total HP lost over the current unexplained-damage streak.
        self._unexplained_damage_streak_loss = 0
        # (floor, observed loss, deadline game turn) of a lethal escape the
        # blindness/confusion cure pre-empted; the next readable board owes it.
        self._blind_cure_escape_carry: (
            tuple[tuple[int, int, int], int, int] | None
        ) = None
        # (floor, monster index) of summoners a posted shot or throw may have
        # damaged on this floor: they may hold a counter-attack target.
        self._summoner_counter_targets: frozenset[
            tuple[tuple[int, int, int], int]
        ] = frozenset()
        # Floor of the strong-fight run whose start was handled (a Speed
        # potion quaffed, or haste already shown); None between runs.
        self._strong_fight_speed_floor: tuple[int, int, int] | None = None
        # (floor, turn) of the Teleportation read out of a retreat enclosure.
        self._enclosure_teleport_read: tuple[tuple[int, int, int], int] | None = None
        # Floor of an unseen hit not yet seen by the unseen-attacker retreat
        # (read with getattr: restored checkpoints predate it).
        self._unseen_hit_pending_floor: tuple[int, int, int] | None = None
        # Whether that pending hit landed while the player was blind, and whether
        # every hit behind the armed unseen retreat did (read with getattr).
        self._unseen_hit_pending_blind = False
        self._unseen_retreat_blind_only = False
        # (floor, position, game turn, Teleportation scrolls carried) of a
        # posted Teleportation read whose landing has not been observed yet;
        # read with getattr (restored checkpoints predate it).
        self._teleport_read_watch: (
            tuple[tuple[int, int, int], Position, int, int] | None
        ) = None
        # (floor, positions observed since) the player's own teleport landed
        # on this floor: ``_recent`` entries older than these are the far
        # side of the jump.  Read with getattr (restored checkpoints).
        self._recent_since_teleport: tuple[tuple[int, int, int], int] | None = None
        # (floor, {(index, race_id)}) of status threats already fled from;
        # read with getattr (restored checkpoints predate it).
        self._status_threat_latch: tuple[
            tuple[int, int, int], frozenset[tuple[int, int]]
        ] | None = None

        # threat_prediction results for the CURRENT snapshot, keyed by object
        # identity — see threat_prediction. Bounded; cleared when it fills.
        self._threat_prediction_memo: dict[tuple, dict] = {}
        # Value-keyed aggregate-p95 cache shared across decisions — see
        # _aggregate_ranged_percentile. Bounded; cleared when it fills.
        self._aggregate_ranged_cache: dict[tuple, object] = {}
        # A targeting macro ending in Escape made no observable progress when
        # the same player/grid pair is offered again.  Bound those retries and
        # clear the guard as soon as the player moves.
        self._ranged_target_guard_position: Position | None = None
        self._ranged_target_attempts: dict[int, int] = {}
        # Cursor-targeted fire can fail before launching a projectile (for
        # example when Hengband's target list selects an out-of-range member of
        # a moving pack).  Per-monster HP tracking alone is insufficient because
        # the visible monster index can change every decision.  Remember the
        # ammunition stack offered to the last targeting macro so an unchanged
        # stack bounds failures across the whole pack.
        self._ranged_target_macro_signature: tuple[
            tuple[int, int, int], Position, int, int, int
        ] | None = None
        self._ranged_target_macro_failures = 0
        # Last observed HP for cursor-targeted shots.  Position is deliberately
        # excluded: a monster pacing between two cells is not evidence that a
        # shot landed and must not reset the failed-targeting guard.
        self._ranged_target_signatures: dict[int, int] = {}
        self._emergency_escape_pending = False
        # Once an emergency escape fires, routine return looting stays disabled
        # for the rest of this floor visit even after relocation makes the
        # immediate threat look safe.
        self._emergency_return_active = False
        # Speed-potion state for the currently engaged unique.  The baseline is
        # the speed observed before quaffing; after the bonus expires we may dose
        # again, while a failed command is not blindly repeated forever.
        self._unique_speed_race_id: int | None = None
        self._unique_speed_baseline: int | None = None
        self._unique_speed_attempted = False
        self._unique_speed_was_active = False
        self._unique_combat_committed_race_id: int | None = None
        self._stuck_escape_streak = 0
        # R1 navigation redesign: the shared per-floor-visit target ledger and
        # the mode-independent no-progress invariant (see NAV_NO_PROGRESS_LIMIT).
        self._nav_ledger = NavigationLedger()
        self._nav_stall_count = 0
        self._nav_exhausted = False
        self._nav_escape_steps = 0
        self._nav_known_high = 0
        self._nav_progress_marker: tuple[int, int, int] | None = None
        self._oscillation_outcome_marker: tuple | None = None
        self._combat_outcomes: deque[tuple] = deque(maxlen=COMBAT_OUTCOME_WINDOW + 1)
        self._combat_outcome_floor: tuple[int, int, int] | None = None
        self._combat_fruitful = True
        self._breeder_engagement_floor: tuple[int, int, int] | None = None
        self._breeder_engagement_score = 0
        # The breeder engagement window (breeder_stalemate, owner 2026-11-02).
        self._breeder_engagement_start_count: int | None = None
        self._breeder_engagement_start_turn: int | None = None
        self._breeder_engagement_actions = 0
        self._breeder_engagement_last_turn: int | None = None
        self._breeder_engagement_race: int | None = None
        self._breeder_engagement_killed = False
        # Kill lines of breeders in the window (breeder_stalemate, supervisor 2026-11-30).
        self._breeder_engagement_kills = 0
        self._breeder_attack_sent = False
        self._breeder_last_board = None
        self._choke_engagement_plan: ChokeEngagementPlan | None = None
        # Floor and snapshot turn of the decision that first waited for a
        # detected pack at a reached choke.  Retain an expired episode until an
        # inherited release stimulus occurs so it cannot immediately re-arm.
        self._detected_threat_hold: tuple[tuple[int, int, int], int] | None = None
        # Separate position keeps restored policies with the old two-field
        # timer compatible.
        self._detected_threat_hold_position: Position | None = None
        # The anticipatory retreat's committed goal: floor, the covered cell it
        # chose, and the detected pack it was opened for.  Without it the owner
        # gives the decision back the moment its own step widens the gap, and
        # the next owner walks that step back (alternating owners, 2026-09-23).
        self._detected_threat_route: tuple[
            tuple[int, int, int], Position, frozenset[int]
        ] | None = None
        # A plan is disposable, but fruitless work against the same observed
        # swarm is not.  Values are (spent decisions, high-water outcome marker)
        # and live for the whole floor visit so release/re-plan cannot mint a
        # fresh combat budget.
        self._choke_outcome_floor: tuple[int, int, int] | None = None
        self._choke_outcome_budgets: dict[Position, tuple[int, tuple[int, ...]]] = {}
        self._breeder_choke_attempt_ended_floor: tuple[int, int, int] | None = None
        # The floor and the trigger indices of choke plans the stall bound
        # released.  The non-breeder analogue of the breeder attempt above: a
        # pack that will not follow into the choke is not re-planned for on
        # this floor, so the adjacent attackers are fought where they stand
        # (n1-c life-162, Orc cave 19F, 2026-11-08 01:46).
        self._choke_stall_released: tuple[
            tuple[int, int, int], frozenset[int]
        ] | None = None
        self._cross_decision_latches["_choke_engagement_plan"] = CrossDecisionLatch(
            "melee-engagement",
            "_release_invalid_choke_plan",
            release_sites=("_release_choke_plan",),
        )
        self._breeder_breakthrough_floor: tuple[int, int, int] | None = None
        # The latch's restart record (breeder_floor_record); the CLI points
        # the path beside the decision log.
        self._breeder_floor_record_path = None
        self._breeder_floor_record = None
        # The Q25 phase battle's restart record (quest25_battle_record); the
        # CLI points the path beside the decision log.  Read with getattr
        # defaults, so restored checkpoints without them record nothing.
        self._q25_battle_record_path = None
        # Each fixed quest's attempts and outcomes (quest_attempt_ledger); the CLI points the
        # path beside the decision log.
        self._quest_outcome_ledger_path = None
        # The room sweep's kills' restart record (quest_sweep_record); the CLI points the path
        # beside the decision log.
        self._sweep_kill_record_path = None
        # Every floor plan's state's restart record (quest_plan_record); the CLI points the path
        # beside the decision log.  Read with getattr defaults, so restored checkpoints without it
        # record nothing.
        self._quest_plan_record_path = None
        # The floor's map memory's restart record (map_memory_record); the CLI points the path
        # beside the decision log.  Read with getattr defaults, so restored checkpoints without it
        # record nothing.
        self._map_memory_record_path = None
        # The turn-free first read of each absorbed-power list a process lacks
        # (me_powers_refresh.resume_read_key); the CLI turns it on, a policy
        # built by a test asks for it as the CLI does.
        self._me_power_resume_reads = False
        self._breeder_breakthrough_frontier_floor: tuple[int, int, int] | None = None
        self._breeder_breakthrough_frontier_goal: Position | None = None
        self._breeder_breakthrough_frontier_origin: Position | None = None
        self._breeder_breakthrough_frontier_retired: set[Position] = set()
        # A breeder floor left by stairs remains an observed walk-out fact until
        # town (or another dungeon) proves the escape complete.  This is not a
        # cooldown: while we are above that floor in the same dungeon, the
        # return owner keeps taking concrete up-stair exits and ordinary descent
        # cannot send us back into the multiplied population.
        self._breeder_fled_floor: tuple[int, int, int] | None = None
        self._fruitless_disengage_floor: tuple[int, int, int] | None = None
        self._quest_sweep_engage_commit = None  # quest_sweep_target.COMMIT_ATTRIBUTE
        self._fruitless_disengage_decisions = 0
        self._fruitless_disengage_marked_high = 0
        self._fruitless_disengage_spent_this_decision = False
        self._escape_wait_budget_floor: tuple[int, int, int] | None = None
        self._escape_wait_decisions: Counter[str] = Counter()
        self.escape_ladder_telemetry: dict[str, object] | None = None
        self.town_teleport_refusal: dict[str, int] | None = None
        self._town_wander_streak = 0
        self._deepest_level = 0
        self._target_dungeon_id = DUNGEON_YEEK_CAVE
        # Display-only (spectator, #47): why _target_dungeon_id holds its value.
        # Set at every assignment of the target; no decision reads it.
        self._target_dungeon_reason: str | None = "initial_yeek_cave"
        self._yeek_victory_loot = False
        # Generic conquest-loot: which dungeons we already know are conquered, and the
        # dungeon whose final-guardian drop we are collecting before we recall out.
        self._conquered_seen: set[int] = set()
        self._victory_loot_dungeon: int | None = None
        self._fixed_quest_reward_pending: int | None = None
        self._fixed_quest_readiness: dict = {}
        self._fixed_quest_speed_floor: tuple[int, int, int] | None = None
        self._fixed_quest_speed_attempted = False
        # Regenerating a depleted KILL_LEVEL floor is a two-floor transaction:
        # leave upward, then return immediately.  Three fruitless fresh floors
        # are a phase bound: enough to distinguish bad luck from a broken quest
        # feed without turning regeneration into another invisible infinite loop.
        self._quest_regen_id: int | None = None
        self._quest_regen_phase: str | None = None
        self._quest_regen_kills_before = 0
        self._quest_regen_zero_rounds = 0
        self._quest_regen_exhausted_floor: tuple[int, int, int] | None = None
        self._telmora_q2_errand = False
        # The conquest target latch (see _conquest_target): sticky once chosen, so
        # consumable possession (a Speed potion bought/drunk/stashed) cannot flip
        # the recall destination back and forth.
        self._conquest_committed: int | None = None
        # Each conquest target's budget, the given-up targets among them (conquest_budget,
        # 2026-11-26); the CLI points its restart record beside the decision log.
        self._conquest_ledger: dict | None = None
        self._conquest_ledger_record = None
        self._conquest_ledger_record_path = None
        # The anti-magic the board does not show (anti_magic_watch, 2026-11-29): the culprits
        # the barrier message revealed; the CLI points its restart record beside the decision log.
        self._anti_magic_watch: dict | None = None
        self._anti_magic_watch_record = None
        self._anti_magic_watch_record_path = None
        # The conquest clear is a one-shot transition per target.  A standing
        # but not-yet-launchable target must not fight the low-gold router on
        # every observation.
        self._fundraising_cleared_for_conquest: int | None = None
        self._rumor_unlock_pending = False
        # The dungeon that bounced a character whose next destination is a rumor
        # away (guardian_rumor).
        self._guardian_rumor_bounced: int | None = None
        # (town visit epoch, bounced dungeon, switches made): the guardian switch's
        # bounded waits (guardian_bounce_fallback.SWITCH_WAITS).
        self._guardian_switch_waits: tuple[int | None, int, int] | None = None
        # Inn travel only lists towns marked as visited by the game.  Rumors can
        # reveal those towns, so keep the intended destination latched until the
        # exported progress confirms that the service can actually select it.
        self._town_travel_rumor_pending: int | None = None
        self._home_claim_uncomposable_signature: tuple[object, ...] | None = None
        self._home_latch_active: dict[str, object] | None = None
        self._home_latch_history: list[dict[str, object]] = []
        self._home_gate_telemetry: dict[str, object] = {}
        self._home_atomic_withdraw_telemetry: dict[str, object] = {}
        # The restock wait lives in town_visit.TownHolds (stage 3-2a).
        # Normal Remove Curse can fail against a heavy curse.  A confirmed
        # unchanged read records that fact both in the runtime latch and in a
        # player-visible, savefile-persistent inscription.  All curse consumers
        # consult _curse_unremovable(), never either backing store directly.
        self._remove_curse_watch: tuple[tuple[str, int, int], int, int] | None = None
        self._permanent_cursed_items: set[tuple[str, int, int]] = MemorySignatures()
        self._heavy_cursed_items: set[tuple[str, int, int]] = MemorySignatures()
        self._heavy_curse_inscription_pending: tuple[str, int, int] | None = None
        self._launcher_enchant_attempted: set[int] = set()
        self._launcher_enchant_watch: tuple[int, tuple[str, int, int], int] | None = None
        # Explicit Home-capacity failures may stop deposits for one town visit.
        # Input-level rejection is tracked separately per item below.
        # Exhausted input retries mean only that deposits should be abandoned
        # for this visit; they do not prove that the Home is at capacity.
        self._home_deposit_abandoned = False
        # A command can reject one item even while the Home still has free pages.
        self._home_rejected_deposits: set[tuple[str, int, int]] = MemorySignatures()
        # The rejections above whose only cause was a full Home: released
        # when a Home page shows a free slot (n1-a life-530 2026-11-17).
        self._home_full_rejected_deposits: set[tuple[str, int, int]] = set()
        # The visit's purchases and sales (a sell-then-rebuy is churn; the
        # 2026-10-03 Identify staff swap sells the emptiest staff for a fuller
        # one, an upgrade) live in town_visit.FloorHolds (stage 3-2b).
        # Prices are learned only from shelves actually shown by the emitter.
        # Values are (unit price, units supplied); no guessed/default shopping
        # price is permitted for the cross-town funds gate.
        self._observed_departure_prices: dict[str, tuple[int, int]] = {}
        self._cross_town_shopping: CrossTownShoppingExpedition | None = None
        self._cross_town_shopping_funds: dict[str, object] = {}
        # The visit whose cross-town trip opened the fundraising set (_cross_town_funds_short).
        self._cross_town_funds_set_epoch: int | None = None
        self._morivant_full_identify: MorivantFullIdentifyExpedition | None = None
        self._morivant_full_identify_attempted: set[
            tuple[tuple[str, int, int], ...]
        ] = set()
        # A fixed quest's carry contract may ask for stock that no supplier has
        # this visit.  Town procurement may waive only those exhausted entries;
        # quest-entry readiness continues to check the original contract.
        self._abandoned_quest_carry_requirements: dict[str, str] = {}
        # Pack-pressure identify verification: items whose identify never lands
        # (device use stalls), plus a watch on the last attempt to detect that
        # the pack's unknown count did not change afterwards.
        self._unidentifiable_sigs: set[tuple[str, int, int]] = MemorySignatures()
        # Full-*Identify* scrolls may not exist in a game. Remember equipment
        # proven unobtainable across town visits, but retry it if a source later
        # appears in the pack.
        self._unbuyable_full_identify_sigs: set[tuple[str, int, int]] = MemorySignatures()
        self._identify_watch: tuple[tuple[str, int, int], int] | None = None
        self._identify_fail_streak = 0
        self._staged_prompt_chain: dict | None = None
        self._prompt_gated_posting: bool = True
        # Town device identification uses the same staff/scroll flow; guard it the
        # same way (dedicated watch, not reset every town turn) so a device whose
        # identify never lands is deferred instead of looped on.
        self._device_identify_watch: tuple[tuple[str, int, int], int] | None = None
        self._device_identify_fail_streak = 0
        self._town_blocked_reason: str | None = None
        self._cross_decision_latches["_town_blocked_reason"] = CrossDecisionLatch(
            "town-router",
            "_release_stale_town_block",
            (
                "departure-unsatisfiable",
                "no-safe-recall-destination",
                "guardian-bounce-no-alternate",
                "overweight-home-unreachable",
                "restock-wait-exhausted",
            ),
            retained_values=("repetition",),
            retained_prefixes=("equipment-transaction:",),
            release_sites=("_release_stale_town_block",),
        )
        self._latch_capture_path: Path | None = None
        self._latch_capture_rotate_bytes = 0
        self._latch_capture_generations = 0
        self._latch_capture_previous: dict[str, object] | None = None
        self._latch_capture_assignment: dict[str, object] | None = None
        self._latch_capture_remaining = 0
        self._home_entry_capture = None
        self._departure_block: dict[str, object] = {}
        self._loadout_report_path = None
        self._loadout_memory_path = None
        self._best_case_gear_path = None
        # The town visit's equipment journal and its file (equipment_visit_journal, review 11-22 E0).
        self._equipment_visit_journal: dict | None = None
        self._equipment_journal_path: Path | None = None
        self._fundraising_mode: str | None = None
        self._scavenge_run_start_turn: int | None = None
        self._fundraising_run_purpose: FundraisingPurpose | None = None
        self._fundraising_purpose_record: FundraisingPurposeRecord | None = None
        # Unknown on a fresh attachment until save-backed progress proves that
        # Yeek Cave has never been entered.  A restart is not a new character.
        self._fundraising_runs_started: int | None = None
        self._fundraising_affordable_food_seen = False
        self._mining_runs_completed = 0
        self._planned_mining_runs: int | None = None
        # The income floor a mining run was ended on by a ruled-out unique
        # (_mining_unbeatable_unique_abort_key); that run is not counted.
        self._mining_abort_floor: tuple[int, int, int] | None = None
        # The return's chosen exit on a fundraising floor: (floor, staircase,
        # door or None), kept while reachable (_fundraising_exit_latch_key).
        self._fundraising_exit_latch: tuple[tuple[int, int, int], Position, Position | None] | None = None
        self._upstairs_door_route_goal: Position | None = None
        # The two stockout mining plans live in the town visit (slice 3-2).
        # Marks a set opened because no recall landing is safe: the gold
        # set-end leaves it running and the run count ends it.
        self._no_safe_destination_set = False
        # Supply-stockout time-pass state survives town resets/checkpoints;
        # old captures read these with getattr defaults.
        self._supply_stockout_cycles = 0
        self._supply_stockout_gold_target = None
        # The town end's mining cycle for unmet departure conditions
        # (town_end_mining) and its record beside the decision log.
        self._town_end_mining_cycle = None
        self._town_end_mining_path = None
        self._mining_scroll_used_floor: tuple[int, int, int] | None = None
        # The scavenge run town chose because no digger can be had (2026-10-23).
        self._scavenge_without_digger = False
        self._mining_detection_centers: list[Position] = []
        self._sell_scavenged_consumables = False
        self._breakout_dig_floor: tuple[int, int, int] | None = None
        self._no_teleport_rearm_pending = False
        self._yeek_conquest_processed = False
        self._home_pending_item: tuple[str, int, int] | None = None
        self._home_errand = HomeErrandExecutor()
        self._home_random_teleport_withdrawal: tuple[str, int, int] | None = None
        self._home_pending_slot: str | None = None
        self._home_pending_quantity: int | None = None
        self._home_pending_batch: list[tuple[str, int, int]] = MemorySignatureList()
        self._home_batch_review_items: set[tuple[str, int, int]] = set()
        self._home_active_from_batch = False
        # One Home take is bound to a fresh-entry macro.  The pending record is
        # observation-only: it is cleared as success or reported as failure on
        # the first ordinary outside snapshot and is never used to repost.
        self._home_atomic_withdraw_pending: tuple[
            tuple[str, int, int], int, StoreItem, int
        ] | tuple[
            tuple[str, int, int],
            int,
            StoreItem,
            int,
            tuple[tuple[tuple[str, int, int], int, StoreItem, int, int], ...],
        ] | None = None
        self._home_atomic_withdraw_procurement_class: tuple[int, int] | None = None
        self._home_atomic_withdraw_move_identity: tuple[int, int] | None = None
        self._home_atomic_withdraw_index: int | None = None
        self._home_atomic_withdraw_posted_turn: int | None = None
        # The pending item whose own posted take was confirmed.  It stays the
        # pending item for carried-item processing, but its withdrawal is done:
        # the atomic composer must neither take it again nor read its shifted
        # shelf slot as a failed withdrawal.  Only a new request for the same
        # identity (``_requeue_home_withdrawal``) makes it withdrawal work
        # again; other work queued beside it does not.
        # Restored checkpoints read None through getattr.
        self._home_pending_take_confirmed: tuple[str, int, int] | None = None
        # Outcome-keyed supervisor for a requested Home take.  The count is in
        # unsatisfied Home-stop passes, not raw decisions, so ordinary page and
        # confirmation latency does not consume the bound.
        self._withdrawal_unsatisfied_for: tuple[
            tuple[str, int, int], int, int, bool
        ] | None = None
        self._withdrawal_unfulfilled_defect: dict[str, object] = {}
        # True only while a charged Identify staff withdrawn from Home is being
        # carried to the Magic shop for sale.  Home used to be a one-way sink:
        # departure readiness counted pack charges only, while useful charged
        # devices in Home were never withdrawn or disposed of.
        self._home_identify_staff_sale_pending = False
        self._home_identify_staff_sold_this_magic_visit = False
        self._home_withdrawal_queued = False
        self._home_digger_withdraw_pending = False
        self._identification_need: str | None = None
        # The identification candidates live in the town visit (slice 3-2).
        # An identification errand owns the next source acquired for it.  Keep
        # the acquisition baseline so a pre-existing source remains unreserved
        # and a newly enlarged stack reserves only one unit.
        self._identification_source_reservation: dict[str, object] | None = None
        # A read command is a capability bound to one scroll identity, not to a
        # pack letter.  Loot can insert an item and shift every following letter
        # between composition and the CLI post boundary.
        self._read_binding: (
            tuple[int, int, str, str, dict[str, object] | None] | None
        ) = None
        self.read_telemetry: dict[str, object] = {}
        self._processed_home_items: set[tuple[str, int, int]] = MemorySignatures()
        # ``~9`` is authoritative content knowledge, but its order is not a
        # shelf address.  Keep addresses separately from observed Home pages.
        self._home_knowledge_items: tuple[InventoryItem, ...] = ()
        self._home_knowledge_valid_before = 0
        self._home_knowledge_current = False
        self._home_procurement_fallthrough: str | None = None
        self._home_procurement_fallthrough_equivalence: str | None = None
        self._mana_survival_device_price: int | None = None
        self._home_knowledge_invalidated = False
        self._home_page_size: int | None = None
        self._home_observed_addresses: dict[
            tuple[str, int, int], tuple[int, int, int, str] | None
        ] = {}
        # A knowledge-only withdrawal must visit Home pages until its selector
        # is observed.  Store the target and pages already requested so a
        # missing target terminates after one bounded pass over the Home.
        self._home_withdraw_page_probe: tuple[
            tuple[str, int, int], tuple[int, ...]
        ] | None = None
        # Consumables are deliberately absent from OwnedEquipmentCatalog.  Keep
        # the one Home consumable whose exact stock matters in the complete
        # duplicate-preserving knowledge catalogue.
        self._home_star_remove_curse_count: int | None = None
        self._home_knowledge_scan_requested = False
        self._home_knowledge_scan_inflight = False
        self._home_knowledge_scan_retries_remaining = 1
        self._home_knowledge_scan_epoch: int | None = None
        # Protocol 3 only: the ~f skill list's two-weapon / shield skill_exp,
        # (two_weapon, shield, level read at, town visit epoch read in).
        # None = unknown; see _skill_exp_cache_valid for invalidation.
        self._skill_exp_cache: tuple[int, int, int, int | None] | None = None
        self._skill_exp_request_inflight = False
        # The read's (two_weapon, shield) at the class maximum (the ~f rows' at_max), and
        # whether a decided board since the read wore what makes each grow (two weapons in
        # hand, a shield in hand); see _skill_exp_cache_valid.
        self._skill_exp_at_max: tuple[bool, bool] = (False, False)
        self._skill_exp_exposed: tuple[bool, bool] = (True, True)
        # A Home leave can briefly yield an interleaved surface page while the
        # game still owns input in the store loop.  A later turn is positive
        # evidence that an ordinary command was processed after that leave.
        self._home_knowledge_scan_leave_turn: int | None = None
        self._home_scan_source: str | None = None
        # Decision whose Home scan page handed a bound take to the outside
        # composer (not a charged stop pass).
        self._home_scan_take_handoff_sequence: int | None = None
        self._home_scan_item_count: int | None = None
        self._star_remove_curse_shelf_seen = False
        self._star_remove_curse_reserve_deposit_pending = False
        self._star_remove_curse_reserve_withdraw_pending = False
        self._star_remove_curse_reserve_buy_inflight: tuple[
            tuple[str, int, int], int
        ] | None = None
        self._star_remove_curse_reserve_deposit_inflight: tuple[
            tuple[str, int, int], int
        ] | None = None
        # Full, duplicate-preserving catalog for the complete-loadout optimizer.
        # The legacy dict above remains temporarily for old sale/deposit paths;
        # it is not authoritative for global optimization because its short
        # signature collapses physically distinct identical items.
        self._equipment_catalog = OwnedEquipmentCatalog()
        # The search's target and memo (equipment_target: the one reader/writer).
        equipment_target.init_loadout_target(self)
        self._equipment_optimization_pack_items: int | None = None
        self._equipment_optimization_telemetry: dict[str, object] = {}
        self._equipment_fresh_search_target_ids: frozenset[str] = frozenset()
        self._town_plan_projection_telemetry: dict[str, object] = {
            "evaluated": False,
            "plan_rebuilt": False,
            "rebuilt_stops": [],
        }
        self._equipment_optimization_search_surviving_ids: frozenset[str] = (
            frozenset()
        )
        self._warrior_evaluator_cache = WarriorEvaluatorCache()
        # Constants from session-correlated equipped character dumps.
        self._character_calibration: CharacterCalibration | None = None
        self._character_calibration_path: Path | None = None
        self._character_calibration_loaded = False
        # The worn gear of the board being decided: the only gear whose
        # effect the displayed stats show (_validated_character_calibration).
        self._calibration_observed_equipment = None
        self._character_dump_path: Path | None = None
        self._calibration_dump_prepared = None
        self._calibration_dump_pending = None
        # The correlated C response, held until its posted dump completes.
        self._calibration_dump_response = None
        self._calibration_unavailable_reason = None
        self._calibration_rejection = None
        # What the last dump read (_calibration_inputs): the same board asks for no other.
        self._calibration_answered_board = None
        # One identity per bot process: a persisted equipped record is
        # accepted only from this process (policies of one process agree).
        from hengbot.policy_calibration import process_calibration_session_id
        self._calibration_session_id = process_calibration_session_id()
        self._character_response_sequence = None
        self._confirmed_loadout: ConfirmedLoadoutRecord | None = None
        self._confirmed_loadout_path: Path | None = None
        self._confirmed_loadout_loaded = False
        self._equipment_optimizer_input_key: str | None = None
        self._equipment_optimizer_knowledge_key: str | None = None
        # Refreshed by the existing periodic character observation.
        self._mutation_signature: tuple[int, ...] | None = None
        # Book tvals of the character sheet's realms (unwanted_kinds).
        self._own_book_tvals: frozenset[int] | None = None
        self._equipment_transaction_session: EquipmentTransactionSession | None = None
        # #8 explicit executor grants (town_hold).  A reserved child binds to
        # the parent's claim at the choose_key exit, before the next gate.
        self._equipment_atomic_withdraw_leave_count = 0
        # Physical equipment removed by the live optimizer transaction remains
        # owned by that transaction until it is observed worn again.  This is
        # deliberately independent of the town-owner gate: classifiers must
        # still refuse these pack items if routing ever bypasses that gate.
        self._equipment_transaction_owned_items: list[tuple[str, str]] = []
        self._cross_decision_latches[
            "_equipment_transaction_owned_items"
        ] = CrossDecisionLatch(
            "equipment-transaction",
            "_equipment_ownership_release_due",
            release_sites=(
                "_release_equipment_transaction_owned_item",
                "_abandon_blocked_equipment_transaction",
            ),
        )
        self._equipment_transaction_restoring = False
        self._equipment_transaction_restore_terminal: str | None = None
        self._equipment_transaction_restore_remainder: tuple[str, ...] = ()
        # equipment_pack_loss: the previous board's carried equipment, the
        # transaction gear the game took out of the pack, and its record.
        self._equipment_pack_view: dict[str, tuple[str, str, str]] | None = None
        self._equipment_transaction_lost: list[str] = []
        self._equipment_transaction_losses: list[dict] = []
        self._equipment_transaction_route_abandonment: tuple[
            str, str, object
        ] | None = None
        self._equipment_transaction_route_terminal_pending = False
        # A Home transaction whose remaining work is known to be retained or
        # impossible is closed for this physical town visit. Keep its evidence
        # with the no-replan latch.
        self._equipment_transaction_visit_closure: dict[str, object] | None = None
        # The town-visit epoch in which a session was abandoned on its own
        # failed action (_abandon_blocked_equipment_transaction).
        self._equipment_transaction_abandoned_epoch: int | None = None
        self._equipment_transaction_failed_items: set[str] = set()
        # A structurally actionless failed transaction may retire for the
        # remainder of this town visit.  Pin the confirmed worn identities as
        # the optimizer target as well as clearing the blocker: otherwise the
        # next rebuild can select the same failed item and recreate work.
        self._equipment_retired_worn_item_ids: frozenset[str] = frozenset()
        from hengbot.runtime_paths import runtime_path
        self._home_store_block_owner = None
        self._overweight_surplus_disposal = None
        self._overweight_surplus_ledger = {"epoch": None, "sold": []}
        self._overweight_surplus_ledger_path = runtime_path("overweight-surplus-ledger.json")
        self._overweight_surplus_record_path = runtime_path("overweight-surplus-disposal.jsonl")
        self._equipment_home_deposit_tombstone: dict[str, object] | None = None
        self._equipment_transaction_last_failure: dict[str, object] | None = None
        self._equipment_transaction_prepared_key: str | None = None
        self._equipment_transaction_prepared_catalog_update: tuple[
            str, object, tuple[object, ...]
        ] | None = None
        self._equipment_transaction_posted_catalog_update = None
        self._equipment_transaction_home_pages = None
        self._equipment_optional_failure_pending = None
        # Item ids readmitted to the optimizer view because a quarantine held
        # every owned source of a mandatory depth gate (strictly diagnostic).
        self._equipment_quarantine_readmitted_ids: tuple[str, ...] = ()
        # Monotonic second-chance ledger for last-source quarantine escapes.
        # An id enters second_chance when the release valve or the last-source
        # readmission puts it back in the optimizer view; if it is quarantined
        # AGAIN afterwards it is burned and never released or readmitted for
        # the rest of the town visit.  Each owned source is therefore retried
        # at most once per visit and the withdraw->stall->release->withdraw
        # cycle is structurally impossible: the candidate set only shrinks.
        # Both sets share the failed-item lifecycle (cleared on town entry).
        self._equipment_quarantine_second_chance_ids: set[str] = set()
        self._equipment_quarantine_burned_ids: set[str] = set()
        # Depth the last optimization pass was asked about, for diagnostics
        # emitted when no snapshot is at hand.
        self._equipment_optimization_last_depth: int | None = None
        self._pending_disposal_slot: str | None = None
        self._pending_disposal_item: tuple[str, int, int] | None = None
        self._destroy_pending = False
        # The emitter can interleave a store-loop snapshot with a main-loop
        # town snapshot at the same door tile. Retain one decision of store
        # context so a latched town stop closes that UI before it waits.
        self._last_snapshot_was_store = False
        self._last_snapshot_store_type: int | None = None
        self.last_reason = ""
        self.prompt_owner_handoff: str | None = None
        self._policy_state_version = 5
        self._execution_pending_post = None
        self._decision_goal = None
        self._decision_expectation = None
        self._decision_triggers = None
        self._hunt_step_target = None

    def __setstate__(self, state):
        # Direct unpickle and deepcopy: upgrade an older state; a current
        # state is copied exactly, so a copy decides as its original does.
        self.__dict__.update(state)
        from hengbot.policy_state import normalize_policy_state
        normalize_policy_state(self)
        active_arbiter = getattr(self, "_town_turn_arbiter", None)
        if active_arbiter is not None and not hasattr(
            active_arbiter, "_retirement_diagnostic"
        ):
            active_arbiter._retirement_diagnostic = None

    # ------------------------------------------------------------------ core
    def _with_grid_memory(self, snapshot: Snapshot) -> Snapshot:
        """Merge this observation with terrain seen earlier in the floor visit.

        Missing grids are normally dark, unmarked floor rather than unknown
        terrain. Monster occupancy is different: it is authoritative only in the
        current snapshot and must never survive after its grid leaves view.
        """
        # A store page without grids is not a terrain observation.  In
        # particular, its metadata must not select/reset a terrain region: the
        # store prompt has not moved the player or changed the surface map, and
        # every store decision which needs an entrance/grid fact must see the
        # retained last surface observation.  Map-bearing store pages from an
        # older emitter continue through the ordinary merge below.
        if snapshot.store is not None and not snapshot.grids:
            return replace(snapshot, grids=dict(self._remembered_grids))

        # Every surface view uses floor_key=(0, 0, 0), including fixed towns,
        # local wilderness, and the differently-sized global map.  Terrain from
        # one of those coordinate spaces must never leak into another one.
        region = (
            *snapshot.floor_key,
            snapshot.width,
            snapshot.height,
            snapshot.town_id,
            snapshot.in_town,
        )
        revision = getattr(self, "_remembered_grid_revision", 0)
        if self._remembered_grid_region != region:
            self._remembered_grid_region = region
            # The first region of a process: the map memory the previous process left on this
            # floor (map_memory_record, n1-c life-221 2026-11-24), under this board's merge.
            self._remembered_grids = map_memory_record.restored_grids(self, region, snapshot)
            self._remembered_grid_signatures = {
                position: _persistent_grid_signature(grid)
                for position, grid in self._remembered_grids.items()}
            self._remembered_grid_sources = {}
            revision += 1
        self._scope_terrain_to_town(snapshot)
        tunnel_feasibility.forget_dug_walls(self, snapshot)
        sealed_pocket.forget_melted_wall(self, snapshot)

        remembered = self._remembered_grids
        for position, grid in snapshot.grids.items():
            if self._remembered_grid_sources.get(position) is grid:
                continue
            signature = _persistent_grid_signature(grid)
            self._remembered_grid_sources[position] = grid
            if self._remembered_grid_signatures.get(position) == signature:
                continue
            self._remembered_grid_signatures[position] = signature
            revision += 1
            remembered[position] = replace(
                grid,
                has_monster=False,
                monster_index=0,
                object_count=0,
                object_tvals=(),
                lit=False,
                in_view=False,
                # Protocol 3 lighting variant: how the map draws the cell now.
                map_lighting=None,
                currently_observed=False,
            )
        self._remembered_grid_revision = revision
        merged = dict(remembered)
        merged.update(snapshot.grids)
        return replace(snapshot, grids=merged)

    @staticmethod
    def _grid_region(snapshot: Snapshot) -> tuple[int, int, int, int, int, int, bool]:
        return (
            *getattr(snapshot, "floor_key", (0, 0, 0)),
            getattr(snapshot, "width", 0),
            getattr(snapshot, "height", 0),
            getattr(snapshot, "town_id", -1),
            getattr(snapshot, "in_town", False),
        )


    def _begin_map_predicate_cache(self, snapshot: Snapshot) -> None:
        self._map_predicate_snapshot = snapshot
        map_key = tuple(
            (position.y, position.x, grid.building_special)
            for position, grid in snapshot.grids.items()
        )
        cached = _map_offer_cache.get(self) if decision_caches_enabled() else None
        if cached is not None and cached[0] == map_key:
            self._fixed_quest_offers = cached[1]
        else:
            self._fixed_quest_offers = _fixed_quest_offers_from_grids(
                snapshot.grids
            )
            _map_offer_cache[self] = (map_key, self._fixed_quest_offers)
        self._hazard_cache.clear()
        self._town_border_cache.clear()
        if decision_caches_enabled():
            _walk_step_memo[self] = (snapshot, {})  # see _walk_step_memo
        else:
            _walk_step_memo.pop(self, None)
        self._refresh_town_facts(snapshot)

    @summoner_wait_decision
    @town_work_decision
    @reservation_decision
    def choose_key(self, snapshot: Snapshot) -> str | None:
        # A bookkeeping label names one decision's key.  Left standing, it would
        # name the key of the next producer that sets no reason of its own.
        if (self.last_reason or "").startswith("periodic:"):
            self.last_reason = ""
        # The label this decision starts with is the previous decision's; a
        # producer that returns a key without naming it must not inherit it
        # (_home_relief_names_approach).
        self._decision_entry_reason = self.last_reason
        # Record only: the cross-layer rules' reading of this decision (cross_rules).
        cross_rules.begin(self)
        safety_watch.begin(self)  # record only: the safe-now gates' answers (owner 2026-11-15 Q9)
        # Recorded checkpoints predating full-Home recovery lack these fields.
        self._home_capacity_observation = getattr(self, "_home_capacity_observation", None)
        self._home_full_relief = relief_of(self)
        self._home_full_refused = getattr(self, "_home_full_refused", False)
        self._home_full_retry_deposits = getattr(self, "_home_full_retry_deposits", None)
        from hengbot.policy_state import normalize_policy_state
        normalize_policy_state(self)
        active_arbiter = getattr(self, "_town_turn_arbiter", None)
        if active_arbiter is not None:
            active_arbiter._retirement_diagnostic = None
        self._observe_cross_town_shopping_arrival(snapshot)
        # Class 16: the displayed absorbed-device lists and the last power use.
        haste_read.observe(self, snapshot)
        me_powers.observe(self, snapshot)
        # The town board's drained-INT state the dungeon return reads (casting_stat_drain, 2026-12-05).
        casting_stat_drain.observe(self, snapshot)
        # A caster's learned spells the game announced (realm_spell_book, owner 2026-11-26).
        from hengbot import realm_spell_book
        realm_spell_book.observe(self, snapshot)
        # The anti-magic the board does not show: the barrier message and its culprit (2026-11-29).
        anti_magic_watch.observe(self, snapshot)
        # The floors where the game absorbs ``m`` and ``U`` (magic_absorption, n1-e life-004
        # 2026-12-08): every producer of this decision reads the board's answer.
        magic_absorption.observe(self, snapshot)
        snapshot = magic_absorption.annotate(self, snapshot)
        # The door detections that landed on this floor visit (door_detect_cover, owner 2026-11-25).
        door_detect_cover.observe(self, snapshot)
        # The Rod of Detection's last zap on 50F+ (deep_detection_rod, owner 2026-11-26).
        deep_detection_rod.observe(self, snapshot)
        # The wall-digging sound of a monster the cheap senses do not show (coordinator 2026-12-19).
        wall_digger_sound.observe(self, snapshot)
        sent_away_t1.observe(self, snapshot)
        me_powerful_activation.observe(self, snapshot)
        # The curses the game announced and the dungeon removal's result (owner 2026-11-15).
        curse_cure.observe(self, snapshot)
        spare_gear.observe(self, snapshot)
        # Transaction gear a thief or element damage took out of the pack.
        equipment_pack_loss.observe(self, snapshot)
        armor_smith.observe(self, snapshot)
        me_inn_refill.observe(self, snapshot)
        wand_tower_recharge.observe(self, snapshot)
        zul_trip.observe(self, snapshot)
        # The ordinary eater's meal: started hungry, counted from the pack (supervisor 2026-12-03).
        meal.observe(self, snapshot)
        arena.observe(self, snapshot)
        speed_dose.observe(self, snapshot)
        # The landed blows that did no damage (melee_effect, n1-c life-238 2026-12-14).
        melee_effect.observe(self, snapshot)
        # The casts that reached nothing (proven_stops, n1-b life-476 and n1-a life-550 2026-12-30).
        proven_stops.observe(self, snapshot)
        area_mapping.observe(self, snapshot)
        quest_target_search.observe(self, snapshot)
        destruction_use.observe(self, snapshot)
        # Supervisor 2026-11-27: Angband's speed ceiling (the floor above the unmet speed row).
        angband_cap.observe(self, snapshot)
        # Owner 2026-11-22 「城は45Fまでにする」: the climb switch's band for the reset-recall answer.
        dive_floor.observe_recall_reset(self, snapshot)
        # The landing of the last 50F+ Teleportation (owner 2026-11-14 「前の着地が射線内なら次は *破壊*」).
        deep_teleport.observe(self, snapshot)
        summon_response.observe(self, snapshot)
        # Owner 2026-11-20 (the 99F/100F directive): the town's readiness latch (the 95F cap's
        # lift) and the expedition's Restore Mana uses.
        angband_finale.observe(self, snapshot)
        tunnel_feasibility.observe(self, snapshot)
        # Two owners stepping opposite ways in turn (owner 2026-11-13 「1と2だけ」, part 2).
        pingpong_guard.observe(self, snapshot)
        # The Home's entries at one gold, pack and listing settle it for the visit (policy_shop).
        self._note_home_entry(snapshot)
        # The town visit's worn gear per slot: re-wears and a slot's A, B, A (equipment_visit_journal,
        # owner 2026-11-22 「決まりは足さず、着け直しを記録。往復が起きたら停止して直す。」).
        equipment_visit_journal.observe(self, snapshot)
        # The Q25 phase battle the previous process left on this floor visit.
        quest25_battle_record.observe(self, snapshot)
        # The room sweep's kills the previous process read on this floor (quest_sweep_record).
        quest_sweep_record.observe(self, snapshot)
        # A decision board is emitted only after the posted C macro returned
        # to the main loop, so its dump file is complete: read it once now.
        self._calibration_observed_equipment = tuple(snapshot.equipment)
        self._complete_character_dump(snapshot)
        # A producer that never reached the previous decision's claim exit
        # cannot carry an unbound grant into this decision.
        town_cancel_unbound_execution_delegations(self)
        # S2a.1 (design rev 9 item 2): the per-decision goal slot.  Only a
        # producer writes it, on the board whose key uses its target; the
        # town hold's declaration at the exit reads nothing else.
        self._decision_goal = None
        self._decision_observed_execution_effects = ()
        self._decision_expectation = None
        self._decision_non_discardable = None
        # S2b.1 (rev 10.1 item 9): the trigger monsters a producer declares.
        self._decision_triggers = None
        self._decision_errand_deferred = []
        self._decision_terminal_admissions = []
        self._observe_home_atomic_deposit_outside(snapshot)
        self._observe_home_full_identification(snapshot)
        # Round 4 (F3): an armed path-target capture never outlives the
        # decision that armed it (each arm/take pair is also try/finally).
        self.__dict__.pop("_claim_target_capture", None)
        self._staged_prompt_chain = None
        self._intentional_entrance_activation = False
        pending_reward = self._fixed_quest_reward_pending
        if pending_reward is not None:
            town_reward = FIXED_QUEST_REWARD_POSITIONS.get(pending_reward)
            if (
                town_reward is None
                or snapshot.town_id not in {-1, town_reward[0]}
            ):
                self._fixed_quest_reward_pending = None
        # Snapshot-derived answers must never survive a public decision
        # boundary, even when a caller reuses and mutates a Snapshot object.
        self._fixed_quest_offer_cache = {}
        self._fixed_quest_head_cache = {}
        self._disposable_armour_cache = None
        # The public boundary is also the diagnostic boundary: capture hooks
        # checkpoint policy state before delegating to ``_choose_key``.  Keep
        # the carried catalogue authoritative here so a freshly observed
        # strip cannot be recorded (or reasoned about) beside the preceding
        # decision's worn set.
        # Combat ends the current entrance-approach episode.  Reset on the
        # following public decision before a resumed route can add to the old
        # count; ordinary route relabelling keeps existing replay behaviour.
        if self._shop_approach_stuck_count and (
            self.last_reason == "melee"
            or (self.last_reason or "").startswith("ranged:")
        ):
            self._shop_approach_stuck_count = 0
            self._shop_approach_stuck_store = None
            self._shop_approach_previous_origin = None
            self._staged_shop_approach = None
            self._pending_shop_approach = None
        # A Magic-Eater menu label names only the key composed with it in its own
        # decision (me_powers.drop_standing_label, n1-c life-221 2026-11-24).
        me_powers.drop_standing_label(self)
        self._acquire_store_visit_attempt = {
            "acquire_store_visit_called": False,
            "requested_owner": None,
            "requested_store": None,
            "acquire_result": None,
        }
        self.prompt_owner_handoff = None
        self._town_progress_invariant_defect = {}
        self._withdrawal_unfulfilled_defect = {}
        self._town_liveness_claim_retired = False
        arbiter = getattr(self, "_town_turn_arbiter", None)
        if arbiter is None:
            # restore_checkpoint upgrades older captures with this explicit
            # slot; reconstruct its advisory observer on first use.
            arbiter = _new_town_turn_arbiter()
            self._town_turn_arbiter = arbiter
        self._decision_context = DecisionContext(
            equipment_transaction_owned=(
                self._equipment_transaction_session is not None
            ),
            identity=self._decision_sequence + 1,
        )
        self._observe_skill_exp_exposure(snapshot)
        snapshot = self._with_cached_skill_exp(snapshot)
        snapshot = self._with_skill_request_board_messages(snapshot)
        # Protocol 3: before any evaluator needs the two-weapon / shield
        # skill_exp, read them off the ~f skill list.  Like the look probe
        # below, this observation-only key costs no game time and is not a
        # policy turn: no decision bookkeeping runs, so the decision on the
        # unchanged board that follows is the one the bot would have made.
        # Probes and terminal results finish one decision block.
        # Every envelope reaches final enforcement and claim recording.
        # One pass; another only after a pass released a town holder and has no key
        # (holder_walk).  A claim is released once, so the open claims bound the passes.
        for _decision_pass in range(1 + len(holder_walk.open_claims(self))):
            skill_request = self._skill_exp_request_key(snapshot)
            if skill_request is not None:
                arbiter.observe(
                    in_town=bool(snapshot.in_town or snapshot.store is not None),
                    reason=self.last_reason,
                    progress_vector=self._town_arbiter_progress_vector(
                        snapshot, self.last_reason
                    ),
                    probe=True,
                    retirement_key_for=lambda owner: self._town_retirement_clearance_key(
                        snapshot, owner
                    ),
                )
                self.decision_attribution = arbiter.decision_owner_for_reason(
                    self.last_reason
                )
                # The board the request answers is never observed: its messages go
                # to the board that follows it (_with_skill_request_board_messages).
                self._skill_request_board_messages = (
                    snapshot.floor_key, snapshot.turn, snapshot.messages)
                key = skill_request
                break
            self._refresh_carried_equipment_catalog(snapshot)
            self._request_priority_body_rearm(snapshot)
            current_progress_core = self._owner_progress_core(snapshot)
            refusal_probe = self._posting_refusal_probe
            if refusal_probe is not None:
                self._posting_refusal_probe = None
                refusal_owner, refusal_core = refusal_probe
                if replace(
                    current_progress_core, decision_sequence=0
                ) == replace(refusal_core, decision_sequence=0):
                    # The probe is the explicit observation barrier after any
                    # sender-side refusal.  A stair watch may belong to an older,
                    # successfully accepted decision (for example when an
                    # interleaved Home scan was refused before the stair result
                    # arrived).  Keeping that watch across the identity-breaking
                    # probe makes the recovered stair key disappear into
                    # stair:await-observation forever.  Release it here: the next
                    # decision either reposts the stair against the new identity or
                    # routes elsewhere visibly.
                    if self._pending_stair_command is not None:
                        self._pending_stair_command = None
                        self._owner_expectations.release("stair-command")
                    self._last_policy_progress_core = current_progress_core
                    decided_reason = self.last_reason
                    key = self._look_probe_key(snapshot)
                    # G2: this observation-only key breaks the posting identity;
                    # it is not a policy turn and cannot replace the last decided
                    # owner's reason.
                    self.last_reason = decided_reason
                    arbiter.observe(
                        in_town=bool(snapshot.in_town or snapshot.store is not None),
                        reason=refusal_owner,
                        progress_vector=self._town_arbiter_progress_vector(
                            snapshot, refusal_owner
                        ),
                        probe=True,
                        retirement_key_for=lambda owner: self._town_retirement_clearance_key(
                            snapshot, owner
                        ),
                    )
                    self.decision_attribution = arbiter.decision_owner_for_reason(
                        decided_reason
                    )
                    break
            self._last_policy_progress_core = current_progress_core
            self._restart_fundraising_for_unaffordable_departure(snapshot)
            home_capture = self._home_entry_capture
            def choose_ladder():
                chosen = (home_capture.choose_key(self, snapshot)
                          if home_capture is not None
                          else self._choose_key_with_latch_capture(snapshot))
                # A power aimed from inside a walk keeps its own reason (me_powers).
                self.last_reason = me_powers.decision_reason(self, chosen) or self.last_reason
                return chosen

            key = choose_ladder()
            # A dungeon step the warning gate refused falls through to the idle layer (refused_step).
            key = refused_step.fall_through(self, snapshot, key)
            # No staircase while Recall counts down on a dungeon floor (recall_stairs: the game's
            # dungeon-0 floor bug, n1-e life-019 2026-12-18): the producers that post '<' or '>'
            # without the stair answers get the recall's wait here.
            key = recall_stairs.guard(self, snapshot, key)
            # Owner 2026-11-15 「呪われていれば休む前に解く」, maintainability review Q4 「1か所で
            # まとめ構えも含める」: the one place a dungeon rest or wait (a stance's hold included)
            # removes a worn curse first (curse_cure).
            cure = curse_cure.before_rest_or_wait(self, snapshot, key)
            if cure is not None:
                key = cure
            # The producers below commit the store visit to the key they return:
            # an in-store leave arms _store_leave_inflight and a composed one-shot
            # marks operation_posted.  Every rewrite between here and the return
            # can replace that key, so remember what the commitment was bound to.
            decided_key = key
            decided_visit = self._store_visit
            # The prompt-bearing board keeps the ordinary warning:blocked-step
            # wait.  The executor answered the live prompt before this board
            # was decided (the screen is back at the command prompt), so the
            # message is only the record of it; turning the wait into no key
            # stopped the bot (no-key-exhausted), and the restart walked onto
            # the refused cell unasked (n1-c life-200, Q25 2026-11-12 12:03).
            if key is None and self._warning_prompt_stops_decision:
                key = None
                break
            # The stuck banned piece's named stop (equipment_visit_journal) sends nothing; no
            # rewrite below may turn it into a key or read the missing key.
            if key is None and equipment_visit_journal.is_stop(self.last_reason):
                break
            if (
                key
                and (self.last_reason or "").startswith("equipment-transaction:")
                and not (self.last_reason or "").startswith(
                    "equipment-transaction:await-"
                )
            ):
                self._post_owner_expectation(
                    snapshot,
                    "equipment-transaction",
                    "inventory",
                    "equipment",
                    "store_type",
                    "gold",
                )
            key = self._refuse_no_progress_cycle(snapshot, key)
            seam_input = (key, self.last_reason)
            open_before = holder_walk.open_claims(self)
            procurement_key = self._town_procurement_decision(snapshot, key)
            if procurement_key is not None:
                key = procurement_key
            town_visit_plan.note_seam(self, snapshot, seam_input, key)
            if holder_walk.released_without_key(self, key, open_before):
                # The game waits for a key: the release leaves this board to the other owners.
                holder_walk.begin_again(self)
                continue
            if (
                self._town_blocked_reason
                == "town:blocked:home-withdraw-failed-stock-present"
            ):
                key = WAIT_KEY
                self.last_reason = self._town_blocked_reason
            if self._withdrawal_unfulfilled_defect:
                self._record_shop_selector_diagnostics(snapshot, key)
            unresolved_quest_candidate = (
                key
                if isinstance(key, DecisionCandidate)
                and key.reason in {
                    "fixedquest:q22-travel:route-unavailable",
                    "fixedquest:prepare-return:route-unavailable",
                    "quest:enter:approach:route-unavailable",
                    "fixedquest:claim:approach:route-unavailable",
                    "fixedquest:request:approach:route-unavailable",
                    "fixedquest:report-failed:approach:route-unavailable",
                    "fixedquest:reward-approach:route-unavailable",
                }
                else None
            )
            unresolved_quest_reason = (
                unresolved_quest_candidate.reason
                if unresolved_quest_candidate is not None else None
            )
            # Safety detector rewrites below are judged on their own evidence,
            # after the holder's producer and the two retirement rewrites have
            # passed the holder check. They do not masquerade as another errand.
            key = self._forbid_wait_while_damaged(snapshot, key)
            # USER DECISION 2026-10-03: the last word on a walking move at low HP
            # or right after a hit, after every producer and the no-wait rewrite.
            key = self._low_hp_walk_gate(snapshot, key)
            # A shot or throw may leave a summoner a counter-attack target (the
            # summoner emergency's reach, USER DECISION 2026-10-03 06:1x).
            self._note_summoner_counter_targets(snapshot, key)
            if (
                unresolved_quest_candidate is not None
                and key is not unresolved_quest_candidate
                and key == WAIT_KEY
            ):
                unresolved_reason = unresolved_quest_candidate.reason
                unresolved_vector = self._town_arbiter_progress_vector(
                    snapshot, unresolved_reason, unresolved_quest_candidate
                )
                unresolved_clearance = self._town_retirement_clearance_key(
                    snapshot, "quest-request", unresolved_reason,
                    unresolved_quest_candidate,
                )
                if not arbiter.preview_may_select(
                    unresolved_reason, unresolved_vector,
                    retirement_key=unresolved_clearance,
                ):
                    # A no-op rewrite must not erase the exact unresolved claim
                    # once that claim has retired.  A real safety action keeps its
                    # detector ownership and always wins over quest arbitration.
                    key = unresolved_quest_candidate
                    self.last_reason = unresolved_reason
            vector = self._town_arbiter_progress_vector(snapshot, self.last_reason, key)
            inn_receipt = self._town_inn_route_receipt(snapshot, self.last_reason, key)
            in_town = bool(snapshot.in_town or snapshot.store is not None)
            arbiter.observe(
                in_town=in_town,
                reason=self.last_reason,
                progress_vector=vector,
                probe=True,
                retirement_key_for=lambda owner: self._town_retirement_clearance_key(
                    snapshot, owner, self.last_reason
                ),
            )
            current_owner = arbiter.owner_for_reason(self.last_reason)
            current_retirement_key = self._town_retirement_clearance_key(
                snapshot, current_owner, self.last_reason,
                key if isinstance(key, DecisionCandidate) else None,
            )
            town_kill_owns_visible_target = (
                (
                    (self.last_reason or "").startswith("town:kill-mob")
                    or self.last_reason == "melee"
                )
                and any(not monster.pet for monster in snapshot.visible_monsters)
            )
            town_order_owns_step4 = bool(
                self._town_order_operation == "normal-step4-bounty"
                and self._town_order_step4_pending(snapshot)
                and (self.last_reason or "").startswith("bounty:")
            )
            if (
                in_town
                and not town_kill_owns_visible_target
                and not town_order_owns_step4
                and not arbiter.preview_may_select(
                    self.last_reason, vector, retirement_key=current_retirement_key,
                    route_receipt=inn_receipt,
                )
            ):
                rejected_candidate = key
                retired_owner = arbiter.owner_for_reason(self.last_reason)
                recurrence_key = (retired_owner, vector)
                recurrence_count = getattr(arbiter, "_recurrences", {}).get(
                    recurrence_key, 0
                )
                recurrence_limit = arbiter.registry["detectors"].budget
                arbiter.retire(
                    retired_owner, current_retirement_key,
                    entry_point="policy.py:2994",
                    recurrence_key=recurrence_key,
                    recurrence_count=recurrence_count,
                    recurrence_limit=recurrence_limit,
                    trigger_category=("recurrence" if recurrence_count >= recurrence_limit
                                     else "retired-key"),
                )
                self._arbiter_close_store_visit(retired_owner, "arbiter-retired-claim")
                supplier = self._departure_supplier_counterfactual(snapshot)
                step = (
                    self._shopping_approach_step(
                        snapshot, supplier, router_plan_stop=True
                    )
                    if (
                        supplier is not None
                        and snapshot.store is None
                        and retired_owner != "store-router"
                        and not self._defer_town_errand(
                            "store-router", "counterfactual-approach"
                        )
                        and arbiter.preview_may_select(
                            "shop:approach",
                            self._town_arbiter_progress_vector(snapshot, "shop:approach"),
                            retirement_key=self._town_retirement_clearance_key(
                                snapshot, arbiter.owner_for_reason("shop:approach"),
                                "shop:approach",
                            ),
                        )
                    )
                    else None
                )
                if self._route_unavailable_terminal_candidate(
                    rejected_candidate, key
                ):
                    self.last_reason = (
                        "fixedquest:prepare-return:unsatisfiable"
                        if rejected_candidate.reason.startswith(
                            "fixedquest:prepare-return:"
                        ) else (
                            "quest:enter:approach:unsatisfiable"
                            if rejected_candidate.reason.startswith(
                                "quest:enter:approach:"
                            ) else (
                                rejected_candidate.reason.replace(
                                    ":route-unavailable", ":unsatisfiable"
                                ) if rejected_candidate.reason.startswith(
                                    ("fixedquest:claim:approach:",
                                     "fixedquest:request:approach:",
                                     "fixedquest:report-failed:approach:",
                                     "fixedquest:reward-approach:")
                                ) else "fixedquest:q22-travel:unsatisfiable"
                            )
                        )
                    )
                    key = WAIT_KEY
                elif step is not None:
                    transaction_owns_relocation = (
                        self._equipment_transaction_owns_town_relocation(snapshot)
                    )
                    foreign_relocation = (
                        self._shopping_approach_store_type != STORE_HOME
                    )
                    if transaction_owns_relocation and foreign_relocation:
                        # Arbitration may retire the transaction's claim, but it
                        # cannot hand the remainder of this decision to a foreign
                        # locomotion owner.  Preserve an executor WAIT unchanged;
                        # a progressing key must instead converge on the existing
                        # named terminal rather than becoming an unnamed WAIT.
                        if key != WAIT_KEY:
                            self.last_reason = "town:blocked:owner-retired"
                            key = WAIT_KEY
                    elif not transaction_owns_relocation:
                        self.last_reason = "shop:approach"
                        key = self._shopping_approach_key(snapshot, step, "shop:travel")
                        if not key:
                            # The approach stood aside (the town hold's holder, often the
                            # owner just retired) or found no route: no step was made, the
                            # same as the no-step branch below.  A reason always carries a key
                            # (n1-d life-015 2026-12-20 19:58:32: shop:approach with None).
                            approach_answer.note_stop(self, "town:blocked:owner-retired")
                            self.last_reason = "town:blocked:owner-retired"
                            key = WAIT_KEY
                else:
                    self.last_reason = "town:blocked:owner-retired"
                    key = WAIT_KEY
                vector = self._town_arbiter_progress_vector(snapshot, self.last_reason)
            if snapshot.store is not None and key in DIRECTION_KEYS.values():
                # This is the final policy emission seam.  No producer or
                # downstream town owner may post a bare direction into Hengband's
                # store command loop; leave through its established command path.
                self.last_reason = "store:direction-refused-leave"
                key = LEAVE_STORE_KEY
                vector = self._town_arbiter_progress_vector(snapshot, self.last_reason)
            # This is the first mutating accounting point and follows every key
            # rewrite.  Only the exact surviving envelope can authorize a route.
            final_candidate = key if isinstance(key, DecisionCandidate) else None
            vector = self._town_arbiter_progress_vector(
                snapshot, self.last_reason, final_candidate
            )
            terminal = self._town_arbiter_terminal_result(key)
            inn_receipt = self._town_inn_route_receipt(
                snapshot, self.last_reason, key, consume=True
            )
            arbiter.observe(
                in_town=bool(snapshot.in_town or snapshot.store is not None),
                reason=self.last_reason,
                progress_vector=vector,
                terminal=terminal,
                route_receipt=inn_receipt,
                observation_wait=bool(
                    key == ""
                    and self._store_visit is not None
                    and self._store_visit.operation_posted
                    and not self._store_visit.operation_released
                ),
                close_visit=self._arbiter_close_store_visit,
                retirement_key=self._town_retirement_clearance_key(
                    snapshot, arbiter.owner_for_reason(self.last_reason),
                    self.last_reason, final_candidate,
                ),
                retirement_key_for=lambda owner: self._town_retirement_clearance_key(
                    snapshot, owner,
                    unresolved_quest_reason
                    if owner == "quest-request" and unresolved_quest_reason is not None
                    else self.last_reason,
                    final_candidate if owner == arbiter.owner_for_reason(self.last_reason) else None,
                ),
            )
            self.decision_attribution = arbiter.decision_owner_for_reason(self.last_reason)
            if self.last_reason in {"shop:await-leave-confirmation",
                                    "shop:await-leave-generation"}:
                self.decision_attribution = town_visit_exit_family(self)
            if (
                self._equipment_transaction_session is None
                and self._town_store_blocked_under_applicable_bound(STORE_HOME, need="equipment-work")
                and self._store_visit is not None
                and self._store_visit.store_type == STORE_HOME
            ):
                # E5: locomotion metrics belong only to a live owner.  Close the
                # retired Home approach after observation so a same-decision
                # counterfactual cannot leak its target across owner stamps.
                self._close_store_visit("equipment-transaction-owner-retired")
                self._release_claim_goal(
                    "shop-approach:equipment-transaction-owner-retired",
                    self._shopping_approach_goal,
                    owners=CLAIM_ENTRANCE_OWNERS,
                )
                self._shopping_approach_goal = None
                self._release_town_travel_claim(
                    "town-travel:equipment-transaction-owner-retired"
                )
                self._town_travel_state = None
                self._town_travel_fallback = None
            here = snapshot.grid_at(snapshot.player.position)
            if (
                key == WAIT_KEY
                and here is not None
                and here.store_number == STORE_HOME
                and self._home_pending_item is not None
                and self._shopping_approach_store_type == STORE_HOME
                and self._shopping_approach_goal == snapshot.player.position
                and not (self.last_reason or "").startswith("town:blocked:")
            ):
                self._intentional_entrance_activation = True
            if (self.last_reason or "").startswith("town:blocked:"):
                self._intentional_entrance_activation = False
            if (
                key == WAIT_KEY
                and snapshot.in_town
                and snapshot.store is None
                and here is not None
                and (
                    here.has_entrance
                    or here.store_number >= 0
                    or here.building_special >= 0
                )
                and not self._intentional_entrance_activation
                and not (self.last_reason or "").startswith(
                    "quest:enter:approach:unsatisfiable"
                )
            ):
                # This is the final emitted-envelope seam, after every owner and
                # stage-2 accounting mutation has observed the producer's original
                # WAIT claim.  Hengband interprets that byte as entrance activation.
                wait_reason = self.last_reason
                key = self._town_entrance_step_off_key(snapshot, wait_reason)
                if (wait_reason or "").startswith("fixedquest:prepare-return"):
                    # Stage-2 quest-travel arbitration/accounting remains owned by
                    # its original producer even though the emitted byte is the
                    # safety step-off envelope.
                    self.last_reason = wait_reason
                if key == WAIT_KEY:
                    key = ""
                    if not (wait_reason or "").startswith(
                        "fixedquest:prepare-return"
                    ):
                        self.last_reason = (
                            f"town:entrance-wait-refused:{wait_reason or 'wait'}"
                        )
            self._release_rewritten_store_posting(decided_visit, decided_key, key)
            self._release_rewritten_prompt_chain(key)
            # A candidate can be discarded by town arbitration and retried on the
            # same board. Only the final envelope has a posted stair identity.
            self._remember_stair_command(snapshot, key)
            tunnel_feasibility.remember_post(self, snapshot, key)
            if getattr(self, "_crossarea_fundraising_enforced", False):
                if key and key[0] == UP_STAIRS_KEY and self.last_reason == "fundraise:ascend":
                    self._post_fundraising_transport(snapshot, "return")
                elif (key and key[0] == DOWN_STAIRS_KEY
                      and self.last_reason in WALK_IN_DEPARTURE_REASONS
                      and snapshot.in_town
                      and self._fundraising_mode in {"mine", "scavenge"}):
                    self._post_fundraising_departure(snapshot)
            break
        step_off = getattr(self, "_store_entrance_step_off", None)
        if (step_off is not None and step_off[0] == self._decision_sequence
                and key not in DIRECTION_KEYS.values()):
            # The entrance step-off the approach decided on this decision was
            # not the emitted key.  Left armed, it refuses the Home composers
            # on the next board, which still shows this turn and cell when the
            # emitted key spends no game time: n1-a life-508 2026-11-10 21:05,
            # the outside ~9 replaced the step-off, the composer then refused
            # the bound Home take, the router re-entered Home, the page left
            # for that take, and the loop made the owner-retired-burst.
            self._store_entrance_step_off = None
        self._release_observed_store_exit(snapshot)
        # A shop page left without an operation settles the shop for that purpose (class C6).
        store_settlement.note_decision(self, snapshot, key)
        town_visit_plan.note_observed_progress(self, snapshot)
        deadline_stop = town_visit_plan.stage_deadline_stop(self, snapshot, key)
        closed_key = (None if deadline_stop is None
                      else stage_closure.close_key(self, snapshot, deadline_stop))
        if closed_key is not None:
            # A stage no departure condition needs closes for the visit (MAINTAINABILITY.md 2).
            key = closed_key
        elif deadline_stop is not None:
            # Owner 2026-11-12/13: the visit's stage spent its deadline (town
            # rebuild stage 3-5, in place of the owner-retired burst).
            self._town_blocked_reason = deadline_stop.removeprefix("town:blocked:")
            self.last_reason = deadline_stop
            key = WAIT_KEY
        # A town:blocked:* reason carries only the halt (or the step off an entrance).
        key = town_blocked_carry.carry(self, snapshot, key)
        town_advance_hold(self, snapshot, key)
        town_visit_plan.note_decision(self, snapshot, key)
        self._town_progress_note_command(key)
        quest25_battle_record.record(self, snapshot)
        quest_sweep_record.record(self, snapshot)
        # Every floor plan's state, for a restart on the same floor (quest_plan_record, review K1 (b)-4).
        quest_plan_record.record(self, snapshot)
        # The floor's map memory, for a restart on the same floor (map_memory_record).
        map_memory_record.record(self, snapshot)
        warning_cell_record.record(self, snapshot)
        # The walk the next board's pingpong guard reads is the one emitted (owner 2026-11-13 part 2).
        pingpong_guard.note_emitted(self, snapshot, key)
        # The stun a list this key shows is printed under (n1-b life-413, me_power_success).
        me_power_success.note_decided(self, snapshot)
        # A return begun on this decision with no trigger is named by its reason (return_start).
        return_start.settle(self)
        cross_rules.end(self, snapshot, key)
        return key

    # -- The producers' side of the town hold (town_hold) -------------------
    #
    # A producer names its goal in the per-decision slots or closes the goal
    # it drops; ``town_hold.advance_hold`` reads the slots at the
    # ``choose_key`` exit and moves the hold, which later decisions read (the
    # errand hold, the bars, the delegation tokens).  Nothing here returns a
    # value a producer reads.

    def _declare_goal(
        self, goal: Goal, family: str | None = None, note: str | None = None
    ) -> None:
        """Write the Reach slot, carrying the writing producer's family.

        Rev 9.2 (C): the family is the writer's -- given explicitly by a shared
        helper that knows whose errand it runs (the store router's
        ``travel_reason``), otherwise the census family of the reason the
        producer has already set.  The declaration uses the slot only when
        that family is the row's own owner.
        """
        self._decision_goal = (
            family if family is not None else town_claim_family_of(self, self.last_reason),
            goal,
            note,
        )

    def _declare_reach(
        self, cell, *, family: str | None = None, note: str | None = None
    ) -> None:
        """The producer names the cell this decision walks toward.

        ``note`` is the internal ``teleport-walk`` marker of
        ``_town_teleport_key`` that ``_adopt_decision_goal`` requires.
        """
        if isinstance(cell, Position):
            self._declare_goal(claim_reach((cell.y, cell.x)), family, note)

    def _declare_monster(self, identity, *, family: str | None = None) -> None:
        """The producer closes with one monster, named ``(index, race_id)``."""
        if isinstance(identity, tuple) and len(identity) == 2:
            self._declare_goal(claim_reach_monster(*identity), family)

    def _declare_place(self, place: str, *, family: str | None = None) -> None:
        """The producer walks to a named place with no local-map cell."""
        self._declare_goal(claim_reach_place(place), family)

    def _take_claim_target(self) -> Position | None:
        """For the town hold (rev 9.3 R2): the target an armed path helper chose.

        A claim site arms the capture (``self._claim_target_capture = []``)
        right before it calls the path helper whose first step it walks, and
        takes the helper's chosen target here right after.  The capture is
        removed again, so the policy's state is what it was.  A helper that
        was replaced (a test double) captures nothing: the site then declares
        no goal.
        """
        capture = self.__dict__.pop("_claim_target_capture", None)
        target = capture[-1] if capture else None
        return target if isinstance(target, Position) else None

    def _adopt_decision_goal(self) -> None:
        """The caller that relabels a helper's walk takes its goal as its own.

        A teleport helper writes the walk to the teleport building under its
        own reason; the caller (a cross-town or quest errand) then sets the
        decision's reason.  The caller asked for that walk, so it re-stamps
        the slot with its family.
        """
        slot = getattr(self, "_decision_goal", None)
        # Rev 9.3 (R7): only the slot the teleport helper itself wrote on this
        # board; on its step-off path it writes none, and an earlier
        # producer's slot must not be adopted.
        if (
            isinstance(slot, tuple)
            and len(slot) == 3
            and slot[2] == CLAIM_TELEPORT_WALK_NOTE
        ):
            self._decision_goal = (
                town_claim_family_of(self, self.last_reason), slot[1], None
            )

    def _declare_expectation(self, goal: Goal, owner_name: str) -> None:
        """``_post_owner_expectation`` names the observation (rev 9.2 C).

        The family is the census family of the registry owner name the
        producer posted under; a name the census does not know (``stair-
        command``, ``home-withdrawal:*``) falls back to the reason already set.
        """
        family = town_claim_family_of(self, owner_name)
        if family == UNREGISTERED_FAMILY:
            family = town_claim_family_of(self, self.last_reason)
        self._decision_expectation = (family, goal)

    def _declare_non_discardable(self, family: str | None = None) -> None:
        """Record that this producer's operation cannot be dropped mid-step."""
        self._decision_non_discardable = (
            family if family is not None else town_claim_family_of(self, self.last_reason)
        )

    def _offer_execution(self, key: str | None, *, producer: str, work_id: str,
                         next_step: str | None = None, arguments: tuple = (),
                         expected_effect: str | None = None,
                         continuation: str | None = None,
                         budget_ref: str | None = None,
                         state: str = "acting", evidence: str | None = None,
                         cause: str | None = None,
                         post_on_emit: bool = True) -> None:
        """Producer's plain-data step; the exit accepts only its final key."""
        from hengbot.town_work import observe_offer
        observe_offer(self, key, work_id)
        buffer = town_offer_buffer(self)
        # Keep the producer's board entry for diagnostics and checkpoint
        # compatibility. The normal ladder calls the producer on each board.
        entry = None
        frame = sys._getframe().f_back
        while frame is not None:
            code = frame.f_code
            if (frame.f_locals.get("self") is self
                    and "snapshot" in frame.f_locals
                    and code.co_argcount == 2):
                method = getattr(self, code.co_name, None)
                owner = getattr(getattr(method, "__func__", None),
                                CLAIM_OWNER_ATTRIBUTE, None)
                if (getattr(method, "__code__", None) is code
                        and getattr(owner, "value", None) == producer):
                    entry = code.co_name
                    break
            frame = frame.f_back
        buffer.steps.append((
            key, producer, work_id, next_step, tuple(arguments),
            expected_effect, continuation, budget_ref, state, evidence, cause,
            post_on_emit, buffer.next_sequence(), entry,
        ))

    def _offer_execution_no_step(self, *, producer: str, cause: str,
                                 work_id: str) -> None:
        """A producer explicitly reports that it has no command to issue."""
        buffer = town_offer_buffer(self)
        buffer.no_steps.append((producer, work_id, cause,
                                buffer.next_sequence(), "releasing"))

    def _offer_execution_done(self, *, producer: str, evidence: str,
                              work_id: str) -> None:
        """A producer reports observed completion without emitting a key."""
        buffer = town_offer_buffer(self)
        receipt = (producer, work_id, evidence, buffer.next_sequence(), "done")
        buffer.no_steps.append(receipt)
        # Final claim declaration consumes the offer buffer. Observed effects
        # still belong to this decision when the driver settles retired owners.
        effects = getattr(self, "_decision_observed_execution_effects", ())
        # Offer-buffer ordinals can include speculative telemetry work from
        # the preceding poll. The driver needs only observed completions.
        observed = (producer, work_id, evidence, len(effects) + 1, "done")
        self._decision_observed_execution_effects = (*effects, observed)

    def _offer_execution_awaiting(
        self, key: str | None, *, producer: str, work_id: str,
        operation_ref: str, expected_effect: str,
        continuation: str | None = None,
    ) -> None:
        """A producer names an already accepted operation it is observing."""
        from hengbot.town_work import observe_offer
        observe_offer(self, key, work_id)
        buffer = town_offer_buffer(self)
        buffer.waits.append((
            key, producer, work_id, operation_ref, expected_effect,
            continuation, buffer.next_sequence(),
        ))

    def _offer_home_scan_leave(self) -> None:
        """A complete Home catalogue still has a page-exit command to send."""
        self._offer_execution(
            LEAVE_STORE_KEY, producer="home-scan",
            work_id=f"home-scan-page:{self._decision_sequence}",
            next_step="store.leave.send", arguments=(STORE_HOME,),
            expected_effect="outside-store",
            continuation="home.knowledge.done",
            budget_ref="home-knowledge-existing-epoch",
        )

    def _release_esp_threat_rest_hunt(self, label: str) -> None:
        """For the town hold (S2b.1b): the rest slot's WEAK / MEDIUM hunt ends.

        ``_esp_threat_rest_key`` recomputes that hunt on every board and keeps
        no plan, and it is asked only where the ordinary rest rule would rest
        (``_decide`` step 4).  So the walk ends -- standing, or suspended under
        the swing that took it over -- on the board where that slot is passed
        without a hunt: the rest gate closed (HP back at the rest target), or
        the slot chose rest, exploration or nothing.  Only a Reach claim
        opened at that rung is closed; the committed STRONG hunt ends through
        its own rung.
        """
        register = town_hold_claims(self)
        if register is None:
            return
        rung = claim_rung_of(ClaimOwner.ESP_THREAT, "esp-threat:hunt-weak").name

        def matches(claim) -> bool:
            return (
                claim.owner == ClaimOwner.ESP_THREAT
                and claim.goal.kind == CLAIM_GOAL_REACH
                and claim.rung == rung
            )

        standing = register.current
        if standing is not None and standing.is_open and matches(standing):
            register.release(label)
            return
        for claim in reversed(register.suspended):
            if matches(claim):
                register.close_suspended(claim.claim_id, "release", label)
                return

    def _release_claim_goal(
        self, label: str, cell=CLAIM_ANY_CELL, *, owners, **scope
    ) -> None:
        """A producer gives up its multi-decision goal (design rev 9 item 3)."""
        town_close_claim(self, "release", label, owners=owners, cell=cell, **scope)

    def _complete_claim_goal(
        self, label: str, cell=CLAIM_ANY_CELL, *, owners, **scope
    ) -> None:
        """A producer's own arrival or confirmation branch saw the goal met."""
        town_close_claim(self, "complete", label, owners=owners, cell=cell, **scope)

    def _complete_observed_effect(self, label: str, *, owners, sources) -> None:
        """A posted store/Home operation's effect was confirmed (item 3).

        Rev 9.2 (U): the confirmation names the owners and sources whose
        operation it confirms, so a late confirmation cannot complete the
        claim of whatever owner happens to hold the decision now.
        """
        self._complete_claim_goal(
            label, owners=owners, kinds=(CLAIM_GOAL_OBSERVE,), sources=sources
        )

    def _complete_equipment_transaction_claim(self) -> None:
        """End the session under the family used for its recorded claim."""
        register = town_hold_claims(self)
        session = getattr(self, "_equipment_transaction_session", None)
        opened_sequence = getattr(session, "opened_sequence", None)
        claims = (() if register is None else (
            register.current, *register.suspended
        ))
        recorded = next((claim for claim in claims if claim is not None and claim.is_open and (claim.owner.value in {'equipment-txn'}) and (claim.goal.source in {'transaction'}) and (opened_sequence is None or str(opened_sequence) in claim.goal.expectation)), None)
        if recorded is None:
            return
        self._complete_observed_effect(
            "equipment-transaction-complete",
            owners=(recorded.owner.value,), sources=(recorded.goal.source,),
        )

    def _release_town_travel_claim(self, label: str) -> None:
        """For the town hold: native travel toward ``_town_travel_state.goal`` ends."""
        state = getattr(self, "_town_travel_state", None)
        self._release_claim_goal(
            label, getattr(state, "goal", None), owners=CLAIM_ENTRANCE_OWNERS
        )

    def _claim_store_visit_closed(
        self, visit, outcome: str, *, operation_posted: bool = False
    ) -> None:
        """``_close_store_visit`` ended the visit that owned a store goal.

        The visit's entrance (``visit.goal``) is the Reach goal of the trip's
        owner, and its posted operation is the ``Observe`` goal of the store
        owner. A completed visit ends a posted operation with its observed
        effect, or expires it when no effect was observed. Other outcomes
        release the visit's open goals.
        """
        if outcome == "completed":
            operation_owners = ('shop-buy', 'shop-sell', 'home-visit', 'home-errand', 'equipment-txn')
            if getattr(visit, "operation_effect_observed", False):
                self._complete_observed_effect(
                    "store-visit:completed", owners=operation_owners,
                    sources=(CLAIM_OBSERVE_STORE_OPERATION,),
                )
            elif operation_posted:
                town_close_claim(
                    self, "expire", "completed-unobserved",
                    owners=operation_owners,
                    kinds=(CLAIM_GOAL_OBSERVE,),
                    sources=(CLAIM_OBSERVE_STORE_OPERATION,),
                )
            else:
                town_close_claim(
                    self, "release", "visit-closed-no-operation",
                    owners=operation_owners,
                    kinds=(CLAIM_GOAL_OBSERVE,),
                    sources=(CLAIM_OBSERVE_STORE_OPERATION,),
                )
            return
        label = f"store-visit:{outcome}"
        self._release_claim_goal(
            label, getattr(visit, "goal", None), owners=CLAIM_ENTRANCE_OWNERS
        )
        self._release_claim_goal(
            label,
            owners=CLAIM_STORE_OPERATION_OWNERS,
            kinds=(CLAIM_GOAL_OBSERVE,),
            sources=(CLAIM_OBSERVE_STORE_OPERATION,),
        )
        self._release_claim_goal(
            label, owners=CLAIM_ENTRANCE_OWNERS,
            kinds=(CLAIM_GOAL_OBSERVE,), sources=(CLAIM_OBSERVE_STORE_ENTRY,),
        )

    # -- S2b.1: the trigger monsters of a decision (design rev 10.1) ----------

    def _declare_triggers(self, monsters, family: str | None = None) -> None:
        """For the town hold (rev 10.1 item 9): the monsters this producer acted on.

        A producer of positioning, esp-threat or escape calls it with the
        selection it already made on this board -- the look-ahead pack it
        retreats from, the committed hunt targets, the hostiles it flees --
        right after setting its reason, as ``_declare_reach`` does.  The slot
        carries the writer's census family; the declaration uses it only when
        that family is the row's owner.  Nothing is recomputed here.
        """
        self._decision_triggers = (
            family if family is not None
            else town_claim_family_of(self, self.last_reason),
            tuple(sorted({
                (int(monster.index), int(monster.race_id))
                for monster in monsters
            })),
        )

    def _town_errand_deferral(self, family, reason, snapshot=None,
                              *, work_identity=None, enforced=True,
                              arrival_board=None):
        """Pure entry admission verdict; recording belongs to the caller."""
        register = town_hold_claims(self)
        if enforced and snapshot is not None and register is not None:
            for bar in register.bars:
                if (bar.kind == CLAIM_BAR_ERRAND
                        and ":no-step:" in (bar.ending or "")
                        and bar.owner.value == family
                        and town_claim_bar_after(self, snapshot, bar) is not None):
                    return {"holder_family": family, "holder_claim_id": None,
                            "deferred_family": family, "deferred_reason": reason,
                            "token_would_admit": False, "token_work_identity": None,
                            "active_bar": True}
        holder = town_errand_hold(
            self, family, enforced=enforced,
            arrival_board=arrival_board if arrival_board is not None else snapshot)
        if holder is None:
            return None
        token = self._recorded_execution_token(
            holder, family, reason, work_identity=work_identity)
        return {"holder_family": holder.owner.value,
                "holder_claim_id": holder.claim_id, "deferred_family": family,
                "deferred_reason": reason, "token_would_admit": token is not None,
                "token_work_identity": token.work_identity if token else None}

    def _town_errand_defer_verdict(
        self, family: str, reason: str, *, work_identity: tuple | None = None,
        preserve_home_hold: bool = True,
    ) -> tuple[dict | None, bool]:
        """The S3.3 hold's verdict for a town producer, without recording it.

        Returns the admission row (None when no holder answers) and whether
        the producer is deferred now.  ``_defer_town_errand`` records it; an
        owner that must know the verdict the seam will reach reads it here.
        """
        enforced = (preserve_home_hold and town_home_sequence_has_holder(self)
                    and not town_home_route_opened_for(self, family)
                    and not town_descent_walk_held_by_own_route(self, family))
        row = self._town_errand_deferral(
            family, reason, getattr(self, "_map_predicate_snapshot", None),
            work_identity=work_identity, enforced=True,
            arrival_board=town_home_hold_board(self) if enforced else None)
        if row is None:
            return None, False
        return row, enforced and not row["token_would_admit"]

    def _defer_town_errand(
        self, family: str, reason: str, *, work_identity: tuple | None = None,
        preserve_home_hold: bool = True,
    ) -> bool:
        """Apply the S3.3 hold to the requested town producer."""
        row, deferred_now = self._town_errand_defer_verdict(
            family, reason, work_identity=work_identity,
            preserve_home_hold=preserve_home_hold)
        if row is None:
            return False
        active_bar = row.pop("active_bar", False)
        if (family in {"home-scan", "home-errand"}
                and reason in {"choose-key-scan", "outside-scan", "open-home-scan"}):
            # These entries immediately guard the knowledge macro. OFF still
            # emits it; ON never reaches its producer when this verdict holds.
            # Bind that fact to the candidate key, not merely to a family that
            # might also have an unrelated, ungated output later this decision.
            row["producer_key"] = ("~9\x1b\x1b" if reason == "outside-scan"
                                   else HOME_KNOWLEDGE_MACRO)
        if not active_bar:
            if getattr(self, "_decision_errand_deferred", None) is None:
                self._decision_errand_deferred = []
            self._decision_errand_deferred.append(row)
        if (deferred_now and family == "home-scan"
                and not row["deferred_reason"].startswith("restore-debt:")):
            self._offer_execution_no_step(
                producer="home-scan",
                work_id=f"home-knowledge:{self._home_knowledge_scan_epoch}",
                cause=(f"deferred:{reason}:active-bar" if active_bar else
                       f"deferred:{reason}:holder:{row['holder_claim_id']}"),
            )
        return deferred_now

    def _town_gate_exempt(self, family: str, reason: str = "",
                          snapshot: Snapshot | None = None) -> bool:
        """Families and survival outputs outside the town errand hold."""
        if family in {"survival", "detectors", "bookkeeping"}:
            return True
        if (claim_is_survival(reason, self._survival_return_trigger)
                or reason.startswith("town:kill-mob")):
            return True
        return bool(
            snapshot is not None and reason == "melee"
            and any(
                not monster.pet
                and snapshot.player.position.distance_to(monster.position) <= 1
                for monster in snapshot.visible_monsters
            )
        )

    def _town_producer_entry(self, rung_name: str, call,
                             *, family: str | None = None, board: Snapshot | None = None):
        """Ask the town holder before running a ladder producer.

        The rung's declaration (``town_terminal.rung_family``) supplies the
        producer's family unless the call site names one.  In particular, this
        test precedes any reservation, visit mutation, or execution offer in
        the producer.  Survival and detectors remain outside the errand hold.
        """
        if board is None:
            board = getattr(self, "_map_predicate_snapshot", None)
        # A rung that does not apply on this board is skipped on and off town.
        terminal = rung_terminal(self, rung_name, board)
        if terminal == NOT_APPLICABLE:
            return None
        if (board is not None
                and not (getattr(board, "in_town", False)
                         or getattr(board, "store", None) is not None)):
            # D21: an attacked player answers with the survival/combat rungs.
            if survival_preemption.preempts(self, rung_name, board):
                return None
            return call()
        if home_cap.holds_home(self, rung_name, board):
            # The Home's one gate: the visit's equipment work owns it (home_cap).
            return None
        family = town_rung_family(rung_name, family)
        # The rung's terminal admission precedes every hold (town_terminal,
        # design 3.6).
        admitted = may_take_board(self, rung_name, family, board, terminal)
        if (terminal is not None and terminal.terminal_id == "no-refusal"
                and terminal.args == ("town-special-dispatch",)):
            # This dispatcher also selects remedies and named closes. Its
            # selected child owns admission; a departure hold must not hide
            # the reactions to an unsatisfied departure.
            return call()
        session = self._equipment_transaction_session
        holder = town_errand_hold(self, "__none__", enforced=True, arrival_board=board)
        before = len(getattr(self, "_decision_errand_deferred", ()) or ())
        if (session is not None and not session.complete
                and holder is not None and holder.owner.value == "equipment-txn"
                and family == "equipment-txn"
                and rung_name not in {
                    "_equipment_transaction_town_key#1", "_equipment_transaction_town_key#2",
                    "_equipment_transaction_town_owner_key", "_equipment_transaction_home_key",
                    "home-atomic-withdraw", "home-atomic-deposit", "_shopping_approach_key#1",
                    "_home_full_relief_key",
                }):
            # The family also contains suppression, inscriptions and rearming.
            # OFF records the same pre-call verdict that ON enforces.
            if getattr(self, "_decision_errand_deferred", None) is None:
                self._decision_errand_deferred = []
            self._decision_errand_deferred.append({
                "holder_family": "equipment-txn", "holder_claim_id": holder.claim_id,
                "deferred_family": family, "deferred_reason": f"entry:{rung_name}",
                "token_would_admit": False, "token_work_identity": None,
            })
        if (not self._town_gate_exempt(family)
                and self._defer_town_errand(
                    family, f"entry:{rung_name}",
                    # These entries were added by S3.3. OFF must only observe
                    # them; historical rungs retain their cross-area Home hold.
                    preserve_home_hold=rung_name not in {
                        "verified-disposal", "town-item-processing", "idle-fallback",
                        "home-atomic-withdraw", "home-atomic-deposit", "town-teleport",
                    })):
            return None
        if not admitted:
            # Confirm a refusal only when this producer would actually run.
            # A foreign holder or earlier plan stop also skips the body's
            # confirmation writes, so they must precede this commit too.
            return commit_refusal(self, board, terminal, rung_name=rung_name)
        key = call()
        if (admitted and terminal is not None and isinstance(key, str)
                and len(key) > 1 and not key.startswith("\x1b`n")
                and key not in {RESTOCK_WAIT_MACRO, "\x1b\x1b"}
                and any(offer[0] == key and offer[8] == "acting"
                        for offer in town_offered_steps(self))):
            # Bind ADMIT to this producer's actual composite operation. A later
            # fingerprint may judge its route, but cannot substitute an errand.
            town_offer_buffer(self).admitted_commands[key] = self.last_reason
        # OFF runs the same admission probe, then runs the historical producer.
        # Bind a refused entry to that producer's actual result. A later output
        # of the same family cannot borrow this evidence.
        for row in (getattr(self, "_decision_errand_deferred", ()) or ())[before:]:
            if (row["deferred_reason"] == f"entry:{rung_name}"
                    and row["deferred_family"] == family
                    and isinstance(key, str)
                    and town_claim_family_of(self, self.last_reason) == family):
                row["producer_key"] = key
        return key

    def _town_shop_entry_family(self) -> str:
        """The shop family authorized by the current visit or its holder."""
        visit = getattr(self, "_store_visit", None)
        family = getattr(visit, "opened_for_family", None)
        if family in {"shop-buy", "shop-sell"}:
            return family
        holder = town_errand_hold(self, "__none__")
        if holder is not None and holder.owner.value in {"shop-buy", "shop-sell"}:
            return holder.owner.value
        return "shop-buy"

    def _recorded_execution_token(
        self, holder, family: str, reason: str,
        *, work_identity: tuple | None = None,
    ):
        """Find the live, identity-matching grant for this executor."""
        for record in town_hold_delegations(self):
            bound = (record.lifecycle == "open"
                     and record.parent_claim_id == holder.claim_id)
            reserved_for_holder = (
                record.lifecycle == "reserved"
                and record.opening_decision == self._decision_sequence
                and record.parent_claim_id is None
                and holder is town_standing_claim(self)
            )
            if (not (bound or reserved_for_holder)
                    or record.parent_family != holder.owner.value
                    or record.delegate_family != family):
                continue
            work = record.work_identity
            if family == "equipment-txn" and work[:1] == ("session",):
                session = self._equipment_transaction_session
                if ((work_identity is None
                     or work == tuple(work_identity))
                        and session is not None
                        and session.target_loadout_id == work[2]
                        and tuple((action.kind, action.target_slot,
                                   action.item_identity)
                                  for action in session.plan.actions) == work[3]):
                    return record
            elif family == "home-scan" and reason in {
                "choose-key-scan", "outside-scan", "open-home-scan",
                "final:home:request-knowledge-scan",
            }:
                request = self._home_errand.request
                if (request is not None and self._home_errand.needs_knowledge
                        and work[:1] == ("knowledge",)
                        and work[2:] == (request.signature, request.purpose)
                        and self._home_atomic_deposit_pending is None
                        and self._home_atomic_withdraw_pending is None):
                    return record
            elif family == "store-router" and work[:1] == ("route",):
                visit = self._store_visit
                if (visit is not None and visit.opened_sequence == work[1]
                        and visit.store_type == work[2]):
                    return record
            elif family == "home-visit" and work[:1] == ("home-operation",):
                visit = self._store_visit
                if (visit is not None and visit.operation_posted
                        and visit.claim_operation_identity == work[1:]
                        and visit.operation_producer_family == holder.owner.value):
                    return record
            elif family == "home-errand" and work[:1] == ("filed",):
                session = self._equipment_transaction_session
                visit = self._store_visit
                unfinished_transaction = (
                    holder.owner.value == "equipment-txn"
                    and (
                        (session is not None and not session.complete)
                        or (visit is not None and visit.operation_posted
                            and not visit.operation_effect_observed)
                    )
                )
                if (reason in {
                        "file", "file-combat-weapon", "file-identification"
                    }
                        and work_identity is not None
                        and work == tuple(work_identity)
                        and not unfinished_transaction
                        and self._home_atomic_deposit_pending is None
                        and self._home_atomic_withdraw_pending is None):
                    return record
        return None

    def _town_holder_wait_key(self, holder, snapshot: Snapshot) -> str | None:
        """Advance the named holder, release an exhausted one, or stop."""
        declaration = holder.execution
        route_unresolved = False
        if (holder.owner.value == "store-router"
                and holder.goal.kind == CLAIM_GOAL_REACH
                and holder.goal.cell is not None):
            goal = Position(*holder.goal.cell)
            previous = holder.execution
            if (previous is not None and previous.state == "awaiting"
                    and previous.continuation == "route.resume"
                    and snapshot.player.position != goal
                    and holder is town_standing_claim(self)):
                town_hold_claims(self).declare_execution(
                    holder.claim_id, work_id=previous.work_id,
                    producer=previous.producer, state="acting",
                    next_step="route.resume", arguments=previous.arguments,
                    expected_effect=previous.expected_effect,
                    continuation="route.resume", budget_ref=previous.budget_ref,
                )
                holder = town_standing_claim(self)
            store_type = (
                self._shopping_approach_store_type
                if self._shopping_approach_goal == goal else None
            )
            visit = getattr(self, "_store_visit", None)
            if (store_type is None and visit is not None
                    and visit.goal == goal):
                store_type = visit.store_type
            if (store_type is None and snapshot.store is None
                    and (entrance := snapshot.grids.get(goal)) is not None
                    and self._is_active_dungeon_entrance(entrance)):
                # The entrance is a store-router Reach without a store visit.
                # Native travel may release short of it; continue toward the
                # recorded cell under the same claim and travel stall budget.
                key = self._town_travel_key(
                    snapshot, goal, ENTRANCE_TRAVEL_MACRO,
                    "town:travel-entrance",
                )
                if key is not None:
                    return key
                step = (self._town_map_goal_step(snapshot, goal)
                        or self._nearest_goal_step(
                            snapshot, lambda grid: grid.position == goal
                        ))
                if step is not None:
                    self.last_reason = "shop:approach"
                    self._declare_reach(goal, family="store-router")
                    if self._step_raises_unintended_confirm(snapshot, step):
                        # #102: the route's fallback attempt may cross a quest entrance;
                        # refuse that step exactly as _step_toward does.
                        self.last_reason = "nav:confirm-cell-avoided"
                        return WAIT_KEY
                    key = self._direction_key(snapshot.player.position, step)
                    self._offer_execution(
                        key, producer="store-router",
                        work_id=f"route:entrance:{goal.y},{goal.x}",
                        next_step="route.resume",
                        arguments=("entrance", (goal.y, goal.x)),
                        expected_effect=f"arrive:{goal.y},{goal.x}",
                        continuation="route.resume", budget_ref="town-travel",
                    )
                    return key
            if store_type is not None:
                step = self._shopping_approach_step(
                    snapshot, store_type, requester="store-router"
                )
                if step is not None and self._shopping_approach_goal == goal:
                    self.last_reason = "shop:approach"
                    key = self._shopping_approach_key(
                        snapshot, step, "shop:travel"
                    )
                    if (key not in {None, "", WAIT_KEY}
                            and town_claim_family_of(self, self.last_reason)
                            == "store-router"):
                        # This is the held route's step, even when a direct
                        # one-cell fallback did not write a fresh goal slot.
                        self._declare_reach(goal, family="store-router")
                    return key
            # A store plan may cease returning its old route after the posted
            # action ends short. The open Reach still names its destination;
            # keep walking there rather than treating the holder as silent.
            step = (self._town_map_goal_step(snapshot, goal)
                    or self._nearest_goal_step(
                        snapshot, lambda grid: grid.position == goal
                    ))
            if step is not None:
                self.last_reason = "shop:approach"
                self._declare_reach(goal, family="store-router")
                if self._step_raises_unintended_confirm(snapshot, step):
                    # #102: the route's fallback attempt may cross a quest entrance;
                    # refuse that step exactly as _step_toward does.
                    self.last_reason = "nav:confirm-cell-avoided"
                    return WAIT_KEY
                key = self._direction_key(snapshot.player.position, step)
                self._offer_execution(
                    key, producer="store-router",
                    work_id=f"route:store:{goal.y},{goal.x}",
                    next_step="route.resume",
                    arguments=("store", (goal.y, goal.x)),
                    expected_effect=f"arrive:{goal.y},{goal.x}",
                    continuation="route.resume", budget_ref="town-travel",
                )
                return key
            # A Reach still en route cannot be released as a no-step errand.
            # The final §3 branch reports an unresolved route consistently.
            route_unresolved = True
        session = self._equipment_transaction_session
        if (holder.owner.value in {'equipment-txn'} and session is not None and (not getattr(session, 'complete', False))):
            if session.pending_action is not None:
                self.last_reason = "equipment-transaction:await-confirmation"
                key = LEAVE_STORE_KEY if snapshot.store is not None else WAIT_KEY
                self._offer_execution(
                    key, producer=holder.owner.value,
                    work_id=("equipment:pending:"
                             f"{getattr(session, 'target_loadout_id', holder.claim_id)}"),
                    next_step="equipment.action.observe",
                    expected_effect="equipment-action-confirmed",
                    continuation="equipment.next-action",
                )
                return key
            if getattr(session, "current_action", None) is not None:
                key = (self._equipment_transaction_home_key(snapshot)
                       if snapshot.store is not None
                       and snapshot.store.store_type == STORE_HOME
                       else self._equipment_transaction_town_key(snapshot))
                if key is not None:
                    return key
        visit = self._store_visit
        if (visit is not None and visit.operation_posted
                and not visit.operation_released
                and not visit.operation_effect_observed
                and visit.operation_producer_family == holder.owner.value):
            if snapshot.store is not None:
                self.last_reason = "shop:await-leave-confirmation"
                return (LEAVE_STORE_KEY if snapshot.store.store_type == STORE_HOME
                        and self._home_entry_operation_posted else "\r")
            self.last_reason = (
                "equipment-transaction:await-confirmation"
                if holder.owner.value == "equipment-txn"
                else "home:atomic-deposit-await-confirmation"
                if holder.owner.value == "home-visit"
                else "shop:one-shot-in-flight"
            )
            return WAIT_KEY
        if (holder.goal.source == CLAIM_OBSERVE_STORE_ENTRY
                and self._store_entry_wait_owner is not None
                and self._store_entry_posted_owner is not None):
            self.last_reason = "store:entry-await-observation"
            return WAIT_KEY
        if (holder.goal.source == CLAIM_OBSERVE_KNOWLEDGE
                and self._home_knowledge_scan_requested):
            if holder is town_standing_claim(self):
                self.last_reason = "home:scan-await-observation"
                self._offer_execution(
                    WAIT_KEY, producer="home-scan",
                    work_id=f"home-knowledge:{self._home_knowledge_scan_epoch}",
                    next_step="home.knowledge.observe",
                    expected_effect="catalogue-adopted",
                    continuation="home.knowledge.observe",
                    budget_ref="home-knowledge-existing-epoch",
                )
                return WAIT_KEY
            # A suspended scan cannot be safely released while posted.
            knowledge_unresolved = True
        else:
            knowledge_unresolved = False
        children = [record for record in town_hold_delegations(self)
                    if record.lifecycle == "open"
                    and record.parent_claim_id == holder.claim_id]
        unresolved = (route_unresolved or knowledge_unresolved or holder.non_discardable or bool(children) or (holder.owner.value in {'equipment-txn'} and False) or (visit is not None and visit.operation_posted and (not visit.operation_effect_observed) and (not visit.operation_released)) or (self._home_atomic_withdraw_pending is not None))
        if not unresolved:
            register = town_hold_claims(self)
            if holder is register.current:
                ended = register.release("no-step:unposted")
            else:
                register.close_suspended(
                    holder.claim_id, "release", "no-step:unposted"
                )
                ended = replace(holder, closed="release",
                                closed_reason="no-step:unposted")
            if ended is not None:
                bar = town_claim_bar_for(self, snapshot, ended, ended.closed)
                if bar is not None:
                    register.set_bar(bar)
            self.last_reason = f"ownership:holder-released:{holder.owner.value}"
            return None
        return self._silent_holder_stop(holder.owner.value)

    def _silent_holder_stop(self, family: str) -> None:
        self.last_reason = f"ownership:holder-silent:{family}"
        return None

    def _offer_home_knowledge_request(self, *, producer: str) -> None:
        """A catalogue scan continues its registered work, without a handoff."""
        holder = (town_home_catalogue_work_holder(self)
                  if producer == "home-scan" else None)
        self._offer_execution(
            HOME_KNOWLEDGE_MACRO,
            producer=holder.owner.value if holder is not None else producer,
            work_id=("equipment:acquire-home-catalog" if holder is not None
                     else f"home-knowledge:{self._town_visit_epoch}"),
            next_step="home.knowledge.request",
            expected_effect=("home-catalog-available" if holder is not None
                             else "catalogue-adopted"),
            continuation=("home.catalogue.acquire" if holder is not None
                          else "home.knowledge.observe"),
            budget_ref="home-knowledge-existing-epoch",
        )

    def _equipment_catalogue_only(self, snapshot: Snapshot) -> bool:
        """Whether a new equipment scan may replace the physical Home route."""
        session = self._equipment_transaction_session
        visit = self._store_visit
        request = self._home_visit.request
        if (
            self._equipment_home_work_deferred()
            or self._equipment_home_full_refused_this_visit()
            or relief_of(self) is not None
            or self._home_full_retry_deposits is not None
            or self._home_pending_item is not None
            or self._home_pending_batch
            or self._home_atomic_withdraw_pending is not None
            or self._home_atomic_deposit_pending is not None
            or self._home_entry_operation_posted
            or (session is not None and session.current_action is not None)
            or (visit is not None and visit.store_type == STORE_HOME
                and visit.operation_posted and not visit.operation_released)
            or (request is not None and request.kind != HomeVisitKind.SCAN)
            or any(queued.kind != HomeVisitKind.SCAN for queued in self._home_visit.queued)
            or self._home_visit.state == HomeVisitState.DEFECT
            or self._home_visit.entry_pending
            or self._home_visit.semantic_churn_cooldown
            or self._home_visit.attempts_used >= self._home_visit.attempt_limit
            or self._store_entry_failed_owner == STORE_HOME
            or (self._town_blocked_reason is not None
                and self._town_blocked_reason != "repetition")
        ):
            return False
        derived = self._derived_home_visit_request(snapshot)
        return derived is not None and derived.kind == HomeVisitKind.SCAN

    @claims(ClaimOwner.EQUIPMENT_TXN)
    def _home_catalogue_work_key(self, snapshot: Snapshot) -> str | None:
        """Start or advance catalogue work before a later Home errand."""
        holder = town_home_catalogue_work_holder(self)
        if holder is not None and self._equipment_home_work_deferred():
            # The visit closed the equipment work after the acquisition began: the catalogue
            # serves nothing at the Home this visit (_equipment_home_work_deferred).
            self._release_claim_goal("catalogue-equipment-deferred",
                                     owners=(holder.owner.value,))
            return None
        if holder is None and snapshot.store is not None:
            return None
        if holder is None and not self._equipment_catalogue_only(snapshot):
            return None
        # The outside acquisition predicates can begin catalogue work before
        # its first decision has registered a holder. Offer that first request
        # as equipment work; subsequent decisions use the registered holder.
        family = holder.owner.value if holder is not None else "equipment-txn"
        if snapshot.store is not None:
            if snapshot.store.store_type != STORE_HOME:
                self._release_claim_goal("catalogue-wrong-store", owners=(family,))
                return None
            if (self._open_home_page_is_complete(snapshot)
                    or self._home_knowledge_current):
                if not self._home_knowledge_current:
                    self._adopt_home_catalogue(tuple(
                        self._inventory_item_from_store_item(item)
                        for item in snapshot.store.items))
                town_claim_exit_completion(self, snapshot, holder, [])
                self.last_reason = "equipment-transaction:home-catalog-acquired"
                self._offer_execution(
                    LEAVE_STORE_KEY, producer=family,
                    work_id="equipment:home-catalog-acquired",
                    next_step="store.leave.send", arguments=(STORE_HOME,),
                    expected_effect="outside-store",
                )
                return LEAVE_STORE_KEY
            # A partial page is not catalogue evidence, but Home's ~9 list is
            # available without leaving the store. Keep the registered
            # transaction on this screen until its catalogue response arrives.
            if self._home_knowledge_scan_inflight:
                self.last_reason = "equipment-transaction:catalogue-await-knowledge"
                self._offer_execution_awaiting(
                    "", producer=family, work_id="equipment:acquire-home-catalog",
                    operation_ref=holder.execution.operation_ref,
                    expected_effect="home-catalog-available",
                    continuation="home.catalogue.acquire",
                )
                return ""
            self.last_reason = "equipment-transaction:catalogue-request-knowledge"
            self._offer_home_knowledge_request(producer="home-scan")
            return HOME_KNOWLEDGE_MACRO
        else:
            if self._home_knowledge_scan_inflight:
                self.last_reason = "equipment-transaction:catalogue-await-knowledge"
                # The outside request may be in flight before the equipment
                # holder has been recorded. Await without reposting or moving.
                self._offer_execution_awaiting(
                    "", producer=family, work_id="equipment:acquire-home-catalog",
                    operation_ref=(holder.execution.operation_ref
                                   if holder is not None else None),
                    expected_effect="home-catalog-available",
                    continuation="home.catalogue.acquire",
                )
                return ""
            else:
                self.last_reason = "equipment-transaction:catalogue-request-knowledge"
                key = HOME_KNOWLEDGE_MACRO
        self._offer_execution(
            key, producer=family, work_id="equipment:acquire-home-catalog",
            next_step="home.catalogue.acquire", expected_effect="home-catalog-available",
            continuation="home.catalogue.acquire", budget_ref="home-knowledge-existing-epoch",
        )
        return key

    # -- rev 9.2 (S): the survival return trigger ----------------------------

    def _note_return_start(self, trigger: str | None) -> None:
        """For the town hold: a return starts here.

        Called by ``return_start.start`` / ``relatch`` just before the latch.  Rev 9.3: the
        trigger is written only when no return is running yet; re-asserting
        the latch during a running return -- with or without a trigger of its
        own -- keeps the trigger that return began with.
        """
        if not getattr(self, "_returning_to_town", False):
            self._survival_return_trigger = trigger

    def _note_return_end(self) -> None:
        """For the town hold: the return ended (``_returning_to_town = False``)."""
        self._survival_return_trigger = None

    def _release_rewritten_prompt_chain(self, key) -> None:
        """Drop a staged prompt chain whose command is not the emitted key.

        A producer stages its prompt-gated chain together with the key it
        returns (identification, launcher enchantment).  The public seam then
        lets detectors and safety rewrites replace that key -- live
        2026-09-25 12:56, sequence 7288: ``town:enchant-launcher-tohit``
        staged 'rlc' and the town progress invariant emitted its approach
        travel instead.  The chain belongs to the replaced command, which is
        never posted, so it cannot gate the replacement: left staged, the
        sender refused the replacement as ``key-replaced`` and the idle game
        produced no further board.  Only the emitted key's own chain may
        survive this seam.
        """
        chain = self._staged_prompt_chain
        if chain is not None and not staged_prompt_chain_matches(chain, key):
            self._release_claim_goal(
                "staged-tail-dropped",
                owners=(town_claim_family_of(self, chain["owner"]),),
                kinds=(CLAIM_GOAL_OBSERVE,),
                sources=(CLAIM_OBSERVE_STORE_OPERATION,),
            )
            self._staged_prompt_chain = None

    def _release_rewritten_store_posting(
        self, decided_visit, decided_key, key,
    ) -> None:
        """Release a store posting whose key never reached the game.

        ``_choose_key`` binds the store visit to the key it returns: an
        in-store leave arms ``_store_leave_inflight`` and a composed one-shot
        marks ``operation_posted`` with the entry ``composed_key``.  The public
        seam then lets detectors and safety rewrites replace that key, and the
        replacement is what is posted.  The bound command therefore never
        reached Hengband, yet the visit keeps waiting for the board it would
        have produced: the entering wait emits no key and the leave
        confirmation repeats its no-op until a driver bound ends the run.  The
        posting did not happen, so end it here and let the ordinary machinery
        re-derive the visit from the next board.  A key that survives this seam
        unchanged keeps its legitimate wait (pinned by
        test_policy_shop.test_pin_fresh_home_catalogue_composes_one_shot_purchase
        and test_posted_effect_unobserved
        .test_p4_posted_one_shot_still_waits_at_its_own_entrance).
        """
        visit = self._store_visit
        if (
            visit is None
            or visit is not decided_visit
            or decided_key is None
            or key is None
            or str(key) == str(decided_key)
        ):
            return
        if (self.last_reason or "").startswith("town:blocked:"):
            # A town-block terminal is the bot's declared, visible stop and the
            # block machinery owns the visit through it (see the arbiter
            # retirement seam above, which closes the retired claim itself).
            # Only a silent rewrite strands a posting.
            return
        entry_bound = (
            visit.operation_posted
            and not visit.operation_released
            and visit.composed_key is not None
            and str(visit.composed_key) == str(decided_key)
        )
        leave_bound = (
            visit.phase == StoreVisitPhase.LEAVING
            and visit.posted_sequence == self._decision_sequence
            and str(decided_key) == LEAVE_STORE_KEY
        )
        if not (entry_bound or leave_bound):
            return
        self._store_entry_wait_owner = None
        self._store_entry_wait_turn = None
        self._town_visit_ledger.pending_store_transaction = None
        self._town_visit_ledger.pending_store_context_waits = 0
        self._close_store_visit("posting-rewritten")

    def arm_store_leave(self, snapshot: Snapshot) -> None:
        """Bind the store visit to the in-store exit posted on ``snapshot``.

        ``_choose_key`` arms its own exit here, and so does the CLI when it
        replaces the decided key with the exit (an owner retirement forgiven
        in a store, cli._handle_owner_retirement): the visit becomes LEAVING
        and the next outside board releases it (_release_observed_store_exit).
        Without it a posted operation's visit stays OPERATING outside the store
        and refuses every other stop (n1-b life-407 2026-11-16: the forgiven
        Home's exit kept the equipment-transaction visit, and the Temple's
        Word of Recall became ``town:blocked:restock-store-unreachable``).
        """
        self._store_leave_inflight = (
            self._decision_sequence,
            getattr(snapshot, "turn", 0),
            snapshot.store.store_type,
        )
        if snapshot.store.store_type == STORE_HOME:
            self._home_knowledge_scan_leave_turn = getattr(snapshot, "turn", 0)

    def _release_observed_store_exit(self, snapshot: Snapshot) -> None:
        """End a posted store exit that this outside board has observed.

        Leaving a store spends the player's turn (cmd-store.cpp
        ``do_cmd_store``), so an outside board with a later turn than the
        posted exit is that exit's effect.  The inflight-leave branch of
        ``_choose_key`` releases the derived LEAVING view on such a board, but
        any producer ahead of it (the Home errand's knowledge exit, cross-town
        travel, ...) can return first and keep the view alive.  The driver
        then suppresses every key as an "unconfirmed" leave and the run stops
        (D34 store-leave-key-suppressed; issue #77 was one such producer).
        Release it at the public boundary once every producer has decided.
        """
        leave = self._store_leave_inflight
        if (leave is not None and snapshot.store is None
                and getattr(snapshot, "turn", 0) > leave[1]):
            self._store_leave_inflight = None

    @staticmethod
    def _route_unavailable_terminal_candidate(rejected_candidate, key) -> bool:
        """Route only the exact rejected unresolved quest claim to its terminal."""
        return (
            isinstance(rejected_candidate, DecisionCandidate)
            and rejected_candidate.reason in {
                "fixedquest:q22-travel:route-unavailable",
                "fixedquest:prepare-return:route-unavailable",
                "quest:enter:approach:route-unavailable",
                "fixedquest:claim:approach:route-unavailable",
                "fixedquest:request:approach:route-unavailable",
                "fixedquest:report-failed:approach:route-unavailable",
                "fixedquest:reward-approach:route-unavailable",
            }
            and rejected_candidate is key
        )





    # Closed list: additions are policy changes and require a dedicated pin.
    TOWN_PROGRESS_ALLOW_SET = frozenset({
        "emergency-lethal-danger",
        "weak-fainting-survival-absorb",
        "recall-entry-invariant",
        "nearby-threat-defer",
        "reserve-already-satisfied",
    })
























    def _refresh_carried_equipment_catalog(self, snapshot: Snapshot) -> None:
        """Refresh carried gear and release Home-only deferrals after withdrawal."""
        self._equipment_catalog.set_average_feeling_trusted(
            average_feeling_trusted(self._mutation_signature)
        )
        self._equipment_catalog.refresh_carried(
            snapshot.inventory, snapshot.equipment
        )
        best_case_gear.refresh_sold_unread(self, snapshot)
        carried_signatures = {
            self._item_signature(owned.item)
            for owned in self._equipment_catalog.items
            if owned.origin in {"pack", "equipped"}
        }
        home_signatures = {
            self._item_signature(owned.item)
            for owned in self._equipment_catalog.items
            if owned.origin == "home"
        }
        if self._equipment_catalog.home_scan_complete:
            self._deferred_home_items.difference_update(
                carried_signatures - home_signatures
            )

    def _choose_key_with_latch_capture(self, snapshot: Snapshot) -> str:
        capture_path = self._latch_capture_path
        if capture_path is None:
            return self._choose_key(snapshot)
        before = self._town_blocked_reason
        withdrawal_defect_before = bool(
            getattr(self, "_withdrawal_unfulfilled_defect", {})
        )
        try:
            predecision = latch_capture_checkpoint(self)
        except Exception:
            return self._choose_key(snapshot)
        key = self._choose_key(snapshot)
        try:
            assignment = self._latch_capture_assignment
            onset = (
                (
                    before is None
                    and self._town_blocked_reason is not None
                )
                or (
                    not withdrawal_defect_before
                    and bool(getattr(
                        self, "_withdrawal_unfulfilled_defect", {}
                    ))
                )
            ) and assignment is not None
            relative = 0 if onset else (
                CAPTURE_DECISIONS_AFTER_ONSET - self._latch_capture_remaining + 1
                if self._latch_capture_remaining > 0
                else -1
            )
            current = latch_capture_decision_record(
                self, snapshot, key, self.last_reason, before, predecision,
                assignment if onset else None, relative,
            )
            if onset:
                records = []
                if self._latch_capture_previous is not None:
                    previous = dict(self._latch_capture_previous)
                    previous["relative_decision"] = -1
                    records.append(previous)
                records.append(current)
                write_latch_capture_window(
                    capture_path,
                    records,
                    replace=True,
                    rotate_bytes=self._latch_capture_rotate_bytes,
                    generations=self._latch_capture_generations,
                )
                self._latch_capture_remaining = CAPTURE_DECISIONS_AFTER_ONSET
                self._latch_capture_assignment = None
            elif self._latch_capture_remaining > 0:
                write_latch_capture_window(
                    capture_path,
                    [current],
                    replace=False,
                    rotate_bytes=self._latch_capture_rotate_bytes,
                    generations=self._latch_capture_generations,
                )
                self._latch_capture_remaining -= 1
            self._latch_capture_previous = current
        except Exception:
            # Serialization and file-system failures are diagnostic failures;
            # the already-selected gameplay decision remains authoritative.
            pass
        return key

    def _home_atomic_withdraw_after_count(self, snapshot: Snapshot) -> int:
        """The pack's count of the posted Home take's kind on ``snapshot``."""
        move_identity = getattr(self, "_home_atomic_withdraw_move_identity", None)
        return (
            self._home_take_count(snapshot, move_identity)
            if move_identity is not None
            else self._inventory_signature_count(
                snapshot, self._home_atomic_withdraw_pending[0])
        )

    @claims(ClaimOwner.HOME_VISIT)
    def _observe_home_atomic_withdrawal_outside(self, snapshot: Snapshot) -> None:
        """Reconcile one posted single-item Home take on its outside board.

        The board is the take's outcome once the game turn moved past the posting
        board, or once the pack already holds the take (its count of the kind grew
        by the quantity).  The game emits a board before every command while the
        player's energy lasts (core/player-processor.cpp: the energy a command costs
        is ``randnor(100, 25)``), so the board after the store can carry the posting
        board's own turn: n1-a life-525 (2026-11-15 13:40:36, Lv37 Warrior) took the
        オークスレイヤーのパイク for the Home-full sale, stood outside on the same turn
        8552723 with it in the pack, and this reconciliation skipped the board.  The
        take was never settled: item processing then dropped the pending take, the
        errand stayed posted, its take was composed again and ``HomeErrandExecutor.post``
        raised "Home errand is not composable" (the bot crashed).  A same-turn board
        whose pack does not hold the take is still the in-flight entrance board (the
        stay key's board before the store UI consumes the take) and is not read.
        """
        pending_withdrawal = self._home_atomic_withdraw_pending
        if (
            pending_withdrawal is not None
            and snapshot.store is None
            and (
                self._store_visit is None
                or not self._store_visit.operation_posted
                or self._store_visit.operation_released
            )
            and (
                self._home_atomic_withdraw_posted_turn is None
                or snapshot.turn > self._home_atomic_withdraw_posted_turn
                or self._home_atomic_withdraw_after_count(snapshot)
                >= pending_withdrawal[1] + pending_withdrawal[3]
            )
        ):
            signature, before_count, withdrawn, quantity = pending_withdrawal
            visit_request = getattr(self._home_visit, "request", None)
            suspended_same_item = (
                visit_request is not None and visit_request.requester == "survival"
                and (any(request.item_identity == signature or request.address == signature
                         for request in self._home_visit.queued)
                     or (self._home_errand.active and self._home_errand.request is not None
                         and self._home_errand.request.signature == signature))
            )
            procurement_class = self._home_atomic_withdraw_procurement_class
            after_count = self._home_atomic_withdraw_after_count(snapshot)
            if getattr(self, "_home_visit", None) is not None:
                self._home_visit.observe_outside(
                    effect_observed=after_count >= before_count + quantity
                )
            if (
                self._home_errand.request is not None
                and self._home_errand.request.signature == signature
            ):
                self._home_errand.observe_outside(after_count)
            if after_count < before_count + quantity:
                self._release_claim_goal(
                    "target-unobserved", owners=("home-visit", "home-errand"),
                    kinds=(CLAIM_GOAL_OBSERVE,),
                    sources=(CLAIM_OBSERVE_STORE_OPERATION,),
                )
            self._home_atomic_withdraw_pending = None
            self._home_atomic_withdraw_procurement_class = None
            self._home_atomic_withdraw_move_identity = None
            self._home_atomic_withdraw_posted_turn = None
            self._home_entry_operation_posted = False
            if after_count >= before_count + quantity:
                # Design rev 9 item 3: the posted Home withdrawal's effect is
                # confirmed.  Before ``_release_invalid_store_visit``, which
                # can close the visit before the exit sees it.
                self._complete_observed_effect(
                    "home-withdraw-observed",
                    owners=CLAIM_HOME_EFFECT_OWNERS,
                    sources=CLAIM_HOME_EFFECT_SOURCES,
                )
                self._observe_home_operation_effect()
                if (
                    self._store_visit is not None
                    and self._store_visit.store_type == STORE_HOME
                ):
                    self._store_visit.operation_effect_observed = True
                    self._release_invalid_store_visit(snapshot)
                failure = self._home_procurement_withdraw_failure
                if (
                    failure is not None
                    and failure.get("item_class")
                    == self._procurement_equivalence(
                        self._procurement_class(withdrawn)
                    )
                ):
                    self._home_procurement_withdraw_failure = None
                tracked = getattr(self, "_withdrawal_unsatisfied_for", None)
                if tracked is not None and tracked[0] == signature:
                    self._withdrawal_unsatisfied_for = None
                self._confirm_home_withdrawal_address(
                    signature, self._home_atomic_withdraw_index,
                    taken=quantity,
                )
                if not suspended_same_item:
                    if same_memory(signature, self._home_pending_item):
                        self._home_pending_take_confirmed = signature
                    if signature in self._home_pending_batch:
                        self._home_pending_batch.remove(signature)
                    self._home_pending_quantities.pop(signature, None)
                if withdrawn.is_digging_tool:
                    # The queued operation, rather than the standing two-tool
                    # optimization target, is the departure premise.  Its
                    # observed inventory gain is confirmed completion.
                    self._home_digger_withdraw_pending = False
                suppression_withdrawal = (
                    same_memory(self._home_random_teleport_withdrawal, signature)
                )
                self._equipment_catalog.record_home_withdrawal(
                    withdrawn,
                    intent=(snapshot.turn, signature, before_count, quantity),
                    quantity=quantity,
                )
                # Gear a take brought out goes back unless the loadout uses it.
                spare_gear.note_taken(self, withdrawn)
                self._refresh_carried_equipment_catalog(snapshot)
                if suppression_withdrawal and same_memory(self._home_pending_item, signature):
                    self._home_pending_item = None
                    self._home_pending_slot = None
                    self._home_random_teleport_withdrawal = None
                if suppression_withdrawal:
                    # This atomic visit has no intervening store snapshot on
                    # which the ordinary leave handler can close the owning
                    # stop.  Report only this suppression withdrawal; other
                    # atomic Home operations retain their existing owners.
                    self._report_town_stop_pass(
                        snapshot,
                        STORE_HOME,
                        goal_satisfied=not self._home_owner_goal_pending(snapshot),
                        operation_completed=True,
                    )
                if (
                    withdrawn.tval == TVAL_SCROLL
                    and withdrawn.sval
                    in {SV_SCROLL_IDENTIFY, SV_SCROLL_STAR_IDENTIFY}
                    and (
                        same_memory(self._home_pending_item, signature)
                        or (
                            self._home_errand.request is not None
                            and self._home_errand.request.signature == signature
                            and self._home_errand.request.purpose == "identification"
                        )
                    )
                    and self._identification_need is not None
                ):
                    # This was the source transaction, not the downstream gear
                    # transaction. Release its address and re-arm the original
                    # candidate now that the source is physically carried.
                    self._home_pending_item = None
                    self._home_pending_slot = None
                    self._home_candidate_waiting = True
                if (
                    not suspended_same_item
                    and withdrawn.tval == TVAL_STAFF
                    and withdrawn.sval == SV_STAFF_IDENTIFY
                ):
                    if same_memory(self._home_pending_item, signature):
                        self._home_pending_item = None
                        self._home_pending_slot = None
                    self._home_pending_quantities.pop(signature, None)
                    self._report_town_stop_pass(
                        snapshot,
                        STORE_HOME,
                        goal_satisfied=self._identify_staff_ready(snapshot),
                        operation_completed=True,
                    )
            else:
                # The take is judged: nothing is in flight any more.  Left
                # open, the visit refused every other store's acquire until
                # its stuck limit, and the town end stopped first (n1-a
                # life-475 2026-11-04 01:53: three Teleport Away wands merged
                # into the carried one, whose name changed with its charges;
                # the Magic Shop's Identify staff stayed on its shelf).
                if (
                    self._store_visit is not None
                    and self._store_visit.store_type == STORE_HOME
                    and in_flight_clause(self._store_visit)
                    == "operation-released-effect-not-observed"
                ):
                    self._close_store_visit("home-take-unobserved")
                if same_memory(self._home_random_teleport_withdrawal, signature):
                    self._home_random_teleport_withdrawal = None
                retry_digger = (
                    withdrawn.is_digging_tool
                    and self._digger_home_withdraw_failures < 1
                )
                if retry_digger:
                    # The command failed against a page-relative address.  Do
                    # not let the generic observed/uncomposable rule consume
                    # the Home stop: retain the exact queued operation, discard
                    # the stale address space, and make the next attempt earn a
                    # fresh ~9 observation.  This is state based; the existing
                    # visible two-failure fallback is the bound.
                    self._home_pending_item = signature
                    self._home_digger_withdraw_pending = True
                    self._invalidate_home_observation()
                    self._rearm_town_store_for_new_work(
                        STORE_HOME, release_visit_bound=True
                    )
                else:
                    self._defer_home_item(signature, "atomic-withdraw-observed-failure")
                    if signature in self._home_pending_batch:
                        self._home_pending_batch.remove(signature)
                    self._home_pending_quantities.pop(signature, None)
                    if same_memory(self._home_pending_item, signature):
                        self._home_pending_item = None
                        self._home_pending_slot = None
                    if withdrawn.is_digging_tool:
                        # This is the bounded visible abandonment.  The
                        # standing fallback purchase now owns procurement.
                        self._home_digger_withdraw_pending = False
                self.last_reason = (
                    self._home_errand.reason("withdraw-failed")
                    if (
                        self._home_errand.request is not None
                        and self._home_errand.request.signature == signature
                    )
                    else "home:atomic-withdraw-failed"
                )
                if withdrawn.is_digging_tool:
                    self._digger_home_withdraw_failures += 1
                terminal_failure = not retry_digger
                if (
                    terminal_failure
                    and procurement_class is not None
                ):
                    self._home_procurement_withdraw_failure = {
                        "item_class": self._procurement_equivalence(
                            procurement_class
                        ),
                        "identity": signature,
                        "reason": self.last_reason,
                        "attempts": (
                            self._digger_home_withdraw_failures
                            if withdrawn.is_digging_tool else 1
                        ),
                        "turn": snapshot.turn,
                    }
                    # The failed command leaves the old catalogue unable to
                    # distinguish a rejected take from concurrently vanished
                    # stock.  Require the next gate decision to use a fresh
                    # complete Home census before applying the failure rule.
                    self._invalidate_home_observation()
                    self._rearm_town_store_for_new_work(
                        STORE_HOME, release_visit_bound=True
                    )
            self._home_atomic_withdraw_index = None

    @claims(ClaimOwner.HOME_VISIT)
    def _observe_home_atomic_deposit_outside(self, snapshot: Snapshot) -> None:
        """Consume the legacy deposit delta before any producer can take over."""
        home_full_message = any(
                "我が家にはもう置く場所がない" in message
                or "Your home is full" in message for message in snapshot.messages)
        if self._home_atomic_deposit_pending is not None and home_full_message:
            self._home_full_refused = True
        session = self._equipment_transaction_session
        if (home_full_message and session is not None
                and session.pending_action is not None
                and session.pending_action.kind == "deposit"):
            self._mark_equipment_home_full_unavailable(snapshot)
            session.block("deposit-refused")
        pending_deposit = self._home_atomic_deposit_pending
        if (
            snapshot.store is None
            and pending_deposit is not None
            and (
                self._store_visit is None
                or not self._store_visit.operation_posted
                or self._store_visit.operation_released
            )
        ):
            entries, _unused, posted_turn, unchanged_pages = pending_deposit
            if snapshot.turn > posted_turn:
                landed = tuple(
                    signature
                    for signature, count_before, expected_count in entries
                    if self._inventory_signature_count(snapshot, signature)
                    <= count_before - expected_count
                )
                deposit_observed = len(landed) == len(entries)
                if deposit_observed:
                    self._home_full_refused = False
                    if self._home_full_retry_deposits is not None:
                        self._home_full_retry_deposits = tuple(
                            entry for entry in self._home_full_retry_deposits
                            if entry[0] not in landed) or None
                    # Design rev 9 item 3: the posted Home deposit's effect is
                    # confirmed, before ``_release_invalid_store_visit``.
                    self._complete_observed_effect(
                        "home-deposit-observed",
                        owners=CLAIM_HOME_EFFECT_OWNERS,
                        sources=CLAIM_HOME_EFFECT_SOURCES,
                    )
                    self._observe_home_operation_effect()
                    if (
                        self._store_visit is not None
                        and self._store_visit.store_type == STORE_HOME
                    ):
                        self._store_visit.operation_effect_observed = True
                        self._release_invalid_store_visit(snapshot)
                    if getattr(self, "_home_visit", None) is not None:
                        self._home_visit.observe_outside(effect_observed=True)
                    self._home_entry_operation_posted = False
                    self._home_atomic_deposit_pending = None
                    self._invalidate_home_observation()
                elif self._home_full_refused or unchanged_pages + 1 >= STORE_STUCK_LIMIT:
                    # The game refused a deposit of the batch ("Your home is
                    # full"): what did not land never will, so the visit settles
                    # now rather than after STORE_STUCK_LIMIT boards.  Waiting
                    # held the Home executor in EXIT_PENDING, the mining kit's
                    # take could not start and the town end stopped first (n1-b
                    # life-370 2026-11-12 02:08, survival:recall_departure_ready).
                    # A11r2 discipline: never recompose against the page that
                    # failed to show the mutation.  Terminate this visit
                    # visibly and reject that identity for this visit.  It may
                    # become eligible only in a later visit epoch, whose normal
                    # Home scan supplies a new address space.
                    if getattr(self, "_home_visit", None) is not None:
                        self._home_visit.observe_outside(effect_observed=False)
                        report = self._home_visit.consume_report()
                        if report is not None:
                            marker = report.defect or report.outcome
                            self._pending_home_visit_report = (
                                f"home-visit:{report.request.requester}:{marker}"
                            )
                    self._home_entry_operation_posted = False
                    self._release_claim_goal(
                        "target-unobserved", owners=("home-visit", "home-errand"),
                        kinds=(CLAIM_GOAL_OBSERVE,),
                        sources=(CLAIM_OBSERVE_STORE_OPERATION,),
                    )
                    self._home_atomic_deposit_pending = None
                    blocked_entries = tuple(entry for entry in entries
                                            if entry[0] not in landed)
                    self._home_full_retry_deposits = None
                    home_full = False
                    if self._home_full_refused:
                        home_full = True
                        self._begin_home_full_relief(snapshot, blocked_entries, refused=True)
                    elif self._home_is_full(snapshot):
                        home_full = True
                        self._begin_home_full_relief(snapshot, blocked_entries)
                    rejected = {
                        signature
                        for signature, _count_before, _expected_count in entries
                        if signature not in landed
                    }
                    self._home_rejected_deposits.update(rejected)
                    if home_full:
                        # Refused for want of a slot only: a later page with a
                        # free slot makes it depositable again
                        # (_release_home_full_rejections).
                        self._home_full_rejected_deposits.update(rejected)
                    if (self._store_visit is not None
                            and self._store_visit.store_type == STORE_HOME):
                        self._close_store_visit("home-deposit-unobserved")
                    self.last_reason = "home:deposit-unobserved-rescan"
                else:
                    self._home_atomic_deposit_pending = (
                        entries, None, posted_turn, unchanged_pages + 1
                    )

    def _choose_key(self, snapshot: Snapshot) -> str | None:
        town_take_offers(self)
        self._execution_pending_post = None
        self._staged_shop_approach = None
        self._read_binding = None
        self.read_telemetry = {}
        self._store_entry_wait_owner = None
        self._store_entry_wait_key = None
        self._store_entry_wait_turn = None
        self._intentional_entrance_activation = False
        self._store_entry_failed_owner = None
        self._decision_sequence += 1
        self._equipment_departure_cache_token = None
        # The executor's POSTED state is the in-flight gate every reader of
        # ``state`` (weight shedding, the space deposit, Home knowledge scans,
        # destroys) consults.  Observe the posted wield/takeoff on each board,
        # not only when the next mutation is requested: a transaction's last
        # wield otherwise stays POSTED after its worn change was observed, and
        # those owners stay silenced for the rest of the town visit.  Each
        # fruitless board counts toward the executor's bounded release, once
        # per board (the driver re-decides the same board after a refused
        # post).  A command prepared on an earlier decision and never posted
        # is discarded first, in the executor and in the equipment
        # transaction that bound the same key (a key rewritten after
        # ``_choose_key`` returned it leaves both halves prepared).
        discarded = self._equipment_mutation.discard_unposted()
        if getattr(self, "_equipment_transaction_prepared_key", None) is not None:
            self._discard_unposted_equipment_transaction_command()
        released = self._equipment_mutation.observe(
            snapshot,
            count_fruitless=(
                snapshot
                is not getattr(self, "_equipment_mutation_counted_board", None)
            ),
        )
        self._equipment_mutation_counted_board = snapshot
        if (released or discarded) is not None:
            self._pending_mutation_report = released or discarded
        self._escape_state.begin_decision(snapshot, self._decision_sequence)
        self._observe_town_equipment_work(snapshot)
        # A slot's second round trip in this town visit closes the visit's equipment
        # transaction and keeps the worn kit (equipment_visit_journal ``settle``).
        equipment_visit_journal.settle(self, snapshot)
        # A worn banned piece that cannot come off while the search cannot run: a final stop by
        # name (owner 2026-11-22 Q7 「外せない時は名指しで止める」, policy_equipment).
        banned_stuck = self._banned_gear_stuck_stop(snapshot)
        if banned_stuck is not None:
            self.last_reason = banned_stuck
            return None
        light_halt = torch_release.light_halt(self, snapshot)
        if light_halt is not None:
            # Owner 2026-11-13: the crossbow light stops are final, nothing is sent
            # (no key: a town wait on an entrance would be rewritten into a step-off).
            self.last_reason = light_halt
            return None
        # A restarted process reads the absorbed-power lists it lacks first (turn-free).
        from hengbot.me_powers_refresh import resume_read_key
        resumed = resume_read_key(self, snapshot)
        if resumed is not None:
            return resumed
        # A caster's spell list this process lacks, as the absorbed-power lists (turn-free).
        from hengbot import realm_spell_book
        resumed = realm_spell_book.resume_read_key(self, snapshot)
        if resumed is not None:
            return resumed
        if dungeon_shop.page_open(snapshot):
            return dungeon_shop.leave_key(self, snapshot)
        if snapshot.store is not None and snapshot.player.recalling:
            # A lagged or externally observed store page cannot revive shopping
            # after departure is armed.  Leave under the departure owner so the
            # store handler cannot recover a fresh visit and later re-approach it.
            self._close_store_visit("recall-in-flight")
            self.last_reason = "town:wait-recall-leave"
            self._offer_execution(
                LEAVE_STORE_KEY, producer="departure",
                work_id="town:recall-leave-store",
                next_step="store.leave-for-recall",
                expected_effect="store-exited",
                continuation="recall.observe-arrival",
            )
            return LEAVE_STORE_KEY
        knowledge_exit_holder = town_standing_claim(self)
        knowledge_exit = getattr(knowledge_exit_holder, "execution", None)
        if (snapshot.store is None and snapshot.in_town
                and (catalogue_holder := town_home_catalogue_work_holder(self)) is not None
                and catalogue_holder.execution.continuation == "home.catalogue.acquire"):
            # The posted partial-page exit owns its outside continuation, even
            # with S3.3 OFF. Dispatch it before entrance acquisition can replace
            # the same work with another approach. A returned catalogue closes
            # this work before any subsequent Home operation is considered.
            self._store_leave_inflight = None
            if self._home_knowledge_current and not self._home_knowledge_invalidated:
                town_claim_exit_completion(self, snapshot, catalogue_holder, [])
            else:
                return self._home_catalogue_work_key(snapshot)
        if (snapshot.in_town and self._home_knowledge_scan_inflight
                and not self._home_knowledge_current
                and (relief_of(self) is not None
                     or self._home_full_retry_deposits is not None)):
            # A posted surplus-sale census keeps its observed scan owner even
            # when the unchanged board still shows the selling store.
            scan_key = self._town_producer_entry(
                "home-full-knowledge", lambda: self._home_full_knowledge_key(snapshot),
                family="home-scan")
            if scan_key is not None:
                return scan_key
        if (
            snapshot.store is not None and snapshot.store.store_type == STORE_HOME and (snapshot.store.stock_num is None or self._store_page_can_request_knowledge(snapshot)) and (not self._equipment_catalog.home_scan_complete or self._home_knowledge_invalidated) and (self._home_errand.needs_knowledge or 'home-scan-incomplete' in equipment_target.loadout_target_blockers(self) or (self._home_procurement_probe is not None or (self._home_visit.request is not None and self._home_visit.request.kind == HomeVisitKind.SCAN))) and (not self._home_knowledge_scan_requested) and (self._home_knowledge_scan_epoch is None) and (self._equipment_transaction_session is None) and (not self._town_space_deposit_actionable(snapshot)) and (self._store_leave_inflight is None) and (not self._defer_town_errand('home-errand' if self._home_errand.needs_knowledge else 'home-scan', 'choose-key-scan'))
        ):
            self.last_reason = (
                self._home_errand.reason("request-knowledge")
                if self._home_errand.needs_knowledge
                else "home:request-knowledge-scan"
            )
            self._offer_home_knowledge_request(
                producer="home-errand" if self._home_errand.needs_knowledge
                else "home-scan")
            return HOME_KNOWLEDGE_MACRO
        if (
            snapshot.store is None
            and snapshot.in_town
            and class_roles.plays_as_warrior(snapshot.player.class_id)
            and self._active_quest_id(snapshot) is None
            and "quest-request" not in self._town_turn_arbiter._retired
            and len(snapshot.inventory) >= PACK_CAPACITY - HOME_BATCH_RESERVED_SLOTS - 1
            and not self._town_space_deposit_actionable(snapshot)
            and self._home_atomic_withdraw_pending is None
            and self._home_atomic_deposit_pending is None
            and not self._home_entry_operation_posted
            and not (self._home_errand.needs_knowledge
                     and knowledge_exit is not None
                     and knowledge_exit.continuation == "home.knowledge.request")
            and relief_of(self) is None
            and self._home_full_retry_deposits is None
            and (not self._equipment_catalog.home_scan_complete
                 or self._home_knowledge_invalidated)
            and not (
                self._equipment_transaction_session is not None
                and self._equipment_transaction_session.current_action is not None
                and self._equipment_transaction_session.required_context == "outside_home"
            )
            and not self._equipment_home_work_deferred()
            and not self._defer_town_errand("equipment-txn", "acquire-home-catalog")
        ):
            here = snapshot.grid_at(snapshot.player.position)
            if (
                (here is not None and here.store_number == STORE_HOME)
                or (here is None and self._current_town_has_home(snapshot))
            ):
                catalogue_key = (self._equipment_catalogue_only(snapshot)
                                 and self._ensure_home_visit_request(snapshot)
                                 and self._town_producer_entry(
                    "_home_catalogue_work_key",
                    lambda: self._home_catalogue_work_key(snapshot),
                    family="equipment-txn",
                ))
                if isinstance(catalogue_key, str):
                    return catalogue_key
                self._ensure_home_visit_request(snapshot)
                self._request_store_trip(STORE_HOME, 'equipment-txn')
                self.last_reason = "equipment-transaction:acquire-home-catalog"
                key = self._shopping_approach_key(
                    snapshot, snapshot.player.position,
                    "equipment-transaction:travel-home",
                )
                if key is not None:
                    self._offer_execution(
                        key, producer="equipment-txn",
                        work_id="equipment:acquire-home-catalog",
                        next_step="home.approach-for-equipment-catalog",
                        expected_effect="home-catalog-available",
                    )
                else:
                    approach_answer.note_stop(self, "home-approach-unavailable")
                    self._offer_execution_no_step(
                        producer="equipment-txn",
                        work_id="equipment:acquire-home-catalog",
                        cause="home-approach-unavailable",
                    )
                return key
        if (snapshot.store is None and snapshot.in_town
                and knowledge_exit_holder is not None and knowledge_exit_holder.is_open
                and knowledge_exit_holder.owner.value in {"home-scan", "home-errand"}
                and knowledge_exit is not None
                and knowledge_exit.expected_effect == "outside-store"
                and knowledge_exit.continuation == "home.knowledge.request"
                and (relief_of(self) is not None
                     or self._home_full_retry_deposits is not None
                     or self._home_errand.needs_knowledge
                     or ((not self._home_knowledge_current or self._home_knowledge_invalidated)
                         and (self._home_visit.request is None
                          or self._home_visit.request.kind == HomeVisitKind.SCAN)
                         and not self._town_space_deposit_actionable(snapshot)
                         and self._home_pending_item is None
                         and not self._home_pending_batch
                         and self._home_atomic_withdraw_pending is None
                         and self._home_atomic_deposit_pending is None
                         and self._equipment_transaction_session is None))):
            # Keep an earlier equipment catalogue acquisition ahead of a
            # generic scan exit. Filed takes and full-Home relief bypass that
            # gate and resume their own observed knowledge continuation.
            family = knowledge_exit_holder.owner.value
            self._store_leave_inflight = None
            self._complete_claim_goal("home-knowledge-store-exited", owners=(family,))
            scan_key = self._town_producer_entry(
                "home-knowledge-after-exit",
                lambda: (self._home_errand_knowledge_key(snapshot)
                         if family == "home-errand"
                         else self._home_full_knowledge_key(snapshot)), family=family)
            if scan_key is not None:
                return scan_key
        if (
            snapshot.store is not None
            and snapshot.store.store_type == STORE_HOME
            and self._home_knowledge_current
            and getattr(snapshot.store, "stock_num", None) is not None
            and snapshot.store.stock_num != self._home_scan_item_count
        ):
            # The in-store count and ~9 are independent observations.  Whichever
            # arrives second invalidates a contradictory address catalogue.
            self._invalidate_home_observation()
        if (
            snapshot.store is not None
            and snapshot.store.store_type == STORE_HOME
            and getattr(snapshot.store, "page_size", None) is not None
            and snapshot.store.page_size > 0
        ):
            self._home_page_size = snapshot.store.page_size
            self._record_observed_home_addresses(snapshot)
        if (
            snapshot.store is not None
            and snapshot.store.store_type == STORE_HOME
            and not snapshot.store.items
            and (snapshot.store.stock_num == 0
                 or (snapshot.store.stock_num is None
                     and snapshot.store.page_top is None
                     and snapshot.store.page_size is None))
        ):
            # Zero stock (or the legacy unpaged envelope) proves empty Home.
            # An empty page of known nonzero stock cannot prove absence.
            self._adopt_home_catalogue(())
            self._home_scan_item_count = 0
            self._home_scan_source = "observed-home-page"
            self._prepare_equipment_optimization(snapshot)
        if (
            snapshot.store is not None
            and snapshot.store.store_type == STORE_HOME
            and getattr(self, "_home_visit", None) is not None
            and self._home_visit.entry_pending
        ):
            self._home_visit.observe_inside(
                (
                    snapshot.store.page_top,
                    snapshot.store.page_size,
                    tuple(
                        self._item_signature(item)
                        for item in snapshot.store.items
                    ),
                ),
                self._decision_sequence,
            )
        decision_floor = getattr(snapshot, "floor_key", None)
        if self._unviable_quest_floor != decision_floor:
            self._unviable_quest_floor = None
        if self._escape_sustain_floor != decision_floor:
            self._escape_sustain_floor = decision_floor
            self._escape_sustain_active = False
            self._escape_sustain_non_escape_decisions = 0
            self._escape_speed_baseline = None
            self._escape_speed_attempted = False
            self._escape_haste_seen = False
            self._escape_start_on_threat = False
        latest_snapshot = snapshot
        self._decision_input_snapshot = latest_snapshot
        # Immutable, so the decision-row observer scope (cli
        # _PolicyObserverScope) shares it instead of copying it: the town
        # fact refresh recognizes this board's emitted window by identity, and
        # a copy made every telemetry capture rerun its full-map pass.
        self._emitted_t = frozenset(
            (position.y, position.x)
            for position in getattr(snapshot, "grids", {})
        )
        snapshot = self._with_grid_memory(snapshot)
        _town_fact_views[self] = (
            getattr(latest_snapshot, "grids", None), snapshot.grids, self._emitted_t,
        )
        self._begin_map_predicate_cache(snapshot)
        # Posted entry observation is handled before ``_decide``, so its empty
        # wait would otherwise bypass the registered release evaluators.  Run
        # them only at that early-return seam: a blanket public-boundary call
        # would reorder every decision path, while the ordinary one-shot wait
        # still reaches the same evaluators at the start of ``_decide``.
        if self._store_entry_posted_owner is not None:
            self._evaluate_cross_decision_latches(snapshot)
        # A hunter the character cannot beat is answered before the store-entry wait re-walks the
        # errand toward it (n1-b life-437 2026-12-08, town_hostile_avoid).
        from hengbot import town_hostile_avoid
        avoided = town_hostile_avoid.key(self, snapshot)
        if avoided is not None:
            return avoided
        posted_entry_owner = self._store_entry_posted_owner
        if posted_entry_owner is not None:
            if (
                snapshot.store is not None
                and snapshot.store.store_type == posted_entry_owner
                and self._store_visit is not None
            ):
                self._store_visit.transition(StoreVisitPhase.OPERATING)
                self._store_visit.posted_sequence = None
                posted_entry_owner = None
            elif snapshot.store is not None:
                # The store page is positive game-state evidence. A posted
                # entry for a different store cannot remain authoritative or
                # be retried as a surface direction while this page is open.
                # Release the mismatched visit at its source; the ordinary
                # in-store handler below now owns the observed store.
                self._store_entry_posted_owner = None
                self._close_store_visit("different-store-observed")
                posted_entry_owner = None
        if posted_entry_owner is not None:
            observed_failed_entry = snapshot.store is None and any(
                "The doors are locked." in message
                or "ドアに鍵がかかっている" in message
                for message in snapshot.messages
            )
            here = snapshot.grid_at(snapshot.player.position)
            # The executor's binding is (sequence, owner), but the owner is the
            # decision's final reason label, which detectors may relabel (e.g.
            # the town progress invariant emitting this same native travel as
            # "...=>town-progress-invariant:approach").  posted_sequence is set
            # only when the posted key equalled the armed native-travel wait
            # key, so the sequence alone identifies the travel operation; an
            # owner-label allowlist left relabelled travels waiting forever.
            interrupted_travel_entry = bool(
                snapshot.store is None
                and self._store_visit is not None
                and (self._store_entry_wait_key or "").startswith("\x1b`")
                and (
                    snapshot.completed_operation_sequence is not None
                    and snapshot.completed_operation_sequence
                        == self._store_visit.posted_sequence
                    and here is not None
                    and here.store_number != posted_entry_owner
                    # The game cannot travel or enter from an unseen own grid,
                    # so such a board after the post is the route's end, not a
                    # lagged surface (the emitter omits the unseen own cell).
                    or self._store_visit.posted_sequence is not None
                    and self._native_travel_sightless(snapshot)
                )
            )
            travel_continue_prompt = snapshot.store is None and any(
                "トラベルを継続しますか" in message
                or "continue previous travel" in message.lower()
                for message in snapshot.messages
            )
            # Failure requires positive message evidence; a lagged store=None
            # is not evidence.  Termination is nevertheless total: both
            # branches discharge the one-shot owner in this decision.  The
            # refusal branch lets routing step off below; the in-flight branch
            # returns an empty, unsent decision now and normal routing owns the
            # next snapshot.  Neither branch retains a wait or emits a filler.
            if observed_failed_entry:
                self._store_entry_posted_owner = None
                self._store_entry_failed_owner = posted_entry_owner
            elif interrupted_travel_entry or travel_continue_prompt:
                # The executor bound this board to the same accepted native
                # travel operation. Reaching its post-key COMMAND barrier
                # proves travel ended. A non-entrance cell therefore proves
                # entry was not achieved. Release only the entry post and let the
                # existing approach owner re-plan in this same decision.
                interrupted_sequence = getattr(self._store_visit, "posted_sequence", None)
                self._store_entry_posted_owner = None
                if self._store_visit is not None:
                    self._store_visit.transition(StoreVisitPhase.APPROACHING)
                if interrupted_travel_entry:
                    self._release_town_travel_claim(
                        "town-travel:interrupted-entry"
                    )
                    self._town_travel_state = None
                # Short native travel ended outside Home. Keep the phase's
                # producer responsible for composing and declaring its retry.
                # A town fight is survival (owner 2026-10-31): a hostile beside
                # the player is fought on this board, not walked past for one.
                step = None if town_last_stand.fights_beside(self, snapshot) else (
                    self._shopping_approach_step(
                        snapshot, posted_entry_owner, router_plan_stop=True
                    ))
                if step is not None:
                    self.last_reason = "store:entry-interrupted-replan"
                    replan = self._shopping_approach_key(
                        snapshot, step, self.last_reason
                    )
                    # The router's walk yields to a holder whose own walk this was: that owner
                    # sends it again from its own rung below (holder_walk, n1-b life-472).
                    if replan or not holder_walk.owns_interrupted_walk(
                            self, interrupted_sequence):
                        return replan
            else:
                visit = self._store_visit
                entry_observation_pending = bool(
                    visit is not None
                    and visit.posted_sequence is not None
                    and self._decision_sequence == visit.posted_sequence + 1
                )
                if (
                    visit is not None
                    and visit.store_type == STORE_HOME
                    and visit.operation_posted
                ):
                    # The staged command and entrance are one owner. A lagged
                    # surface snapshot cannot discharge only the entry half:
                    # that strands operation_posted in APPROACHING, where no
                    # producer can consume or release it. Keep the posted
                    # sequence for the matching page or the existing whole-
                    # visit posted-entry-unobserved release.
                    withdrawal = self._home_atomic_withdraw_pending
                    deposit = self._home_atomic_deposit_pending
                    deposit_observed = bool(
                        deposit is not None
                        and all(
                            self._inventory_signature_count(snapshot, signature)
                            <= count_before - expected_count
                            for signature, count_before, expected_count
                            in deposit[0]
                        )
                    )
                    observed_effect = bool(
                        withdrawal is not None
                        and (
                            self._home_take_count(
                                snapshot,
                                getattr(
                                    self, "_home_atomic_withdraw_move_identity", None
                                ),
                            ) >= withdrawal[1] + withdrawal[3]
                            if getattr(
                                self, "_home_atomic_withdraw_move_identity", None
                            ) is not None
                            else self._inventory_signature_count(
                                snapshot, withdrawal[0]
                            ) >= withdrawal[1] + withdrawal[3]
                        )
                    ) or deposit_observed
                    if not observed_effect:
                        self.last_reason = "store:entry-await-observation"
                        return ""
                    # A completed composed command is stronger evidence than
                    # the absent intermediate store page. Let the established
                    # outside observers consume and close it below.
                    visit.operation_released = True
                if not entry_observation_pending and not (
                    visit is not None
                    and visit.operation_posted
                    and not visit.operation_released
                ):
                    # Only the first decision after a confirmed post can be
                    # the lagged surface paired with that entry. Later surface
                    # snapshots are routing observations, so release the
                    # posted owner instead of absorbing the captured window.
                    self._store_entry_posted_owner = None
                    self._release_claim_goal(
                        "store-entry-unobserved", owners=("store-router",),
                        kinds=("Observe",), sources=(CLAIM_OBSERVE_STORE_ENTRY,))
                    if self._store_visit is not None:
                        self._store_visit.transition(StoreVisitPhase.APPROACHING)
                state = self._town_travel_state
                short_travel = bool(
                    state is not None
                    and visit is not None
                    and not visit.operation_posted
                    and not entry_observation_pending
                    and (self._store_entry_wait_key or "").startswith("\x1b`")
                    and snapshot.turn > state.last_turn
                    and snapshot.player.position != state.goal
                    and snapshot.player.position.distance_to(state.goal)
                    < state.best_distance
                )
                if short_travel:
                    # The prior decision already consumed the lagged surface
                    # board paired with the native-travel post.  A subsequent
                    # later-turn board still short of the entrance proves the
                    # travel completed without entering; release the barrier
                    # and let the existing approach owner route immediately.
                    self._store_entry_posted_owner = None
                    if self._store_visit is not None:
                        self._store_visit.transition(StoreVisitPhase.APPROACHING)
                    self.last_reason = "store:entry-interrupted-replan"
                    travel = self._town_travel_key(
                        snapshot,
                        state.goal,
                        self._store_entry_wait_key,
                        self.last_reason,
                    )
                    if travel is not None:
                        self._store_entry_wait_owner = posted_entry_owner
                        self._store_entry_wait_key = travel
                        self._store_entry_wait_turn = snapshot.turn
                        return travel
                if (
                    state is not None
                    and (self._store_entry_wait_key or "").startswith("\x1b`")
                    and self.last_reason == "store:entry-interrupted-replan"
                    and state.last_turn == snapshot.turn
                    and snapshot.player.position.distance_to(state.goal)
                    >= state.best_distance
                ):
                    # The first interrupted-travel observation already proved
                    # that the original native route ended away from the
                    # entrance. If its immediate replan returns the same board,
                    # abandon native travel and route by the walking fallback.
                    # A duplicate board after the original post alone is only
                    # a lagged entry observation and must retain the barrier.
                    self._town_travel_fallback = state.goal
                    self._release_town_travel_claim(
                        "town-travel:interrupted-replan-repeated"
                    )
                    self._town_travel_state = None
                    if (
                        entry_observation_pending
                        and snapshot.player.position != state.goal
                    ):
                        # The native route has stopped away from its entrance,
                        # so there is no longer an entry observation to await.
                        # Release the post and immediately let the established
                        # approach owner route using the walking fallback.
                        self._store_entry_posted_owner = None
                        if self._store_visit is not None:
                            self._store_visit.transition(
                                StoreVisitPhase.APPROACHING
                            )
                        step = self._shopping_approach_step(
                            snapshot, posted_entry_owner, router_plan_stop=True
                        )
                        if step is not None:
                            self.last_reason = (
                                "store:entry-interrupted-replan"
                            )
                            return self._shopping_approach_key(
                                snapshot, step, self.last_reason
                            )
                if entry_observation_pending:
                    self.last_reason = (
                        "shop:one-shot-in-flight"
                        if visit is not None and visit.operation_posted
                        and visit.operation_producer_family in {"shop-buy", "shop-sell"}
                        else "store:entry-await-observation"
                    )
                    self._offer_execution_awaiting(
                        "", producer=(visit.operation_producer_family
                                      if visit is not None and visit.operation_posted
                                      else "store-router"),
                        work_id=f"store-entry:{posted_entry_owner}",
                        operation_ref=f"decision:{visit.posted_sequence}:{self._store_entry_wait_key}",
                        expected_effect="store-page-open", continuation="store.entry.observe")
                    return ""
        pending_store_transaction = (
            self._town_visit_ledger.pending_store_transaction
        )
        if (
            snapshot.store is not None
            and pending_store_transaction is not None
            and snapshot.store.store_type == pending_store_transaction[0]
            and self._decision_sequence > pending_store_transaction[1]
            and not (
                snapshot.store.store_type == STORE_HOME
                and self._home_entry_operation_posted
            )
            and not (
                self._store_buy_inflight is not None
                and self._store_buy_inflight[0] == snapshot.store.store_type
            )
        ):
            # Any subsequent page from the same store is the observation the
            # transaction was waiting for.  The individual buy/sell/Home
            # handlers still decide whether it made progress; this correlation
            # only prevents an interleaved surface page from authorizing a
            # step-off/re-entry by itself.
            self._town_visit_ledger.pending_store_transaction = None
            self._town_visit_ledger.pending_store_context_waits = 0
        self._observe_home_history(snapshot)
        self._observe_star_remove_curse_reserve_inflight(snapshot)
        self._observe_home_atomic_withdrawal_outside(snapshot)
        # Shop one-shots complete (or become retryable) only from the following
        # outside inventory/gold observation.  No in-store confirmation phase
        # owns a key.  An in-store operation's own post-operation store board
        # is state-bound by the executor and confirms it in place
        # (SOL-DESIGN-store-reentry-20261003 3.1 "effect confirmation").
        in_store_board = self._in_store_post_op_board(snapshot)
        if (
            (snapshot.store is None or in_store_board)
            and self._store_buy_inflight is not None
            and (
                self._store_visit is None
                or not self._store_visit.operation_posted
                or self._store_visit.operation_released
            )
        ):
            (
                watched_store,
                watched_signature,
                before_count,
                before_gold,
                wait_count,
                action_generation,
            ) = self._store_buy_inflight
            magic_staff = (watched_store == STORE_MAGIC
                           and watched_signature[1:] == (TVAL_STAFF, SV_STAFF_IDENTIFY))
            magic_watch = getattr(self, "_magic_staff_buy_watch", None)
            matched_staff_count = (sum(
                item.count for item in snapshot.inventory
                if item.tval == TVAL_STAFF and item.sval == SV_STAFF_IDENTIFY
                and item.charges == magic_watch[1]
            ) if magic_staff and magic_watch is not None else 0)
            confirmed = (bool(
                magic_watch is not None and magic_watch[0] == action_generation
                and matched_staff_count > magic_watch[2]
            ) if magic_staff else (
                self._inventory_signature_count(snapshot, watched_signature)
                > before_count
                or snapshot.player.gold < before_gold
            ))
            if confirmed:
                if magic_staff:
                    self._magic_staff_buy_receipt = (
                        watched_store, action_generation, watched_signature,
                        magic_watch[1], magic_watch[2], matched_staff_count,
                    )
                # Design rev 9 item 3: the posted purchase is confirmed.
                self._complete_observed_effect(
                    "purchase-observed",
                    owners=(ClaimOwner.SHOP_BUY,),
                    sources=(CLAIM_OBSERVE_STORE_OPERATION,),
                )
                self._town_visit_purchases.add(watched_signature)
                bought = max(
                    0,
                    self._inventory_signature_count(snapshot, watched_signature)
                    - before_count,
                )
                if magic_staff:
                    bought = matched_staff_count - magic_watch[2]
                self._town_visit_purchase_quantities[watched_signature] = (
                    self._town_visit_purchase_quantities.get(watched_signature, 0)
                    + bought
                )
                # A successful purchase is fresh evidence for this supplier.
                # In particular, the repetition repair may have inherited an
                # attempted-store latch and restock wait from the cycle it is
                # breaking; neither may survive observed purchase progress.
                self._town_store_attempted.pop(watched_store, None)
                self._town_restock_wait_until = None
                if self._store_visit is not None:
                    self._store_visit.operation_posted = False
                    self._store_visit.operation_effect_observed = True
                self._store_buy_inflight = None
                ability_gear.note_bought(self, snapshot, watched_store, watched_signature)
                self._in_store_best_effort("_note_shelf_trade",
                    snapshot, watched_store, "buy", watched_signature, bought,
                    gold_spent=before_gold - snapshot.player.gold,
                )
                if in_store_board:
                    self._in_store_effect_confirmed(snapshot)
                bought_item = next(
                    (
                        item for item in snapshot.inventory
                        if self._item_signature(item) == watched_signature
                        and item.tval == TVAL_STAFF
                        and item.sval == SV_STAFF_IDENTIFY
                    ),
                    None,
                )
                if (
                    bought_item is not None
                    and self._identify_staff_ready(snapshot)
                ):
                    self._identify_staff_mining_plan = False
            elif in_store_board:
                # No effect on the state-bound page: no in-store retry and no
                # outside wait is charged here; the entry ends.
                pass
            elif wait_count + 1 >= STORE_STUCK_LIMIT:
                self._store_buy_inflight = None
                self._close_store_visit("one-shot-buy-unconfirmed")
            else:
                self._store_buy_inflight = (
                    watched_store,
                    watched_signature,
                    before_count,
                    before_gold,
                    wait_count + 1,
                    action_generation,
                )
        if (
            (snapshot.store is None or in_store_board)
            and self._batch_sell_pending is not None
            and self._batch_sell_pending.get("phase") == "await-sale"
            and (
                self._store_visit is None
                or not self._store_visit.operation_posted
                or self._store_visit.operation_released
            )
        ):
            # Match the buy lifecycle: lagged surface and intermediate store
            # pages remain owned by the posted one-shot.  Only its own pack or
            # gold effect, visit closure, or the shared wait budget can release
            # it.  In particular, a merely outside page is not a negative sale
            # observation and must not advance the ordinary attempt record.
            pending = self._batch_sell_pending
            entries = pending["entries"]
            confirmed = snapshot.player.gold > pending["before_gold"]
            for entry in entries:
                survivor = next((
                    current for current in snapshot.inventory
                    if self._sale_item_identity(current) == entry["signature"]
                    and self._item_has_sale_tag(current, str(entry["tag"]))
                ), None)
                expected = entry["count"] - entry["quantity"]
                if survivor is None or survivor.count <= expected:
                    confirmed = True
            wait_count = int(pending.get("wait_count", 0))
            if not confirmed and any(game_messages.line_text(message) in STORE_FULL_SALE_MESSAGES
                                     for message in snapshot.messages):
                # The store had no room (store/sell-order.cpp): no sale is coming.  Left
                # waiting, the re-entered page found the posted sale still owning it and
                # sent no key (n1-c life-217 2026-11-19 16:44, no-key-exhausted).
                full_store = int(pending["store_type"])
                self._close_store_visit("one-shot-sale-store-full")
                self.note_store_full(full_store)
            elif confirmed or (not in_store_board and wait_count + 1 >= STORE_STUCK_LIMIT):
                pending_store = int(pending["store_type"])
                self._batch_sell_key(
                    replace(snapshot, store=StoreState(pending_store, []))
                )
                if confirmed:
                    for entry in entries:
                        self._in_store_best_effort("_note_shelf_trade",
                            snapshot, pending_store, "sell",
                            entry["signature"], int(entry.get("quantity", 0)),
                        )
                    if in_store_board:
                        self._in_store_effect_confirmed(snapshot)
            elif not in_store_board:
                pending["wait_count"] = wait_count + 1
        self._in_store_best_effort("_in_store_shadow_visit_outcome", snapshot)
        self._refresh_carried_equipment_catalog(snapshot)
        if snapshot.store is not None and snapshot.store.store_type == STORE_HOME:
            fresh_home_entry = not self._last_snapshot_was_store
            if fresh_home_entry and self._home_knowledge_scan_epoch is None:
                self._home_knowledge_scan_requested = False
                self._home_knowledge_scan_inflight = False
                self._home_knowledge_scan_retries_remaining = 1
                self._home_knowledge_scan_leave_turn = None
        if self._equipment_transaction_session is not None:
            session = self._equipment_transaction_session
            pending = session.pending_action
            posted_command = session.posted_command_id
            operation_outcome = getattr(
                self, "_equipment_transaction_operation_outcome", None
            )
            advanced = session.observe(observe_equipment_transactions(
                snapshot, operation_outcome=operation_outcome,
            ))
            self._equipment_transaction_operation_outcome = None
            if (advanced and pending is not None and pending.kind in {"deposit", "withdraw"}
                    and self._equipment_transaction_posted_catalog_update is not None):
                # Legacy atomic Home operations reconcile their knowledge at
                # their own observed effect seam. Direct prepared transaction
                # operations carry the update fenced to this session below.
                self._invalidate_home_observation()
                self._equipment_transaction_home_pages = None
            catalog_update = self._equipment_transaction_posted_catalog_update
            if advanced and catalog_update is not None:
                target_id, action_index, command, kind, item, intent = catalog_update
                if (target_id == session.target_loadout_id
                        and action_index == session.index - 1
                        and command == posted_command):
                    if self._open_home_page_is_complete(snapshot):
                        self._adopt_home_catalogue(tuple(
                            self._inventory_item_from_store_item(ware)
                            for ware in snapshot.store.items))
                    elif item.count > 1:
                        # Reacquire a split stack's actual name/count from
                        # observed pages, preserving its physical move identity.
                        self._equipment_catalog.invalidate_home()
                    elif kind == "deposit":
                        self._equipment_catalog.record_home_deposit(item, intent=intent)
                    elif kind == "withdraw":
                        self._equipment_catalog.record_home_withdrawal(item, intent=intent)
                self._equipment_transaction_posted_catalog_update = None
            if (
                advanced
                and pending is not None
                and pending.kind in {"deposit", "withdraw"}
            ):
                # The confirmed transaction moved an item into or out of Home.
                self._observe_home_operation_effect()
            if advanced and pending is not None:
                if (
                    pending.kind == 'takeoff' and pending.target_slot is not None
                ):
                    self._equipment_transaction_owned_items.append(
                        (
                            pending.move_identity or pending.item_identity,
                            pending.target_slot,
                        )
                    )
                elif pending.kind in {"equip", "reposition"}:
                    self._release_equipment_transaction_owned_item(
                        pending.move_identity or pending.item_identity
                    )
                elif pending.kind == "deposit":
                    self._release_equipment_transaction_owned_item(
                        pending.move_identity or pending.item_identity
                    )
            reconciled_any = False
            reconciled_index = session.index
            while session.reconcile_carried(snapshot):
                reconciled_any = True
                # Only already observed carried/worn targets can advance here.
                for reconciled in session.plan.actions[reconciled_index:session.index]:
                    if reconciled.kind in {"equip", "reposition"}:
                        self._release_equipment_transaction_owned_item(
                            reconciled.move_identity or reconciled.item_identity)
                reconciled_index = session.index
            # A deposit of gear the game took out of the pack is moot; the
            # rest of the plan completes (n1-a life-505 2026-11-10).
            if equipment_pack_loss.skip_lost_deposits(self, session):
                reconciled_any = True
            if (advanced or reconciled_any) and not session.complete:
                held = town_standing_claim(self)
                declaration = getattr(held, "execution", None)
                if (held is not None and held.owner.value == "equipment-txn"
                        and declaration is not None
                        and declaration.continuation == "equipment.next-action"):
                    action = session.current_action
                    town_hold_claims(self).declare_execution(
                        held.claim_id, producer="equipment-txn",
                        work_id=f"equipment:{session.target_loadout_id}:{session.index}",
                        state="acting", next_step="equipment.next-action",
                        arguments=(action.kind, action.target_slot, action.item_identity),
                        expected_effect="equipment-action-confirmed",
                        continuation="equipment.next-action", budget_ref=declaration.budget_ref)
            if self._equipment_transaction_session.complete:
                self._retire_replaced_equipment_transaction_owned_items(
                    snapshot, self._equipment_transaction_session
                )
                if (
                    self._equipment_transaction_restoring
                    and self._equipment_transaction_owned_items
                ):
                    # The recoverable prefix is complete.  Reconcile it and
                    # rebuild the remainder before any ordinary town policy can
                    # observe a session gap.
                    self._abandon_blocked_equipment_transaction(snapshot)
                    equipment_target.invalidate_loadout_search(self)
                else:
                    self._complete_equipment_transaction_claim()
                    # The plan ran to its end (equipment_visit_journal ``refuses_repeat``).
                    equipment_visit_journal.note_completed(
                        self, snapshot, self._equipment_transaction_session)
                    self._equipment_transaction_session = None
                    self._equipment_transaction_restoring = False
                    self._equipment_transaction_restore_terminal = None
                    self._equipment_transaction_restore_remainder = ()
                    equipment_target.invalidate_loadout_search(self)
                    if self._equipment_transaction_route_terminal_pending:
                        self._close_equipment_route_repeat(snapshot, None)
        if (getattr(self, '_crossarea_fundraising_enforced', False) and self.last_reason in {*()}):
            return WAIT_KEY
        self._observe(snapshot, observation=latest_snapshot)
        if snapshot.inside_arena:
            return arena.fight_key(self, snapshot)
        if ((snapshot.in_town or snapshot.store is not None)
                and self._effective_town_id(snapshot) > OUTPOST_TOWN_ID
                and (snapshot.player.gold < TOWN_TELEPORT_COST
                     or getattr(self, "_outpost_fare_recovering", False)
                     or getattr(self, "_outpost_fare_dive", False))):
            self._build_grid_index(snapshot)
            recovery = self._outpost_fare_recovery_key(snapshot)
            if recovery is not None:
                return recovery
        elif snapshot.in_town and self._effective_town_id(snapshot) == OUTPOST_TOWN_ID:
            self._outpost_fare_recovering = False
            self._outpost_fare_dive = False
        if (snapshot.in_town and snapshot.store is None
                and self._cross_town_circuit_under_way(snapshot)
                and self._cross_town_quest_hold(snapshot)
                and not self._cross_town_shopping_hold(snapshot)):
            # Local suppliers are exhausted. Finish the admitted circuit's
            # next leg before a quest/restock owner can buy another fare.
            # The leg's inn route reads this board's grid index, built here
            # as for the fare recovery above (without it the route was
            # "unroutable" and the circuit ended at its first leg).
            self._build_grid_index(snapshot)
            key = self._town_producer_entry(
                "_cross_town_shopping_key",
                lambda: self._cross_town_shopping_key(snapshot), family="cross-town")
            if key is not None:
                return key
        if not self._observe_fundraising_transport(snapshot):
            purpose_record = self._fundraising_purpose_record
            if purpose_record is not None:
                town_hold_claims(self).set_bar(ClaimBar(
                    owner=ClaimOwner.FUNDRAISING,
                    goal=claim_observe(
                        ("fundraising-purpose",
                         str(purpose_record.purpose.identity)), None,
                        source="fundraising-purpose",
                    ),
                    kind=CLAIM_BAR_ERRAND,
                    clearance=town_claim_errand_clearance(
                        self, snapshot, "fundraising", None
                    ),
                    rung="fundraising",
                    since_turn=snapshot.turn,
                    since_sequence=self._decision_sequence,
                    claim_id=purpose_record.purpose.identity,
                    ending=f"failed:{purpose_record.failure}",
                ))
            self.last_reason = (
                "ownership:contract-conflict:fundraising:wrong-destination"
            )
            return WAIT_KEY
        self._nav_ledger.begin_decision()
        self.escape_ladder_telemetry = None
        self.town_teleport_refusal = None
        self._fruitless_disengage_spent_this_decision = False
        if (self._home_errand.state == HomeErrandState.STOPPED
                and not quest_optional_carry.release_stopped(self)
                and not finale_prep.release_stopped(self)):
            self._release_claim_goal(
                "home-errand-stopped", owners=("home-errand",),
                kinds=(CLAIM_GOAL_OBSERVE,),
                sources=(CLAIM_OBSERVE_STORE_OPERATION,),
            )
            self.last_reason = self._home_errand.reason("stopped")
            return WAIT_KEY
        if (
            snapshot.store is None
            and getattr(snapshot, "in_town", False)
            and not self._opening_q1_active(snapshot)
            and (
                "home-scan-incomplete" in equipment_target.loadout_target_blockers(self)
                or self._home_available(snapshot)
            )
            and not snapshot.player.recalling
            and not any(
                grid.store_number >= 0
                for grid in (snapshot.grid_at(snapshot.player.position),)
                if grid is not None
            )
            # A Home observation permits ordinary first acquisition.  Once
            # optimization names incomplete contents as its blocker, however,
            # no Home existence, reachability, route, visit state, or other
            # outstanding equipment work may veto ``~9``.
            and self._home_catalogue_scan_owed()
            and self._equipment_transaction_session is None
            and self._store_leave_inflight is None
            and self._store_entry_posted_owner is None
            and (
                self._equipment_mutation.state.name == "IDLE"
                or self._equipment_mutation.goal == "transaction-apply"
            )
            # The space deposit goes before a renewed list, never before this process's first one:
            # the open page of an unread Home only leaves (home:scan-incomplete-open-page), and two
            # such entries settle the Home for the visit, so the deposit is never made (n1-a
            # life-550 2026-12-26 14:02 with the *Remove Curse* deposit of 2026-12-27, simulated:
            # town:blocked:supply-load-retained:food_ready).
            and not (self._equipment_catalog.home_scan_complete
                     and self._town_space_deposit_actionable(snapshot))
            and not self._defer_town_errand("home-scan", "outside-scan")
        ):
            if self._home_errand.needs_knowledge:
                return self._home_errand_knowledge_key(snapshot)
            else:
                self.last_reason = "home:request-knowledge-scan"
            self._offer_execution(
                "~9\x1b\x1b",
                producer=("home-errand" if self._home_errand.needs_knowledge
                          else "home-scan"),
                work_id=f"home-knowledge:{self._town_visit_epoch}",
                next_step="home.knowledge.request",
                expected_effect="catalogue-adopted",
                continuation="home.knowledge.observe",
                budget_ref="home-knowledge-existing-epoch",
            )
            return "~9\x1b\x1b"
        leaving_home = (
            self._store_leave_inflight is not None
            and self._store_leave_inflight[2] == STORE_HOME
        )
        pending_deposit = self._home_atomic_deposit_pending
        if (
            snapshot.store is None
            and leaving_home
            and self._home_atomic_deposit_pending is None
            and pending_deposit is None
        ):
            if getattr(self, "_home_visit", None) is not None:
                self._home_visit.observe_outside(
                    effect_observed=bool(
                        self._store_visit is not None
                        and self._store_visit.operation_effect_observed
                    )
                )
            self._home_entry_operation_posted = False
        if (
            snapshot.store is not None
            and snapshot.store.store_type == STORE_HOME
            and self._store_visit is None
            and self._equipment_transaction_session is not None
        ):
            # Reconnect/import boundary: turn the already-existing operation
            # owner into a visit once, before any in-store decision is routed.
            self._store_visit = StoreVisit(
                owner="equipment-transaction", purpose="equipment-work",
                store_type=STORE_HOME, phase=StoreVisitPhase.OPERATING,
                visit_origin="equipment-transaction-recovery",
                opened_sequence=self._decision_sequence,
                opened_producer_family="equipment-txn",
            )
        elif snapshot.store is not None and self._store_visit is None:
            self._store_visit = StoreVisit(
                owner="shop-handler", purpose="recovered-shopping",
                store_type=snapshot.store.store_type,
                phase=StoreVisitPhase.OPERATING,
                visit_origin="shop-handler-recovery",
                opened_sequence=self._decision_sequence,
                opened_producer_family=None,
            )
        unintended_store_context = (
            snapshot.store is not None and self._store_visit is None
        )
        if unintended_store_context:
            if (
                snapshot.store.store_type == STORE_HOME and self._home_knowledge_current and (self._home_scan_item_count == 0) and (self._home_atomic_deposit_pending is None) and (self._equipment_transaction_session is None)
            ):
                self._report_town_stop_pass(
                    snapshot, STORE_HOME, goal_satisfied=True,
                )
                self.last_reason = "home:scan-complete-from-open-page"
            else:
                self.last_reason = (
                    "home:store-context-exit"
                    if snapshot.store.store_type == STORE_HOME
                    else "shop:store-context-exit"
                )
            key = LEAVE_STORE_KEY
            if self.last_reason == "home:scan-complete-from-open-page":
                self._offer_home_scan_leave()
            else:
                self._offer_execution(
                    key, producer=town_claim_family_of(self, self.last_reason),
                    work_id="store:unexpected-context-exit",
                    next_step="store.leave.send",
                    arguments=(snapshot.store.store_type,),
                    expected_effect="outside-store",
                )
        elif (
            snapshot.store is not None
            and snapshot.store.store_type == STORE_HOME
            and self._store_visit is not None
            and self._store_visit.store_type != STORE_HOME
            and self._home_scan_source != "foreign-store-page"
            and self._equipment_transaction_session is None
            and not self._identify_staff_ready(snapshot)
            and self._home_knowledge_current
            and self._home_pending_item is None
            and not self._home_pending_batch
            and self._home_atomic_withdraw_pending is None
            and not any(
                item.tval == TVAL_STAFF
                and item.sval == SV_STAFF_IDENTIFY
                and item.charges > 0
                and self._identify_staff_acquisition_worthwhile(
                    snapshot, item.charges
                )
                and self._item_signature(item) not in self._deferred_home_items
                for item in self._home_knowledge_items
            )
        ):
            # The first lagged Home page cannot transfer a different shop's
            # live visit to Home or spend Home's unavailable-stock terminal.
            # Record that page, leave it, and let a later proper Home pass own
            # the terminal if the shortage remains.
            self._home_scan_source = "foreign-store-page"
            self.last_reason = "home:scan-complete-from-open-page"
            key = LEAVE_STORE_KEY
            self._offer_home_scan_leave()
        elif (
            snapshot.store is not None
            and snapshot.store.store_type == STORE_HOME
            and (
                staged_home_operation :=
                self._town_producer_entry(
                    "_release_staged_store_operation",
                    lambda: self._release_staged_store_operation(snapshot),
                    family=(getattr(self._store_visit,
                                    "operation_producer_family", None)
                            or "home-visit"))
            )
            is not None
        ):
            # Home has an earlier store-context owner than ordinary shops.  A
            # surplus tail staged by another Home-purpose visit is already
            # pack-letter-bound here; never derive a new letter from this page.
            # Release through the same StoreVisit fields at that seam so its
            # legacy leave-after-one-operation branch cannot steal the fresh
            # page that authorizes this two-stage tail.
            key = staged_home_operation
            self.last_reason = (
                "home:atomic-withdraw"
                if key.lstrip().startswith(BUY_KEY)
                else (
                    "home:weight-overload-deposit"
                    if self._inventory_overweight(snapshot)
                    else "home:atomic-deposit"
                )
            )
        elif (
            snapshot.store is not None
            and snapshot.store.store_type == STORE_HOME
            and (relief_of(self) is not None
                 or (self._home_full_retry_deposits is not None
                     and self._equipment_transaction_session is None))
            and not self._equipment_transaction_owned_items
            and self._home_atomic_deposit_pending is None
            and self._home_atomic_withdraw_pending is None
        ):
            # A full Home must run its sale/destroy relief before a refused
            # equipment deposit is retired. The transaction holder admits this
            # one relief producer; if it has no legal action, the transaction
            # handler records the existing visit-local deferral and leaves.
            equipment_home = (
                self._equipment_transaction_session is not None
                and not (relief_of(self) is not None
                         and self._home_errand.active)
            )
            if equipment_home:
                # The pending equipment plan has not changed inventory yet.
                # Yield its transaction claim while the separately filed
                # relief errand frees Home space; the session object remains
                # intact and can resume after relief completes.
                self._release_claim_goal(
                    "equipment-transaction-yields-to-home-relief",
                    owners=("equipment-txn",), kinds=(CLAIM_GOAL_OBSERVE,),
                    sources=("transaction",),
                )
            key = self._town_producer_entry(
                "_equipment_transaction_home_key" if equipment_home
                else "_home_full_relief_key",
                lambda: (self._equipment_transaction_home_key(snapshot)
                         if equipment_home
                         else self._home_full_relief_key(snapshot)),
                family="equipment-txn" if equipment_home else "home-visit")
        elif (
            snapshot.store is not None
            and snapshot.store.store_type == STORE_HOME
            and self._equipment_transaction_session is not None
            and not self._home_entry_operation_posted
            and self._store_leave_inflight is None
        ):
            # An independently observed Home page is not transaction failure:
            # Home is the required context for deposits and the handoff back to
            # the entrance-bound atomic withdrawal.  The Home handler may only
            # advance that existing plan or leave; it still cannot bind a new
            # item command from the store page.
            key = self._town_producer_entry(
                "_equipment_transaction_home_key",
                lambda: self._equipment_transaction_home_key(snapshot),
                family="equipment-txn")
            if key is None and self.last_reason == "equipment-transaction:defer-identification":
                key = LEAVE_STORE_KEY
        elif (
            snapshot.store is not None
            and snapshot.store.store_type == STORE_HOME
            and self._home_entry_operation_posted
            and self._equipment_transaction_session is None
        ):
            # The combined command already completed this entry's sole input
            # operation.  Leave immediately; confirmation comes from the next
            # ordinary outside snapshot, never from waiting or retrying inside.
            self.last_reason = "home:leave-after-one-operation"
            key = LEAVE_STORE_KEY
            self._offer_execution(
                key, producer=town_claim_family_of(self, self.last_reason),
                work_id="home:leave-after-one-operation",
                next_step="store.leave.send", arguments=(STORE_HOME,),
                expected_effect="outside-store",
            )
        elif (
            snapshot.store is None
            and self._shop_observation is not None
            and self._store_leave_inflight is not None
            and (self._can_compose_shop_observation(snapshot)
                 or self._can_resume_magic_shelf(snapshot))
        ):
            # The saved ordinary-store page is the address of the second
            # visit.  Claim it before generic routing can turn the entrance
            # board into another approach.  The page/position predicate is
            # sufficient provenance even when the derived LEAVING view was
            # lost between the posted ESC and this authoritative board.
            if self._can_resume_magic_shelf(snapshot):
                # ESC completed the cleanup child, not this shelf's work.
                # Keep its visit identity through transport and composition.
                self._store_visit.transition(StoreVisitPhase.APPROACHING)
                self._store_visit.posted_sequence = None
                self._store_visit.posted_turn = None
            else:
                self._store_leave_inflight = None
            observed_store = self._shop_observation[0].store_type
            arbiter = self._town_turn_arbiter
            if arbiter is None:
                arbiter = _new_town_turn_arbiter()
                self._town_turn_arbiter = arbiter
            visit = arbiter.acquire_store_visit(
                owner="shop-one-shot",
                purpose="observed-transaction",
                store_type=observed_store,
                opened_sequence=self._decision_sequence,
                opened_producer_family=None,
                close_visit=self._close_store_visit,
            )
            assert visit is not None, (
                "an adjacent saved shop page must own its one-shot visit"
            )
            self._acquire_store_visit_attempt = {
                "acquire_store_visit_called": True,
                "requested_owner": "shop-one-shot",
                "requested_store": observed_store,
                "acquire_result": "granted-observed-outside",
            }
            key = self._town_producer_entry(
                "_atomic_shop_transaction_key",
                lambda: self._atomic_shop_transaction_key(snapshot),
                family=self._town_shop_entry_family())
            if key is not None:
                visit.opened_producer_family = town_claim_family_of(self, self.last_reason)
            if key is None:
                self._close_store_visit("one-shot-no-operation")
                key = self._decide(snapshot)
        elif self._store_leave_inflight is not None:
            leave_generation, leave_turn, leave_store = self._store_leave_inflight
            if snapshot.store is None:
                self._store_leave_inflight = None
                # Visit A has just produced its authoritative page and left.
                # Give the derived address first ownership of this adjacent
                # outside generation; unrelated town waits cannot interleave
                # between observation and the one-shot Visit B.
                if (
                    leave_store != STORE_HOME
                    and self._shop_observation is not None
                    and self._shop_observation[0].store_type == leave_store
                ):
                    # _store_leave_inflight is a derived view of _store_visit.
                    # Clearing it above closes that visit, so the arbiter slot
                    # is provably empty and this acquire always grants a new
                    # visit.
                    arbiter = self._town_turn_arbiter
                    if arbiter is None:
                        arbiter = _new_town_turn_arbiter()
                        self._town_turn_arbiter = arbiter
                    visit = arbiter.acquire_store_visit(
                        owner="shop-one-shot",
                        purpose="observed-transaction",
                        store_type=leave_store,
                        opened_sequence=self._decision_sequence,
                        close_visit=self._close_store_visit,
                    )
                    assert visit is not None, (
                        "clearing derived _store_leave_inflight must empty "
                        "the arbiter slot before one-shot acquire"
                    )
                    self._acquire_store_visit_attempt = {
                        "acquire_store_visit_called": True,
                        "requested_owner": "shop-one-shot",
                        "requested_store": leave_store,
                        "acquire_result": "granted-new",
                    }
                    key = self._town_producer_entry(
                        "_atomic_shop_transaction_key",
                        lambda: self._atomic_shop_transaction_key(snapshot),
                        family=self._town_shop_entry_family())
                    if key is None:
                        self._close_store_visit("one-shot-no-operation")
                        key = self._decide(snapshot)
                else:
                    key = self._decide(snapshot)
            elif snapshot.store.store_type != leave_store:
                self._store_leave_inflight = None
                key = self._decide(snapshot)
            elif getattr(snapshot, "turn", 0) > leave_turn:
                self._store_leave_inflight = None
                if snapshot.store.store_type == STORE_HOME:
                    if (
                        self._home_knowledge_current and self._home_scan_item_count == 0 and (self._home_atomic_deposit_pending is None) and (self._equipment_transaction_session is None)
                    ):
                        self._report_town_stop_pass(
                            snapshot, STORE_HOME, goal_satisfied=True,
                        )
                        self.last_reason = "home:scan-complete-from-open-page"
                    else:
                        self.last_reason = "home:store-context-exit"
                    key = LEAVE_STORE_KEY
                    if self.last_reason == "home:scan-complete-from-open-page":
                        self._offer_home_scan_leave()
                    else:
                        self._offer_execution(
                            key, producer="home-visit",
                            work_id="home:store-context-exit",
                            next_step="store.leave.send",
                            arguments=(STORE_HOME,),
                            expected_effect="outside-store",
                        )
                else:
                    key = self._decide(snapshot)
            elif (
                self._decision_sequence <= leave_generation
                or getattr(snapshot, "turn", 0) < leave_turn
            ):
                self.last_reason = "shop:await-leave-generation"
                key = "\r"
            elif (
                self._decision_sequence - leave_generation >= STORE_STUCK_LIMIT
            ):
                # The confirmation key of an open Home page is a no-op that
                # cannot advance the turn, so ``turn > leave_turn`` above is
                # not reachable by waiting: without a bound this branch repeats
                # forever and the driver's prompt bound ends the run.  A whole
                # confirmation budget without a new store generation means the
                # posted leave never took effect; release the visit and decide
                # this page again, exactly as the other releases above do.
                self._close_store_visit("leave-unconfirmed")
                key = self._decide(snapshot)
            else:
                # Planning itself may reserve inventory or transaction state.
                # An unchanged store generation is therefore a hard barrier,
                # not a filter applied after a side-effecting decision.
                self.last_reason = "shop:await-leave-confirmation"
                key = (
                    LEAVE_STORE_KEY
                    if snapshot.store.store_type == STORE_HOME
                    and self._home_entry_operation_posted
                    else "\r"
                    if snapshot.store.store_type == STORE_HOME
                    else LEAVE_STORE_KEY
                )
        elif (
            snapshot.store is not None
            and snapshot.store.store_type == STORE_HOME
        ):
            # Home item selection is never decided in the store loop.  Every
            # authorized deposit/withdrawal is a complete outside-composed
            # one-shot; an independently observed Home context is recovery-only.
            session = self._equipment_transaction_session
            if (snapshot.player.food_type == FOOD_TYPE_MANA
                    and snapshot.player.hungry and self._find_edible(snapshot) is None
                    and self._home_atomic_deposit_pending is None
                    and self._home_atomic_withdraw_pending is None
                    # The food take refused for room shelves surplus first
                    # (owner rule 2026-10-31); that pass is not optional and
                    # starts here, on the open page, before this entry is spent.
                    and not town_pack_headroom.organizing_for_mana_food_take(self, snapshot)):
                # Recovery pages must return to the survival owner before any
                # optional Home deposit, errand, or equipment work is selected.
                self.last_reason = "survival:mana-leave-wrong-store"
                key = LEAVE_STORE_KEY
                self._offer_execution(
                    key, producer="survival", work_id="survival:mana-home",
                    next_step="store.leave.send", arguments=(STORE_HOME,),
                    expected_effect="outside-store",
                    continuation="survival.mana-home.resume",
                )
            elif (town_home_catalogue_sequence_enforced(self)
                    and (catalogue_key := self._home_catalogue_work_key(snapshot)) is not None):
                key = catalogue_key
            elif (rearm := self._town_producer_entry(
                "_home_rearm_key", lambda: self._home_rearm_key(snapshot),
                family="equipment-txn")) is not None:
                key = rearm
            elif (
                self._home_atomic_deposit_pending is None and not home_cap.equipment_work_open(self) and (not self._town_space_deposit_actionable(snapshot)) and getattr(self, '_queue_home_catalogue_shortages', lambda _snapshot: False)(snapshot)
            ):
                # This is the single live catalogue-shortage owner.  Purchase
                # gates may route here first, but no shop shelf is required.
                self._request_store_trip(STORE_HOME, "home-visit")
                self.last_reason = "home:queue-catalogue-shortage"
                key = LEAVE_STORE_KEY
                self._offer_execution(
                    key, producer="home-visit", work_id="home:queue-catalogue-shortage",
                    next_step="store.leave.send", arguments=(STORE_HOME,),
                    expected_effect="outside-store",
                )
            elif (
                self._home_atomic_deposit_pending is None and self._equipment_transaction_session is None and (not self._identify_staff_ready(snapshot)) and (self._home_pending_item is None) and (not self._home_pending_batch) and (self._home_atomic_withdraw_pending is None) and ((identify_staff := max(((catalogue_index, item) for catalogue_index, item in enumerate(self._home_knowledge_items if self._home_knowledge_current else snapshot.store.items) if item.tval == TVAL_STAFF and item.sval == SV_STAFF_IDENTIFY and (item.charges > 0) and self._identify_staff_acquisition_worthwhile(snapshot, item.charges) and (self._item_signature(item) not in self._deferred_home_items) and identify_staff_take_room(self, snapshot, item) and home_take_admission.admit(self, snapshot, item, 1)), key=lambda indexed_item: (indexed_item[1].charges, indexed_item[0]), default=None)) is not None)
            ):
                # The Home entry owner, unlike _shop(), is on the live path.
                # The take must fit the weight limit: n1-a life-492 2026-11-07
                # 12:30:39 took a 鑑定の杖 (+50) right after the overweight
                # sales, overloaded the pack again and the surplus producer
                # stopped on the arrows it had partly sold.
                # Bind the catalogue item here so the outside owner can compose
                # the complete withdrawal on the following decision.
                _catalogue_index, identify_staff = identify_staff
                signature = self._item_signature(identify_staff)
                self._home_pending_item = signature
                self._requeue_home_withdrawal(signature)
                self._home_pending_quantity = 1
                self._home_pending_quantities[signature] = 1
                self._home_withdrawal_queued = True
                self.last_reason = "home:queue-withdraw-identify-staff-reserve"
                key = LEAVE_STORE_KEY
            elif (
                self._home_atomic_deposit_pending is None and self._equipment_transaction_session is None and ((standing_digger := self._queue_standing_home_digger(snapshot)) is not None)
            ):
                # The open page is authoritative Home-stock evidence even when
                # entry ownership was recovered after a restart or lagged post.
                # Selection is bound here; the outside decision composes it.
                key = standing_digger
            elif (
                self._home_knowledge_current and self._home_scan_item_count == 0 and (self._home_atomic_deposit_pending is None) and (self._equipment_transaction_session is None)
            ):
                self._report_town_stop_pass(
                    snapshot, STORE_HOME, goal_satisfied=True,
                )
                self.last_reason = "home:scan-complete-from-open-page"
                key = LEAVE_STORE_KEY
                self._offer_home_scan_leave()
            elif (
                self._home_atomic_deposit_pending is None and self._equipment_transaction_session is None and self._open_home_page_is_complete(snapshot) and (not self._equipment_catalog.home_scan_complete or not self._home_knowledge_current or self._home_knowledge_invalidated)
            ):
                self._adopt_home_catalogue(tuple(
                    self._inventory_item_from_store_item(item)
                    for item in snapshot.store.items
                ))
                self._home_scan_source = "observed-home-page"
                self.last_reason = "home:scan-complete-from-open-page"
                key = LEAVE_STORE_KEY
                self._offer_home_scan_leave()
                if (
                    self._home_knowledge_current
                    and not self._home_knowledge_invalidated
                    and self._bound_home_take_signatures()
                    and self._keep_home_takes_within_pack_budget(
                        snapshot, snapshot.store.items)
                ):
                    # The scan a filed take waited for (its errand needed
                    # knowledge) also hands that take to the outside composer,
                    # exactly as home:leave-for-pending-withdraw does on a page
                    # whose knowledge was already current: not a failed stop
                    # pass.  n1-c life-196 2026-11-12 00:44: the Magic-Eater's
                    # spare *Identify* take re-scanned an invalidated Home, the
                    # scan was charged as Home's third unsatisfied pass, Home
                    # was blocked with the take still filed, and the visit
                    # waited under town:blocked:equipment-home-unavailable
                    # (home_candidate_resolved unmet) until owner retirement.
                    self._home_scan_take_handoff_sequence = self._decision_sequence
                    self._request_store_trip(STORE_HOME, "home-visit")
            elif (
                self._home_atomic_deposit_pending is None and self._equipment_transaction_session is None and self._home_knowledge_current and (not self._home_knowledge_invalidated) and self._bound_home_take_signatures() and self._keep_home_takes_within_pack_budget(snapshot, snapshot.store.items if self._open_home_page_is_complete(snapshot) else (*snapshot.store.items, *self._home_knowledge_items))
            ):
                # Ordinary withdrawals are composed only from the adjacent
                # outside snapshot.  This hand-off is not a failed stop pass.
                # A take the town pack budget refuses there is released, not
                # handed off: the composer would refuse it and re-enter Home.
                self._request_store_trip(STORE_HOME, "home-visit")
                self.last_reason = "home:leave-for-pending-withdraw"
                key = LEAVE_STORE_KEY
                self._offer_execution(
                    key, producer="home-visit", work_id="home:leave-for-pending-withdraw",
                    next_step="store.leave.send", arguments=(STORE_HOME,),
                    expected_effect="outside-store",
                )
            elif (
                self._home_atomic_deposit_pending is None and self._equipment_transaction_session is None and (not self._equipment_catalog.home_scan_complete or not self._home_knowledge_current or self._home_knowledge_invalidated)
            ):
                routed_home_visit = bool(
                    self._store_visit is not None
                    and self._store_visit.store_type == STORE_HOME
                    and self._store_visit.owner != "shop-handler"
                    and not self._store_visit.operation_released
                )
                if (
                    routed_home_visit
                    and (snapshot.store.stock_num is None
                         or self._store_page_can_request_knowledge(snapshot))
                    and self._home_knowledge_invalidated
                    and not self._home_knowledge_scan_requested
                    and self._home_knowledge_scan_epoch is None
                    and self._store_leave_inflight is None
                    and not self._defer_town_errand(
                        "home-scan", "open-home-scan"
                    )
                ):
                    self.last_reason = "home:request-knowledge-scan"
                    key = HOME_KNOWLEDGE_MACRO
                    self._offer_home_knowledge_request(producer="home-scan")
                else:
                    # A visible page of a multi-page (or metadata-poor) Home is
                    # useful evidence, but it cannot replace the complete ~9 list.
                    self.last_reason = "home:scan-incomplete-open-page"
                    key = LEAVE_STORE_KEY
                    self._offer_execution(
                        key, producer="home-scan",
                        work_id=f"home-knowledge-leave:{self._decision_sequence}",
                        next_step="store.leave.send",
                        expected_effect="outside-store",
                        continuation="home.knowledge.request",
                        budget_ref="home-knowledge-existing-epoch",
                    )
            elif (
                self._home_atomic_deposit_pending is None and self._equipment_transaction_session is None and ((open_page_deposit := self._town_producer_entry('_open_home_deposit_key', lambda: self._open_home_deposit_key(snapshot), family='home-visit')) is not None)
            ):
                key = open_page_deposit
            elif (
                self._home_atomic_deposit_pending is None and not home_cap.equipment_work_open(self) and (not self._town_space_deposit_actionable(snapshot)) and self._queue_home_catalogue_shortages(snapshot, departure_blocking_only=True)
            ):
                # Issue #64: the closing Home terminals below must not leave
                # a departure-blocking shortage (the fundraising kit) that
                # Home holds behind.  A filed non-scan visit request refused
                # the class binder above; with no Home operation pending the
                # shortage is bound here and composed outside.
                self._request_store_trip(STORE_HOME, "home-visit")
                self.last_reason = "home:queue-catalogue-shortage"
                key = LEAVE_STORE_KEY
                self._offer_execution(
                    key, producer="home-visit", work_id="home:queue-catalogue-shortage",
                    next_step="store.leave.send", arguments=(STORE_HOME,),
                    expected_effect="outside-store",
                )
            elif (
                self._home_atomic_deposit_pending is None and (not self._identify_staff_ready(snapshot)) and self._home_knowledge_current and (self._home_pending_item is None) and (not self._home_pending_batch) and (self._home_atomic_withdraw_pending is None) and (STORE_HOME not in self._town_store_attempted) and (not any((item.tval == TVAL_STAFF and item.sval == SV_STAFF_IDENTIFY and (item.charges > 0) and self._identify_staff_acquisition_worthwhile(snapshot, item.charges) and (self._item_signature(item) not in self._deferred_home_items) and identify_staff_take_room(self, snapshot, item) for item in self._home_knowledge_items)))
            ):
                has_usable_staff = any(
                    item.tval == TVAL_STAFF
                    and item.sval == SV_STAFF_IDENTIFY
                    and item.charges > 0
                    and self._identify_staff_acquisition_worthwhile(
                        snapshot, item.charges
                    )
                    and self._item_signature(item)
                    not in self._deferred_home_items
                    for item in self._home_knowledge_items
                )
                self._report_town_stop_pass(
                    snapshot, STORE_HOME, goal_satisfied=False
                )
                self._set_town_store_attempted(
                    STORE_HOME, snapshot.turn, "identify-staff-reserve-terminal"
                )
                home_claim_settlement.note(self, snapshot)
                self.last_reason = (
                    "home:identify-staff-reserve-no-pack-space"
                    if has_usable_staff
                    else "home:identify-staff-reserve-unavailable"
                )
                key = LEAVE_STORE_KEY
                self._offer_execution(
                    key, producer="home-visit",
                    work_id=self.last_reason,
                    next_step="store.leave.send", arguments=(STORE_HOME,),
                    expected_effect="outside-store",
                )
            elif (
                self._home_atomic_deposit_pending is None
                and self._home_atomic_withdraw_pending is None
                and (self._begin_home_cap_tidy(snapshot)
                     or self._begin_home_junk_sweep(snapshot))
                and (sweep_key := self._town_producer_entry(
                    "_home_full_relief_key",
                    lambda: self._home_full_relief_key(snapshot),
                    family="home-visit")) is not None
            ):
                # #95 slice 1b-2: no Home work is left on this page.
                key = sweep_key
            elif (
                self._home_atomic_deposit_pending is None and self._equipment_transaction_session is None
            ):
                home_already_unfulfilled = STORE_HOME in self._town_store_attempted
                self._report_town_stop_pass(
                    snapshot, STORE_HOME, goal_satisfied=False
                )
                self._set_town_store_attempted(STORE_HOME, snapshot.turn, "home-capture-complete")
                home_claim_settlement.note(self, snapshot)
                if (
                    home_already_unfulfilled
                    and self._home_knowledge_current
                    and not self._home_knowledge_invalidated
                ):
                    # A repeated pass had the complete catalogue in hand and
                    # no Home producer could act on its incomplete items.
                    # Close that work for this town stay instead of routing
                    # back to Home for it.
                    for owned in self._equipment_catalog.items:
                        if owned.origin == "home" and owned.identification_incomplete:
                            signature = self._item_signature(owned.item)
                            if signature not in self._deferred_home_items:
                                self._defer_home_item(
                                    signature, "home-route-claim-unfulfilled"
                                )
                # This page could not serve the claim: a latch whose take it
                # cannot compose must not route Home again.
                self._release_unservable_home_latches()
                self.last_reason = "home:route-claim-unfulfilled"
                self._post_owner_expectation(
                    snapshot, self.last_reason, "store_type"
                )
                key = LEAVE_STORE_KEY
                self._offer_execution(
                    key, producer="home-visit", work_id="home:route-claim-unfulfilled",
                    next_step="store.leave.send", arguments=(STORE_HOME,),
                    expected_effect="outside-store",
                )
            else:
                request = getattr(self._home_visit, "request", None)
                requester = (
                    request.requester if request is not None else "unknown-requester"
                )
                claim_uncomposable = bool(request is not None and False)
                if claim_uncomposable:
                    refusal = "home-knowledge-invalidated"
                    verdict = f"claim-uncomposable:{requester}:{refusal}"
                    self._report_town_stop_pass(
                        snapshot, STORE_HOME, goal_satisfied=False
                    )
                    self._home_claim_uncomposable_signature = (
                        self._home_claim_signature(request)
                    )
                    self._set_town_store_attempted(
                        STORE_HOME, snapshot.turn, verdict
                    )
                    self.last_reason = f"town:blocked:home-{verdict}"
                else:
                    self.last_reason = "home:store-context-exit"
                self._post_owner_expectation(
                    snapshot, self.last_reason, "store_type"
                )
                key = LEAVE_STORE_KEY
                self._offer_execution(
                    key, producer=town_claim_family_of(self, self.last_reason),
                    work_id=self.last_reason,
                    next_step="store.leave.send", arguments=(STORE_HOME,),
                    expected_effect="outside-store",
                    continuation=("equipment.next-action"
                        if town_claim_family_of(self, self.last_reason) == "equipment-txn"
                        and self._equipment_transaction_session is not None else None),
                )
        else:
            key = self._decide(snapshot)
        if (
            snapshot.store is not None
            and snapshot.store.store_type == STORE_HOME
            and not self._home_entry_operation_posted
            and self._equipment_transaction_session is None
            # Released owners return None so the common fallback below can
            # choose the safe context-specific action.  The sell guard only
            # classifies concrete commands; it does not own that sentinel.
            and key is not None
            and key.startswith(SELL_KEY)
        ):
            # A resumed process may first observe an already-open Home.  An
            # ordinary deposit is only safe when its pack letter was bound in
            # the adjacent outside snapshot and posted with entry and exit.
            self.last_reason = "home:leave-unbound-deposit"
            key = LEAVE_STORE_KEY
            self._offer_execution(
                key, producer="home-visit", work_id="home:leave-unbound-deposit",
                next_step="store.leave.send", arguments=(STORE_HOME,),
                expected_effect="outside-store",
            )
        self._remember_swarm_distances(snapshot)
        if key is None and self._warning_prompt_stops_decision:
            return None
        # The ladder's answer, as the stuck count reads an upkeep posted in its place
        # (upkeep_substitute, n1-c life-232).
        decided_key, decided_reason = key, self.last_reason
        key = self._flee_sustain_key(snapshot, key)
        # USER DECISION 2026-10-03 06:2x: Speed at a strong fight's start, in
        # place of the fighting action only.
        key = self._strong_fight_speed_filter(snapshot, key)
        # Supervisor 2026-11-27: on 70-90F a character admitted by sustained doses keeps the
        # haste up while an awake hostile is in view or sensed (haste_sustain).
        key = haste_sustain.after_ladder(self, snapshot, key)
        # Owner 2026-11-11 「恐怖の呪文を持つ強い相手と戦い始める時に先に飲む」: the Potion of
        # Heroism in place of an attack on a T2-or-worse fear caster (heroism_potion).
        key = heroism_potion.fight_filter(self, snapshot, key)
        # Class 16's absorbed Speed in place of an attack (me_powers FIGHT).
        key = me_powers.fight_key(self, snapshot, key)
        # Owner 2026-11-17 (the Amberites' blood curse): the one gate of a strike that can kill
        # an Amberite (amberite_curse), after every filter that may still decide an attack.
        key = amberite_curse.after_ladder(self, snapshot, key)
        # Bookkeeping is a separate, higher rung: save and dump may replace
        # the selected key under their safe-filler predicates. The result
        # detector excludes their family from town errand judgement.
        selected = key
        key = self._periodic_game_save_key(snapshot, key)
        key = self._periodic_character_dump_key(snapshot, key)
        # Owner 2026-11-20 Q8 「町で、99F・100Fへ帰還する前に入れる」: the small-floor option in
        # place of the town's Word of Recall toward the finale (angband_finale).
        key = self._angband_finale_small_floor_key(snapshot, key)
        from hengbot.me_powers_refresh import periodic_magic_eater_powers_key
        key = periodic_magic_eater_powers_key(self, snapshot, key)
        # A caster's study and the read of a list shown at another level (realm_spell_book).
        from hengbot import realm_spell_book
        key = realm_spell_book.periodic_key(self, snapshot, key)
        upkeep_substitute.note(self, decided_key, decided_reason, key)
        if key is not selected:
            # The replaced key is never posted: what its owner waits for
            # cannot arrive, so its expectation of this decision is withdrawn.
            self._owner_expectations.withdraw_unposted(self._decision_sequence)
            self.withdraw_unposted_chest_drop(self._decision_sequence)
            from hengbot import me_powerful_activation
            me_powerful_activation.withdraw_unposted_use(self, self._decision_sequence)
        if key is None:
            def fallback():
                self.last_reason = (
                    "policy:none-store-exit" if snapshot.store is not None
                    else "policy:none-wait"
                )
                return LEAVE_STORE_KEY if snapshot.store is not None else WAIT_KEY
            key = self._town_producer_entry(
                "idle-fallback", fallback, family="idle",
            )
            if key is None:
                return None
        if snapshot.store is not None and key == WAIT_KEY:
            # Hengband's store command loop rejects the normal rest command.
            # Carriage return is an explicit no-op in the store command loop.
            key = "\r"
        if (
            snapshot.store is not None
            and snapshot.store.store_type == STORE_HOME
            and key == LEAVE_STORE_KEY
            and self.last_reason != "home:processing-complete"
            # The take's hand-off to the outside composer is not a stop pass
            # (its producer says so); charging it can block Home before the
            # composed take is posted.
            and self.last_reason != "home:leave-for-pending-withdraw"
            and not (
                self.last_reason == "home:leave-after-one-operation"
                and self._home_random_teleport_withdrawal is not None
            )
            and not (
                self.last_reason == "home:scan-complete-from-open-page"
                and self._store_visit is not None
                and self._store_visit.store_type != STORE_HOME
            )
            # A scan page that handed a bound take to the outside composer.
            and not (
                self.last_reason == "home:scan-complete-from-open-page"
                and getattr(self, "_home_scan_take_handoff_sequence", None)
                == self._decision_sequence
            )
            and not self.last_reason.startswith(
                "town:blocked:home-claim-uncomposable:"
            )
            # Abandonment is not a completed Home pass.  In particular, the
            # last-resort restore installed for already removed gear must not
            # spend the visit allowance that belongs to useful Home work.
            and not (
                self._equipment_transaction_restoring
                and not self._home_entry_operation_posted
            )
        ):
            self._report_town_stop_pass(
                snapshot,
                STORE_HOME,
                goal_satisfied=not self._home_owner_goal_pending(snapshot),
                operation_completed=bool(
                    self._store_visit is not None
                    and self._store_visit.operation_effect_observed
                ),
            )
        if (
            snapshot.store is not None
            and snapshot.store.store_type != STORE_HOME
            and key == LEAVE_STORE_KEY
        ):
            # Non-Home stops also need a bounded owner.  The ordinary attempted
            # latch can be deliberately re-opened by an identification request;
            # without advancing the plan, an out-of-stock Alchemist was entered
            # and left forever.  Count a completed store visit and block this
            # stop after TOWN_STOP_PASS_LIMIT unsatisfied passes, just like Home.
            store_type = snapshot.store.store_type
            goal_satisfied = not any(
                need.store_type == store_type
                for need in self._enumerate_town_needs(snapshot)
            )
            self._report_town_stop_pass(
                snapshot,
                store_type,
                goal_satisfied=goal_satisfied,
                operation_completed=bool(
                    self._store_visit is not None
                    and self._store_visit.operation_effect_observed
                ),
            )
        key = pingpong_guard.after_ladder(self, snapshot, key)
        key = self._break_positional_oscillation(snapshot, key)
        key = self._break_livelock(snapshot, key)
        key = self._bound_escape_wait(snapshot, key)
        # Supervisor 2026-12-20 (n1-b life-463 49F): below 50F no rest or Recall wait in place
        # inside the spell range of a remembered T1 that reaches the HP (remembered_t1_wait).
        from hengbot import remembered_t1_wait  # import cycle (t1_spell_range)
        key = remembered_t1_wait.after_ladder(self, snapshot, key)
        # The stationary waits taken out of the loop guard stop by name past their bound
        # (owner 2026-11-23 (b)-1, stationary_bounds).
        from hengbot import stationary_bounds  # import cycle (angband_finale_battle)
        key = stationary_bounds.bound(self, snapshot, key)
        # On a quest plan's floor the generic walk, pickup and exploration only by the plan's name
        # (owner 2026-11-23 (b)-3 「作戦が名指しで許した時だけ」, plan_generic_gate).
        from hengbot import plan_generic_gate  # import cycle (the plans import the policy's modules)
        key = plan_generic_gate.after_ladder(self, snapshot, key)
        if (
            key == WAIT_KEY
            and snapshot.store is None
            and not (
                self._store_visit is not None
                and self._store_visit.operation_posted
                and not self._store_visit.operation_released
            )
            and (
                self._home_atomic_withdraw_pending is not None
                or (
                    self._equipment_transaction_session is not None
                    and self._equipment_transaction_session.pending_action is not None
                    and self._equipment_transaction_session.pending_action.kind == "withdraw"
                    and self._equipment_transaction_session.index + 1
                    < len(self._equipment_transaction_session.plan.actions)
                    and self._equipment_transaction_session.plan.actions[
                        self._equipment_transaction_session.index + 1
                    ].phase
                    != PHASE_EQUIP
                )
            )
        ):
            # The outside half of an atomic Home withdrawal is still owned by
            # the posted one-shot until inventory confirms it.  On the Home
            # entrance, ordinary WAIT would either re-enter the store or be
            # projected by the entrance invariant into a step away.  Escape is
            # a command-loop no-op: it preserves the entrance position so the
            # next queued Home operation can post directly from the same
            # derived catalogue address, without weakening the invariant for
            # any other caller.  A final withdrawal gets the ordinary bounded
            # confirmation behavior.
            here = snapshot.grid_at(snapshot.player.position)
            if here is not None and here.store_number == STORE_HOME:
                self.last_reason = (
                    "home:atomic-withdraw-await-confirmation"
                    if self._home_atomic_withdraw_pending is not None
                    else "equipment-transaction:await-confirmation-on-home"
                )
                key = LEAVE_STORE_KEY
        key = self._forbid_wait_on_town_entrance(snapshot, key)
        key = self._suppress_pending_stair_command(snapshot, key)
        self._update_combat_outcome(snapshot)
        self._update_navigation_progress(snapshot)
        if (
            snapshot.store is None
            and self._store_buy_inflight is not None
            and (
                self._town_visit_ledger.pending_store_transaction is None
                or self._town_visit_ledger.pending_store_transaction[0]
                != self._store_buy_inflight[0]
            )
        ):
            # The transaction ledger alone owns the correlation.  Neither a
            # surface decision reason nor player position proves rejection;
            # the store handler confirms or bounds the pending purchase.
            self._store_buy_inflight = None
        if (
            self._equipment_transaction_prepared_key is not None
            and key != self._equipment_transaction_prepared_key
        ):
            self._discard_unposted_equipment_transaction_command()
        if snapshot.store is not None and key == LEAVE_STORE_KEY:
            self.arm_store_leave(snapshot)
        elif snapshot.store is not None and key not in {WAIT_KEY, "\r"}:
            self._town_visit_ledger.pending_store_transaction = (
                snapshot.store.store_type,
                self._decision_sequence,
            )
            self._town_visit_ledger.pending_store_context_waits = 0
        if (
            snapshot.store is not None
            and snapshot.store.store_type != STORE_HOME
            and key.startswith(BUY_KEY)
            and len(key) > 1
            and self._store_buy_inflight is None
        ):
            bought = next(
                (item for item in snapshot.store.items if item.letter == key[1]),
                None,
            )
            if bought is not None:
                signature = self._item_signature(bought)
                self._store_buy_inflight = (
                    snapshot.store.store_type,
                    signature,
                    self._inventory_signature_count(snapshot, signature),
                    snapshot.player.gold,
                    0,
                    self._decision_sequence,
                )
        if (
            snapshot.store is not None
            and snapshot.store.store_type == STORE_HOME
            and key.startswith(SELL_KEY)
            and len(key) > 1
            and key != self._equipment_transaction_prepared_key
        ):
            deposited = next(
                (item for item in snapshot.inventory if item.slot == key[1]),
                None,
            )
            if deposited is not None:
                # Deposits are additive. Preserve the completed scan that the
                # withdrawal batch is consuming and add the new physical item
                # once, even if the same pre-command snapshot is observed again.
                self._equipment_catalog.record_home_deposit(
                    deposited,
                    intent=(
                        snapshot.turn,
                        deposited.slot,
                        self._item_signature(deposited),
                        deposited.count,
                        deposited.charges,
                        len(snapshot.inventory),
                    ),
                )
        if (
            snapshot.store is not None
            and snapshot.store.store_type == STORE_HOME
            and len(key) > 1
            and key[0] in {BUY_KEY, SELL_KEY}
        ):
            bound_content_update = (
                self._home_atomic_withdraw_pending is not None
                or self._home_atomic_deposit_pending is not None
                or self._equipment_transaction_prepared_catalog_update is not None
                or (
                    key.startswith(SELL_KEY)
                    and any(item.slot == key[1] for item in snapshot.inventory)
                )
            )
            if not bound_content_update:
                self._equipment_catalog.invalidate_home()
            self._home_entry_operation_posted = True
            self._invalidate_home_observation()
        self._capture_home_history_intent(snapshot, key)
        if (
            self._dark_without_recovery(snapshot)
            and self.last_reason != "dark:locomotion-exhausted"
        ):
            # Preserve the chosen action while making the otherwise invisible
            # failure state explicit in JSONL diagnostics.
            self.last_reason = f"dark:no-recovery:{self.last_reason}"
        # The rest counter only survives consecutive rests; anything else clears it.
        if self.last_reason != "rest":
            self._rest_count = 0
        # A loss on the next board breaks this rest (ongoing_damage).
        ongoing_damage.note_decision(self, snapshot, key)
        # A stair leave keeps whether its board was quiet (fled_floor_stairs ``quiet_way_back``).
        fled_floor_stairs.note_leave(self, snapshot, key)
        self._last_snapshot_was_store = snapshot.store is not None
        self._last_snapshot_store_type = (
            snapshot.store.store_type if snapshot.store is not None else None
        )
        self._exploration_ledger.marked_high = max(
            self._exploration_ledger.marked_high,
            len(self._remembered_marked_t),
        )
        self._exploration_ledger.note_decision(latest_snapshot)
        return key








    @claims(ClaimOwner.FLOOR_LOOT)
    def _look_probe_key(self, snapshot: Snapshot) -> str:
        self._look_floor_key = snapshot.floor_key
        self._look_floor_items.clear()
        self._look_floor_object_counts = {
            grid.position: grid.object_count
            for grid in snapshot.grids.values()
            if grid.object_count > 0
        }
        self._look_probe_inflight = True
        self.last_reason = "loot:look-floor-items"
        return "l\x1b"

    def _skill_exp_cache_valid(self, snapshot: Snapshot) -> bool:
        """Whether the cached ~f values still describe this character.

        skill_exp only grows, and only through combat while wearing what trains it:
        TWO_WEAPON on a blow with a weapon in each hand (cmd-attack.cpp,
        PlayerSkill::gain_two_weapon_skill_exp), SHIELD on a monster's blow at a player
        with a shield in a hand (MonsterAttackPlayer::gain_armor_exp); both stop at the
        class maximum.  The cache is invalid when it is empty; otherwise only a value
        that is below its maximum and was exposed (``_observe_skill_exp_exposure``) since
        the read can be out of date, and then the cache is invalid on a level above the
        one it was read at, or on a town board of another visit (a new arrival) than the
        one it was read in.

        n1-c life-222 (Lv50, 95F/100F, 2026-11-26): the ~f list was asked on every
        arrival and on every level the exp drain took and gave back, though a value at
        its maximum, or one no worn item trains, cannot change.  A level-up in the
        dungeon under a visible or sensed hostile keeps the read values until the board
        is quiet (``_skill_exp_refresh_deferred``).
        """
        cache = getattr(self, "_skill_exp_cache", None)
        if cache is None:
            return False
        _two_weapon, _shield, level, visit_epoch = cache
        at_max = getattr(self, "_skill_exp_at_max", None) or (False, False)
        exposed = getattr(self, "_skill_exp_exposed", None) or (True, True)
        if not any(seen and not top for seen, top in zip(exposed, at_max)):
            return True
        if snapshot.player.level > level:
            return self._skill_exp_refresh_deferred(snapshot)
        current_epoch = getattr(self, "_town_visit_epoch", None)
        return not (
            snapshot.in_town
            and current_epoch is not None
            and current_epoch != visit_epoch
        )

    def _skill_exp_refresh_deferred(self, snapshot: Snapshot) -> bool:
        """A dungeon board with a hostile in sight or sensed keeps the read values."""
        return not snapshot.in_town and self._periodic_threat_present(snapshot)

    def _observe_skill_exp_exposure(self, snapshot: Snapshot) -> None:
        """Remember that a decided board wore what trains a skill_exp value since the read."""
        if getattr(self, "_skill_exp_cache", None) is None:
            return
        two_weapons, shield = skill_exp_training_worn(snapshot)
        exposed = getattr(self, "_skill_exp_exposed", None) or (True, True)
        updated = (exposed[0] or two_weapons, exposed[1] or shield)
        if updated != exposed:
            self._skill_exp_exposed = updated

    def with_known_skill_exp(self, snapshot: Snapshot) -> Snapshot:
        """Public: the board as the policy sees it (protocol-3 ~f values filled).

        Telemetry and report paths outside choose_key read this board so
        they agree with the decision; before ~f is read the values stay
        None and every evaluator reports them unknown.
        """
        if not hasattr(self, "_skill_exp_cache"):
            return snapshot
        return self._with_cached_skill_exp(snapshot)

    def _with_cached_skill_exp(self, snapshot: Snapshot) -> Snapshot:
        """Fill protocol-3 two-weapon / shield skill_exp from a valid cache."""
        if getattr(snapshot, "protocol_version", 2) < 3:
            return snapshot
        if not self._skill_exp_cache_valid(snapshot):
            return snapshot
        two_weapon, shield, _level, _epoch = self._skill_exp_cache
        return replace(
            snapshot,
            player=replace(
                snapshot.player, two_weapon_skill=two_weapon, shield_skill=shield
            ),
        )

    def _with_skill_request_board_messages(self, snapshot: Snapshot) -> Snapshot:
        """The board after a ~f request carries the messages of the board the request
        answered, when the game shows none of its own on the same floor and turn.

        The request returns before any observation (``choose_key``), and the game's
        message line is spent by then, so a kill shown on that board was never read:
        n1-c life-183 (Angband 49F, 2026-11-09 20:33) killed an 古代レッド・ドラゴン with
        the blow that made it Lv38; the level-up asked ~f on that board, the next board
        showed no message, and the dragon stayed remembered awake at [37,108] for the
        routes' veto (sleeper_reach_memory) until the loop detector stopped the bot."""
        held = self.__dict__.pop("_skill_request_board_messages", None)
        if (held is None or snapshot.messages
                or held[:2] != (snapshot.floor_key, snapshot.turn)):
            return snapshot
        return replace(snapshot, messages=held[2])

    @claims(ClaimOwner.BOOKKEEPING)
    def _skill_exp_request_key(self, snapshot: Snapshot) -> str | None:
        """Request ~f while a protocol-3 board lacks the skill list values."""
        if getattr(snapshot, "protocol_version", 2) < 3:
            self._offer_execution_no_step(
                producer="bookkeeping", work_id="skill-exp-knowledge",
                cause="skill-list-protocol-unavailable",
            )
            return None
        if (
            snapshot.player.two_weapon_skill is not None
            and snapshot.player.shield_skill is not None
        ):
            self._offer_execution_done(
                producer="bookkeeping", work_id="skill-exp-knowledge",
                evidence="skill-list-already-known",
            )
            return None
        if any(
            home_page_message_body(message).startswith(WARNING_PROMPT_MESSAGE_PREFIXES)
            for message in snapshot.messages
        ):
            # An open TR_WARNING [y/n] prompt would consume the request keys;
            # its handler (which needs no evaluator) owns this board.
            self._offer_execution_no_step(
                producer="bookkeeping", work_id="skill-exp-knowledge",
                cause="warning-prompt-open",
            )
            return None
        if getattr(self, "_skill_exp_request_inflight", False):
            # The emitter writes the skill list before the viewer opens,
            # so a board after the posted request without it is a
            # protocol defect, not something to retry blindly.
            raise ProtocolSchemaError(
                "the requested ~f skill list did not arrive before the next board"
            )
        self.last_reason = "periodic:skill-exp-knowledge"
        self._offer_execution(
            SKILL_KNOWLEDGE_MACRO, producer="bookkeeping",
            work_id="skill-exp-knowledge", next_step="knowledge.skill-exp.request",
            expected_effect="skill-exp-list-observed",
            continuation="bookkeeping.resume",
        )
        return SKILL_KNOWLEDGE_MACRO

    def consume_skill_knowledge(self, data: Mapping[str, object]) -> None:
        """Cache the ~f skill list (knowledge category skill_exp).

        SKILL_EXP rows are PlayerSkillKindType ids (1 TWO_WEAPON,
        3 SHIELD); ``exp`` is printed only under show_actual_value and is
        capped at the class maximum, as on screen.
        """
        knowledge = data.get("knowledge")
        rows = knowledge.get("skills") if isinstance(knowledge, Mapping) else None
        if not isinstance(rows, list):
            raise ProtocolSchemaError("skill_exp knowledge lacks skills")
        by_id = {
            row.get("id"): row for row in rows if isinstance(row, Mapping)
        }
        values = []
        at_max = []
        for skill_id in (1, 3):
            row = by_id.get(skill_id)
            exp = row.get("exp") if row is not None else None
            if isinstance(exp, bool) or not isinstance(exp, int):
                raise ProtocolSchemaError(
                    f"skill_exp knowledge row {skill_id} has no exp; "
                    "the save must enable show_actual_value"
                )
            values.append(exp)
            # bot-json-output.cpp SKILL_EXP: at_max = exp >= the class's s_max.
            at_max.append(row.get("at_max") is True)
        player = data.get("player")
        level = player.get("level") if isinstance(player, Mapping) else None
        if isinstance(level, bool) or not isinstance(level, int):
            raise ProtocolSchemaError("skill_exp knowledge lacks player.level")
        self._skill_exp_cache = (
            values[0], values[1], level, getattr(self, "_town_visit_epoch", None)
        )
        self._skill_exp_at_max = (at_max[0], at_max[1])
        self._skill_exp_exposed = (False, False)
        self._skill_exp_request_inflight = False

    def request_character_dump(self) -> None:
        """Latch a CLI timer request until an ordinary quiet filler decision."""
        self._periodic_dump_requested = True

    def request_game_save(self) -> None:
        """Latch a CLI timer request until an ordinary quiet filler decision."""
        self._periodic_save_requested = True


    @claims(ClaimOwner.BOOKKEEPING)
    def _periodic_game_save_key(self, snapshot: Snapshot, key: str) -> str:
        """Replace a safe filler with Ctrl-S; saving consumes no game energy."""
        if (
            not self._periodic_save_requested
            or key == CHARACTER_DUMP_MACRO
            or not self._periodic_filler_is_safe(snapshot)
        ):
            return key
        self._periodic_save_requested = False
        self.last_reason = "periodic:game-save"
        self._offer_execution(
            "\x13", producer="bookkeeping", work_id="periodic-game-save",
            next_step="game.save.send", expected_effect="game-save-confirmed",
        )
        return "\x13"

    @claims(ClaimOwner.BOOKKEEPING)
    def _periodic_character_dump_key(self, snapshot: Snapshot, key: str) -> str:
        """Replace a safe filler action without delaying combat or prompts."""
        self._calibration_reask_after_timed_effect(snapshot)
        if (
            not self._periodic_dump_requested
            or key == "\x13"
            or not self._periodic_filler_is_safe(snapshot)
            # In the dungeon the dump waits for a board with no hostile seen or sensed.
            or (not snapshot.in_town and self._periodic_threat_present(snapshot))
        ):
            return key
        self._periodic_dump_requested = False
        self.last_reason = "periodic:character-dump"
        self._prepare_character_sheet_dump()
        self._offer_execution(
            CHARACTER_DUMP_MACRO, producer="bookkeeping",
            work_id="periodic-character-dump", next_step="character.dump.send",
            expected_effect="character-dump-confirmed",
        )
        return CHARACTER_DUMP_MACRO

    @claims(ClaimOwner.BOOKKEEPING)
    def _angband_finale_small_floor_key(self, snapshot: Snapshot, key: str) -> str:
        """The pref command '"Y:always_small_floor' in place of the town's Word of Recall read
        toward Angband once the 99F/100F readiness is latched and the option is not yet set
        (angband_finale ``town_recall_key``); the recall is decided again on the next board."""
        instead = angband_finale.town_recall_key(self, snapshot, key)
        if instead is None:
            return key
        self._offer_execution(
            instead, producer="bookkeeping", work_id="angband-finale-small-floor",
            next_step="pref.send", expected_effect="small-floor-option",
        )
        return instead

    def prime(self, snapshot: Snapshot) -> None:
        """Remember a dangerous landing before follow mode begins tailing.

        The launcher uses a separate one-shot process for the first waiting turn.
        Priming lets the long-lived policy retain the safety consequence of that
        decision without sending a duplicate key.
        """
        snapshot = self._with_grid_memory(snapshot)
        self._last_snapshot_was_store = snapshot.store is not None
        self._last_snapshot_store_type = (
            snapshot.store.store_type if snapshot.store is not None else None
        )
        self._revalidate_home_full_destroy_after_restore(snapshot)
        self._observe(snapshot)
        self._build_grid_index(snapshot)
        self._exploration_ledger.marked_high = max(
            self._exploration_ledger.marked_high,
            len(self._remembered_marked_t),
        )
        self._fruitless_disengage_marked_high = (
            self._exploration_ledger.marked_high
        )
        # Save-backed remembered terrain in the launch snapshot may describe the
        # pre-reload layout. Keep it targetable, but label stairs as unverified;
        # rejected commands below will self-heal them without a startup leash.
        self._unverified_stairs = {
            (direction, grid.position)
            for grid in snapshot.grids.values()
            for direction, present in (
                (DOWN_STAIRS_KEY, grid.has_down_stairs),
                (UP_STAIRS_KEY, grid.has_up_stairs),
            )
            if present and grid.position.distance_to(snapshot.player.position) <= 1
        }
        if snapshot.store is not None and snapshot.store.store_type == STORE_HOME:
            # resume uses a one-shot policy to kick the waiting turn before the
            # long-lived policy starts. If that turn withdrew Home equipment,
            # reconstruct the pending item from the resulting store snapshot so
            # the fresh policy does not immediately deposit it again.
            # No current Home withdrawal path selects a light, so excluding
            # unknown lights is narrower than the old disposal-based check but
            # unreachable across all withdrawal emitters. When optimizer target
            # knowledge is unavailable, this may conservatively pin equipment
            # that disposal would retain; that mismatch is suppressive only.
            withdrawn = self._first_item(
                snapshot,
                lambda item: self._spare_equipment_deposit_shape(item)
                and not item.known,
            )
            if withdrawn is not None:
                self._home_pending_item = self._item_signature(withdrawn)
                self._home_pending_slot = withdrawn.slot
        if snapshot.in_town:
            # Inventory candidates are not evidence of Home membership.  The
            # identification flow owns them in the pack; only Home-sourced
            # observations may create Home withdrawal claims.
            if self._home_pending_item is not None or self._home_pending_batch:
                self._home_candidate_waiting = False
        treasure_scrolls = self._count_treasure_detection_scrolls(snapshot)
        fundraising_evidence = (
            snapshot.angband_recall_unlocked
            or self._equipped_digging_tool(snapshot) is not None
            or (
                treasure_scrolls >= 2
                and snapshot.player.gold < FUNDRAISING_START_GOLD
            )
            or (treasure_scrolls > 0 and self._has_digging_tool(snapshot))
        )
        if (
            snapshot.in_town
            and snapshot.player.class_id >= 0
            and treasure_scrolls >= 2
            and snapshot.player.gold < FUNDRAISING_START_GOLD
            and not home_cash_sale.pending(self, snapshot)
        ):
            # Owner 2026-11-25 「帰還の深さ50F以上なら潜る」 (fundraising_route).
            fundraising_route.open_set(self, snapshot, fundraising_route.POVERTY)
        resumable_fundraising_floor = snapshot.dungeon_level == 1
        main_hand_digger = next(
            (
                item
                for item in snapshot.equipment
                if item.slot == "main_hand" and item.is_digging_tool
            ),
            None,
        )
        if (
            snapshot.floor_key[0] == DUNGEON_YEEK_CAVE
            and resumable_fundraising_floor
            and snapshot.player.class_id >= 0
            and fundraising_evidence
        ):
            self._fundraising_mode = (
                "mine"
                if main_hand_digger is not None
                or (treasure_scrolls > 0 and self._has_digging_tool(snapshot))
                else ("scavenge" if self._scavenge_allowed(snapshot)
                      else "prepare")
            )
            if main_hand_digger is not None:
                # A fresh policy cannot remember that treasure detection was
                # already read before the bot restart.  A digger still wielded
                # in the main hand is stronger evidence of an interrupted mining
                # run than the remaining scroll count: resume from the saved
                # known-treasure map instead of downgrading to scavenge or
                # immediately returning for another detection scroll.
                self._mining_scroll_used_floor = snapshot.floor_key
        here = snapshot.grid_at(snapshot.player.position)
        # A fresh process standing on dungeon downstairs may be the follow-mode
        # half of an ascent performed by resume's one-shot process. Conservatively
        # step away and explore before using the same stairs again.
        if (
            here is not None
            and here.has_down_stairs
            and snapshot.dungeon_level > 0
        ):
            self._descent_blocked = True
            self._descent_block_countdown = RESUME_DESCENT_BLOCK_DECISIONS
        if here is None or not here.has_up_stairs:
            return

        hostiles = self._physical_hostiles(snapshot)
        adjacent = self._physical_adjacent_hostiles(snapshot)
        if self._should_flee(snapshot, hostiles, adjacent):
            self._defer_descent(snapshot)

    @claims(ClaimOwner.DETECTORS)
    def _break_livelock(self, snapshot: Snapshot, key: str) -> str:
        """Guard against re-issuing a move the game keeps rejecting.

        A rejected move (walking into a locked door, a blocked diagonal, ...)
        costs no energy, so the game re-emits the same snapshot and we would
        otherwise choose the same key forever. When we notice the player has not
        moved despite repeating a pathing key, force a guaranteed-valid step.
        """
        position = snapshot.player.position
        if (
            self.last_reason in MOVE_REASONS
            and key == self._last_move_key
            and position == self._last_move_pos
            # Opening a door and tunnelling rubble both legitimately repeat the
            # same key while the player stays put, and are already bounded by
            # DOOR_OPEN_LIMIT / tunnel_feasibility.not_dug — don't let the livelock guard
            # abort them early.
            and not key.startswith(OPEN_KEY)
            and not key.startswith(TUNNEL_KEY)
        ):
            self._move_repeat += 1
        else:
            self._move_repeat = 0
        self._last_move_key = key
        self._last_move_pos = position

        if self._move_repeat >= LIVELOCK_LIMIT:
            self._move_repeat = 0
            alternate = self._breakout_step(snapshot, key)
            if alternate is not None and not self._step_raises_unintended_confirm(
                snapshot, alternate
            ):
                self.last_reason = "breakout"
                key = self._direction_key(position, alternate)
                self._last_move_key = key
        return key


    def _escape_action_selected(self) -> bool:
        reason = self.last_reason
        return (
            reason.startswith(
                (
                    "emergency:",
                    "flee",
                    "return:",
                    "combat:disengage-",
                    "combat:avoid-unprofitable-unique-",
                    "unseen-recall:",
                )
            )
            # summoner:retreat: the walk to cover from an awake summoner in view is a retreat as the
            # flee step is (ladder_combat posts it as the family "escape"), so the escape's Speed dose
            # against a melee monster at least as fast is owed on it too (owner 2026-11-10 「接敵して
            # しまったらまず加速」, 2026-11-04 「戦闘時加速する」).  n1-c life-248 (Angband 66F, 2026-12-23
            # 20:14, turn 4357616): プラネター (+20) two cells off, the player at +0 with 26 absorbed
            # Speed at 95%; the step was walked unhasted, and two boards later HP 789 was 192.
            or reason in {"status-threat:retreat", "threat:reposition", "summoner:retreat"}
        )






    def _release_invalid_choke_plan(self, snapshot: Snapshot) -> None:
        """Release an active engagement when its defining floor no longer exists."""
        plan = self._choke_engagement_plan
        if (
            plan is not None
            and plan.phase in {"reposition", "validate", "hold"}
            and plan.floor != snapshot.floor_key
        ):
            self._release_choke_plan("floor-change")

    def _required_supply_suppresses_normal_loot(
        self, snapshot: Snapshot
    ) -> bool:
        if not snapshot.in_town:
            return False
        supplier = self._actionable_departure_supplier(snapshot)
        if supplier is None:
            return False
        return not any(
            grid.currently_observed and grid.object_count > 0
            for grid in snapshot.grids.values()
        )

    # -- low-HP walk gate (USER DECISION 2026-10-03 04:0x) -------------------
    # 「低HPのときの優先度を再度確認。特に「危険を確認せず歩行」は最悪手。
    # 普通に死ぬ。」 / 「HP50%と最大HP-300の大きい方を閾値とする」.  Below the
    # threshold, or right after taking damage, no producer's walking move is
    # posted unless it is a flee/reposition step that neither adds adjacent
    # hostiles nor turns away from an adjacent attacker at least as fast.
    # Instead: healing potion -> teleport/recall -> fight the adjacent enemy.
    LOW_HP_CHECKED_STEP_REASONS = frozenset({
        "flee", "no-wait:flee", "status-threat:retreat", "threat:reposition",
        "threat:avoid-engagement", "threat:paralyzer-avoid", "summoner:retreat",
        "combat:disengage-step", "melee:choke-reposition",
        "summoner:hold-reposition", "emergency:seek-upstairs", "emergency:clear-escape-path",
        "unseen-recall:move",
    })

    @staticmethod
    def _low_hp_walk_threshold(max_hp: int) -> float:
        return max(max_hp * LOW_HP_WALK_RATIO, max_hp - LOW_HP_WALK_MARGIN)

    def _low_hp_walk_gate_active(self, snapshot: Snapshot) -> tuple[bool, bool]:
        """(gate active, below the HP threshold).

        追加決定 (10-03 05:0x): 「含めない（閾値未満だけ）」 -- a hit alone
        does not arm the gate."""
        player = snapshot.player
        low = player.hp < self._low_hp_walk_threshold(player.max_hp)
        return low, low

    @claims(ClaimOwner.DETECTORS)
    def _low_hp_no_kit_hit_key(
        self, snapshot: Snapshot, hostiles: list[MonsterState]
    ) -> str | None:
        """Below the threshold with no heal/escape/recall and nothing adjacent,
        after a hit (追加決定2, 10-03 05:1x): 「近接で敵の方向が分からなければ
        ランダムな方向に攻撃。遠距離で射線が切れなければ遮蔽と敵のうち近い方に
        移動。」  Melee by an unseen attacker: the strike of unseen_strike
        (every survival path's answer).  Ranged: one step out of the line of
        fire, not next to a hostile; else toward the nearer of cover and the
        attacker."""
        if (
            not getattr(self, "_took_damage", False)
            or getattr(self, "_took_curse_damage", False)
            or getattr(self, "_took_trap_or_terrain_damage", False)
        ):
            return None
        if unseen_strike.hit_in_melee(self, snapshot):
            return unseen_strike.key(self, snapshot, hostiles)
        player = snapshot.player
        here = player.position
        messages = [game_messages.line_text(m) for m in snapshot.messages]
        unseen = [m for m in messages if self._is_unseen_attack_message(m)]
        named_shooters = [
            monster for monster in hostiles
            if monster.name
            and any(
                m.startswith(monster.name) and self._is_unseen_spell_message(m)
                for m in messages
            )
        ]
        ranged = [m for m in unseen if self._is_unseen_spell_message(m)]
        if not (ranged or named_shooters):
            return None

        def exposed_to(cell: Position) -> bool:
            # A named shooter's line of fire to the cover cell, the unknown grids open
            # (line_of_fire ``cell_exposed``, owner 2026-11-08 「未知のマスを壁と見ない」): cover
            # behind unexplored grids is no cover (los-readers-1215).
            if named_shooters:
                return any(
                    line_of_fire.cell_exposed(self, snapshot, m, cell)
                    for m in named_shooters
                )
            # The attacker's square is unknown: a choke square is the cover.
            return self._open_neighbor_count(snapshot, cell) > (
                SUMMONER_CHOKE_NEIGHBORS - 1
            )

        def next_to_hostile(cell: Position) -> bool:
            return any(m.position.distance_to(cell) <= 1 for m in hostiles)

        neighbors = [
            cell for cell in self._walkable_neighbors(snapshot, here)
            if not next_to_hostile(cell)
            and not self._warning_step_refused(snapshot, cell)
        ]
        for cell in neighbors:
            if not exposed_to(cell):
                self.last_reason = "no-wait:flee"
                # The walkable neighbours include orthogonal rubble, which the
                # game refuses as a plain step; the router tunnels it.
                return self._step_toward(snapshot, cell)
        # Nearest cover by walking distance, against the nearest attacker.
        queue = deque((cell, cell, 1) for cell in neighbors)
        seen = {here, *neighbors}
        cover = None
        while queue:
            cell, first, depth = queue.popleft()
            if not exposed_to(cell):
                cover = (depth, first)
                break
            for neighbor in self._walkable_neighbors(snapshot, cell):
                if (
                    neighbor not in seen
                    and not next_to_hostile(neighbor)
                    and not self._warning_step_refused(snapshot, neighbor)
                ):
                    seen.add(neighbor)
                    queue.append((neighbor, first, depth + 1))
        enemy = min(
            named_shooters, key=lambda m: m.position.distance_to(here), default=None
        )
        if enemy is not None and (
            cover is None or enemy.position.distance_to(here) <= cover[0]
        ):
            # The adjacent square toward the attacker is unchecked terrain;
            # post it through the router like every other step.
            toward = Position(
                here.y + max(-1, min(1, enemy.position.y - here.y)),
                here.x + max(-1, min(1, enemy.position.x - here.x)),
            )
            # A grid the weapon warning refused is not a choice: the cover
            # (if any) is.
            if not self._warning_step_refused(snapshot, toward):
                self.last_reason = "no-wait:flee"
                return self._step_toward(snapshot, toward)
        if cover is not None:
            self.last_reason = "no-wait:flee"
            return self._step_toward(snapshot, cover[1])
        return None

    def _walk_step_target(self, snapshot: Snapshot, key: str | None) -> Position | None:
        if not key:
            return None
        direction = key[1:] if key[0] in (OPEN_KEY, TUNNEL_KEY) else key
        delta = next(
            (offset for offset, value in DIRECTION_KEYS.items() if value == direction),
            None,
        )
        if delta is None:
            return None
        here = snapshot.player.position
        return Position(here.y + delta[0], here.x + delta[1])

    def _low_hp_step_cannot_outrun(
        self, snapshot: Snapshot, hostiles: list[MonsterState]
    ) -> bool:
        """An awake hostile in view that one retreat step does not escape: a
        summoner, a TELE_TO caster (it pulls the player back), or a monster
        faster than the player (owner 2026-11-06 「召喚する敵・引き寄せる敵・
        速い敵」).  A monster's speed is its race speed, +10 while hasted and
        -10 while slowed (MonsterEntity::get_temporary_speed)."""
        player_speed = snapshot.player.speed
        for monster in hostiles:
            if monster.asleep:
                continue
            if monster.can_summon:
                return True
            knowledge = self._monrace_knowledge.get(monster.race_id)
            if knowledge is not None and "TELE_TO" in knowledge.abilities:
                return True
            speed = monster.speed + (10 if monster.fast else 0) - (10 if monster.slow else 0)
            if speed > player_speed:
                return True
        return False

    def _low_hp_teleport_or_recall(self, snapshot: Snapshot) -> str | None:
        """The read that replaces the retreat step: *Destruction* where it stands
        in for a teleport (destruction_use), Teleportation, else Word of Recall
        (once_quest_recall's floor rules).  A phase door is no replacement
        (owner 2026-11-02 「ショートテレポートはテレポートの代替にならない」)."""
        if (used := destruction_use.key(self, snapshot)) is not None:
            return used
        scroll = self._escape_scroll(snapshot, teleport_only=True)
        if scroll is not None:
            return self._issue_emergency_consumable(snapshot, scroll, "emergency:teleport")
        return once_quest_recall.read_key(self, snapshot)

    def _low_hp_walk_gate(self, snapshot: Snapshot, key: str | None) -> str | None:
        if (
            snapshot.in_town
            or snapshot.inside_arena  # arena.py owns the floor: its answers refuse scrolls
            or snapshot.store is not None
            or self._on_global_wilderness_map(snapshot)
        ):
            return key
        target = self._walk_step_target(snapshot, key)
        if (target is None or quest_find_exit.planned_step(self, snapshot)
                or quest_room_sweep.planned_step(self, snapshot)
                or quest25_battle.planned_step(self, snapshot)
                or melee_finale_battle.planned_step(self, snapshot)):
            return key
        active, low = self._low_hp_walk_gate_active(snapshot)
        if not active:
            return key
        player = snapshot.player
        hostiles = [m for m in snapshot.visible_monsters if m.hostile]
        if key in DIRECTION_KEYS.values() and any(
            monster.position == target for monster in hostiles
        ):
            # Owner 2026-11-12 「殴り合いにも効かせる」: 「低 HP の線を下回り、速い敵・召喚する
            # 敵・引き寄せる敵が起きて見えている時は、T3 でも離れる判断を出す。既存の退却の順
            # （*破壊*→巻物のテレポート→帰還）で離れる。」  n1-a life-514 (49F) meleed the
            # speed +20 風の女王『アリエル』 at HP 722 -> 681 -> 623 of 1168 on a T3 reading.
            # Where the tiers act (threat_tiers.acts_here): an approved quest plan keeps its order
            # (owner 2026-11-07 Q25 「テレポートの優先度を下げる」).
            if (low and threat_tiers.acts_here(self, snapshot)
                    and self._low_hp_step_cannot_outrun(snapshot, hostiles)
                    and (escape := self._low_hp_teleport_or_recall(snapshot)) is not None):
                return escape
            return key  # an attack, not a walk
        adjacent = [
            m for m in hostiles if m.position.distance_to(player.position) <= 1
        ]
        # The step off damaging ground (owner 2026-11-04 「先に出る」, damaging_ground): onto a
        # safe cell it is a checked step like the retreats; a crossing over more of the ground
        # leaves the heal, the escape and the fight below first, as a quaff stays there (the
        # module's rule), and stands in for the rest or wait they end in.  n1-b life-429 (Angband
        # 89F, 2026-12-05): the step onto the floor beside the deep lava pool was replaced by rest /
        # emergency:wait from HP 393 to death (ongoing_damage).
        step_off = self.last_reason == damaging_ground.STEP_REASON
        checked_step = self.last_reason in self.LOW_HP_CHECKED_STEP_REASONS or (
            step_off and not damaging_ground.hurts_at(self, snapshot, target))
        # Owner 2026-11-06 「HP が低い時、召喚する敵・引き寄せる敵・速い敵が見えて
        # いれば、退却の1歩で済まさずテレポートか帰還を読む。」  n1-b life-325
        # (城33階): at HP 155/386 one summoner:retreat step was let through with
        # a hasted 智天使 (summoner), hasted jackals and a セイレーン (TELE_TO) in
        # view; the siren pulled the player back and it died.  The checked step
        # below only weighs the adjacent monsters, so with such a monster in
        # view the escape read comes first; without a read the step stays.
        if (
            low
            and key in DIRECTION_KEYS.values()
            and checked_step
            and self._low_hp_step_cannot_outrun(snapshot, hostiles)
            and (escape := self._low_hp_teleport_or_recall(snapshot)) is not None
        ):
            return escape
        # An unseen attacker's melee blow on this board is an adjacent attacker
        # the step cannot be checked against: it is struck back below (追加決定2,
        # unseen_strike).  n1-a life-466 (2026-11-03 02:31, オークの洞窟14階):
        # blind, the emergency walk to the up-stair went on bitten by a ヴラスタ
        # on almost every step (HP 274 -> 23).  Only a step onto an up-stair
        # still escapes it (owner 2026-11-03).
        if (
            key in DIRECTION_KEYS.values()
            and checked_step
            and (not unseen_strike.hit_in_melee(self, snapshot)
                 or unseen_strike.up_stair_step(self, snapshot, target))
            and len([
                m for m in hostiles if m.position.distance_to(target) <= 1
            ]) <= len(adjacent)
            and not any(m.speed >= player.speed for m in adjacent)
        ):
            return key
        # A poison tick with nothing in view and no attack evidenced is no threat either
        # (status_cure.poison_tick_only, 2026-11-26: the Zombie was never poisoned).
        tick_only = (once_quest_recall.tick_is_no_threat(self, snapshot)
                     or status_cure.poison_tick_only(self, snapshot))
        # Supervisor 2026-12-27: where nothing acts on the player (no damage predicted within three
        # turns, no unseen attacker) a teleport or a Recall buys nothing and lands somewhere
        # unscouted: the board heals, else rests where a rest is taken, else the planned step goes on.
        # An awake summoner, puller or faster monster in view keeps the escape (owner 2026-11-06).
        # n1-d life-025 (Quest 33, 2026-12-27): its absorbed Teleportation went on such landings.
        from hengbot import threat_projection  # import cycle
        planned = self.last_reason
        quiet = low and not self._low_hp_step_cannot_outrun(snapshot, hostiles) and (
            not threat_projection.acts_on_player(self, snapshot, [
                m for m in (*snapshot.visible_monsters, *snapshot.detected_monsters)
                if m.hostile and not m.asleep]))
        if low:
            threatened = bool(hostiles) or bool(
                [m for m in snapshot.detected_monsters if m.hostile]
            ) or (getattr(self, "_took_damage", False) and not tick_only)
            # USER DECISION 2026-10-03 06:0x (heal-vs-teleport): with an enemy
            # about, heal first only with a potion whose heal is at least the
            # next turn's predicted damage; otherwise teleport/recall first.
            potion = (
                self._low_hp_heal_first_potion(snapshot, hostiles)
                if threatened
                else self._find_heal_potion(snapshot, expected_damage=1)
            )
            # Supervisor 2026-12-03 (healing_reserve): the absorbed Healing heals before a Healing
            # potion, and a potion a gate ahead counts is not drunk by this ordinary heal (the
            # rungs below answer as without a potion).
            cast, potion = healing_reserve.answer(self, snapshot, potion)
            if cast is not None:
                return cast
            if potion is not None:
                self.last_reason = "item:heal"
                return reserved_item_command(self, snapshot, "quaff", potion)
            if threatened and (used := destruction_use.key(self, snapshot)) is not None:
                return used
            # Owner 2026-11-14 (line_of_fire): the read below counts when a threat it weighed
            # has a line of fire, or the damage that reached the player stands for one.
            if not quiet:
                line_of_fire.note(
                    self, snapshot, line_of_fire.known_causes(snapshot),
                    proof=getattr(self, "_took_damage", False) and not tick_only)
            scroll = self._escape_scroll(snapshot) if threatened and not quiet else None
            if scroll is not None:
                return self._issue_emergency_consumable(
                    snapshot, scroll,
                    "emergency:teleport" if scroll.is_teleport_scroll
                    else "emergency:phase",
                )
            recall_read = None if quiet else once_quest_recall.read_key(self, snapshot)
            if recall_read is not None:
                return recall_read
            # No escape: the heal that loses to the next turn still beats a walk.
            potion = self._find_heal_potion(snapshot, expected_damage=1)
            if potion is not None and not healing_reserve.withheld(self, snapshot, potion):
                self.last_reason = "item:heal"
                return reserved_item_command(self, snapshot, "quaff", potion)
        if not quiet and (adjacent_answer := combat_answer.adjacent_attack(
                self, snapshot, adjacent, "melee")) is not None:
            return adjacent_answer.key
        if low and not tick_only:
            answer = combat_answer.unseen_attacker_key(
                self, snapshot, unseen_strike.speed_key,
                lambda: self._low_hp_no_kit_hit_key(snapshot, hostiles))
            if answer is not None:
                return answer
        # A walk this gate stops on ground that hurts ends in the rest or wait below, and leave_first
        # (inside ``_decide``) has already passed the walk by: the one answer to a standstill there
        # is asked here.  n1-d life-020 (Angband 64F, 2026-12-24 10:53): the approach to a sensed T1
        # crossed a poison swamp, was stopped at HP 333/639 and waited for the Recall on the deep
        # swamp from HP 300 to death, an open door seven steps off.
        if not step_off and (off := damaging_ground.step_off_key(self, snapshot, WAIT_KEY)) is not None:
            key, step_off = off, True
        if step_off:
            # Nothing above answered: the crossing's step, not a rest or wait on the ground.
            self.last_reason = damaging_ground.STEP_REASON
            return key
        tick_rest = once_quest_recall.tick_rest_key(self, snapshot)
        if tick_rest is not None:
            return tick_rest
        if (
            not hostiles
            and not getattr(self, "_took_damage", False)
            and not player.poisoned
            and not player.cut
            and not player.confused
            and player.food_state in {"normal", "full", "gorged"}
            # Owner 2026-11-21 (LOCKED) 「99F 100Fでの休憩は許可していない」.
            and not _finale_forbids_rest(self, snapshot)
            # A rest a loss broke is not sent again while the loss goes on (ongoing_damage).
            and not ongoing_damage.ongoing(self, snapshot)
            # The rest rung's own refusal (ladder_rest): an awake sensed monster that would end it, a
            # summoner on its way in (supervisor 2026-12-26).
            and (not quiet or self._esp_threat_assess(snapshot)[0] is None)
        ):
            self.last_reason = "rest"
            return REST_MACRO
        # A loss that goes on and would kill: the heal before the idle turn (ongoing_damage).
        if (heal := ongoing_damage.heal_key(self, snapshot)) is not None:
            return heal
        if quiet and not player.confused:  # confused, the wait below: the step would stumble
            self.last_reason = planned
            return key
        # Owner 2026-11-07: the down staircase underfoot before the WAIT.
        if (down := self._down_stairs_underfoot_key(
                snapshot, DOWN_STAIRS_LAST_RESORT_REASON)) is not None:
            return down
        self.last_reason = "emergency:wait"
        return WAIT_KEY

    @damaging_ground.leave_first
    def _decide(self, snapshot: Snapshot) -> str:
        self._evaluate_cross_decision_latches(snapshot)
        # A0 hands this visit to repetition. Pre-empt optional enchants and
        # required-purchase/release branches before they can reopen its work.
        if (snapshot.in_town and self._visit_departure_committed
                and not self._release_lost_visit_departure(snapshot)):
            cancel_unsafe_recall = self._town_producer_entry("_town_cancel_unsafe_recall_key", lambda: self._town_cancel_unsafe_recall_key(snapshot), family="survival")
            if cancel_unsafe_recall is not None:
                return cancel_unsafe_recall
            return self._town_producer_entry("_town_blocked_key", lambda: self._town_blocked_key(snapshot), family="town-plan")
        # Diagnostic: describes this decision's rest check only.
        self._esp_threat_assessment = None
        if (snapshot.in_town and self._home_errand.needs_knowledge
                and not self._opening_q1_active(snapshot)
                and self._home_atomic_deposit_pending is None
                and self._home_atomic_withdraw_pending is None
                and snapshot.player.hp >= snapshot.player.max_hp
                and not (snapshot.player.poisoned or snapshot.player.cut
                         or snapshot.player.confused or snapshot.player.blind)
                and snapshot.player.food_state in {"normal", "full", "gorged"}
                and not self._physical_hostiles(snapshot)):
            knowledge_key = self._town_producer_entry(
                "home-errand-knowledge", lambda: self._home_errand_knowledge_key(snapshot),
                family="home-errand")
            if knowledge_key is not None:
                return knowledge_key
        if (snapshot.in_town and snapshot.store is None
                and self._home_atomic_deposit_pending is not None
                and self._store_visit is not None
                and self._store_visit.store_type == STORE_HOME
                and self._store_visit.operation_posted
                and self._store_visit.operation_released
                and self._store_visit.operation_producer_family == "home-visit"
                and snapshot.player.hp >= snapshot.player.max_hp
                and not (snapshot.player.poisoned or snapshot.player.cut
                         or snapshot.player.confused or snapshot.player.blind)
                and snapshot.player.food_state in {"normal", "full", "gorged"}
                # A sleeping hostile does not act on the waiting turn.  Kept
                # silent by one (n1-a life-497 2026-11-09 11:31: a sleeping
                # ブラックマーケットのエージェント 7 cells away, a deposit the full
                # Home refused in part), no owner answered while the visit
                # stayed in flight and the town end stopped the visit.
                and not any(not monster.asleep
                            for monster in self._physical_hostiles(snapshot))):
            # A released legacy deposit still owns its outside observation
            # budget. Do not enqueue an equipment Home visit before it ends.
            self.last_reason = "home:atomic-deposit-await-confirmation"
            self._offer_execution(
                WAIT_KEY, producer="home-visit",
                work_id=f"home-operation:{self._store_visit.opened_sequence}:{self._store_visit.operation_key}",
                next_step="home.operation.observe",
                expected_effect="home-inventory-effect",
                continuation="home.operation.observe",
                budget_ref="home-operation-existing-budget",
            )
            return WAIT_KEY
        if snapshot.in_town and snapshot.store is None:
            # The outside-store producers below route on the grid index. On
            # the first town board after a recall it still held the previous
            # floor's cells, so an adjacent store was "unreachable" (#73).
            self._build_grid_index(snapshot)
        # Junk is destroyed in town, never deposited (#95 step 1b, owner
        # 2026-10-20): under weight pressure (the departure's
        # inventory_weight_ready would fail) or pack-slot pressure (below the
        # departure minimum), carried junk goes first through the verified
        # destroy path, before any deposit or sale of other items.
        if (snapshot.in_town and snapshot.store is None
                and not self._physical_hostiles(snapshot)
                and self._home_atomic_deposit_pending is None
                and self._home_atomic_withdraw_pending is None
                and self._store_buy_inflight is None
                and self._batch_sell_pending is None
                and relief_of(self) is None
                and self._equipment_transaction_session is None
                and (self._inventory_overweight(snapshot)
                     or self._town_pack_space_shortage(snapshot))):
            junk_key = self._town_producer_entry(
                "_worthless_junk_destroy_key",
                lambda: self._worthless_junk_destroy_key(snapshot),
                family="identification")
            if junk_key is not None:
                return junk_key
        self._drop_batch_sale_off_store_page(snapshot)
        if snapshot.in_town and self._overweight_surplus_disposal is not None:
            surplus_key =self._town_producer_entry("_overweight_surplus_sale_key",
                lambda: self._overweight_surplus_sale_key(snapshot), family="shop-sell")
            if surplus_key is not None:
                return surplus_key
        if snapshot.in_town and getattr(self, surplus_artifact_sale.STATE, None) is not None:
            # The released artifact's sale (surplus_artifact_sale), begun by a full-Home stop.
            sale_key = self._town_producer_entry("surplus_artifact_sale.key",
                lambda: surplus_artifact_sale.key(self, snapshot), family="shop-sell")
            if sale_key is not None:
                return sale_key
        # An accepted town recall hands every surface decision to the departure
        # (ladder_objectives: town:wait-recall).  This optional relief runs before
        # that guard, so it must not walk to Home under a counting-down recall:
        # n1-c life-207 2026-11-14 05:50 stepped onto the Home entrance, left the
        # page for the recall and re-entered it until the burst retired the owner.
        relief_ready = (snapshot.in_town and not snapshot.player.recalling
                and snapshot.player.hp >= snapshot.player.max_hp
                and not (snapshot.player.poisoned or snapshot.player.cut
                         or snapshot.player.confused or snapshot.player.blind)
                and snapshot.player.food_state in {"normal", "full", "gorged"}
                and not self._physical_hostiles(snapshot)
                and self._home_atomic_deposit_pending is None
                and self._home_atomic_withdraw_pending is None
                and self._store_buy_inflight is None
                and self._batch_sell_pending is None)
        if (relief_ready
                and (relief_of(self) is not None
                     or self._home_full_retry_deposits is not None
                     # Owner 2026-11-19 「200件（空き40）」: a Home past its cap first.
                     or self._begin_home_cap_tidy(snapshot)
                     or self._home_is_full(snapshot)
                     or self._begin_home_junk_sweep(snapshot))):
            relief_key = self._town_producer_entry("_home_full_relief_key",
                lambda: self._home_full_relief_key(snapshot))
            if relief_key is not None:
                return relief_key
        if (relief_ready and relief_of(self) is None
                and home_cap.census_wanted(self, snapshot)):
            # The Home stood over its cap (owner 2026-11-19 「200件（空き40）」): one census
            # per visit lets its tidy begin.
            census_key = self._town_producer_entry(
                "home-full-knowledge", lambda: self._home_full_knowledge_key(snapshot),
                family="home-scan")
            if census_key is not None:
                home_cap.census_requested(self)
                return census_key
        if (relief_ready and relief_of(self) is None
                and home_cash_sale.census_wanted(self, snapshot)):
            # Home's cash wares wait on a current census (owner 2026-11-18).
            census_key = self._town_producer_entry(
                "home-full-knowledge", lambda: self._home_full_knowledge_key(snapshot),
                family="home-scan")
            if census_key is not None:
                home_cash_sale.census_requested(self, snapshot)
                return census_key
        if (relief_ready and relief_of(self) is None
                and bm_destruction_fund.census_wanted(self, snapshot)):
            # The Black Market's *Destruction* staff is short (owner 2026-11-07):
            # its fund reads Home's spares from a current census.
            census_key = self._town_producer_entry(
                "home-full-knowledge", lambda: self._home_full_knowledge_key(snapshot),
                family="home-scan")
            if census_key is not None:
                bm_destruction_fund.census_requested(self, snapshot)
                return census_key
        # Admission of an already-built Home transaction precedes evaluators
        # that may ask whether town departure is ready.  Those evaluators are
        # allowed to build a plan only when no transaction owns the character;
        # rebuilding here would discard its recorded pack-letter continuation.
        admitted_session = self._equipment_transaction_session
        if (
            snapshot.in_town and admitted_session is not None and admitted_session.executable and (admitted_session.required_context == 'home') and (admitted_session.physical_context == 'home') and (self._home_pending_item is None) and (not self._home_pending_batch) and (self._home_atomic_withdraw_pending is None) and any((grid.store_number == STORE_HOME for grid in (snapshot.grid_at(snapshot.player.position),) if grid is not None)) and (snapshot.player.hp >= snapshot.player.max_hp) and (not any((monster.hostile for monster in snapshot.visible_monsters)))
        ):
            return self._town_producer_entry("_equipment_transaction_town_key#1", lambda: self._equipment_transaction_town_key(snapshot)) or WAIT_KEY
        # A TR_WARNING prompt reported by this snapshot is disposed of before
        # any other purpose is pursued: a refused movement is latched so it is
        # not re-chosen (the loop this handler removes), and an unsanctioned
        # tail-answered crossing is latched even when the walk opened a store
        # screen (the handler posts nothing in that case).
        warning_response = self._town_producer_entry("_warning_prompt_response_key", lambda: self._warning_prompt_response_key(snapshot), family="survival")
        if warning_response is not None:
            return warning_response
        if self._warning_prompt_stops_decision:
            return None

        # A failed equipment transaction is a visit-local terminal, including
        # on the outside Home snapshot where the failure was discovered.  The
        # store-context guard in choose_key only owns an open/interleaved UI;
        # without this outside guard the ordinary need router can rebuild Home
        # immediately, despite there being no executable transaction to post.
        if (
            snapshot.in_town
            and not self._opening_q34_active(snapshot)
            and (self._town_blocked_reason or "").startswith(
                "equipment-transaction:withdraw-item-unobserved:"
            )
        ):
            return self._town_producer_entry("_town_blocked_key", lambda: self._town_blocked_key(snapshot), family="town-plan")

        # Once a transaction has physically stripped anything, restoration or
        # completion owns every town decision.  No shopping, sale, disposal,
        # fundraising, or errand classifier is reachable until ownership ends.
        if (
            snapshot.in_town
            and self._equipment_transaction_owned_items
            and not self._opening_q34_active(snapshot)
        ):
            release_suspended_home_route(self)
            key = self._town_producer_entry("_equipment_transaction_town_owner_key", lambda: self._equipment_transaction_town_owner_key(snapshot))
            if key is None:
                self.last_reason = "equipment-transaction:deferred-wait"
                return WAIT_KEY
            return key

        if (
            snapshot.store is None
            and self._store_visit is not None
            and self._store_visit.operation_posted
            and not self._store_visit.operation_released
            and (
                self._store_visit.store_type != STORE_HOME
                or self._store_visit.phase == StoreVisitPhase.ENTERING
            )
        ):
            # A player-turn at the entrance can be emitted after the leading
            # stay key but before the queued store UI consumes the transaction.
            # The posted macro owns that page just as it owns an intermediate
            # store page; only observed completion or visit closure releases it.
            # That queue is consumed at the entrance the operation was composed
            # on.  A later turn that finds the player somewhere else proves the
            # entry never happened and can never happen, so the wait has no
            # board to wait for; this wait emits no command, and the driver's
            # no-key bound ends the run long before the retry budget below.
            here = snapshot.grid_at(snapshot.player.position)
            posted_turn = self._store_visit.posted_turn
            if (
                posted_turn is not None
                and snapshot.turn > posted_turn
                and (here is None or here.store_number != self._store_visit.store_type)
            ):
                self._close_store_visit("one-shot-entrance-left")
            else:
                self._town_visit_ledger.pending_store_context_waits += 1
                if (
                    self._town_visit_ledger.pending_store_context_waits
                    < STORE_STUCK_LIMIT
                ):
                    self.last_reason = "shop:one-shot-in-flight"
                    return ""
                self._close_store_visit("one-shot-entry-unconfirmed")
        if snapshot.store is None:
            self._release_unposted_store_watch(snapshot)
        if (
            snapshot.store is None
            and (
                self._store_buy_inflight is not None
                or (
                    self._batch_sell_pending is not None
                    and self._batch_sell_pending.get("phase") == "await-sale"
                )
            )
        ):
            # A legacy/orphaned watch has no visit phase to own this page, but
            # its confirmation budget above remains authoritative.  Do not let
            # ordinary routing create a replacement visit before it resolves.
            self.last_reason = "shop:one-shot-in-flight"
            return ""

        # A town-block latch owns the store exit before ordinary Home/shop page
        # processing. WAIT_KEY is not a valid store command.
        if (
            self._town_blocked_reason is not None
            and self._town_blocked_store_context(snapshot)
            and not self._town_blocked_entrance_has_composable_operation(snapshot)
            and not (
                self._town_blocked_reason == "repetition"
                and snapshot.store is not None
                and self._store_visit is not None
                and self._store_visit.operation_posted
            )
        ):
            key = self._town_producer_entry("_town_blocked_key", lambda: self._town_blocked_key(snapshot), family="town-plan")
            if snapshot.store is not None:
                self._record_shop_selector_diagnostics(snapshot, key)
            return key

        # In a store the town map and monsters are irrelevant — only buy/leave.
        if snapshot.store is not None:
            if (
                snapshot.store.store_type != STORE_HOME
                and self._store_visit is not None
                and not self._store_visit.operation_posted
                and len(snapshot.inventory) < PACK_CAPACITY
            ):
                ordered = self._town_producer_entry("_town_order_step4_key#1", lambda: self._town_order_step4_key(snapshot))
                if ordered is not None:
                    return ordered
            if snapshot.store.store_type != STORE_HOME:
                self._town_supplier_stock[snapshot.store.store_type] = snapshot.store
                self._town_supplier_stock_observations[snapshot.store.store_type] = (
                    self._effective_town_id(snapshot),
                    snapshot.turn,
                )
                self._observe_restock_supplier_page(snapshot)
                mining_oil_sale.observe_shop_page(self, snapshot)
                self._in_store_best_effort("_observe_shelf_evidence", snapshot)
                if self._opening_q1_active(snapshot):
                    opening_page = self._town_producer_entry(
                        "_opening_q34_town_key",
                        lambda: self._opening_q34_town_key(snapshot, []), family="quest-request")
                    if opening_page is not None:
                        return opening_page
                if self._start_unobtainable_recall_stockout_mining(snapshot):
                    # Owner 2026-11-17 「他の町に買いに行く。」: the circuit to
                    # another town when one is left, else the time-pass.
                    travelling = recall_stockout_travel.circuit(self) is not None
                    self.last_reason = (recall_stockout_travel.LEAVE_REASON if travelling
                                        else "town:recall-stockout-mining")
                    self._offer_execution(
                        LEAVE_STORE_KEY,
                        producer="cross-town" if travelling else "fundraising",
                        work_id=("cross-town-shopping:stockout-circuit" if travelling
                                 else "fundraising:recall-stockout"),
                        next_step="store.leave.send",
                        arguments=(snapshot.store.store_type,),
                        expected_effect="outside-store",
                    )
                    return LEAVE_STORE_KEY
            if snapshot.store.store_type != STORE_HOME:
                # An entry that already emitted an in-store operation continues
                # in the store or leaves; it never mixes with the one-shot
                # path (SOL-DESIGN-store-reentry-20261003 3.1).
                in_store_key = self._in_store_entry_key(snapshot)
                if in_store_key is not None:
                    return in_store_key
            visit = self._store_visit
            staged_operation = self._release_staged_store_operation(snapshot)
            if staged_operation is not None:
                # Selection and composition happened on the preceding outside
                # page.  This page makes no policy choice: it only proves that
                # this exact visit crossed the entry flush, so the sender may
                # release the already-bound operation tail.
                self.last_reason = (
                    "shop:one-shot-buy"
                    if staged_operation.startswith(BUY_KEY)
                    else "shop:one-shot-sell"
                )
                if snapshot.store.store_type != STORE_HOME:
                    self._in_store_best_effort("_in_store_shadow_agreement", snapshot, staged_operation)
                return staged_operation
            self._release_unposted_store_watch(snapshot)
            if (
                (self._store_visit is not None
                 and self._store_visit.operation_posted)
                or self._store_buy_inflight is not None
                or (
                    self._batch_sell_pending is not None
                    and self._batch_sell_pending.get("phase") == "await-sale"
                )
            ):
                # The already-posted one-shot owns these intermediate pages.
                # Its queued tail is the only input; policy contributes none.
                self.last_reason = "shop:one-shot-in-flight"
                return ""
            if snapshot.store.store_type != STORE_HOME:
                # Phase 0 shadow (pure), then Phase 1 when switched on.
                self._in_store_best_effort("_in_store_shadow", snapshot)
                in_store_key = self._in_store_try_start(snapshot)
                if in_store_key is not None:
                    return in_store_key
            # Observation visit: never select or answer an item prompt here.
            self._shop_observation = (snapshot.store, self._decision_sequence)
            self._note_observed_without_operation(snapshot)
            self.last_reason = OBSERVE_AND_LEAVE_REASON
            key = LEAVE_STORE_KEY
            self._offer_execution(
                key, producer="shop-buy", work_id="shop:observe-shelf",
                next_step="store.leave.send",
                arguments=(snapshot.store.store_type,),
                expected_effect="outside-store",
            )
            self._record_shop_selector_diagnostics(snapshot, key)
            self._continue_observed_shop(snapshot, key)
            return key

        self._build_grid_index(snapshot)
        retreat_veto_life.observe(self, snapshot)
        threat_tiers.observe(self, snapshot)
        oneshot_breath.observe(self, snapshot)
        self._refresh_warning_avoidance(snapshot)
        # Owner 2026-11-22: the known traps of a floor whose trap door would land on 50F+
        # unsanctioned are kept off by every walk (deep_fall_guard).
        deep_fall_guard.refresh_avoid(self, snapshot)
        # Coordinator 2026-11-30 (n1-c life-226): no walk into the spell range of a T1 whose casts
        # on the next monster turns reach the HP (t1_spell_range).
        t1_spell_range.refresh_zone(self, snapshot)
        giveup_plan = self._choke_engagement_plan
        if (
            giveup_plan is not None
            and giveup_plan.floor == snapshot.floor_key
            and giveup_plan.release_cause in {
                "immobile-breeder-growth",
                "breeder-outcome-bound",
            }
        ):
            self._claim_engagement_avoid_cells([
                *giveup_plan.trigger_last_seen.values(),
                *(
                    monster.position
                    for monster in self._engagement_breeder_population(snapshot)
                ),
            ], owner="breeder-giveup")
            if any(
                step in self._engagement_avoid_cells
                for step in self._explore_path
            ):
                self._clear_explore_path(ExplorationPathOutcome.INVALIDATE)
        player = snapshot.player
        strategic_hostiles = self._strategic_hostiles(snapshot)
        strategic_adjacent = self._strategic_adjacent_hostiles(snapshot)
        physical_hostiles = self._physical_hostiles(snapshot)
        physical_adjacent = self._physical_adjacent_hostiles(snapshot)
        paralyzers = self._refresh_paralyzer_avoidance(
            snapshot, physical_hostiles
        )
        self._observe_navigation_commitments(snapshot)
        # The global-map layer: on the global map nothing below is asked (ladder_global_map).
        global_map = ladder_global_map.key(self, snapshot, physical_hostiles=physical_hostiles)
        if global_map is not PASS:
            return global_map
        self._update_mining_combat_streaks(
            snapshot, physical_hostiles, physical_adjacent
        )
        profile = self.approved_quest_strategy(snapshot.floor_key[2])

        self._latch_unviable_quest_return(snapshot, strategic_hostiles)

        # The plan-above-survival layer: the floor plans, each answering survival and the summons
        # itself (ladder_plan_above_survival).
        plan = ladder_plan_above_survival.key(self, snapshot)
        if plan is not PASS:
            return plan

        # 0. Emergency consumables (teleport out / heal up / eat before fainting).
        # Emergency material-threat spending deliberately stays strategic. A
        # suppressed weak breeder must not re-arm emergency return after a
        # teleport; disabling blows are covered by the physical status rung.
        # D46: suppressed attackers count once they endanger the player.
        weighed_hostiles = survival_preemption.emergency_hostiles(
            self, snapshot, strategic_hostiles, physical_hostiles
        )
        emergency_hostiles = (
            self._quest_strategy_emergency_hostiles(
                snapshot, profile, weighed_hostiles
            )
            if profile is not None
            else weighed_hostiles
        )
        # The above-emergency layer: the 50F+ Recall without the means (ladder_above_emergency).
        above_emergency = ladder_above_emergency.key(self, snapshot)
        if above_emergency is not PASS:
            return above_emergency
        # The emergency layer: the emergency consumables and the survival rungs after them
        # (ladder_emergency).
        # Its walks are survival walks: the left cells' bounded records do not hold them
        # (left_cells.survival_walks).
        with left_cells.survival_walks(self):
            emergency = ladder_emergency.key(
                self,
                snapshot,
                emergency_hostiles=emergency_hostiles,
                paralyzers=paralyzers,
                physical_hostiles=physical_hostiles,
                physical_adjacent=physical_adjacent,
            )
            if emergency is not PASS:
                return emergency

        # The summoner-shots layer: the committed STRONG-tier hunt (owner 2026-11-15 Q8), what
        # dies 被害無く, then the last shots at a summoner (ladder_summoner_shots).
        summoner_shots = ladder_summoner_shots.key(
            self, snapshot, emergency_hostiles=emergency_hostiles,
            strategic_hostiles=strategic_hostiles)
        if summoner_shots is not PASS:
            return summoner_shots

        # The floor-avoidance layer: the owner's floor rules, the unseen retreat, the dug
        # pocket and the detected-threat preparation (ladder_floor_avoidance).
        avoidance = ladder_floor_avoidance.key(
            self, snapshot, strategic_hostiles=strategic_hostiles,
            strategic_adjacent=strategic_adjacent, physical_hostiles=physical_hostiles,
            physical_adjacent=physical_adjacent)
        if avoidance is not PASS:
            return avoidance

        # The light layer: repair the light before combat/mining/navigation (ladder_light).
        light = ladder_light.key(self, snapshot)
        if light is not PASS:
            return light

        # The opening layer: the opening route's Q34 town rung and the breakout dig's weapon
        # (ladder_opening).
        opening = ladder_opening.key(self, snapshot, strategic_hostiles=strategic_hostiles)
        if opening is not PASS:
            return opening

        # The plan-approved-quest layer: an approved quest floor's navigator owns the whole floor
        # (ladder_plan_approved_quest).
        approved_quest = ladder_plan_approved_quest.key(
            self,
            snapshot,
            profile=profile,
            strategic_hostiles=strategic_hostiles,
            strategic_adjacent=strategic_adjacent,
            physical_hostiles=physical_hostiles,
        )
        if approved_quest is not PASS:
            return approved_quest

        # The pre-combat layer: from the mining loadout's rollback to the swarm's melee
        # (ladder_pre_combat).  It leaves the mining view it chose in ``mining`` for the combat layer.
        mining = ladder_pre_combat.MiningViews()
        pre_combat = ladder_pre_combat.key(
            self,
            snapshot,
            strategic_hostiles=strategic_hostiles,
            strategic_adjacent=strategic_adjacent,
            physical_hostiles=physical_hostiles,
            physical_adjacent=physical_adjacent,
            mining=mining,
        )
        if pre_combat is not PASS:
            return pre_combat
        mining_hostiles = mining.hostiles

        # The combat layer: survival, flight and the fight itself (ladder_combat).
        # Its walks are survival walks, as the emergency layer's (left_cells.survival_walks).
        with left_cells.survival_walks(self):
            combat = ladder_combat.key(
                self,
                snapshot,
                strategic_hostiles=strategic_hostiles,
                strategic_adjacent=strategic_adjacent,
                physical_hostiles=physical_hostiles,
                physical_adjacent=physical_adjacent,
                mining_hostiles=mining_hostiles,
            )
            if combat is not PASS:
                return combat

        # The safe-now layer: the survival gate and the floor work done while it is safe
        # (ladder_safe_now).
        safe_now = ladder_safe_now.key(
            self,
            snapshot,
            strategic_hostiles=strategic_hostiles,
            physical_hostiles=physical_hostiles,
        )
        if safe_now is not PASS:
            return safe_now

        # The objectives layer: the floor's and the town's work, interleaved as before
        # (ladder_objectives).
        objectives = ladder_objectives.key(
            self,
            snapshot,
            strategic_hostiles=strategic_hostiles,
            physical_hostiles=physical_hostiles,
            physical_adjacent=physical_adjacent,
        )
        if objectives is not PASS:
            return objectives

        here = snapshot.grid_at(player.position)
        # The rest layer: recover between fights (ladder_rest).
        rest = ladder_rest.key(self, snapshot, strategic_hostiles=strategic_hostiles)
        if rest is not PASS:
            return rest

        # The descent layer: descend while healthy, else walk to the way down (ladder_descent).
        descent = ladder_descent.key(
            self, snapshot, strategic_hostiles=strategic_hostiles, here=here)
        if descent is not PASS:
            return descent

        # The idle layer, last: it always answers (ladder_idle).
        return ladder_idle.key(
            self,
            snapshot,
            strategic_hostiles=strategic_hostiles,
            physical_hostiles=physical_hostiles,
            here=here,
        )

    def _town_idle_key(self, snapshot: Snapshot) -> str:
        if snapshot.in_town:
            # No town owner answered: the visit takes its declared end
            # instead of a least-visited wander (owner 2026-11-02).
            return town_end_key(self, snapshot)
        # A continuing unseen attack's area that holds every way on is waited out, not paced
        # nor dug out of: it lifts with its quiet window (unseen_area_seal, n1-c life-227).
        area_wait = unseen_area_seal.key(self, snapshot)
        if area_wait is not None:
            return area_wait
        melt = sealed_pocket.key(self, snapshot)
        if melt is not None:
            return melt
        last_way = trap_warning.last_way_key(self, snapshot)
        if last_way is not None:
            return last_way
        # Retreat vetoes that wall this side off from known ground leave the
        # wander nothing but the sealed pocket: the enclosure ladder answers
        # first (owner 2026-11-04 maze-veto rule, 2026-11-06 openers).
        if (
            snapshot.floor_key[2] == 0
            and not snapshot.player.recalling
            and not snapshot.player.blind
            and not snapshot.player.confused
        ):
            sealed = retreat_enclosure.sealed_in_key(self, snapshot)
            if sealed is not None:
                self._stuck_escape_streak = 0
                return sealed
        # This fallback is reached only after exploration, secret-wall search,
        # known-stair routing, and local movement have all failed.  On a dungeon
        # floor the wait below cannot build the stuck counter, so a stale
        # engagement avoidance ring can otherwise trap the bot at this exact
        # point forever.  Use the same guarded Recall escape as the ordinary
        # stuck-floor path when no safe step remains.  An unconquered forgetting
        # maze keeps its guardian objective against a stuck count, but its one-wide
        # corridors are what a retreat's veto seals: with the only steps vetoed,
        # the wait lasted until the loop guard (retreat_enclosure).
        forgetting_maze = self._is_forgetting_maze(snapshot)
        completed_forgetting_maze = self._is_completed_forgetting_maze(snapshot)
        leave_answers = (
            not snapshot.in_town
            and snapshot.floor_key[2] == 0
            and (
                not forgetting_maze
                or completed_forgetting_maze
                or retreat_enclosure.encloses(self, snapshot)
            )
            and not snapshot.player.recalling
            and not snapshot.player.blind
            and not snapshot.player.confused
        )
        # Where that leave answers a wander with no step, the wander keeps off the walks' one
        # veto (``_walk_veto``: a sleeper's area among it), as every other walker does.
        # n1-b life-401 (Angband 49F, 2026-11-15 17:17): teleported to the dead end (20,1)-(20,3)
        # of a corridor whose one way on ran past a sleeping バイクロプス on (20,11), the wander
        # stepped '6' from (20,2) into its area (20,3), threat:avoid-engagement stepped '4' back
        # (its veto would seal the pocket, engagement_avoid_seal, so none was made), the wander
        # went '4' to (20,1) and '6' again, 18 times: each retreat reset the stuck count, and
        # the four-move round over three cells was no two-cell alternation the ping-pong guard
        # reads, so the loop detector stopped the bot twice.
        step = self._least_visited_neighbor(snapshot, walk_veto=leave_answers)
        if step is not None:
            self.last_reason = "stuck:wander"
            return self._step_toward(snapshot, step)

        if leave_answers:
            teleport = retreat_enclosure.enclosed_key(self, snapshot)
            if teleport is not None:
                self._stuck_escape_streak = 0
                return teleport
            # 50F+ off the 即死 board the stuck escape's one answer (owner 2026-11-15
            # 「岩石溶解で掘る・だめなら帰還」, deep_teleport.stuck_key): the walk to a known
            # stair, Stone to Mud, Recall last.  On its goal it answers None and the Recall
            # below is read, as before.
            if deep_teleport.movement_refused(self, snapshot):
                deep = deep_teleport.stuck_key(self, snapshot)
                if deep is not None:
                    return deep
            # The Zul trip's ambush leaves by the map edge (zul_trip.holds_surface_recall).
            recall = None if zul_trip.holds_surface_recall(self, snapshot) else self._find_recall_scroll(snapshot)
            if recall is not None and self._can_read_scrolls(snapshot):
                self._stuck_escape_streak = 0
                return_start.start(self)
                self.last_reason = "stuck:recall-escape"
                return self._read_dungeon_recall_scroll_key(snapshot, recall)

        self.last_reason = "wait"
        return WAIT_KEY

    # -------------------------------------------------------------- observers


    def _up_stairs_exit_to_wilderness(self, grid: GridState | None = None) -> bool:
        """Whether '<' here leaves the dungeon for the wilderness (wilderness_exit)."""
        return wilderness_exit.up_stairs_exit_to_wilderness(
            self._floor_key, self._dungeon_knowledge, self._wilderness_map, grid
        )

    def _walk_out_ends_in_wilderness(self) -> bool:
        """Whether walking up from here can never reach town (wilderness_exit)."""
        return wilderness_exit.entrance_is_wilderness(
            self._floor_key, self._dungeon_knowledge, self._wilderness_map
        )

    def _is_upstairs_target(self, snapshot: Snapshot, grid: GridState, *,
                            back_to_fled_floor: bool = False) -> bool:
        """The up stair at ``grid`` is one to take off this floor: the one answer to "which up
        stair may be taken" (MAINTAINABILITY.md 3).

        Not the stair back to a floor an escape by stairs left (fled_floor_stairs ``leads_back``,
        owner 2026-10-31 「逃げた階に戻らないための決定」): the connected stairs load that saved
        floor with its monsters where they were, and the escape that left it (the quiet way back
        included) would carry the bot between the two floors (n1-a life-535 2026-11-24, n1-c
        life-242 2026-12-18: 39 round trips between 71F and 70F).  ``back_to_fled_floor`` is the
        named permission of a caller with nothing else left (the emergency ladder's last answer
        before the wait, policy_combat ``_emergency_item``).

        Never while Word of Recall counts down on a dungeon floor (recall_stairs ``refuses``: the
        game's dungeon-0 floor bug, n1-e life-019 2026-12-18), unless the stair is the only escape
        from death this turn."""
        return grid.has_up_stairs and not self._up_stairs_exit_to_wilderness(grid) and (
            (
                grid.in_view
                and self._stair_rejection_strikes[(UP_STAIRS_KEY, grid.position)] < 2
            )
            or
            (UP_STAIRS_KEY, grid.position) in self._unverified_stairs
            or not self._nav_ledger.is_expired("ascend", grid.position)
        ) and (back_to_fled_floor
               or not fled_floor_stairs.leads_back(self, snapshot, grid.position)
               ) and not recall_stairs.refuses(self, snapshot)

    def _upstairs_goal(self, snapshot: Snapshot, *, back_to_fled_floor: bool = False):
        """``_is_upstairs_target`` on this board as a walk's goal predicate.  The lambda is made
        here only, so every walk to an up stair shares one goal kind across boards (goal_route
        ``goal_kind`` names a predicate by its code, not by the object)."""
        return lambda grid: self._is_upstairs_target(
            snapshot, grid, back_to_fled_floor=back_to_fled_floor)

    def _remembered_stair_goals(self, snapshot: Snapshot, allow_descent: bool) -> set[Position]:
        """The remembered stairs a stuck walk may take: upstairs on the terms of
        ``_is_upstairs_target`` for a stair out of view, and, when descent is allowed,
        the downstairs the descent owner may still route to (``_usable_downstairs``).
        None while Recall counts down on a dungeon floor (recall_stairs ``refuses``)."""
        goals = set()
        if recall_stairs.refuses(self, snapshot):
            return goals
        if not self._up_stairs_exit_to_wilderness():
            goals.update(
                position for position in self._remembered_upstairs
                if (UP_STAIRS_KEY, position) in self._unverified_stairs
                or not self._nav_ledger.is_expired("ascend", position))
        if allow_descent:
            goals.update(self._usable_downstairs(snapshot))
        return goals

    def _is_downstairs_expired(self, position: Position) -> bool:
        """Let a launch-snapshot stair receive its conclusive command test."""
        return (
            (DOWN_STAIRS_KEY, position) not in self._unverified_stairs
            and self._nav_ledger.is_expired("descend", position)
        )

    def _observe_stair_command(
        self, snapshot: Snapshot, *, observation: Snapshot | None = None
    ) -> None:
        """Strike a remembered stair only on conclusive command rejection."""
        pending = self._pending_stair_command
        if pending is None:
            return
        direction, floor_key, position, turn, pending_observation = pending
        current_observation = snapshot if observation is None else observation
        if (
            current_observation is pending_observation
            or (
                pending_observation.messages
                and not current_observation.messages
                and current_observation.turn == pending_observation.turn
                and self._owner_progress_core(current_observation)
                == self._owner_progress_core(pending_observation)
            )
        ):
            return
        self._pending_stair_command = None
        self._stair_observation_waits = 0
        if (
            snapshot.floor_key != floor_key
            or snapshot.player.position != position
            or snapshot.turn != turn
        ):
            return
        strike_key = (direction, position)
        self._stair_rejection_strikes[strike_key] += 1
        if self._stair_rejection_strikes[strike_key] < 2:
            return
        kind = "descend" if direction == DOWN_STAIRS_KEY else "ascend"
        remembered = (
            self._remembered_downstairs
            if direction == DOWN_STAIRS_KEY
            else self._remembered_upstairs
        )
        remembered.discard(position)
        self._unverified_stairs.discard((direction, position))
        self._nav_ledger.expire(kind, position)


    # ---------------------------------------------------------------- combat
    @staticmethod
    def _is_weak_breeder(
        snapshot: Snapshot, monster: MonsterState
    ) -> bool:
        return (
            monster.can_multiply
            and max(monster.max_melee_damage, monster.max_ranged_damage)
            < snapshot.player.max_hp * WEAK_BREEDER_MAX_DAMAGE_RATIO
        )


    def _physical_hostiles(self, snapshot: Snapshot) -> list[MonsterState]:
        return [
            monster for monster in snapshot.visible_monsters
            if monster.hostile
        ]



    def _strategic_adjacent_hostiles(self, snapshot: Snapshot) -> list[MonsterState]:
        origin = snapshot.player.position
        return [
            monster
            for monster in self._strategic_hostiles(snapshot)
            if origin.distance_to(monster.position) <= 1
        ]

    def _physical_adjacent_hostiles(self, snapshot: Snapshot) -> list[MonsterState]:
        origin = snapshot.player.position
        return [
            monster
            for monster in self._physical_hostiles(snapshot)
            if origin.distance_to(monster.position) <= 1
        ]

    def _equipped_launcher(self, snapshot: Snapshot) -> InventoryItem | None:
        return next(
            (it for it in snapshot.equipment if it.is_launcher and it.ammo_tval is not None),
            None,
        )

    def _matching_ammo(self, snapshot: Snapshot) -> InventoryItem | None:
        launcher = self._equipped_launcher(snapshot)
        if launcher is None:
            return None
        if not snapshot.in_town and angband_finale.no_ammunition(self, snapshot):
            # Owner 2026-11-23 「魔道具術師は決戦で矢は撃たない。」: no round is fired.
            return None
        # Owner 2026-11-18 「射撃威力が100ダメージ/ターンを下回る場合は矢も持たない」: out of town
        # the 50F+ Magic-Eater fires no round under the floor (me_deep_launcher ``weak_round``;
        # n1-c life-222 2026-11-26 shot 67/turn arrows at 95F).
        weak = (lambda it: False) if snapshot.in_town else (
            lambda it: me_deep_launcher.weak_round(self, snapshot, it))
        return next(
            (it for it in snapshot.inventory if it.tval == launcher.ammo_tval and not weak(it)),
            None,
        )

    def _estimated_ranged_damage_per_shot(self, snapshot: Snapshot) -> float:
        launcher = self._equipped_launcher(snapshot)
        ammo = self._matching_ammo(snapshot)
        if (
            launcher is None
            or ammo is None
            or launcher.sval not in LAUNCHER_PROPERTIES
            or ammo.damage_dice_num <= 0
            or ammo.damage_dice_sides <= 0
        ):
            return 0.0
        _ammo_tval, _energy, multiplier = LAUNCHER_PROPERTIES[launcher.sval]
        ammo_average = ammo.damage_dice_num * (ammo.damage_dice_sides + 1) / 2
        return max(
            0.0,
            (ammo_average + ammo.to_d + launcher.to_d) * multiplier,
        )

    def _summoner_shots_to_kill(
        self, snapshot: Snapshot, monster: MonsterState
    ) -> int | None:
        damage = self._estimated_ranged_damage_per_shot(snapshot)
        if damage <= 0:
            return None
        return max(1, ceil(monster.hp / damage))

    def _summoner_ranged_attack_available(
        self, snapshot: Snapshot, monster: MonsterState
    ) -> bool:
        player = snapshot.player
        distance = player.position.distance_to(monster.position)
        return (
            self._matching_ammo(snapshot) is not None
            and not player.blind
            and not player.confused
            and 2 <= distance <= RANGED_MAX_DISTANCE
            and not self._sleeper_beyond_ranged_reach(monster, distance)
        )

    @claims(ClaimOwner.COMBAT)
    def _summoner_ranged_kill_key(
        self, snapshot: Snapshot, hostiles: list[MonsterState]
    ) -> str | None:
        """Finish a summoner in at most three shots before summoning-space flee."""
        # Owner 2026-11-26 「期待値の高い方（殴る）」: a plan's summoner the walk and the blows
        # out-damage is walked to by the plan, not shot (quest_summoner_light ``walks_to``).
        summoners = [
            monster for monster in hostiles
            if monster.can_summon and not monster.asleep
            and not self._summoner_never_approaches(snapshot, monster)
            and not quest_summoner_light.walks_to(self, snapshot, monster)
        ]
        candidates = [
            (shots, monster)
            for monster in summoners
            if (shots := self._summoner_shots_to_kill(snapshot, monster)) is not None
            and shots <= SUMMONER_RANGED_KILL_SHOTS
            and self._summoner_ranged_attack_available(snapshot, monster)
        ]
        if not candidates:
            return None
        # Not while the hostiles can kill within the three shots.
        if self._predicted_damage(snapshot, hostiles, turns=3) >= snapshot.player.hp:
            return None
        # Owner 2026-11-09 C 「T1では撃たず離れる」 (n1-b life-350, 迷宮15階: three shots at a
        # ミ=ゴウ in a T1 engagement, then the Umber hulk's gaze): outside quests, a T1 engagement
        # (threat_tiers.cannot_win, the owner's 11-08 「勝てないと分かれば離脱」) is left by the
        # tiers' leave below instead.  T2 and T3 shoot as before.
        if snapshot.floor_key[2] == 0 and threat_tiers.leave_decided_here(self, snapshot):
            engaged = threat_tiers.engagement(self, snapshot)
            if engaged and threat_tiers.cannot_win(
                    threat_tiers.tiered(self, snapshot, engaged), snapshot.player.hp):
                return None
        # The quickest kill with a clear shot: a body on another's bolt path
        # takes the arrow instead (_ranged_attack_key refuses that shot).
        for _shots, target in sorted(
            candidates, key=lambda pair: (pair[0], pair[1].distance)
        ):
            ranged = self._ranged_attack_key(snapshot, [target], [])
            if ranged is not None:
                # Only a projectile's reason is renamed: the executor runs an absorbed power,
                # the absorbed Magic Missile and a carried wand by their own reasons (the
                # Magic-Eater's answer the rung may choose over the shot, owner 2026-11-12).
                # n1-c life-196 2026-11-12 04:05: 'mCz@1,39' renamed here went out as raw keys
                # and the power prompt stayed open (stuck-prompt:summoner:ranged-kill).
                if (self.last_reason or "").startswith(PROJECTILE_REASON_PREFIXES):
                    self.last_reason = "summoner:ranged-kill"
                return ranged
        return None

    def _count_throwing_torches(self, snapshot: Snapshot) -> int:
        # ``is_equipment`` describes a wearable kind, not its current location.
        # Inventory/equipment are already separate emitter arrays; live pack
        # torch stacks therefore legitimately carry is_equipment=True.
        return sum(
            it.count
            for it in snapshot.inventory
            if it.is_torch and it.fuel > 0
        )




    def _count_matching_ammo(self, snapshot: Snapshot) -> int:
        return self._ammo_plan(snapshot, AMMO_CARRY_TARGET).carried_count

    def _ammo_plan(self, snapshot: Snapshot, target: int, launcher=None):
        """The shared carry plan (ammo_carry ``ammo_carry_plan``) of ``launcher`` (default the
        worn one) without the rounds the 50F+ Magic-Eater does not carry (me_deep_launcher
        ``weak_round``).  Every policy reader of the plan comes here
        (scripts/ammo_plan_lint.py)."""
        if launcher is None:
            launcher = self._equipped_launcher(snapshot)
        return ammo_carry_plan(snapshot, launcher, target,
                               me_deep_launcher.plan_admits(self, snapshot))






    @staticmethod
    def _is_quest_wall_breach_item(item: InventoryItem | StoreItem) -> bool:
        return (
            item.tval == TVAL_WAND
            and item.sval == SV_WAND_STONE_TO_MUD
            and item.charges > 0
        ) or (item.is_digging_tool and item.pval >= Q2_BREACH_MIN_DIGGING)






    def _abandon_unobtainable_quest_carries(
        self, snapshot: Snapshot, strategy: StrategyProfile
    ) -> None:
        if not snapshot.in_town:
            return
        for name, status in self._quest_carry_status(
            snapshot, strategy.required_force
        ).items():
            if bool(status["ready"]) or name in self._abandoned_quest_carry_requirements:
                continue
            if name == "utility_tools.wall_breach":
                from hengbot import q2_tower_recharge
                if (strategy.quest_id == q2_tower_recharge.Q2_QUEST_ID
                        and q2_tower_recharge.applies(self, snapshot)
                        and q2_tower_recharge.recharge_meets_breach(self, snapshot)):
                    # Owner 2026-10-31 「モリバントの塔で充填」: the Tower
                    # supplies a short wand's charges.
                    continue
            supply = self._quest_carry_obtainability(
                snapshot, strategy, name, status
            )
            if supply.stores and not supply.obtainable:
                self._abandoned_quest_carry_requirements[name] = (
                    "all-suppliers-visited-without-affordable-stock"
                )





    @staticmethod
    def _target_cursor_sort_key(
        origin: Position, monster: MonsterState
    ) -> tuple[int, int, int]:
        """target-sorter.cpp double-distance with its stable y/x scan tie."""
        dy = abs(monster.position.y - origin.y)
        dx = abs(monster.position.x - origin.x)
        return 2 * max(dy, dx) + min(dy, dx), monster.position.y, monster.position.x

    @staticmethod
    def _cursor_delta_keys(origin: Position, target: Position) -> str:
        """Move the free targeting cursor exactly to an arbitrary grid."""
        dy = target.y - origin.y
        dx = target.x - origin.x
        keys: list[str] = []
        while dy or dx:
            step_y = (dy > 0) - (dy < 0)
            step_x = (dx > 0) - (dx < 0)
            keys.append(DIRECTION_KEYS[(step_y, step_x)])
            dy -= step_y
            dx -= step_x
        return "".join(keys)

    @staticmethod
    def _is_processable_chest(item: InventoryItem) -> bool:
        """A chest still worth the drop/search/disarm/open pipeline.

        An opened or smashed chest announces itself in the display name
        (player-visible), in either language; those are junk, not work."""
        if not item.is_chest:
            return False
        name = item.name
        return not any(
            marker in name for marker in ("(empty)", "(空)", "壊れた", "(disarmed)")
        )


    def _should_flee(
        self,
        snapshot: Snapshot,
        hostiles: list[MonsterState],
        adjacent: list[MonsterState],
        *,
        melee_slots: tuple[int, int] | None = None,
    ) -> bool:
        """Whether to leave this engagement.

        Threat tiers plan step 6 (docs/threat-tiers-design.md 3.2, 3.4, answer 6): on the
        shared ladder's dungeon floors the tiers decide first: T1 (「物資を全て使っても倒しきれ
        ない」) and a T2 with no selected target (answer 4) are left; a T2 with a selected
        target is not left.  Where the tiers do not decide (T3, a tier past the cost cap, quest
        plan floors, town) today's HP-below-40% winnability test stays.  The fear and swarm
        clauses stay as inputs.  ``melee_slots``: the tiers judged with the melee slots of
        another cell (the choke's origin)."""
        player = snapshot.player
        if not hostiles:
            return False
        if player.afraid and adjacent and not heroism_potion.cures_fear(self, snapshot):
            # Fear forbids melee, so back away instead of failing to attack -- unless a
            # Potion of Heroism ends it (owner 2026-11-11 「恐怖になって殴れなくなった時に飲む」):
            # the melee rung's refused blow drinks it (combat_answer.adjacent_attack).
            return True
        if self._committed_unique_fight_viable(snapshot, hostiles):
            # Once rare consumables have been committed, do not spend them and
            # then flee solely because the race is over-level or HP crossed the
            # generic threshold. The live 95% projection is rechecked every turn;
            # if it ceases to be viable, normal retreat immediately resumes.
            return False
        tiers_leave = threat_tiers.leave_due(self, snapshot, hostiles, melee_slots)
        if tiers_leave:
            return True
        if tiers_leave is None and player.hp_ratio < FLEE_HP_RATIO:
            return not self._engagement_is_winnable(snapshot, hostiles)
        # Surrounded: flee only if the swarm could take a big share of HP soon.
        # A raw adjacent count fled full-HP characters from weak (often sleeping)
        # packs — e.g. a clvl20 warrior stair-scumming away from three lvl-9 Skaven.
        # _predicted_damage assumes every hostile attacks (sleepers included), which
        # matches a low-stealth character that wakes them on arrival.
        if (
            len(adjacent) >= SWARM_COUNT
            and self._predicted_damage(
                snapshot, hostiles, turns=SWARM_LOOKAHEAD, expected=True
            )
            >= player.hp * SWARM_FLEE_DAMAGE_RATIO
        ):
            return True
        return False


    # -------------------------------------------------------------- consumables

    @staticmethod
    def _healing_potion_effective_hp(
        snapshot: Snapshot, item: InventoryItem
    ) -> int:
        missing_hp = max(0, snapshot.player.max_hp - snapshot.player.hp)
        raw = HEAL_POTION_EXPECTED_HP.get(item.sval, snapshot.player.max_hp)
        return min(raw, missing_hp)

    def _quest_floor_heal_svals(self, snapshot: Snapshot) -> frozenset[int]:
        """The heal potion the current quest floor's strategy carries.

        QUEST_14 carries Cure Critical Wounds as its heal potions (owner
        2026-10-31 「致命傷の治癒でよい」); its heal_threshold_ratio spends them.
        """
        profile = self.approved_quest_strategy(snapshot.floor_key[2])
        if profile is None:
            return frozenset()
        return frozenset({heal_potion_sval(profile.required_force)})

    def _find_heal_potion(
        self, snapshot: Snapshot, *, expected_damage: int = 0
    ) -> InventoryItem | None:
        svals = HEAL_POTION_SVALS | self._quest_floor_heal_svals(snapshot)
        candidates = [
            item
            for item in snapshot.inventory
            if item.slot
            and item.is_potion
            and item.aware
            and item.sval in svals
            and self._healing_potion_effective_hp(snapshot, item)
            >= expected_damage
        ]
        return min(
            candidates,
            key=lambda item: (self._healing_potion_effective_hp(snapshot, item), item.slot),
            default=None,
        )

    def _find_exact_potion(
        self, snapshot: Snapshot, sval: int
    ) -> InventoryItem | None:
        return self._first_item(
            snapshot,
            lambda item: item.is_potion and item.aware and item.sval == sval,
        )

    def _exact_potion_count(self, snapshot: Snapshot, sval: int) -> int:
        return sum(
            item.count
            for item in snapshot.inventory
            if item.is_potion and item.aware and item.sval == sval
        )

    def _strategy_heal_potion_count(self, snapshot: Snapshot, force: dict) -> int:
        """Carried potions counted as ``force``'s ``heal_potions`` (quest_strategies
        ``heal_potion_svals``: a healing budget's are the in-quest leave's own count)."""
        if quest_entry_supply.BUDGET in force:
            return quest_entry_supply.budget_count(self, snapshot)
        return self._exact_potion_count(snapshot, heal_potion_sval(force))


    def _is_spare_lantern(self, snapshot: Snapshot, item: InventoryItem) -> bool:
        # A brass lantern in the pack while a light is already worn is a redundant
        # spare — sell it (General Store) or shed it. The equipped light lives in
        # the equipment list, not the pack, so it is never a candidate here. Keep
        # anything sensed special (a possible ego lantern) rather than dump it.
        equipped = next(
            (candidate for candidate in snapshot.equipment if candidate.is_light),
            None,
        )
        equipped_replaces_lantern = (
            equipped is not None
            and equipped.sval >= SV_LITE_LANTERN
            and self._expedition_light_ready(snapshot)
        )
        return (
            item.is_lantern
            and equipped_replaces_lantern
            and not item.is_ego
            and item.pseudo_feeling not in equipment_rules.HIGH_GRADE_PSEUDO_FEELINGS
        )



    @claims(ClaimOwner.IDENTIFICATION)
    def _verified_destroy_key(self, snapshot: Snapshot, finder, reason: str) -> str | None:
        return self._town_producer_entry(
            "verified-disposal", lambda: self._verified_destroy_dispatch_key(snapshot, finder, reason),
            family="identification")

    @claims(ClaimOwner.IDENTIFICATION)
    def _verified_destroy_dispatch_key(self, snapshot: Snapshot, finder, reason: str) -> str | None:
        """Destroy a selected item while detecting refused or stalled attempts."""
        if snapshot.in_town:
            town_errand_hold(self, "identification")
        transaction = self._equipment_transaction_session
        if (
            self._equipment_mutation.state == EquipmentMutationState.POSTED
            or (
                transaction is not None
                and transaction.pending_action is not None
            )
        ):
            self.last_reason = "inventory:destroy-deferred-equipment-mutation"
            self._offer_execution_no_step(
                producer="identification", work_id="verified-destroy",
                cause="equipment-mutation-pending",
            )
            return None

        candidate_snapshot = snapshot
        disposable = finder(candidate_snapshot)
        refused_superior = False
        while disposable is not None:
            owner = "equipment-txn" if reason.startswith("equipment:") else "identification"
            if not item_available(self, snapshot, disposable, owner, "destroy"):
                candidate_snapshot = replace(candidate_snapshot, inventory=[
                    item for item in candidate_snapshot.inventory if item is not disposable])
                skipped = disposable
                disposable = finder(candidate_snapshot)
                if disposable is skipped:
                    disposable = None
                continue
            if not self._entire_stack_is_surplus(candidate_snapshot, disposable):
                self._offer_execution_no_step(
                    producer="identification", work_id="verified-destroy",
                    cause="stack-not-surplus",
                )
                return None
            if self._destroy_would_discard_superior_item(snapshot, disposable):
                self.last_reason = "inventory:destroy-refused-superior-item"
                refused_superior = True
                candidate_snapshot = replace(
                    candidate_snapshot,
                    inventory=[
                        item
                        for item in candidate_snapshot.inventory
                        if item is not disposable
                    ],
                )
                refused = disposable
                disposable = finder(candidate_snapshot)
                # A finder bound to one selected stack returns it again after
                # its removal; every later pass repeats this refusal unchanged.
                if disposable is refused:
                    disposable = None
                continue
            watch = (
                self._item_signature(disposable),
                disposable.count,
                len(snapshot.inventory),
            )
            if watch == self._destroy_watch:
                self._destroy_fail_streak += 1
                if self._destroy_fail_streak >= DESTROY_FAIL_LIMIT:
                    self._undestroyable_sigs.add(self._item_signature(disposable))
                    self._destroy_watch = None
                    self._destroy_fail_streak = 0
                    disposable = finder(candidate_snapshot)
                    continue
            else:
                self._destroy_watch = watch
                self._destroy_fail_streak = 0
            self.last_reason = (
                "inventory:destroy-after-superior-item-refusal"
                if refused_superior
                else reason
            )
            key = self._destroy_item_key(disposable, snapshot, owner, policy=self)
            self._offer_execution(
                key, producer="identification",
                work_id=f"verified-destroy:{self._item_signature(disposable)}",
                next_step="inventory.destroy.send",
                arguments=(self._item_signature(disposable), disposable.count),
                expected_effect="surplus-stack-removed",
            )
            return key
        self._destroy_watch = None
        self._destroy_fail_streak = 0
        self._offer_execution_no_step(
            producer="identification", work_id="verified-destroy",
            cause="no-disposable-target",
        )
        return None

    def _destroy_would_discard_superior_item(
        self, snapshot: Snapshot, item: InventoryItem
    ) -> bool:
        """Fail closed when destruction would discard the best comparable gear."""
        if self._item_is_procurement_protected(snapshot, item):
            return True
        if self._junk_class(snapshot, item) is not None:
            # Junk is never a loadout candidate (cursed gear is not evaluated).
            return False
        counterparts = [
            candidate
            for candidate in (*snapshot.equipment, *snapshot.inventory)
            if candidate is not item
        ]
        if item.is_digging_tool:
            peers = [candidate for candidate in counterparts if candidate.is_digging_tool]
            return bool(peers) and self._digging_tool_sale_quality(item) > max(
                self._digging_tool_sale_quality(candidate) for candidate in peers
            )
        if item.tval == TVAL_BOW:
            peers = [candidate for candidate in counterparts if candidate.tval == TVAL_BOW]
            return bool(peers) and self._quest_launcher_quality(item) > max(
                self._quest_launcher_quality(candidate) for candidate in peers
            )
        if item.is_melee_weapon:
            peers = [candidate for candidate in counterparts if candidate.is_melee_weapon]
            calibration = self._validated_character_calibration(snapshot)
            quality = weapon_expected_dps(snapshot, item, 100, calibration)
            peer_qualities = [
                weapon_expected_dps(snapshot, candidate, 100, calibration)
                for candidate in peers
            ]
            known_peer_qualities = [value for value in peer_qualities if value is not None]
            if quality is None:
                return not self._is_disposable_item(
                    item, food_type=snapshot.player.food_type
                )
            return bool(known_peer_qualities) and quality > max(known_peer_qualities)
        if item.is_equipment and (
            slot_for(item) is not None
            or self._equipment_slot_group(item) is not None
            or item.tval == TVAL_RING
        ):
            if self._is_disposable_item(
                item,
                food_type=snapshot.player.food_type,
                overflow_pressure=(
                    snapshot.in_town and self._town_pack_space_shortage(snapshot)
                ),
            ) or self._is_spare_lantern(snapshot, item) or (
                item.is_torch
                and item.known
                and item.fuel > 0
                and self._retention_reservation(snapshot, item) == 0
            ):
                return False
            item_group = self._equipment_slot_group(item)
            item_slot = slot_for(item)
            peers = [
                candidate
                for candidate in counterparts
                if candidate.is_equipment
                and candidate.known
                and not candidate.is_cursed
                and not candidate.is_broken
                and (
                    not item_requires_full_identification(candidate)
                    or candidate.fully_known
                )
                and (
                    (item.tval == TVAL_RING and candidate.tval == TVAL_RING)
                    or (
                        item.tval != TVAL_RING
                        and item_slot is not None
                        and slot_for(candidate) == item_slot
                    )
                    or (
                        item.tval != TVAL_RING
                        and item_slot is None
                        and item_group is not None
                        and self._equipment_slot_group(candidate) == item_group
                    )
                )
            ]
            return not any(
                self._equipment_dominates(candidate, item)
                for candidate in peers
            )
        return self._item_is_procurement_protected(snapshot, item)

    def _item_is_procurement_protected(
        self, snapshot: Snapshot, item: InventoryItem
    ) -> bool:
        """Refuse disposal of anything the bot buys or reserves, any kind."""
        if self._retention_reservation_detail(snapshot, item)[0] > 0:
            return True
        if self._disposal_protected_by_identification(item):
            return True
        return self._item_matches_purchase_rung(snapshot, item)

    def _floor_item_identifiable_at(
        self, snapshot: Snapshot, position: Position, item: InventoryItem
    ) -> bool:
        """Whether _floor_item_identify_key can act on ``item`` standing on ``position``.

        The floor choice '-' names the object only on a single-object grid, and
        the identification source is the carried one.  D31 (n1-b life-249/273):
        the full-pack triage walked between two piles whose unknown items it
        could identify on neither, until the loop detector stopped the run.
        """
        if item.aware and item.sval >= 0:
            return False
        grid = snapshot.grids.get(position)
        if grid is None or grid.object_count != 1:
            return False
        return self._carried_identification_source(snapshot, full=False) is not None

    @claims(ClaimOwner.FLOOR_LOOT)
    def _floor_item_identify_key(
        self, snapshot: Snapshot, item: InventoryItem
    ) -> str | None:
        if not self._floor_item_identifiable_at(
            snapshot, snapshot.player.position, item
        ):
            return None
        command, src = self._carried_identification_source(snapshot, full=False)
        self._look_floor_items.clear()
        self._look_floor_object_counts.clear()
        self.last_reason = "loot:identify-floor-item"
        # Hengband's item chooser uses '-' to select the floor object.
        # This completes selection without another prompt only while the game
        # option `carry_query_flag` remains off (its current default).
        if command == READ_KEY:
            return self._read_key(snapshot, src, "-")
        return reserved_item_command(self, snapshot, command, src, suffix="-")



    def _find_cure_critical_potion(self, snapshot: Snapshot) -> InventoryItem | None:
        return self._first_item(
            snapshot,
            lambda it: it.is_potion and it.aware and it.sval == SV_POTION_CURE_CRITICAL,
        )

    def _find_status_cure_potion(self, snapshot: Snapshot) -> InventoryItem | None:
        """Return the cheapest carried potion that clears confusion/blindness/cuts.

        Hengband implements Healing by calling the same cure-critical routine with
        a larger HP amount.  It is therefore a valid emergency status cure even at
        full HP.  Keep Cure Critical first so Healing is only spent when the cheap
        cure is exhausted; status treatment is intentionally independent of the
        combat-healing expected-damage gate.
        """
        return self._find_cure_critical_potion(snapshot) or self._find_exact_potion(
            snapshot, SV_POTION_HEALING
        )

    def _find_teleport_scroll(self, snapshot: Snapshot) -> InventoryItem | None:
        if quest_no_teleport.forbids(self, snapshot) or self._relocation_refused(snapshot):
            return None
        # 50F+ with no means (deep_teleport.no_means): Teleportation is not offered; Teleport
        # Level, which the owner's rule does not cover, still is.
        svals = (TELEPORT_SCROLL_SVALS - {SV_SCROLL_TELEPORT}
                 if deep_teleport.no_means(self, snapshot) else TELEPORT_SCROLL_SVALS)
        # Nor where its downward half lands on a floor the bot may not enter
        # (deep_fall_guard.teleport_level_refused, the one answer; n1-e life-022 2026-12-21).
        if deep_fall_guard.teleport_level_refused(self, snapshot):
            svals = svals - {SV_SCROLL_TELEPORT_LEVEL}
        return self._first_item(
            snapshot, lambda it: it.is_scroll and it.aware and it.sval in svals
        )

    def _find_phase_scroll(self, snapshot: Snapshot) -> InventoryItem | None:
        if (quest_no_teleport.forbids(self, snapshot) or self._relocation_refused(snapshot)
                or deep_teleport.no_means(self, snapshot)):
            return None
        return self._first_item(
            snapshot,
            lambda it: (
                it.is_scroll and it.aware and it.sval == SV_SCROLL_PHASE_DOOR
            ),
        )

    def _has_light_equipped(self, snapshot: Snapshot) -> bool:
        return any(item.is_light for item in snapshot.equipment)

    def _find_light(
        self, snapshot: Snapshot, *, include_unknown: bool = True
    ) -> InventoryItem | None:
        light = max(
            (
                item for item in snapshot.inventory
                if self._is_usable_light(item)
                and torch_release.light_wearable(snapshot, item)
                and not self._equip_blocked_by_identification(item)
            ),
            key=self._light_rank,
            default=None,
        )
        if light is not None:
            return light
        # Dungeon-found lights are unidentified, so their fuel is hidden (reads
        # as 0). With nothing else to light the way, wielding one is strictly
        # better than walking in the dark — the exact failure mode that killed
        # the torch-carrying Half-Troll.
        if not include_unknown:
            return None
        if snapshot.in_town:
            return self._town_q34_lantern(snapshot)
        return max(
            (item for item in snapshot.inventory if item.is_light and not item.known
             and torch_release.light_wearable(snapshot, item)),
            key=self._light_rank,
            default=None,
        )

    @staticmethod
    def _light_rank(item: InventoryItem) -> int:
        if item.sval >= SV_LITE_FEANOR:
            return 2
        if item.is_lantern:
            return 1
        return 0

    @staticmethod
    def _is_usable_light(item: InventoryItem) -> bool:
        # Torches and lanterns consume fuel; higher svals are permanent lights.
        # Fuel is only visible on identified lights (birth gear and store buys
        # are known); unknown ones are handled by _find_light's fallback.
        return (
            item.is_light
            and (item.sval > SV_LITE_LANTERN or item.fuel > 0)
            and not lights_nothing(item)
        )

    def _light_to_wield(self, snapshot: Snapshot) -> InventoryItem | None:
        """Wield the best usable light: torch < lantern < permanent light."""
        equipped = self._worn_light(snapshot)
        if equipped is None:
            return self._find_light(
                snapshot,
                include_unknown=self._unknown_light_last_resort(snapshot),
            )
        candidate = self._find_light(snapshot, include_unknown=False)
        if candidate is None:
            if self._unknown_light_last_resort(snapshot):
                return self._find_light(snapshot)
            return None
        # A nearly exhausted known lantern can strand the character in town:
        # native travel consumes the last fuel before reaching the General
        # Store, while the ordinary rank comparison refuses to replace the
        # lantern with a lower-ranked but well-fuelled torch.  If no compatible
        # refill is already carried, temporarily prefer any usable spare light
        # so the shopping route can reach the oil supply.
        # An unidentified lantern hides its fuel; the player sees it out when
        # it no longer lights them (lamp_fuel, n1-c life-085: drained by a
        # light-eating jelly, the carried fueled lantern stayed unworn).
        low_without_refill = lamp_fuel.spent_without_refill(
            equipped, snapshot.inventory, worn=True) or (
            not equipped.known and equipped.is_lantern
            and lamp_fuel.unidentified_lantern_out(snapshot) is True
            and self._light_refill_item(snapshot) is None
        )
        # The fuel question is asked of both lights alike (lamp_fuel ``spent_without_refill``),
        # ahead of the visit target and the rank: a spent light displaces only a worn light that
        # is spent too and holds less fuel.  Asked of the worn light alone, the two boards of one
        # pair answered differently (n1-b life-441 2026-12-08: worn lantern, the target wore the
        # spent ego torch; worn torch, this rule wore the lantern back; 19 swaps).
        if lamp_fuel.spent_without_refill(candidate, snapshot.inventory, worn=False) and (
            not low_without_refill or candidate.fuel <= equipped.fuel
        ):
            return None
        if not low_without_refill:
            # The light is the visit target's (n1-a life-534, equipment_target
            # ``compared_target_piece``): when the target compared this candidate and the
            # worn light (n1-b life-416: an older target that never saw the worn, newly
            # identified lantern answers nothing about it), its piece is the answer -- worn,
            # nothing to change; carried, that piece.  The rank below serves only lights no
            # target compared, or a target piece that cannot light now (not carried, unusable).
            piece = equipment_target.compared_target_piece(self, "light", candidate, equipped)
            if piece is not None:
                identity = equipment_move_identity(piece)
                if equipment_move_identity(equipped) == identity:
                    return None
                chosen = self._first_item(
                    snapshot, lambda item: item.is_light
                    and equipment_move_identity(item) == identity
                    and self._is_usable_light(item)
                    and torch_release.light_wearable(snapshot, item)
                    and not self._equip_blocked_by_identification(item))
                if chosen is not None:
                    return chosen
        if not low_without_refill and equipped.is_torch and candidate.is_lantern:
            preparation = equipment_target.loadout_target(self)
            best = getattr(getattr(preparation, "result", None), "best", None)
            loadout = getattr(best, "loadout", None)
            if getattr(preparation, "ready", False) and isinstance(loadout, Loadout):
                selected = dict(loadout.slots).get("light")
                if (selected is not None
                        and equipment_identity(selected.item) == equipment_identity(equipped)):
                    # The optimizer compared this ego torch's combat value and
                    # light radius already. Carry the required lantern without
                    # alternating the selected light with the legacy ranker.
                    return None
        if not low_without_refill and self._light_rank(candidate) <= self._light_rank(equipped):
            return None
        return candidate

    def _empty_lantern_to_restore(self, snapshot: Snapshot) -> InventoryItem | None:
        """Equip a carried empty lantern in town so the next action can oil it."""
        if self._owns_usable_permanent_light(snapshot):
            return None
        if self._first_item(snapshot, lambda it: it.is_oil and it.fuel > 0) is None:
            return None
        equipped = self._worn_light(snapshot)
        # Do not replace a working light with an empty lantern just to refill
        # it. The refill path runs after the worn light is exhausted; this
        # keeps the optimizer and the refill owner from alternating slots.
        if equipped is not None and (
            self._is_usable_light(equipped)
            or not equipped.known
        ):
            return None
        if equipped is not None and (
            equipped.sval > SV_LITE_LANTERN
            or (equipped.is_lantern and equipped.fuel > LANTERN_REFILL_FUEL)
        ):
            return None
        # Prefer an already usable lantern through the ordinary rank path.  The
        # restoration step is only for the case that every carried lantern is
        # currently excluded from `_find_light` by low/zero fuel.
        if any(
            item.is_lantern and item.known and item.fuel > LANTERN_REFILL_FUEL
            for item in snapshot.inventory
        ):
            return None
        candidates = [
            item
            for item in snapshot.inventory
            if item.is_lantern
            and not self._equip_blocked_by_identification(item)
            and item.fuel <= LANTERN_REFILL_FUEL
            and not item.is_cursed
            and not item.is_broken
        ]
        return max(
            candidates,
            key=lambda item: (item.is_artifact, item.is_ego, item.fuel),
            default=None,
        )



    def _player_can_see_empty_cell(
        self,
        snapshot: Snapshot,
        position: Position,
        *,
        race_id: int | None = None,
    ) -> bool:
        """Certify an empty cell from the player's live light and clear LOS."""
        cell = snapshot.grid_at(position)
        if (
            cell is None
            or not cell.known
            or not cell.currently_observed
            or cell.has_monster
            or any(
                monster.position == position
                for monster in snapshot.visible_monsters
            )
            or snapshot.player.blind
        ):
            return False
        race = self._monrace_knowledge.get(race_id) if race_id is not None else None
        if race is not None and "INVISIBLE" in race.flags:
            return False
        if cell.in_view:
            return True
        if (
            snapshot.can_see_own_grid is not True
            or snapshot.light_radius is None
            or snapshot.player.position.distance_to(position) > snapshot.light_radius
        ):
            return False
        # Certifying the cell empty: an unknown grid on the way is no sight (line_of_fire
        # ``known_sight``, the action side).
        return line_of_fire.known_sight(snapshot, snapshot.player.position, position)

    def _is_dark(self, snapshot: Snapshot) -> bool:
        if snapshot.can_see_own_grid is not None:
            return (
                snapshot.dungeon_level >= 1
                and not snapshot.player.blind
                and not snapshot.can_see_own_grid
            )
        here = getattr(snapshot, "grids", {}).get(snapshot.player.position)
        return (
            snapshot.dungeon_level >= 1
            and not snapshot.player.blind
            and (
                # Real emitted own cells always carry grids_observed. Preserve
                # legacy synthetic snapshots that supplied grids without the
                # observation contract and treated their unlit default as inert.
                here is not None and snapshot.grids_observed and not here.lit
                # The emitter exports only perceivable cells. The game always
                # marks the player's own cell in view, so an observed grid set
                # that omits it means no_lite() and scroll reads are refused.
                or here is None and snapshot.grids_observed
            )
        )



    def _clear_dark_route(self) -> None:
        self._dark_route.clear()
        self._release_claim_goal(
            "dark-route-cleared", getattr(self, "_dark_route_goal", None), owners=("detectors",)
        )
        self._dark_route_goal = None
        self._dark_route_expected = None



    def _darkness_torch(self, snapshot: Snapshot) -> InventoryItem | None:
        worn = self._worn_light(snapshot)
        if worn is not None and (
            worn.sval > SV_LITE_LANTERN
            or (worn.is_lantern and worn.fuel > LANTERN_REFILL_FUEL)
            or (worn.is_torch and worn.fuel > TORCH_REFILL_FUEL)
        ):
            # A fresher torch in the pack does not improve usable illumination.
            # Only the existing low-fuel rule can replace the worn torch.
            return None
        return max(
            (
                item
                for item in snapshot.inventory
                if item.is_light
                and item.sval == SV_LITE_TORCH
                and torch_release.light_wearable(snapshot, item)
                and not self._equip_blocked_by_identification(item)
                and item.fuel > 0
            ),
            key=lambda item: item.fuel,
            default=None,
        )

    def _darkness_recovery_key(self, snapshot: Snapshot) -> str | None:
        if not self._is_dark(snapshot):
            # Protocol 3 reports whether the player can see their own square.
            # A stale/unlit grid flag cannot override that direct observation:
            # doing so swaps a healthy worn torch for a fresher pack torch.
            if snapshot.can_see_own_grid is not None:
                return None
            here = snapshot.grid_at(snapshot.player.position)
            legacy_unlit = (
                snapshot.dungeon_level >= 1
                and not snapshot.player.blind
                and here is not None
                and not here.lit
            )
            if not legacy_unlit:
                return None
        refill = self._light_refill_item(snapshot)
        if refill is not None:
            self.last_reason = "refill-light"
            return reserved_item_command(self, snapshot, "refill", refill)
        torch = self._darkness_torch(snapshot)
        if torch is not None:
            self.last_reason = "wield-light"
            return self._equipment_wield(
                snapshot, "light-loadout", torch, "light"
            )
        # The worn light is exhausted and no torch is left, but a carried
        # lantern can be oiled from the pack: wield it so the refill above
        # lights it on the next decision instead of walking blind (#85).
        lantern = self._empty_lantern_to_restore(snapshot)
        if lantern is not None:
            self.last_reason = "restore-lantern"
            return self._equipment_wield(
                snapshot, "light-loadout", lantern, "light"
            )
        # The last link of the same chain as _light_judgment's swap: a carried
        # unidentified light under the last-resort rule (n1-c life-055: the
        # torch out and the Brass Lantern {average} carried, #47).
        light = self._light_to_wield(snapshot)
        if light is not None:
            self.last_reason = "wield-light"
            return self._equipment_wield(snapshot, "light-loadout", light, "light")
        return None


    def _unknown_lantern_departure_refill_item(
        self, snapshot: Snapshot
    ) -> InventoryItem | None:
        if (
            not snapshot.in_town
            or self._unknown_lantern_departure_refilled
            or (self._oil_below_departure_target(snapshot)
                # The worn Q34 lantern seen out takes the oil the sale bought.
                and not lamp_fuel.q34_worn_lantern_out(self, snapshot))
            or lamp_fuel.refill_known_unneeded(self, snapshot)
        ):
            return None
        equipped = next((item for item in snapshot.equipment if item.is_light), None)
        if equipped is None or equipped.known or not equipped.is_lantern:
            return None
        return self._first_item(snapshot, lambda item: item.is_oil and item.fuel > 0)

    def _oil_departure_count(self, snapshot: Snapshot) -> int:
        """Oil remaining after the refill already implied by this snapshot."""
        count = self._count_oil(snapshot)
        equipped = next((it for it in snapshot.equipment if it.is_light), None)
        if (
            count > 0
            and equipped is not None
            and equipped.known
            and equipped.is_lantern
            and equipped.fuel <= LANTERN_REFILL_FUEL
        ):
            return count - 1
        return count

    # ------------------------------------------------------------------ shopping
    def _planned_depth(self) -> int:
        return self._equipment_optimization_last_depth or max(
            1, self._deepest_level + 1
        )

    @staticmethod
    def _effective_divable_depth(
        snapshot: Snapshot,
        loadout: Loadout,
        calibration: CharacterCalibration,
        *,
        has_destruction: bool,
        player_speed: int,
        staff_gate=None,
        haste_sustained: bool = False,
    ) -> int:
        return divable_depth(
            loadout,
            intrinsic_abilities=_effective_intrinsic_abilities(
                snapshot.player, calibration.intrinsic_abilities
            ),
            has_destruction=has_destruction,
            player_speed=player_speed,
            staff_gate=staff_gate,
            haste_sustained=haste_sustained,
        )


    @staticmethod
    def _recall_target(depth: int) -> int:
        if depth <= 4:
            return 3
        if depth <= 10:
            return 6
        if depth <= 15:
            return 6
        if depth <= 20:
            return 9
        return 10

    def _count_recall_scrolls(self, snapshot: Snapshot) -> int:
        return sum(it.count for it in snapshot.inventory if it.is_recall_scroll)

    @staticmethod
    def _recall_supply_units(items) -> int:
        """Recall units in ``items``: every scroll, and one for a Rod of Recall.

        The rod reads Word of Recall (cmd-zaprod.cpp SV_ROD_RECALL:
        recall_player, the scroll's call, with choose_dungeon on the surface)
        and recharges (pval 60), so it is the town departure's read
        (``_town_recall_device``), the one scroll the departure requirement
        adds on top of the standing target (``_compute_supply_ledger``).  A
        second rod reads nothing more at the departure, so the rods count once
        (n1-a life-508, 2026-11-11 00:40: ten scrolls of the eleven and a rod
        in Home, the bot mined for the stock-out).
        """
        items = list(items)
        return (sum(item.count for item in items if item.is_recall_scroll)
                + int(any(item.is_recall_rod and item.count > 0 for item in items)))

    def _count_recall_means(self, snapshot: Snapshot) -> int:
        """The supply ledger's recall count: the carried scrolls and rod, and with no rod the
        caster's held Word of Recall as the rod's one unit (the supervisor 2026-11-27: the
        departure's read; the scrolls of the standing target are still bought as the backup)."""
        units = self._recall_supply_units(snapshot.inventory)
        if not any(item.is_recall_rod and item.count > 0 for item in snapshot.inventory):
            units += self._recall_spell_unit(snapshot)
        return units

    @staticmethod
    def _carried_recall_rod(snapshot: Snapshot, *, charged: bool = False) -> InventoryItem | None:
        """A carried Rod of Recall (with ``charged``, one not recharging)."""
        return next((item for item in snapshot.inventory
                     if item.is_recall_rod and (not charged or not item.charging)), None)

    def _recall_issue_stock(self, snapshot: Snapshot) -> int:
        """What a recall read or zap spends: the scrolls and the charged rods.

        The issue watches compare it across the read: a read scroll leaves the
        stack, a zapped rod starts recharging.
        """
        return (self._count_recall_scrolls(snapshot)
                + sum(item.count for item in snapshot.inventory
                      if item.is_recall_rod and not item.charging))

    def _count_teleport_scrolls(self, snapshot: Snapshot) -> int:
        return sum(it.count for it in snapshot.inventory if it.is_teleport_scroll)

    def _count_cure_critical_potions(self, snapshot: Snapshot) -> int:
        return sum(
            it.count
            for it in snapshot.inventory
            if it.is_potion
            and it.aware
            and it.sval == SV_POTION_CURE_CRITICAL
        )

    @staticmethod
    def _supply_threshold(kind: str, phase: str, depth: int) -> int:
        applicable = [
            target
            for minimum_depth, target in SUPPLY_THRESHOLDS[kind][phase]
            if depth >= minimum_depth
        ]
        # Town is depth 0, below the first expedition band.  Callers that
        # evaluate combat or store policy before choosing a planned depth must
        # still get the shallowest threshold instead of indexing an empty list.
        if not applicable:
            return SUPPLY_THRESHOLDS[kind][phase][0][1]
        return applicable[-1]






    def _destination_depth_allowed(
        self, snapshot: Snapshot, destination_depth: int
    ) -> bool:
        """Bind a deeper-floor decision and its refusal to the arrival depth.

        A destination gate: in town a carried or Home piece the visit's target wears counts
        (``owned``, equipment review E4, owner Q3)."""
        # Angband's recall landing one floor past the speed ceiling is climbed from (angband_cap;
        # in town only, a stair down keeps its gaps).
        missing = angband_cap.landing_gaps(
            self, snapshot, self._target_dungeon_id, destination_depth,
            self._missing_required_abilities(snapshot, destination_depth, owned=True))
        if not missing:
            return True
        # Owner 2026-11-22 「城の50Fに帰還してすぐ38〜42Fへ登る」: the held Castle's 50F landing,
        # its only gaps the 50F row, is recalled to and climbed from at once (deep_climb).
        if deep_admission.verdict(
                self._target_dungeon_id, destination_depth, "recall",
                climbing=lambda: deep_climb.departure_admits(
                    self, snapshot, destination_depth, missing=missing)).climb:
            return True
        self.last_reason = (
            f"depth-gate:destination-{destination_depth}:missing-"
            + ",".join(sorted(missing))
        )
        return False

    @staticmethod
    def _ledger_return_shortages(
        ledger: dict[str, SupplyStatus], depth: int
    ) -> list[SupplyStatus]:
        return [
            status for status in ledger.values()
            if status.kind != "recall"
            and status.count < status.required_return
            and (status.obtainable or depth > WALK_OUT_MAX_DEPTH)
        ]

    @staticmethod
    def _ledger_departure_shortages(
        ledger: dict[str, SupplyStatus]
    ) -> list[SupplyStatus]:
        return [
            status for status in ledger.values()
            if status.count < status.required_departure and status.obtainable
        ]

    def _count_treasure_detection_scrolls(self, snapshot: Snapshot) -> int:
        # Class 16's absorbed Detect Treasure power counts by its charges
        # (me_capability.REPLACES).
        return sum(
            it.count for it in snapshot.inventory if it.is_treasure_detection_scroll
        ) + me_capability.replacing_charges(
            self, snapshot, (TVAL_SCROLL, SV_SCROLL_DETECT_TREASURE))

    def _count_usable_torches(self, snapshot: Snapshot) -> int:
        return sum(
            it.count
            for it in snapshot.inventory
            if it.is_light and it.sval == 0 and it.known and it.fuel > 0
        )

    def _has_digging_tool(self, snapshot: Snapshot) -> bool:
        return any(
            it.is_digging_tool and not self._equip_blocked_by_identification(it)
            for it in snapshot.inventory
        ) or any(
            it.is_digging_tool and not self._equip_blocked_by_identification(it)
            for it in snapshot.equipment
        )

    def _digging_tool_count(self, snapshot: Snapshot) -> int:
        return sum(
            it.count for it in snapshot.inventory
            if it.is_digging_tool and not self._equip_blocked_by_identification(it)
        ) + sum(
            1 for it in snapshot.equipment
            if it.is_digging_tool and not self._equip_blocked_by_identification(it)
        )




    def _digger_buy_fallback_available(self, snapshot: Snapshot) -> bool:
        """Allow one visible replacement only while total stock is short.

        Two failed Home takes release the bot from retrying an unreachable
        address; they do not make known Home stock disappear.  A successful
        fallback buy can itself raise carried + withdrawable Home stock to the
        two-digger target, so every consumer must recheck that ceiling before
        routing or selecting another shop purchase.
        """
        return (
            self._digger_home_withdraw_failures >= 2
            and not self._digger_fallback_bought_this_visit
            and self._withdrawable_digging_tool_count(snapshot) < 2
        )






    @staticmethod
    def _stack_charges(item: InventoryItem) -> int:
        """Return total charges represented by an inventory stack."""
        return max(0, item.charges) * max(1, item.count)


    def _food_ready(self, snapshot: Snapshot) -> bool:
        status = self._supply_ledger(snapshot, self._planned_depth())["food"]
        return status.count >= status.required_departure

    def _food_adequate(self, snapshot: Snapshot) -> bool:
        """The departure may leave without the food top-up: the carried nutrition covers one
        planned dive at this character's digestion (food_supply ``below_trip``).
        departure_leaf_classes TOP_UP reads it; ``_food_ready`` stays the purchase target.  A
        mana eater's device charges keep the target.

        The Zul trip's extra food (zul_trip ``extra_food_items``) is the trip's own gate (its
        ``town_key`` waits for ``_food_ready``, which counts it), not the dive's: a visit that
        reaches the departure without the trip's food leaves on the ordinary dive and the trip
        is asked again on the next visit.  n1-a life-546 2026-12-01 22:22:43: 15 Rations' worth
        carried, one dive eats 10, the trip's 7 extra made the line 17, and the town end named
        town:blocked:survival:food_ready with a full stomach (2026-11-28 two-tier rule)."""
        return (snapshot.player.food_type != FOOD_TYPE_MANA
                and not food_supply.below_trip(snapshot.player, snapshot.inventory))

    def _food_waived_for_departure(self, snapshot: Snapshot) -> bool:
        """A departure the town end committed (``_visit_departure_committed``) leaves with one
        trip's food (``_food_adequate``): its walk-in and its recall read this, not the target.
        n1-a life-545 2026-11-28: the town end waived the margin Ration and the repetition
        departure then waited on ``_food_ready`` with the recall scroll in the pack.  The food the
        town end waived for this visit (departure_leaf_classes ``waived_for_visit``: a refused
        adoption of the 1F mining, n1-a life-550 2026-12-17) reads as one trip's food."""
        from hengbot import departure_leaf_classes
        return bool(self._visit_departure_committed) and (
            self._food_adequate(snapshot)
            or "food_ready" in departure_leaf_classes.waived_for_visit(self))




    def _own_grid_visible(self, snapshot: Snapshot) -> bool:
        """Whether the player can see their own grid (issue #89, question 6).

        The game's ``player_can_see_bold(own grid)``: false while blind
        (geometry.cpp) and false when the grid is unlit (grid.cpp ``no_lite``),
        at any depth, the town at night included.  Protocol 3 reports it
        directly as ``can_see_own_grid``; older boards keep the dungeon-only
        unlit-grid inference of ``_is_dark``."""
        if snapshot.player.blind:
            return False
        if snapshot.can_see_own_grid is not None:
            return snapshot.can_see_own_grid
        return not self._is_dark(snapshot)

    def _can_read_now(self, snapshot: Snapshot) -> bool:
        """The game's read rule (``_can_read_scrolls``)."""
        return self._can_read_scrolls(snapshot)

    def _can_read_scrolls(self, snapshot: Snapshot) -> bool:
        """Return whether Hengband permits reading a scroll now.

        The game's rule (cmd-read.cpp do_cmd_read_scroll): ``cmd_limit_blind``
        (blind, or ``no_lite`` on the own grid) and ``cmd_limit_confused``
        refuse the read with no game time spent.  The confusion test was left
        to each caller; the ones that forgot it read on and on.  n1-b life-392
        (2026-11-13 19:52, オークの洞窟19階): confused by the claws of a
        <スラーネッシュ>の女悪魔, the low-HP walk gate read Word of Recall
        (``rf``) twenty times, each refused 「混乱していてできない！」, and
        the character died there.
        """
        if snapshot.player.blind or snapshot.player.confused:
            return False
        return self._own_grid_readable(snapshot)

    def _own_grid_readable(self, snapshot: Snapshot) -> bool:
        """The ``no_lite`` half of the read rule: the own grid is lit or visible."""
        if snapshot.can_see_own_grid is not None:
            # The reported own grid is the game's answer at every depth: an
            # unlit town street at night refuses the read like a dark room.
            return self._own_grid_visible(snapshot)
        if not self._is_dark(snapshot):
            return True
        equipped = self._worn_light(snapshot)
        if equipped is None and not snapshot.equipment_observed:
            # Direct legacy Snapshot constructors predate equipment presence
            # tracking. Live parsed snapshots always mark this channel observed.
            return True
        if equipped is not None and (
            equipped.sval > SV_LITE_LANTERN or equipped.fuel > 0
        ):
            return True
        return False

    def _recall_ready(self, snapshot: Snapshot) -> bool:
        status = self._supply_ledger(snapshot, self._planned_depth())["recall"]
        return status.count >= status.required_departure

    def _recall_departure_ready(self, snapshot: Snapshot) -> bool:
        """Whether recall stock meets the depth-banded departure requirement."""
        status = self._supply_ledger(snapshot, self._planned_depth())["recall"]
        return status.count >= status.required_departure

    def _recall_adequate(self, snapshot: Snapshot, depth: int | None = None) -> bool:
        """The recall a departure may leave with short of its target: the dive's own line.

        The dungeon goes home for the recall when its reads fall under
        ``_recall_shortage_retreat_threshold`` (ladder_objectives' recall-shortage return; the
        ledger's ``required_return`` for recall is the stock target, which
        ``_ledger_return_shortages`` does not read).  The departure reads one more
        (RECALL_DEPARTURE_READS), and at least two reads go with the dungeon.  The repetition
        departure's ordinary branch (town_terminal ``gather_blocked_recall``), the town end's waiver
        (departure_leaf_classes TOP_UP) and the recall restock wait (restock_wait) read it;
        ``depth`` defaults to the planned depth.

        Until 2026-12-03 the line was the ledger's return line, the stock target itself (10 from
        21F): n1-b life-427 came home from 86F with 9 scrolls, below that line, and the restock
        wait held the visit until town:blocked:stage-deadline:buy.
        """
        return self._dungeon_recall_units(snapshot) >= self._recall_adequate_line(depth)

    def _recall_adequate_line(self, depth: int | None = None) -> int:
        """The recall count ``_recall_adequate`` asks: the dive's return line plus the departure's
        read, at least two (departure_leaf_classes ``adequate_count`` reads it too)."""
        depth = self._planned_depth() if depth is None else depth
        return max(2, self._recall_shortage_retreat_threshold(depth) + RECALL_DEPARTURE_READS)

    def _recall_departure_shortage(self, snapshot: Snapshot) -> bool:
        status = self._supply_ledger(snapshot, self._planned_depth())["recall"]
        return status.count < status.required_departure

    @staticmethod
    def _recall_shortage_retreat_threshold(depth: int) -> int:
        return 1 if depth <= 5 else RECALL_RETURN_THRESHOLD

    def _recall_shortage_opening_exempt(self, snapshot: Snapshot) -> bool:
        return (
            snapshot.player.class_id < 0
            or self._opening_q34_active(snapshot)
        )

    def _recall_destination_safe(
        self, snapshot: Snapshot, dungeon_id: int, *, assume_detection: bool = False
    ) -> bool:
        """Reject recall when its landing floor violates mandatory depth gates.

        ``assume_detection`` reads every gate but the deep fall guard's (trap_detection_scrolls:
        whether the Scrolls of Detect Traps are all the landing lacks).

        It also rejects a landing that is a guardian floor the current kit
        cannot pass.  Such a recall is answered at once by the
        guardian-kit-insufficient return (live 2026-09-25 06:22:31: the
        conquest latch held the Orc cave after the kit that made its guardian
        beatable was changed, and the recall landed on 23, its guardian
        floor).  ``_recall_refused_only_for_guardian`` tells that refusal
        apart.
        """
        if angband_cap.deep_recall_refused(snapshot, dungeon_id, self):
            return False
        depth = self._dungeon_entry_depth(snapshot, dungeon_id, via_recall=True)
        # A destination gate (equipment review E4, owner Q3): the target's Home piece counts.
        # Angband's landing one floor past the speed ceiling is climbed from (angband_cap).
        missing = angband_cap.landing_gaps(
            self, snapshot, dungeon_id, depth,
            self._missing_required_abilities(snapshot, depth, owned=True))
        # Owner 2026-11-22 「城の50Fに帰還してすぐ38〜42Fへ登る」 (deep_climb).
        if missing and not deep_admission.verdict(
                dungeon_id, depth, "recall",
                climbing=lambda: deep_climb.departure_admits(
                    self, snapshot, depth, dungeon_id=dungeon_id, missing=missing)).climb:
            return False
        # Owner 2026-11-22 「そもそも50Fに降りない方をしっかり作ること」: no recall onto a floor whose
        # trap door may land on 50F+ and which the deep fall guard leaves at once (n1-a life-535:
        # Angband 49F five times, then the Castle's 48F and its trap door onto 50F).
        if not assume_detection and deep_fall_guard.landing_refused(
                self, snapshot, dungeon_id, depth):
            return False
        # The climb landing the town end's dive planned (guardian_landing ``attempting``,
        # ``climb_landing``): a pinned guardian floor taken only to climb at once.
        return (not self._recall_landing_guardian_blocked(snapshot, dungeon_id, depth)
                or (guardian_landing.attempting(self, dungeon_id)
                    and guardian_landing.climb_landing(self, snapshot, dungeon_id, depth)))

    def _recall_refused_only_for_guardian(
        self, snapshot: Snapshot, dungeon_id: int
    ) -> bool:
        """Whether the landing passes the depth gates but is a blocked guardian floor."""
        depth = self._dungeon_entry_depth(snapshot, dungeon_id, via_recall=True)
        return (
            not self._missing_required_abilities(snapshot, depth, owned=True)
            and self._recall_landing_guardian_blocked(snapshot, dungeon_id, depth)
        )

    def _recall_landing_guardian_blocked(
        self, snapshot: Snapshot, dungeon_id: int, depth: int
    ) -> bool:
        """Whether a recall to ``dungeon_id`` lands on a blocked guardian floor: one the kit
        cannot pass, or the last floor whose guardian is T1 (guardian_landing, owner
        2026-11-10 「守護者が T1 の最下層は、*破壊* の有無に関係なく帰還先にしない。」)."""
        return (self._guardian_floor_blocked(snapshot, dungeon_id, depth)
                or guardian_landing.t1_landing(self, snapshot, dungeon_id, depth))

    def _recall_departure_minimum(self, snapshot: Snapshot) -> int:
        """Hard minimum that must remain available when leaving town."""
        status = self._supply_ledger(snapshot, self._planned_depth())["recall"]
        return status.required_departure

    def _recall_required_target(self, snapshot: Snapshot) -> int:
        if self._fundraising_mode in {"mine", "scavenge"}:
            return 0
        return self._recall_target(self._planned_depth())

    def _taken_kill_quest_requires_walk_in(self, snapshot: Snapshot) -> bool:
        """Enter above a taken kill objective instead of recalling below it."""
        return any(
            self.fixed_quest_supported(quest.id)
            and quest.status == QUEST_STATUS_TAKEN
            and (info := self._quest_knowledge.get(quest.id)) is not None
            and info.type in {QUEST_TYPE_KILL_LEVEL, QUEST_TYPE_KILL_NUMBER}
            and info.dungeon == self._target_dungeon_id
            and info.level < snapshot.recall_depth
            for quest in snapshot.quests.values()
        )

    def _teleport_ready(self, snapshot: Snapshot) -> bool:
        status = self._supply_ledger(snapshot, self._planned_depth())["teleport"]
        return status.count >= status.required_departure

    def _cure_critical_ready(self, snapshot: Snapshot) -> bool:
        status = self._supply_ledger(snapshot, self._planned_depth())["cure"]
        if status.count >= status.required_departure:
            return True
        # Keep the normal target strict while either supplier remains unchecked.
        # Once Temple and Alchemist are both known unavailable, however, a
        # one-potion shortfall is safer than an unbounded restock wait in town.
        return (
            status.count == status.required_departure - 1
            and not status.obtainable
        )

    @staticmethod
    def _count_potion(snapshot: Snapshot, sval: int) -> int:
        return sum(
            item.count
            for item in snapshot.inventory
            if item.is_potion and item.aware and item.sval == sval
        )

    def _total_identify_staff_charges(self, snapshot: Snapshot) -> int:
        return sum(
            self._stack_charges(it)
            for it in snapshot.inventory
            if it.tval == TVAL_STAFF
            and it.aware
            and it.sval == SV_STAFF_IDENTIFY
        )



    def _outstanding_equipment_work(self) -> bool:
        """Return whether the equipment lifecycle retains its Home allowance.

        This scope describes work that remains, not why optimization is stuck.
        In particular, optimizer success can open the transaction that applies
        its result; that success must not revoke the Home allowance the new
        session needs to execute.
        The allowance spans outside equip and posted observations; route and
        store-need projections separately ask for the current Home action.
        """
        preparation = equipment_target.loadout_target(self)
        # R1: a preparation with no target is not work that owns a Home route
        # or can exhaust one.
        blockers = tuple(
            blocker for blocker in getattr(preparation, "blockers", ())
            if not blocker_leaves_no_target(blocker)
        )
        optimization_already_applied = self._optimization_already_applied(preparation)
        if self._pack_space_only_without_home_relief(preparation):
            # A swap waiting only on pack room Home does not free is not Home
            # work: the sales free it.  n1-a life-532 2026-11-22: its
            # pack-space-required:4 widened the Home bound to 300 and a Home
            # claim that could not take its ware looped 32 times until
            # town:blocked:stage-deadline:home.
            blockers = ()
        return bool(blockers and (not optimization_already_applied) or (self._equipment_transaction_session is not None and not self._equipment_transaction_session.complete) or self._home_pending_item is not None or self._home_pending_batch or (self._home_atomic_withdraw_pending is not None) or (self._home_atomic_deposit_pending is not None))

    @staticmethod
    def _optimization_already_applied(preparation: object | None) -> bool:
        """Return whether the selected loadout is exactly the worn loadout."""
        result = getattr(preparation, "result", None)
        best = getattr(result, "best", None)
        current = getattr(preparation, "current", None)
        target = getattr(best, "loadout", None)
        transaction = getattr(preparation, "transaction", None)
        return bool(
            isinstance(current, Loadout)
            and isinstance(target, Loadout)
            and current.slots == target.slots
            and (
                transaction is None
                or (
                    isinstance(transaction, EquipmentTransactionPlan)
                    and not transaction.actions
                )
            )
        )

    def calibration_entry_state(self, snapshot: Snapshot) -> dict[str, object]:
        present = self._character_calibration is not None
        reason = self._calibration_unavailable_reason
        if not present and reason is None:
            # D38: a missing calibration always names where its dump is.
            # Outside town the optimizer republishes its last town
            # result_source, so ``present`` is the calibration itself.
            reason = (
                "dump-pending" if self._calibration_dump_pending is not None
                else "dump-requested"
                if getattr(self, "_periodic_dump_requested", False)
                else "record-not-loaded"
                if not self._character_calibration_loaded
                else "no-equipped-observation"
            )
        return {"source": "equipped-c-screen", "schema_version": 2,
                "present": present,
                "pending": self._calibration_dump_pending is not None,
                "unavailable_reason": reason}

    def equipment_transaction_entry_state(
        self, snapshot: Snapshot
    ) -> dict[str, object]:
        """Bounded diagnostics for equipment transaction's town gate."""
        session = self._equipment_transaction_session
        blocker = None
        if not snapshot.in_town:
            blocker = "not-in-town"
        elif (
            snapshot.store is not None
            and not (
                session is not None
                and session.required_context == "home"
                and snapshot.store.store_type == STORE_HOME
            )
        ):
            blocker = "inside-store"
        elif session is None:
            blocker = "no-session"
        elif not session.executable:
            blocker = "session-not-executable"
        elif session.pending_action is not None:
            blocker = "action-awaiting-confirmation"
        return {
            "context": session.required_context if session is not None else None,
            "entry_blocker": blocker,
        }





    def _set_equipment_transaction_session(
        self, session: EquipmentTransactionSession | None
    ) -> None:
        """Install a plan; the plan may request but never re-arm a Home visit.

        A plan this visit already ran to its end on the same inputs is not installed: the visit's
        transaction closes (equipment_visit_journal ``refuses_repeat``, n1-c life-232)."""
        previous = self._equipment_transaction_session
        if (session is not None and session is not previous
                and equipment_visit_journal.refuses_repeat(self, session)):
            session = None
        if session is not previous:
            self._equipment_transaction_posted_catalog_update = None
            self._equipment_transaction_home_pages = None
        self._equipment_transaction_session = session
        if session is not None and session is not previous:
            action = getattr(session, "current_action", None)
            if action is not None:
                self._offer_execution(
                    "", producer="equipment-txn",
                    work_id=f"equipment-session:{self._decision_sequence}",
                    next_step="equipment.next-action",
                    arguments=(action.kind, action.item_identity),
                    expected_effect=f"equipment-effect:{action.kind}",
                    continuation="equipment.next-action",
                    budget_ref="equipment-session",
                )
        if session is not previous:
            self._equipment_atomic_withdraw_leave_count = 0
        if (
            session is None
            or session is previous
            or not session.executable
            or session.required_context != "home"
        ):
            return
        # _derived_home_visit_request snapshots this session on the next
        # outside observation.  In particular, do not pop STORE_HOME or rebuild
        # the route: those are visit history and a replacement optimizer
        # session has no authority to reset them.
        if (
            self._town_blocked_reason is not None
            and self._town_blocked_reason.startswith("equipment-")
        ):
            self._town_blocked_reason = None


    def equipment_optimization_state(
        self, snapshot: Snapshot | None = None
    ) -> dict[str, object]:
        catalog = self._equipment_catalog.items
        preparation = (
            self._prepare_equipment_optimization(snapshot)
            if snapshot is not None
            else equipment_target.loadout_target(self)
        )
        session = self._equipment_transaction_session
        state: dict[str, object] = {
            "calibration": (
                self.calibration_entry_state(snapshot) if snapshot is not None else {'source': 'equipped-c-screen', 'schema': 2, 'pending': False, 'unavailable_reason': None}
            ),
            "equipment_transaction": (
                self.equipment_transaction_entry_state(snapshot)
                if snapshot is not None
                else {
                    "phase": (
                        session.required_context if session is not None else None
                    ),
                    "entry_blocker": None,
                }
            ),
            "home_scan_complete": self._equipment_catalog.home_scan_complete,
            "home_knowledge_current": self._home_knowledge_current,
            "home_knowledge_invalidated": self._home_knowledge_invalidated,
            "catalog_items": len(catalog),
            "incomplete_items": sum(
                item.identification_incomplete for item in catalog
            ),
            "incomplete_item_details": [
                {
                    "id": owned.id,
                    "origin": owned.origin,
                    "slot": owned.equipped_slot,
                    "tval": owned.item.tval,
                    "sval": owned.item.sval,
                    "known": owned.item.known,
                    "fully_known": owned.item.fully_known,
                    "processed": (
                        self._item_signature(owned.item)
                        in self._processed_home_items
                    ),
                    "retried": (
                        self._item_signature(owned.item)
                        in self._retried_home_identification_items
                    ),
                }
                for owned in catalog
                if owned.identification_incomplete
            ],
            "catalog_tval_counts": {
                str(tval): sum(owned.item.tval == tval for owned in catalog)
                for tval in sorted({owned.item.tval for owned in catalog})
            },
            "evaluator": "warrior-composite-confirmed-transaction-execution-enabled",
            # Quarantine visibility (2026-08-02 20:06 stop was undiagnosable
            # without these): the two live quarantine sets and any last-source
            # readmissions the optimizer view performed.  Strictly diagnostic.
            "failed_transaction_item_ids": sorted(
                key for key in self._equipment_transaction_failed_items
                if not key.startswith("identity:")
            ),
            "failed_transaction_item_identities": sorted(
                key.removeprefix("identity:")
                for key in self._equipment_transaction_failed_items
                if key.startswith("identity:")
            ),
            "deferred_home_item_signatures": [
                list(signature)
                for signature in sorted(self._deferred_home_items)
            ],
            "quarantine_readmitted_item_ids": list(
                self._equipment_quarantine_readmitted_ids
            ),
            "quarantine_second_chance_item_ids": sorted(
                key for key in self._equipment_quarantine_second_chance_ids
                if not key.startswith("identity:")
            ),
            "quarantine_second_chance_item_identities": sorted(
                key.removeprefix("identity:")
                for key in self._equipment_quarantine_second_chance_ids
                if key.startswith("identity:")
            ),
            "quarantine_burned_item_ids": sorted(
                key for key in self._equipment_quarantine_burned_ids
                if not key.startswith("identity:")
            ),
            "quarantine_burned_item_identities": sorted(
                key.removeprefix("identity:")
                for key in self._equipment_quarantine_burned_ids
                if key.startswith("identity:")
            ),
            "home_procurement": dict(getattr(self, "_home_procurement_approach_state", {})),
            "home_route_projection": (
                # Town only (home_route_projection): the dungeon row says it is not computed.
                home_route_projection.dungeon_row()
                if snapshot is not None and not snapshot.in_town
                else {
                    "home_owner_goal_pending": (
                        self._home_owner_goal_pending(snapshot)
                        if snapshot is not None else None
                    ),
                    "equipment_work_need_present": (
                        any(
                            need.category in {
                                "equipment-work", "equipment-transaction"
                            }
                            for need in self._enumerate_live_store_claims(snapshot)
                        )
                        if snapshot is not None else None
                    ),
                    "equipment_work_home_route_available": (
                        self._equipment_work_home_route_available()
                    ),
                    "outstanding_equipment_work": self._outstanding_equipment_work(),
                    "town_plan_exhausted": (
                        self._town_errand_plan is not None
                        and self._town_errand_plan.index
                        >= len(self._town_errand_plan.stops)
                    ),
                    "home_approach_fails": self._town_visit_ledger.approach_fails[
                        STORE_HOME
                    ],
                    "home_visit_limit": self._town_store_visit_limit(STORE_HOME),
                    "home_unsatisfied_passes": (
                        self._town_visit_ledger.unsatisfied_passes[STORE_HOME]
                    ),
                    "home_blocked": (
                        self._town_store_blocked_under_applicable_bound(STORE_HOME)
                    ),
                    "projection": dict(getattr(
                        self,
                        "_town_plan_projection_telemetry",
                        {"evaluated": False, "plan_rebuilt": False, "rebuilt_stops": []},
                    )),
                }
            ),
        }
        state.update(self._equipment_optimization_telemetry)
        if snapshot is not None and (
            not class_roles.plays_as_warrior(snapshot.player.class_id)
            or not snapshot.in_town
        ):
            state["search_telemetry_freshness"] = "stale-republished"
        if state.get("result_source") != "fresh-search":
            state.pop("fresh_search_transition", None)
        if preparation is not None:
            if snapshot is not None:
                state["optimization_depth"] = self._equipment_optimization_depth(
                    snapshot
                )
            state["blockers"] = list(preparation.blockers)
            if "no-valid-loadout" in preparation.blockers:
                state["required_gate_sources"] = (
                    self._required_gate_source_report(snapshot)
                )
                state["required_gate_search_surviving_sources"] = [
                    {
                        "gate": entry["gate"],
                        "flag": entry["flag"],
                        "search_surviving_sources": sum(
                            item.id
                            in self._equipment_optimization_search_surviving_ids
                            for item in catalog
                            if entry["flag"] in item.flags
                        ),
                    }
                    for entry in state["required_gate_sources"]
                ]
            state["encounters_total"] = preparation.encounters_total
            state["encounters_evaluated"] = preparation.encounters_evaluated
            state["optimization_timed_out"] = bool(
                preparation.result is not None and preparation.result.timed_out
            )
            if preparation.result is not None:
                state["optimization_search"] = {
                    "considered": preparation.result.combinations_considered,
                    "evaluated": preparation.result.combinations_evaluated,
                    "invalid": preparation.result.invalid_combinations,
                    "elapsed_seconds": preparation.result.elapsed_seconds,
                    "truncated": preparation.result.search_truncated,
                }
            state["transaction_actions"] = (
                len(preparation.transaction.actions)
                if preparation.transaction is not None
                else 0
            )
        if session is not None:
            action = session.current_action
            pending = session.pending_action
            state["transaction_context"] = session.required_context
            state["transaction_next"] = (
                None
                if action is None
                else {
                    "phase": action.phase,
                    "kind": action.kind,
                    "item_id": action.item_id,
                    "target_slot": action.target_slot,
                }
            )
            state["transaction_pending"] = (
                None
                if pending is None
                else {
                    "phase": pending.phase,
                    "kind": pending.kind,
                    "item_id": pending.item_id,
                    "target_slot": pending.target_slot,
                }
            )
            state["transaction_target_loadout_id"] = session.target_loadout_id
            state["transaction_applied"] = session.complete
            state["transaction_unconfirmed_observations"] = (
                session.unconfirmed_observations
            )
            state["transaction_posted_command_id"] = session.posted_command_id
            state["transaction_posted_context"] = (
                session.posted_context_identity
            )
        if self._equipment_transaction_last_failure is not None:
            state["transaction_last_failure"] = dict(
                self._equipment_transaction_last_failure
            )
        if self._equipment_home_deposit_tombstone is not None:
            state["home_full_work_closed"] = dict(self._equipment_home_deposit_tombstone)
        optional_failure = (self._equipment_optional_failure_departure
                            or self._equipment_optional_failure_pending)
        if optional_failure is not None:
            state["optional_failure_departure"] = dict(optional_failure)
        if self._equipment_transaction_restore_remainder:
            state["transaction_restore_remainder"] = list(
                self._equipment_transaction_restore_remainder
            )
        pack_losses = equipment_pack_loss.losses_report(self)
        if pack_losses:
            state["transaction_pack_losses"] = pack_losses
        return state

    def _required_gate_source_report(
        self, snapshot: Snapshot | None
    ) -> list[dict[str, object]]:
        """Census of owned sources for every mandatory depth gate (diagnostic).

        Emitted with a no-valid-loadout blocker so a live capture shows which
        required flag lost its sources and to which quarantine each source
        belongs.  Never gates behaviour.
        """
        depth = (
            self._equipment_optimization_depth(snapshot)
            if snapshot is not None
            else self._equipment_optimization_last_depth
        )
        if depth is None:
            return []
        report: list[dict[str, object]] = []
        for ability in sorted(required_depth_gates(depth)):
            flag = ability_sources.ability_flag(ability)
            if flag is None:
                continue
            sources = ability_sources.owned_ability_items(self, ability, ability_sources.OWNED)
            report.append({
                "gate": ability,
                "flag": flag,
                "owned_sources": len(sources),
                "operational_sources": sum(
                    operational_equipment_candidate(item) for item in sources
                ),
                "failed_quarantined_ids": sorted(
                    item.id
                    for item in sources
                    if self._equipment_memory_contains(
                        self._equipment_transaction_failed_items, item
                    )
                ),
                "deferred_home_ids": sorted(
                    item.id
                    for item in sources
                    if item.origin == "home"
                    and self._item_signature(item.item)
                    in self._deferred_home_items
                ),
                "burned_ids": sorted(
                    item.id
                    for item in sources
                    if self._equipment_memory_contains(
                        self._equipment_quarantine_burned_ids, item
                    )
                ),
            })
        return report

    def _block_equipment_transaction(self, reason: str) -> None:
        session = self._equipment_transaction_session
        if session is not None:
            session.block(reason)
        self._town_blocked_reason = f"equipment-transaction:{reason}"




    def _release_unposted_store_watch(self, snapshot: Snapshot) -> None:
        """End a buy/sale watch whose operation no visit holds as posted.

        A watch is live only while its store visit holds the posted operation
        (``_close_store_visit`` drops a posted visit's watches with it).  A
        watch left behind after the visit stopped holding it -- an entry that
        left without sending the staged tail, or a closed visit -- has no
        queued input that could ever produce its effect, so waiting on it with
        an empty key ends the run.  It is settled now through the same release
        its confirmation budget uses, judged on this board.
        """
        visit = self._store_visit
        if visit is not None and visit.operation_posted:
            return
        if self._store_buy_inflight is not None:
            self._store_buy_inflight = None
            self._close_store_visit("one-shot-buy-unconfirmed")
        pending = self._batch_sell_pending
        if pending is not None and pending.get("phase") == "await-sale":
            self._batch_sell_key(
                replace(snapshot, store=StoreState(int(pending["store_type"]), []))
            )

    def confirm_key_posted(self, key: str) -> bool:
        """Commit policy state whose command was successfully posted by CLI."""
        pending_execution = getattr(self, "_execution_pending_post", None)
        self._execution_pending_post = None
        if pending_execution is not None and pending_execution[1] == key:
            claim = town_standing_claim(self)
            if (claim is not None and claim.claim_id == pending_execution[0]
                    and claim.execution is not None
                    and claim.execution.work_id == pending_execution[2]):
                declaration = claim.execution
                town_hold_claims(self).declare_execution(
                    claim.claim_id, work_id=declaration.work_id,
                    producer=declaration.producer, state="awaiting",
                    arguments=declaration.arguments,
                    # Entry dispatch waits for the page without posting the
                    # staged purchase/sale operation.
                    operation_ref=(
                        None if declaration.next_step == "shop.one-shot.dispatch"
                        else f"decision:{self._decision_sequence}:{key}"
                    ),
                    expected_effect=declaration.expected_effect,
                    continuation=declaration.continuation or declaration.next_step,
                    budget_ref=declaration.budget_ref,
                )
        self._confirm_staged_shopping_approach(key)
        # The Magic-Eater staff sequence counts an attempt only once posted.
        me_staff_sequence.confirm_posted(self, key)
        disposal = self._overweight_surplus_disposal
        pending_disposal = disposal.get("pending") if disposal else None
        if pending_disposal and pending_disposal.get("key") == key:
            pending_disposal["posted"] = True
            self._overweight_surplus_ledger["pending"] = dict(pending_disposal)
            self._save_overweight_surplus_ledger()
        relief = relief_of(self)
        if relief is not None and relief.destroy_pending_key is not None:
            if relief.consume("destroy_pending_key") == key:
                relief.destroy_posted = True
        if relief is not None and relief.identify_pending is not None:
            # The relief's offered ID is awaited only once it is posted.
            offered, identifying, counts = relief.consume("identify_pending")
            if offered == key:
                relief.identifying = identifying
                relief.identification_counts = counts
        if (
            self._store_visit is not None
            and self._store_visit.operation_posted
            and key == self._store_visit.operation_key
        ):
            # Executor completion means every owned segment has retired and a
            # fresh board is ready for same-loop business reconciliation.
            self._store_visit.operation_released = True
        if key.startswith(FIRE_KEY):
            # The ledger establishes that no bolt was visible on these cells
            # since the last policy-composed launcher shot. It cannot prove
            # absence after every possible source of a bolt.
            self._q2_blue_recovery_perceived.clear()
        read_binding = self._read_binding
        board = self._decision_input_snapshot
        from hengbot import me_absorbed_substitutes  # import cycle
        self._confirm_optional_equipment_failure_departure(board, key)
        if (
            key.startswith(READ_KEY)
            and read_binding is not None
            and read_binding[0] == TVAL_SCROLL
            and read_binding[1] == SV_SCROLL_TELEPORT
            and board is not None
            and not board.in_town
        ):
            # The player's own Teleportation read: its landing is observed on
            # a later board as the stack one scroll smaller and the player two
            # or more cells from here.
            self._teleport_read_watch = (
                board.floor_key,
                board.player.position,
                board.turn,
                sum(
                    item.count
                    for item in board.inventory
                    if item.tval == TVAL_SCROLL
                    and item.sval == SV_SCROLL_TELEPORT
                ),
            )
        elif (key == me_absorbed_substitutes.POWERS[me_absorbed_substitutes.TELEPORTATION].key
              and board is not None and not board.in_town):
            # The absorbed Teleportation's landing is one too; it spends no scroll.
            self._teleport_read_watch = (board.floor_key, board.player.position, board.turn, None)
        if (
            self._quest_strategy_recovery_pickup_prepared
            and key == getattr(
                self, "_quest_strategy_recovery_pickup_prepared_key", None
            )
        ):
            self._quest_strategy_recovery_pickup_posted = (
                self._quest_strategy_recovery_pickup_prepared
            )
            self._quest_strategy_recovery_pickup_prepared = None
            self._quest_strategy_recovery_pickup_prepared_key = None
        mutation_committed = self._equipment_mutation.confirm_posted(key)
        if mutation_committed:
            equipment_visit_journal.note_posted(self, key)
        pending_mutation_commit = self._equipment_mutation_post_commit
        if (
            mutation_committed
            and pending_mutation_commit is not None
            and pending_mutation_commit[0] == key
        ):
            if pending_mutation_commit[1] == "breakout-restore":
                self._breakout_dig_floor = None
            elif pending_mutation_commit[1] == "no-teleport-rearm":
                self._no_teleport_rearm_pending = False
            self._equipment_mutation_post_commit = None
        if (
            self._store_entry_wait_owner is not None
            and self._store_visit is not None
            and getattr(self._store_visit, "armed_sequence", None)
            == self._decision_sequence
            and key == (self._store_entry_wait_key or WAIT_KEY)
        ):
            self._store_entry_posted_owner = self._store_entry_wait_owner
            armed_turn = self._store_entry_wait_turn
            if armed_turn is not None:
                self._store_visit.posted_turn = armed_turn
            if (
                self._store_visit.operation_posted
                and self._store_visit.operation_released
                and key == self._store_visit.composed_key
            ):
                # A composed entry+operation+leave macro has no intermediate
                # store page for the entry barrier to observe. Preserve the
                # operation ledger for outside effect reconciliation, but
                # retire ENTERING after acknowledging the whole posted macro.
                self._store_visit.transition(StoreVisitPhase.APPROACHING)
                self._intentional_entrance_activation = False
            if key != self._equipment_transaction_prepared_key:
                return True
        if key in {"~9\x1b\x1b", HOME_KNOWLEDGE_MACRO}:
            self._home_knowledge_scan_requested = True
            self._home_knowledge_scan_inflight = True
            self._home_knowledge_scan_epoch = self._town_visit_epoch
            self._home_knowledge_scan_wait_decisions = 0
            self._home_knowledge_scan_wait_sequence = None
            self._home_knowledge_scan_wait_outcome_recorded = False
            return True
        if key == SKILL_KNOWLEDGE_MACRO:
            self._skill_exp_request_inflight = True
            return True
        if key in {CHARACTER_DUMP_MACRO, HOME_CHARACTER_DUMP_MACRO}:
            prepared = self._calibration_dump_prepared
            self._calibration_dump_pending = {
                "baseline": prepared["baseline"] if prepared else None,
                "started_ns": prepared["started_ns"] if prepared else None,
                "sequence": self._character_response_sequence,
            }
            return True
        if key != self._equipment_transaction_prepared_key:
            return mutation_committed
        session = self._equipment_transaction_session
        committed = session is not None and session.confirm_posted(key)
        if committed and self._equipment_transaction_prepared_catalog_update is not None:
            kind, item, intent = self._equipment_transaction_prepared_catalog_update
            self._equipment_transaction_posted_catalog_update = (
                session.target_loadout_id, session.index, key, kind, item, intent)
        self._equipment_transaction_prepared_key = None
        self._equipment_transaction_prepared_catalog_update = None
        return committed or mutation_committed

    def reconcile_input_operation(self, owner: str, business_outcome: str | None) -> None:
        """Apply an executor-proven business result before the next decision."""
        if (
            owner.startswith("equipment-transaction:")
            and business_outcome in {"refused", "cancelled", "failed"}
        ):
            self._equipment_transaction_operation_outcome = business_outcome
        if owner == "shop:one-shot-buy" and business_outcome == "failed:purchase-refused":
            self._store_buy_inflight = None
            self._close_store_visit("one-shot-buy-refused")
        self._in_store_reconcile(owner, business_outcome)

    def peek_staged_prompt_chain(self) -> dict | None:
        """Return the current decision's prompt chain without consuming it."""
        return self._staged_prompt_chain

    def commit_staged_prompt_chain(self, result: dict) -> dict:
        """Record a transport outcome and clear the current prompt chain."""
        chain = self._staged_prompt_chain
        self._staged_prompt_chain = None
        if chain is None:
            return dict(result)
        owner = town_claim_family_of(self, chain["owner"])
        if result.get("outcome") == "released":
            self._complete_observed_effect(
                "staged-tail-posted", owners=(owner,),
                sources=(CLAIM_OBSERVE_STORE_OPERATION,),
            )
        else:
            self._release_claim_goal(
                "staged-tail-dropped", owners=(owner,),
                kinds=(CLAIM_GOAL_OBSERVE,),
                sources=(CLAIM_OBSERVE_STORE_OPERATION,),
            )
        return {
            **result,
            "owner": chain["owner"],
            "sequence": chain["sequence"],
            "turn": chain["turn"],
            "gates": chain["gates"],
        }

    def consume_pending_mutation_report(self) -> str | None:
        """Return the mutation report produced during this decision, once."""
        report = self._pending_mutation_report
        self._pending_mutation_report = None
        return report


    def consume_pending_hunt_report(self) -> str | None:
        """Return the hunt-abandonment report produced this decision, once."""
        report = self._pending_hunt_report
        self._pending_hunt_report = None
        return report


    def refuse_key_posting(self, owner: str, key: str) -> None:
        """Make a sender-side refusal actionable on the next policy decision."""
        pending_execution = getattr(self, "_execution_pending_post", None)
        self._execution_pending_post = None
        if pending_execution is not None and pending_execution[1] == key:
            claim = town_standing_claim(self)
            if (claim is not None and claim.claim_id == pending_execution[0]
                    and claim.execution is not None
                    and claim.execution.work_id == pending_execution[2]
                    and claim.execution.state == "acting"):
                declaration = claim.execution
                town_hold_claims(self).declare_execution(
                    claim.claim_id, work_id=declaration.work_id,
                    producer=declaration.producer, state="acting",
                    next_step="transport.resolve-refusal",
                    arguments=(owner, key),
                    expected_effect=declaration.expected_effect,
                    continuation=declaration.continuation,
                    budget_ref=declaration.budget_ref,
                    evidence="posting-refused",
                )
        # The posting contract correctly refuses an identical key/effect pair.
        # Interleave the existing look probe while the issuing progress core is
        # frozen so a recovered modal cannot make that refusal absorbing.
        pending = self._owner_expectations._pending.get(owner)
        if pending is None and owner.startswith("equipment-transaction:"):
            pending = self._owner_expectations._pending.get(
                "equipment-transaction"
            )
        if pending is not None:
            self._posting_refusal_probe = (owner, pending.progress_core)
        else:
            core = self._last_policy_progress_core
            if core is not None:
                self._posting_refusal_probe = (owner, core)
        if key and key[0] in {UP_STAIRS_KEY, DOWN_STAIRS_KEY}:
            self._owner_expectations.release("stair-command")
        if owner == "return:recall" and key.startswith(READ_KEY):
            self._owner_expectations.yield_owner(owner)
            # The command was not posted, so there is nothing to await.  The
            # refusal latch above makes the existing walk-out route the next
            # return action without guessing why Hengband ignored the read.
            self._dungeon_recall_issue_watch = None
        if owner in {"shop:travel", "town:travel-entrance"}:
            state = self._town_travel_state
            if state is not None:
                self._town_travel_fallback = state.goal
                self._release_town_travel_claim("town-travel:posting-refused")
                self._town_travel_state = None
        if (
            owner in {"shop:leave", "shop:await-leave-confirmation"}
            and self._store_buy_inflight is not None
        ):
            # A buy prompt is still owned by the purchase that raised it.  If
            # a leave flow raced that prompt, restore the purchase observation
            # window so the fallback decision is the prompt owner's bounded
            # await, never another foreign Escape.
            store, signature, count, gold, _waits, _generation = (
                self._store_buy_inflight
            )
            self._store_buy_inflight = (
                store, signature, count, gold, 0, self._decision_sequence
            )
            magic_watch = getattr(self, "_magic_staff_buy_watch", None)
            if magic_watch is not None and magic_watch[0] == _generation:
                self._magic_staff_buy_watch = (
                    self._decision_sequence, magic_watch[1], magic_watch[2],
                )
        self._discard_unposted_equipment_transaction_command()

    def _discard_unposted_equipment_transaction_command(self) -> None:
        self._equipment_transaction_prepared_key = None
        self._equipment_transaction_prepared_catalog_update = None
        session = self._equipment_transaction_session
        if session is not None and hasattr(session, "discard_prepared"):
            session.discard_prepared()




    def _release_equipment_transaction_owned_item(self, identity: str) -> None:
        """Release one physical member of a duplicate-preserving owned set."""
        for index, (owned_identity, _) in enumerate(
            self._equipment_transaction_owned_items
        ):
            if owned_identity == identity:
                del self._equipment_transaction_owned_items[index]
                return


    @claims(ClaimOwner.EQUIPMENT_TXN)
    def _release_stalled_equipment_transaction(
        self, snapshot: Snapshot | None = None
    ) -> bool:
        """Release a posted action after the reviewed store observation budget."""
        session = self._equipment_transaction_session
        if (
            session is None
            or session.pending_action is None
            or session.unconfirmed_observations
            < EQUIPMENT_TRANSACTION_CONFIRMATION_LIMIT
        ):
            return False
        action = session.pending_action
        self._equipment_transaction_last_failure = {
            "reason": "confirmation-stall-bound",
            "applied": False,
            "phase": action.phase,
            "kind": action.kind,
            "item_id": action.item_id,
            "target_slot": action.target_slot,
            "item_identity": action.item_identity,
            "observations": session.unconfirmed_observations,
            "budget": EQUIPMENT_TRANSACTION_CONFIRMATION_LIMIT,
            "bound": "STORE_STUCK_LIMIT",
            "target_loadout_id": session.target_loadout_id,
        }
        self._equipment_mutation.release()
        self._release_claim_goal(
            "confirmation-stall-bound", owners=("equipment-txn",),
            kinds=(CLAIM_GOAL_OBSERVE,),
            sources=("transaction", CLAIM_OBSERVE_STORE_OPERATION),
        )
        self._abandon_blocked_equipment_transaction(snapshot)
        self.last_reason = "equipment-transaction:confirmation-stall-bound"
        return True



    @claims(ClaimOwner.EQUIPMENT_TXN)
    def _invalidate_stale_equipment_transaction(
        self,
        snapshot: Snapshot,
        action: EquipmentTransaction,
        observed_identity: str | None,
    ) -> None:
        """Re-derive a plan when its current letter no longer names its item.

        The item is out of every plan for the rest of the visit, so this is
        the visit's Home route attempt for it, as an abandonment on its own
        failed action is (_equipment_failure_unexecutable_this_visit).
        Without it no producer routed to Home for the failed target and the
        departure gate still waited on Home: n1-b life-411 2026-11-20 22:32,
        town:blocked:unmet:equipment_departure_ready after a takeoff went
        stale mid-swap.
        """
        self._equipment_transaction_failed_items.update(
            self._equipment_action_memory_keys(action)
        )
        self._equipment_transaction_abandoned_epoch = self._town_visit_epoch
        self._replan_equipment_transaction(snapshot)
        self.last_reason = (
            "equipment-transaction:stale-identity-invalidated:"
            f"{action.kind}:{observed_identity or 'missing'}"
        )

    def _pass_takeoff_already_off(
        self, snapshot: Snapshot, action: EquipmentTransaction,
        observed_identity: str | None,
    ) -> bool:
        """Pass an unposted takeoff the game already performed.

        The planned slot is empty and its item is in the pack, worn nowhere:
        the takeoff's postcondition holds (the game moved the item, e.g.
        verify_equip_slot pulling a sub-hand weapon into an emptied main
        hand, then a wield replacing it into the pack).  The item is recorded
        as taken off, as a confirmed takeoff records it, and the plan goes on
        with its next action instead of failing the item.
        """
        session = self._equipment_transaction_session
        if (
            observed_identity is not None
            or action.kind != "takeoff"
            or action.target_slot is None
            or session is None
            or session.pending_action is not None
            or session.current_action != action
            or planned_item(action, snapshot.inventory) is None
            or planned_item(action, snapshot.equipment) is not None
        ):
            return False
        self._discard_unposted_equipment_transaction_command()
        self._equipment_transaction_owned_items.append(
            (action.move_identity or action.item_identity, action.target_slot)
        )
        session.drop_current_action()
        return True

    def _replan_equipment_transaction(self, snapshot: Snapshot) -> None:
        """Drop the open plan and derive it again from the live board.

        Nothing is quarantined: the caller knows why the plan's identities no
        longer name the carried items (a *Identify* that changed what the
        player sees of a planned deposit, me_powerful_activation).
        """
        self._equipment_transaction_route_terminal_pending = False
        self._discard_unposted_equipment_transaction_command()
        self._set_equipment_transaction_session(None)
        equipment_target.clear_loadout_target(self)
        self._equipment_optimization_pack_items = None
        self._prepare_equipment_optimization(snapshot)

    @staticmethod
    def _temporary_status_clear(snapshot: Snapshot) -> bool:
        player = snapshot.player
        return not any(
            (
                player.blind,
                player.confused,
                player.afraid,
                player.poisoned,
                player.stunned,
                player.cut,
                player.paralyzed,
                player.hallucinated,
            )
        )








    def _current_worn_loadout_confirmed(
        self, snapshot: Snapshot, preparation: object | None
    ) -> bool:
        """Match live snapshot equipment to the disk-backed confirmation."""
        live_carried = OwnedEquipmentCatalog()
        live_carried.refresh_carried(snapshot.inventory, snapshot.equipment)
        current = current_loadout(live_carried.items)
        result = getattr(preparation, "result", None)
        best = getattr(result, "best", None)
        if best is not None and not isinstance(getattr(best, "loadout", None), Loadout):
            return False
        record = self._validated_confirmed_loadout()
        return bool(
            current.item_ids
            and record is not None
            and current.item_ids == record.item_ids
            and self._equipment_optimizer_input_key is not None
            and self._equipment_optimizer_input_key == record.optimizer_input_key
        )

    def _validated_confirmed_loadout(self) -> ConfirmedLoadoutRecord | None:
        if not self._confirmed_loadout_loaded and self._confirmed_loadout_path is not None:
            self._confirmed_loadout = load_confirmed_loadout(self._confirmed_loadout_path)
            self._confirmed_loadout_loaded = True
        return self._confirmed_loadout

    def _record_confirmed_loadout(self, snapshot: Snapshot) -> None:
        live_carried = OwnedEquipmentCatalog()
        live_carried.refresh_carried(snapshot.inventory, snapshot.equipment)
        item_ids = current_loadout(live_carried.items).item_ids
        optimizer_input_key = self._equipment_optimizer_input_key
        if not item_ids or optimizer_input_key is None:
            return
        existing = self._validated_confirmed_loadout()
        if (
            existing is not None
            and existing.item_ids == item_ids
            and existing.optimizer_input_key == optimizer_input_key
        ):
            return
        record = confirmed_loadout_record(item_ids, optimizer_input_key)
        if self._confirmed_loadout_path is None:
            return
        if not save_confirmed_loadout(self._confirmed_loadout_path, record):
            return
        self._confirmed_loadout = record
        self._confirmed_loadout_loaded = True

    def _terminal_equipment_blocker(self, snapshot: Snapshot) -> str | None:
        """Name an unrepairable optimizer block after all town routes are spent."""
        preparation = self._prepare_equipment_optimization(snapshot)
        # R1: a preparation with no target never names a terminal equipment
        # blocker.
        no_target = preparation is not None and any(
            blocker_leaves_no_target(blocker) for blocker in preparation.blockers
        )
        # Equipment work the Home cannot serve this visit is no block (MAINTAINABILITY.md rule 2):
        # it waits for the next visit (_equipment_home_work_deferred) and the town end reads its
        # optional leaf (the worn loadout departs).  n1-a life-546 2026-11-30 11:31: the Home's
        # passes were spent and the town end waited under town:blocked:equipment-home-unavailable
        # 23 times until loop-detected.
        # The required-store evaluation also runs the town terminal
        # transitions (a stock-out installs its restock wait), so it runs
        # before the calibration return exactly as it did before R1.
        if (
            preparation is None
            or self._next_required_store_type(snapshot) is not None
            or no_target
        ):
            return None
        if "no-valid-loadout" in preparation.blockers:
            return "equipment-no-valid-loadout"
        if "incomplete-equipment-catalog" in preparation.blockers:
            return "equipment-incomplete-catalog"
        return None

    def _activate_safe_recall_fallback(
        self, snapshot: Snapshot, unsafe_depth: int, *,
        guardian_bounced_dungeon: int | None = None,
        allow_yeek_cave: bool = False,
    ) -> int | None:
        """Select the deepest entered dungeon below an unsafe destination.

        ``unsafe_depth`` is the arrival depth the caller refused, not
        ``snapshot.recall_depth``.  The two differ whenever the objective's
        destination is not the destination the Word of Recall currently
        points at: the live 2026-09-23 18:23 board refused Angband's 50
        while the scroll still pointed at the Yeek cave's 13, so bounding the
        alternates by the board's own recall depth demanded a landing shallower
        than 12 and rejected every safe dungeon the character had entered.

        ``guardian_bounced_dungeon``: the destination was refused only
        because its landing is a guardian floor the kit cannot pass.  The
        recall would be a guardian bounce, so the choice is the guardian
        valve's (user decision 2026-09-25, 「倒せない階でなければ深くても可」):
        any landing that is not a blocked guardian floor, deeper allowed,
        never the refused dungeon itself.  ``allow_yeek_cave``: the Yeek cave is
        a candidate too (guardian_bounce_fallback, after the pick without it
        and the inn rumor found nothing, supervisor 2026-12-07).
        """
        refused_dive = False
        if guardian_bounced_dungeon is not None:
            alternate = self._pick_alternate_dungeon(
                snapshot, guardian_bounced_dungeon=guardian_bounced_dungeon,
                allow_yeek_cave=allow_yeek_cave,
            )
        else:
            # Owner 2026-11-10 「収まる中で一番深い所へ」: the refused landing was
            # too deep for the kit, so the deepest entered landing below it;
            # 「条件を満たす一番深い所へ」 (n1-b life-365): Angband among them.
            # Both answers together: with an over-extension recorded, the landing
            # is also strictly shallower than the over-extended depth (n1-b
            # life-365: Angband 49 against the over-extended 49 is not).
            # An over-extended depth shallower than the fallback depth floor (owner 2026-11-13
            # 「最新到達-20Fまで」) can bound nothing: the character has since gone on more than
            # 20 floors deeper (n1-b life-411: over-extended at Angband 30, then reached 51; the
            # ceiling 29 under the floor 31 refused every landing).
            ceiling = unsafe_depth - 1
            if (self._last_overextended_depth > 0
                    and self._last_overextended_depth - 1
                    >= fallback_depth_floor.floor(self, snapshot)):
                ceiling = min(ceiling, self._last_overextended_depth - 1)
            alternate = self._pick_alternate_dungeon(
                snapshot,
                max_entry_depth=max(1, ceiling),
                prefer_deepest=True,
                refused_dungeon=self._target_dungeon_id,
            )
            # Owner 2026-11-19, the one exception to angband_hold for a refused Angband landing
            # (survival items or abilities missing): 「この場合だけ城40F付近を許す」.
            # Not for Angband refused for its 96F+ recall depth (angband_hold ``deep_refused``):
            # no landing at all, the town prepares the finale (finale_hold).
            if (alternate is None
                    and not (self._target_dungeon_id == DUNGEON_ANGBAND
                             and angband_hold.deep_refused(self, snapshot))):
                # Owner 2026-11-17 (n1-b life-411) 「想定は城の20Fから潜り城40F付近を探索」, (n1-a
                # life-530) 「49Fに帰還して上り階段を探して適正階層まで行く」: no landing fits, so
                # the Castle (else the Mountain) is explored around 40F wherever it lands.
                alternate = dive_floor.pick_refused(
                    self, snapshot, refused_depth=unsafe_depth)
                refused_dive = alternate is not None
        if alternate is None:
            return None
        self._alternate_dungeon = alternate
        self._alternate_dungeon_reason = (
            "guardian_valve" if guardian_bounced_dungeon is not None
            else "safe_fallback"
        )
        # The Castle's band is held (dive_floor.refused_dive_held).
        if refused_dive:
            dive_floor.bind_refused(self, snapshot, alternate)
        else:
            dive_floor.bind(self, snapshot, alternate)
        self._target_dungeon_id = alternate
        self._target_dungeon_reason = self._alternate_dungeon_reason
        if alternate == DUNGEON_ANGBAND:
            self._rumor_unlock_pending = not snapshot.angband_recall_unlocked
        self._conquest_committed = None
        equipment_target.clear_loadout_target(self)
        return alternate


















    def _target_loadout_known(self) -> bool:
        """Whether the optimizer currently supplies a concrete target loadout."""
        preparation = equipment_target.loadout_target(self)
        if preparation is None:
            return False
        result = getattr(preparation, "result", None)
        best = getattr(result, "best", None)
        return getattr(best, "loadout", None) is not None












    def _is_surplus_digging_tool(self, snapshot: Snapshot, item: InventoryItem) -> bool:
        """Permit weaker duplicate stacks beyond the retained tool choices."""
        if not item.is_digging_tool:
            return False
        if self._disposal_protected_by_identification(item):
            return False
        diggers = [
            candidate
            for candidate in (*snapshot.equipment, *snapshot.inventory)
            if candidate.is_digging_tool
            and not self._equip_blocked_by_identification(candidate)
        ]
        keep = sorted(
            diggers,
            key=self._digging_tool_sale_quality,
            reverse=True,
        )[:2]
        if item.count > 1 and any(
            self._digging_tool_sale_quality(candidate)
            > self._digging_tool_sale_quality(item)
            for candidate in diggers
            if candidate is not item
        ):
            return True
        return all(candidate is not item for candidate in keep)




    @staticmethod
    def _survival_essential(item: InventoryItem) -> bool:
        # Items the bot actively depends on to survive and to get home; these are
        # never shed by the last-resort overflow drop.
        return (
            item.is_recall_scroll
            or item.is_teleport_scroll
            or (
                item.is_potion
                and item.aware
                and item.sval
                in {
                    SV_POTION_CURE_CRITICAL,
                    SV_POTION_SPEED,
                    SV_POTION_HEALING,
                }
            )
            or (item.is_food and item.aware and item.sval >= FOOD_MIN_SVAL)
            or item.is_light
            or item.is_oil
            or item.is_digging_tool
        )

    def _has_town_economic_path(self, item: InventoryItem) -> bool:
        # Keep Home equipment and saleable items out of last-resort destruction.
        # Visiting a store (or exhausting this visit's route) cannot turn an
        # item with positive sale value into something that nobody buys.
        return item.is_equipment or self._is_high_value_book(item) or (
            not item.aware and (item.is_potion or item.is_scroll)
        ) or any(self._store_accepts_sale(store_type, item) for store_type in (
            STORE_GENERAL, STORE_WEAPON, STORE_ARMOURY, STORE_TEMPLE,
            STORE_ALCHEMIST, STORE_MAGIC, STORE_BLACK,
        ))

    @staticmethod
    def _is_high_value_book(item: InventoryItem) -> bool:
        """Third and fourth realm books are valuable town-sale loot."""
        return item.tval in SPELLBOOK_TVALS and item.sval in {2, 3}

    @staticmethod
    def _book_sale_store_type(item: InventoryItem) -> int | None:
        if not HengbotPolicy._is_high_value_book(item):
            return None
        if item.tval in {TVAL_LIFE_BOOK, TVAL_CRUSADE_BOOK}:
            return STORE_TEMPLE
        if item.tval == TVAL_HISSATSU_BOOK:
            return STORE_WEAPON
        return STORE_MAGIC


    def _overflow_disposal_item(self, snapshot: Snapshot) -> InventoryItem | None:
        # A full pack of items no shop buys and the Home will not take strands
        # the bot in town. As a last resort, destroy one such item so a slot
        # always frees; it runs after the productive sale and deposit producers.
        # A known curse is an explicit auto-destroy target first (owner
        # 2026-09-18); items a shop could still buy stay protected (owner
        # 2026-10-04/10: sell first, destroy only what nobody buys).
        cursed = self._first_item(
            snapshot,
            lambda item: self._entire_stack_is_surplus(snapshot, item)
            and self._junk_class(snapshot, item) == "cursed",
        )
        if cursed is not None:
            return cursed
        disposable = self._find_worthless_junk(snapshot) or self._find_disposable_item(snapshot)
        if disposable is not None:
            return disposable
        return self._first_item(
            snapshot,
            # Destroy always removes the whole stack to free one pack slot.
            # A partially surplus stack still contains reserved supplies and
            # therefore cannot be an overflow victim.
            lambda item: self._entire_stack_is_surplus(snapshot, item)
            and not self._item_is_procurement_protected(snapshot, item)
            and not self._survival_essential(item)
            and not self._is_useful_device(item)
            and not self._has_town_economic_path(item)
            and self._item_signature(item) not in self._undestroyable_sigs,
        )


    @staticmethod
    def _item_signature(item: InventoryItem | StoreItem) -> tuple[str, int, int]:
        return item_identity.display_signature(item)

    @staticmethod
    def _home_take_count(snapshot: Snapshot, kind: tuple[int, int]) -> int:
        """The pack's count of a Home take's (tval, sval)."""
        return sum(
            max(1, item.count)
            for item in snapshot.inventory
            if (item.tval, item.sval) == kind
        )

    def _read_key(
        self, snapshot: Snapshot, item: InventoryItem, suffix: str = ""
    ) -> str:
        """Compose a read while retaining the selected scroll's identity."""
        # Owner 2026-11-14 「50F以降のテレポートの条件を厳しくする。」: *Destruction* or the walk to
        # it in place of a Teleportation or Phase Door the 50F+ rule refuses (deep_teleport).
        if (instead := deep_teleport.scroll_substitute(self, snapshot, item)) is not None:
            return instead
        if snapshot.dungeon_level >= DEEP_FLOOR_DEPTH and deep_teleport.is_self_teleport_scroll(item):
            cross_rules.produce(self, cross_rules.DEEP_TELEPORT)  # record only
        if (takeoff := self._anti_teleport_takeoff_key(snapshot, item)) is not None:
            return takeoff
        from hengbot import relocation_means  # import cycle
        if relocation_means.is_absorbed_means(item):
            # The absorbed Teleportation or Recall in the scroll's place: cast under the rung's reason
            # with the suffix me_device_attacks_input answers its prompts for.
            if item.is_recall_scroll:
                return relocation_means.recall_cast(self, snapshot)
            from hengbot import me_absorbed_substitutes
            reason = (self.last_reason or "relocation").removesuffix(me_absorbed_substitutes.CAST_SUFFIX)
            cast = me_absorbed_substitutes.cast(self, snapshot, me_absorbed_substitutes.TELEPORTATION, reason)
            if cast is not None:
                relocation_means.cast_sent(self)  # the shown count is stale until read again
            return cast
        from hengbot import realm_spells
        if not suffix and item.is_recall_scroll and snapshot.dungeon_level == 0 \
                and not snapshot.player.recalling:
            # D22: a surface recall read asks which dungeon (choose_dungeon).
            # Every reader carries the established destination's letter; with
            # none the executor cancels the chooser under a named stop.
            # On the open wilderness the landing chain of the owner's
            # 2026-11-08 rule (「条件を満たす帰還先へ読む」) answers.
            # The caster's Word of Recall asks the same question (realm_spells.recall_means).
            suffix = (self._wilderness_recall_selection(snapshot)
                      if snapshot.on_open_wilderness
                      else self._surface_recall_selection(snapshot)) or ""
        if realm_spells.is_spell_means(item):
            # The caster's spell in an escape, recall, Teleport Level or identification scroll's
            # place (``_escape_scroll``, ``_find_recall_scroll``, ``_teleport_level_item``,
            # ``_find_identification_source``): cast it, the suffix answering the identification's
            # item question or the surface recall's dungeon question.
            return realm_spells.means_cast_key(snapshot, item, suffix)
        if item.is_recall_rod:
            # The dungeon's Rod of Recall in the scroll's place (``_recall_rod_means``).
            return reserved_item_command(self, snapshot, "rod", item)
        composed_item = next(
            (candidate for candidate in snapshot.inventory if candidate.slot == item.slot),
            None,
        )
        self._read_binding = (
            item.tval,
            item.sval,
            item.name,
            item.slot,
            (
                {
                    "tval": composed_item.tval,
                    "sval": composed_item.sval,
                    "name": composed_item.name,
                }
                if composed_item is not None
                else None
            ),
        )
        return self.validate_read_key(snapshot, reserved_item_command(self, snapshot, "read", item, suffix=suffix))

    def validate_read_key(self, snapshot: Snapshot, key: str | None) -> str | None:
        """Rebind a composed read to its intended scroll in the acting snapshot."""
        if key is None or not key.startswith(READ_KEY) or len(key) < 2 or self._read_binding is None:
            return key
        (
            intended_tval,
            intended_sval,
            intended_name,
            composed_letter,
            composed_resolved,
        ) = self._read_binding
        old_letter = key[1]
        suffix = key[2:]
        resolved = next(
            (item for item in snapshot.inventory if item.slot == old_letter), None
        )
        selected = resolved
        if (
            selected is None
            or selected.tval != intended_tval
            or selected.sval != intended_sval
        ):
            selected = next(
                (
                    item
                    for item in snapshot.inventory
                    if item.tval == intended_tval and item.sval == intended_sval
                ),
                None,
            )
        posted_key = reserved_item_command(self, snapshot, "read", selected, suffix=suffix) if selected is not None else WAIT_KEY
        self.read_telemetry = {
            "key": posted_key,
            "letter": selected.slot if selected is not None else None,
            "resolved": (
                {
                    "tval": selected.tval,
                    "sval": selected.sval,
                    "name": selected.name,
                }
                if selected is not None
                else None
            ),
            "intended": {
                "tval": intended_tval,
                "sval": intended_sval,
                "name": intended_name,
            },
            "composed": {
                "letter": composed_letter,
                "resolved": composed_resolved,
            },
        }
        return posted_key

    def _normal_identification_flow_candidate(
        self, item: InventoryItem | StoreItem,
    ) -> bool:
        """Union of carried/worn gear, device and unaware-consumable
        plain-Identify consumers."""
        return (
            self._identification_flow_candidate(item) and not item.known
        ) or (
            item.tval in {TVAL_WAND, TVAL_STAFF, TVAL_ROD} and not item.known
        ) or self._unaware_consumable_awaits_identification(item)

    def _unaware_consumable_awaits_identification(
        self, item: InventoryItem | StoreItem,
    ) -> bool:
        """An unaware potion or scroll the identification flow owns.

        Owner 2026-11-15 「自宅に未鑑定の薬と巻物を溜め込む問題」→「鑑定の
        手段で調べる」: an unaware flavour is identified with the character's
        means (Identify scroll, Staff/Rod of Perception, the Magic-Eater's
        absorbed Identify) wherever it is (pack or Home), and the now-known
        kind is then kept, sold or destroyed by the existing rules.  With no
        means it stays as it is: never sold to learn it, never tried
        (spells-perception.cpp identify_item makes the kind aware; the
        Identify chooser's object_is_not_identified accepts it).  Where
        unaware consumables are sold as they are (``_find_low_level_sale``:
        shallower than 20F, or a scavenging run's haul) the sale keeps them.

        Owner 2026-11-22 「キノコも鑑定する」: an unaware mushroom (the only food with a
        flavour) is identified the same way, so a curing one is eaten when blind or confused
        (status_cure.cure_mushroom).  The low-level sale never sells food, so the depth that
        gives a potion or scroll to that sale does not hold a mushroom back: n1-a life-533
        (2026-11-22, deepest 19F) died blind and confused on Orc Cave 19F with an unknown
        Mushroom of Cure Serious Wounds and an Identify staff carried.
        """
        if item.tval == TVAL_FOOD:
            return not item.aware
        return (
            item.tval in {TVAL_POTION, TVAL_SCROLL}
            and not item.aware
            and not (self._deepest_level < 20 or self._sell_scavenged_consumables)
        )







    @staticmethod
    def _is_ammunition(item: InventoryItem | StoreItem) -> bool:
        return item.tval in {TVAL_SHOT, TVAL_ARROW, TVAL_BOLT}


    def _pending_inventory_item(self, snapshot: Snapshot) -> InventoryItem | None:
        pending_kind = (
            self._home_pending_item[1:]
            if self._home_pending_item is not None
            else None
        )
        if self._home_pending_slot is not None:
            item = next(
                (it for it in snapshot.inventory if it.slot == self._home_pending_slot),
                None,
            )
            if item is not None and (
                self._home_pending_item is None
                or same_memory(self._item_signature(item), self._home_pending_item)
                or (item.tval, item.sval) == pending_kind
            ):
                return item
        if self._home_pending_item is None:
            return None
        item = item_identity.remembered_stack(
            (it for it in snapshot.inventory if it.slot),
            self._home_pending_item, self._item_signature,
        )
        if item is None:
            # Consuming an Identify scroll can shift every later inventory slot,
            # while identification itself changes the item's name/signature.
            # Recover the pending equipment by its stable base kind instead of
            # accepting whichever unrelated item moved into the old slot.
            item = self._first_item(
                snapshot,
                lambda it: it.is_equipment and (it.tval, it.sval) == pending_kind,
            )
        if item is None and same_memory(getattr(
            self, "_home_pending_take_confirmed", None
        ), self._home_pending_item):
            # The take itself was confirmed by the pack's count of its kind
            # (_observe_home_atomic_withdrawal_outside).  A take that merges
            # into a carried stack renames it: the game's ItemEntity::absorb
            # keeps the larger discount and the inscription, so the stored
            # 耐性の薬 {50%引き} became part of the carried 耐性の薬 {75%引き}.
            # Its name proves nothing; the carried stack of the kind is the
            # take.  n1-c life-216 2026-11-18 01:59: the confirmed take was
            # deferred as failed, the Home kept its 78 potions and the next
            # Black Market stopped under
            # town:blocked:home-withdraw-failed-stock-present.
            item = self._first_item(
                snapshot, lambda it: (it.tval, it.sval) == pending_kind,
            )
        if item is not None:
            self._home_pending_slot = item.slot
        return item


    def _reserve_next_identification_source(
        self,
        snapshot: Snapshot,
        target: tuple[str, int, int],
        *,
        full: bool,
    ) -> None:
        reservation = self._identification_source_reservation
        if reservation is not None and reservation.get("target") == target:
            return
        baseline: dict[tuple[str, int, int], int] = {}
        for item in self._identification_source_items(snapshot, full=full):
            signature = self._item_signature(item)
            baseline[signature] = (
                baseline.get(signature, 0) + self._identification_source_units(item)
            )
        self._identification_source_reservation = {
            "target": target,
            "kind": "full" if full else "normal",
            "source": None,
            "state": "awaiting-source",
            "baseline": baseline,
        }

    def _release_identification_source_reservation(
        self, target: tuple[str, int, int] | None = None
    ) -> None:
        reservation = self._identification_source_reservation
        if reservation is None:
            return
        if target is None or reservation.get("target") == target:
            self._identification_source_reservation = None



    @staticmethod
    def _is_useful_device(item: InventoryItem) -> bool:
        return (
            item.tval == TVAL_WAND
            and item.sval in {SV_WAND_STONE_TO_MUD, SV_WAND_TELEPORT_AWAY}
        ) or (
            # A drained Staff of Identify cannot identify anything, so it stops
            # counting as useful — it becomes sale/disposal fodder like any junk.
            item.tval == TVAL_STAFF
            and item.sval == SV_STAFF_IDENTIFY
            and item.charges > 0
        )

    @staticmethod
    def _is_weapon(item: InventoryItem | StoreItem) -> bool:
        # tvals 20-23 (DIGGING, HAFTED, POLEARM, SWORD) are the melee weapon group.
        return item.tval in {20, 21, 22, 23}

    @staticmethod
    def _weapon_is_high_grade(item: InventoryItem | StoreItem) -> bool:
        # 高級品以上: excellent/special pseudo-ID, or a known ego/artifact (equipment_rules).
        return equipment_rules.is_high_grade(item)

    @staticmethod
    def _blocks_teleport(item: InventoryItem | StoreItem) -> bool:
        return TR_NO_TELE in item.known_flags

    def _teleport_blocked_by_equipment(self, snapshot: Snapshot) -> bool:
        """Is teleportation blocked by a worn or wielded NO_TELE item?

        Hengband derives anti-teleportation only from the wielding slots
        (has_anti_tele -> common_cause_flags -> check_equipment_flags over
        INVEN_WIELDING_SLOTS, src/player/player-status-flags.cpp), never from
        carried pack items, so an unequipped NO_TELE item is no departure or
        recall hazard.
        """
        return any(self._blocks_teleport(item) for item in snapshot.equipment)

    def _anti_teleport_takeoff_slot(self, snapshot: Snapshot) -> str | None:
        """The worn NO_TELE piece to take off before a relocation read, or None.

        A worn NO_TELE piece makes the game refuse Teleportation and Phase Door
        (teleport_player_aux, spells-teleport.cpp:286-289) and Teleport Level
        (teleport_level, spells-world.cpp:80-83) with 「不思議な力がテレポートを防いだ！」;
        Word of Recall is not refused.  Owner 2026-11-07 (threat tiers, answer 8)
        「逃げる手段を取り戻すのが先」: in the dungeon a removable piece comes off
        first, then the escape is read.  Not removable: a cursed piece
        (do_cmd_takeoff, cmd-equipment.cpp:372-389).  On a floor an approved quest
        plan runs, the plan decides (answer 11): Q25 wears its piece on purpose
        (quest25_druj_gear) and a no_teleport floor reads no relocation scroll.
        """
        pieces = [item for item in snapshot.equipment if self._blocks_teleport(item)]
        if (
            not pieces
            or snapshot.dungeon_level < 1
            or self.approved_quest_strategy(snapshot.floor_key[2]) is not None
            or any(item.is_cursed for item in pieces)
        ):
            return None
        return pieces[0].slot

    def _relocation_refused(self, snapshot: Snapshot) -> bool:
        """A relocation scroll read now is refused by the game and no take-off lifts it.

        The escape finders answer None then, so a rung falls to its next answer
        instead of reading a scroll the game refuses.
        """
        return (
            self._teleport_blocked_by_equipment(snapshot)
            and self._anti_teleport_takeoff_slot(snapshot) is None
        )

    def _anti_teleport_takeoff_key(
        self, snapshot: Snapshot, item: InventoryItem
    ) -> str | None:
        """Take the anti-teleport piece off in place of reading relocation ``item``.

        Every relocation read goes through here (``_read_key``,
        ``_issue_emergency_consumable`` and the rungs that compose the read
        themselves), so the rung that chose the escape reads it on the next
        decision, once the piece is off.
        """
        if not (item.tval == TVAL_SCROLL and item.sval in RELOCATION_SCROLL_SVALS):
            return None
        slot = self._anti_teleport_takeoff_slot(snapshot)
        if slot is None:
            return None
        key = self._equipment_takeoff(
            snapshot, ANTI_TELEPORT_TAKEOFF_GOAL, EQUIPMENT_SLOT_KEY[slot]
        )
        if key is not None:
            self.last_reason = ANTI_TELEPORT_TAKEOFF_REASON
        return key

    def _equipped_weapon_high_grade(self, snapshot: Snapshot) -> bool:
        weapon = next(
            (it for it in snapshot.equipment if it.slot == "main_hand"), None
        )
        return weapon is not None and self._weapon_is_high_grade(weapon)

    def _weapon_is_inferior(self, item: InventoryItem) -> bool:
        # 上質以下: a melee weapon (not a digging tool, not a bounty remain) we are
        # sure is at most "good" quality. Two ways to be sure it is not secretly an
        # ego/artifact: it is *identified* (known) and turned out mundane, or it is
        # still unidentified but pseudo-sensed as good/average. An identified plain
        # weapon carries NO pseudo_feeling, so also requiring the pseudo tag used to
        # let every mundane +0,+0 spare slip through unsold. Worthless/cursed
        # weapons go down the disposal path instead.
        return (
            self._is_weapon(item)
            and not item.is_digging_tool
            and not getattr(item, "is_bounty", False)  # StoreItem lacks this field
            and not self._weapon_is_high_grade(item)
            and (item.known or item.pseudo_feeling in {"good", "average"})
        )


    def _device_food_reserve_slot(self, snapshot: Snapshot) -> str | None:
        if snapshot.player.food_type != FOOD_TYPE_MANA:
            return None
        from hengbot.magic_eater_devices import staple_food
        staple = staple_food(snapshot)
        if staple is not None:
            return staple.slot
        wands = [item for item in snapshot.inventory if item.tval == TVAL_WAND and item.known]
        if wands:
            return max(wands, key=self._stack_charges).slot
        staffs = [item for item in snapshot.inventory if item.tval == TVAL_STAFF and item.known]
        if staffs:
            return max(staffs, key=self._stack_charges).slot
        return None



    def _request_identification(self, kind: str) -> None:
        if kind == "full" and me_capability.replaced_by_absorbed(
                self, None, (TVAL_SCROLL, SV_SCROLL_STAR_IDENTIFY)):
            # Class 16 serves *Identify* with Powerful Activation, never a scroll.
            return
        if kind == "normal" and self._identification_need != kind:
            # Basic Identify is ordinary Alchemist stock. Re-arm both the coarse
            # attempted latch and the bounded errand plan for newly requested
            # normal-tier work. *Identify* is not sold there, so a full-tier
            # escalation must preserve the exhausted-store latch.
            self._rearm_town_store_for_new_work(STORE_ALCHEMIST)
        self._identification_need = kind






    def _defer_full_identification(self, signature: tuple[str, int, int]) -> None:
        """Defer unavailable *Identify* work without retaining its Home latch."""
        self._defer_identification_candidate(signature, "full-identification-unavailable")
        self._release_identification_source_reservation(signature)
        self._unbuyable_full_identify_sigs.add(signature)
        self._identification_candidate = None
        if self._identification_need == "full":
            self._identification_need = None
        if same_memory(self._home_pending_item, signature):
            self._home_pending_item = None
            self._home_pending_slot = None
            self._home_candidate_waiting = False






    @staticmethod
    def _ring_candidate(item: InventoryItem) -> bool:
        return (
            item.tval == TVAL_RING
            and item.known
            and not item.is_cursed
            and not item.is_broken
            and (
                bool(item.known_flags)
                or item.pval > 0
                or item.to_a > 0
                or item.is_ego
                or item.is_artifact
            )
        )

    @staticmethod
    def _amulet_candidate(item: InventoryItem) -> bool:
        return (
            item.tval == TVAL_AMULET
            and item.known
            and not item.is_cursed
            and not item.is_broken
            and (
                bool(item.known_flags)
                or item.pval > 0
                or item.to_a > 0
                or item.is_ego
                or item.is_artifact
            )
        )





    @claims(ClaimOwner.SURVIVAL)
    def _stat_gain_quaff_key(
        self, snapshot: Snapshot, hostiles: list[MonsterState]
    ) -> str | None:
        # Permanent stat-gain potions (Strength … Charisma, Augmentation) are one-
        # shot upgrades with no downside, so drink any identified one on sight when
        # safe. Never hoard them — a stat point banked in the pack is a stat point
        # not working for us (and pack weight we could shed).
        player = snapshot.player
        if hostiles or player.confused or player.blind:
            return None
        # The owner's table names the potions (consumable_policy.DRINK_AT_ONCE); one
        # that does nothing for this character is surplus, not drunk.
        potion = next(
            (it for it in snapshot.inventory
             if consumable_policy.drunk_now(snapshot, it)),
            None,
        )
        if (potion is not None and snapshot.in_town
                and not self._home_takes_let_drink(self._item_signature(potion))):
            return None
        if potion is not None:
            # Self Knowledge / *Enlightenment* (owner 2026-11-13): the viewer
            # the quaff opens is closed by the input executor.
            self_knowledge = potion.sval in SELF_KNOWLEDGE_POTION_SVALS
            self.last_reason = "stat-gain:self-knowledge" if self_knowledge else "stat-gain:quaff"
            key = reserved_item_command(self, snapshot, "quaff", potion)
            self._offer_execution(
                key, producer="survival", work_id=self.last_reason,
                next_step="survival.quaff-stat-gain",
                arguments=(self._item_signature(potion),),
                expected_effect=("self-knowledge-viewer-closed" if self_knowledge
                                 else "stat-gain-observed"),
            )
            return key
        return None

    def _is_disposable_dominated_armour(
        self, snapshot: Snapshot, candidate: InventoryItem | StoreItem
    ) -> bool:
        """item_need's ``dominated-armour`` ground: disposal-safe under the R1 prune, and
        nothing needs it (equipment review E6)."""
        if candidate.tval == TVAL_BOW:
            return self._is_disposable_dominated_launcher(snapshot, candidate)
        if not class_roles.plays_as_warrior(snapshot.player.class_id):
            return False
        if (
            item_need.needed(self, snapshot, candidate)
            or not candidate.is_equipment
            or not candidate.known
            or candidate.is_cursed
            or candidate.is_broken
            or (item_requires_full_identification(candidate) and not candidate.fully_known)
            or self._equipment_disposal_reserved(snapshot, candidate)
            or not self._equipment_catalog.home_scan_complete
        ):
            return False
        scan_cache = getattr(self, "_disposable_armour_scan_cache", None)
        catalog_owner = self._equipment_catalog
        catalog_fingerprint = (
            id(catalog_owner._carried), id(catalog_owner._home),
            len(catalog_owner._carried), len(catalog_owner._home),
        )
        if (scan_cache is not None and scan_cache[0] is snapshot
                and scan_cache[1] is catalog_owner
                and scan_cache[2] == catalog_fingerprint
                and scan_cache[3] == self._decision_sequence):
            catalog, protected = scan_cache[4], scan_cache[5]
        else:
            catalog = catalog_owner.items
            protected = frozenset(
                owned.id
                for owned in catalog
                if owned.origin == "equipped"
                or owned.item.is_cursed
                or self._equipment_disposal_reserved(snapshot, owned.item)
            )
        candidate_identity = equipment_identity(candidate)
        # Full-Home relief asks this before and after the take. Preserve the
        # dominance proof as the item moves from Home to the pack. It depends
        # only on the immutable catalog and protected IDs, not the candidate.
        # Recheck both inputs so catalog/ownership changes within a decision
        # also invalidate the result (including direct helper callers).
        cached = getattr(self, "_disposable_armour_cache", None)
        if cached is None or cached[:2] != (catalog, protected):
            disposable = disposable_dominated_item_ids(
                catalog, protected, snapshot.player.class_id)
            identities = frozenset(
                equipment_identity(owned.item)
                for owned in catalog
                if owned.id in disposable and owned.origin != "equipped"
            )
            cached = (catalog, protected, identities)
            self._disposable_armour_cache = cached
        return candidate_identity in cached[2]

    @staticmethod
    def _is_plain_gear(item: InventoryItem | StoreItem) -> bool:
        """Identified non-ego melee weapon, launcher or armour.

        #95 slice 1b-1 took the items with no positive bonus; owner Q-A
        (2026-10-22, 「壊す」) adds identified {good} items, so a positive
        modifier no longer keeps a plain item (it is still compared with
        the selected loadout).  An unidentified item stays kept and goes
        through the identify-first flow; feeling-only items (Q-B) are a
        later slice.  Digging tools (tval 20), lights, ammunition and
        jewelry have owners of their own.
        """
        return (
            item.tval in {19, 21, 22, 23, 30, 31, 32, 33, 34, 35, 36, 37, 38}
            and item.known
            and not item.is_ego
            and not item.is_artifact
            and not item.is_cursed
            and not item.is_broken
            and not (item_requires_full_identification(item)
                     and not item.fully_known)
        )

    @staticmethod
    def _plain_gear_armour_slot(item: InventoryItem | StoreItem) -> str | None:
        # slot_for has no shield slot; a shield is compared with the shield
        # the selected loadout holds in its off hand.
        return "shield" if item.tval == 34 else slot_for(item)

    @staticmethod
    def _plain_gear_armour_dominated(
        candidate: OwnedEquipment, reference: OwnedEquipment
    ) -> bool:
        """R1's dominance parts with base AC and to_a folded into one sum."""
        candidate_exact, candidate_vector, candidate_flags = (
            _item_dominance_parts(candidate))
        reference_exact, reference_vector, reference_flags = (
            _item_dominance_parts(reference))

        def folded(vector: tuple[int, ...]) -> tuple[int, ...]:
            return (vector[0], vector[1], vector[2] + vector[3], *vector[4:])

        return (
            candidate_exact == reference_exact
            and candidate_flags.issubset(reference_flags)
            and all(a <= b for a, b in zip(folded(candidate_vector),
                                           folded(reference_vector)))
        )

    def _plain_gear_baseline(self, snapshot: Snapshot) -> dict | None:
        """The selected loadout plain gear is compared with, once per decision.

        Keyed like ``_disposable_armour_scan_cache`` (decision sequence and
        the catalog fingerprint), not by board: the Home relief scans build a
        probe board per ware.  None (everything kept) without the optimizer
        result, a valid calibration or the complete Home catalog.
        """
        catalog_owner = self._equipment_catalog
        key = (
            self._decision_sequence,
            id(equipment_target.loadout_target(self)),
            id(catalog_owner),
            id(catalog_owner._carried), id(catalog_owner._home),
            len(catalog_owner._carried), len(catalog_owner._home),
        )
        cached = getattr(self, "_plain_gear_baseline_cache", None)
        if cached is not None and cached[0] == key:
            return cached[1]
        baseline = self._build_plain_gear_baseline(snapshot)
        self._plain_gear_baseline_cache = (key, baseline)
        return baseline

    def _build_plain_gear_baseline(self, snapshot: Snapshot) -> dict | None:
        if not self._target_loadout_known():
            return None
        loadout = equipment_target.loadout_target(self).result.best.loadout
        catalog_owner = self._equipment_catalog
        if not catalog_owner.home_scan_complete:
            return None
        calibration = self._validated_character_calibration(snapshot)
        if calibration is None:
            return None
        # Every selected item must still be owned as selected: an old
        # loadout naming a sold item, or worn armour whose to_a acid lowered,
        # no longer describes this character (everything kept).
        owned = {equipment_identity(item)
                 for item in (*snapshot.equipment, *snapshot.inventory)}
        owned.update(equipment_identity(entry.item)
                     for entry in catalog_owner._home.values())
        selected = tuple(entry for _, entry in loadout.slots)
        if any(equipment_identity(entry.item) not in owned for entry in selected):
            return None
        armour_tvals = {30, 31, 32, 33, 34, 35, 36, 37, 38}
        armour: dict[str, OwnedEquipment | None] = {}
        for entry in selected:
            if entry.item.tval in armour_tvals:
                armour[self._plain_gear_armour_slot(entry.item)] = (
                    entry if entry.item.known else None)
        # An unidentified worn piece in a slot the loadout leaves empty keeps
        # that whole slot.
        for worn in snapshot.equipment:
            slot = self._plain_gear_armour_slot(worn)
            if worn.tval in armour_tvals and slot not in armour and not worn.known:
                armour[slot] = None
        # Any other empty slot keeps its best plain item (highest total AC).
        keepers: dict[str, OwnedEquipment] = {}
        for entry in catalog_owner.items:
            slot = self._plain_gear_armour_slot(entry.item)
            if (entry.item.tval not in armour_tvals or slot in armour
                    or not self._is_plain_gear(entry.item)):
                continue
            keeper = keepers.get(slot)
            if keeper is None or (
                    entry.item.ac + entry.item.to_a,
                    repr(_loadout_value_signature(entry))) > (
                    keeper.item.ac + keeper.item.to_a,
                    repr(_loadout_value_signature(keeper))):
                keepers[slot] = entry
        armour.update(keepers)
        selected = (*selected, *keepers.values())
        melee_reference = None
        main = loadout.item_at(SLOT_MAIN_HAND)
        # M1: melee plain gear is judged only behind `_find_weapon_sale`'s
        # gate, here applied to the selected main weapon.
        if main is not None and self._weapon_is_high_grade(main.item):
            hands = [main]
            sub = loadout.item_at(SLOT_SUB_HAND)
            if sub is not None and sub.item.tval in {21, 22, 23}:
                hands.append(sub)
            values = [weapon_expected_dps(snapshot, hand.item, 100, calibration)
                      for hand in hands]
            if all(value is not None for value in values):
                # R1's rule: an evaluator flag the selected hands lack keeps
                # the weapon whatever its expected damage.
                parts = [_item_dominance_parts(hand) for hand in hands]
                melee_reference = (min(values), frozenset.intersection(
                    *(exact[4] | flags for exact, _, flags in parts)))
        return {
            "signatures": frozenset(
                _loadout_value_signature(entry) for entry in selected),
            "armour": armour,
            "melee_reference": melee_reference,
            "calibration": calibration,
        }

    def _plain_gear_weapon_dps(
        self, snapshot: Snapshot, item: InventoryItem | StoreItem,
        signature: tuple, calibration,
    ) -> float | None:
        """`weapon_expected_dps`, remembered across decisions per context."""
        context = (
            tuple((worn.slot, equipment_identity(worn))
                  for worn in snapshot.equipment),
            calibration.natural_stats, calibration.base_stats,
            calibration.intrinsic_adjustments,
            snapshot.player.level, snapshot.player.melee_skill,
            snapshot.player.two_weapon_skill,
        )
        memo = getattr(self, "_plain_gear_dps_memo", None)
        if memo is None or memo[0] != context:
            memo = (context, {})
            self._plain_gear_dps_memo = memo
        if signature not in memo[1]:
            memo[1][signature] = weapon_expected_dps(
                snapshot, item, 100, calibration)
        return memo[1][signature]

    def _plain_gear_surplus(
        self, snapshot: Snapshot, item: InventoryItem | StoreItem
    ) -> bool:
        """Is this plain item worse than the optimizer's selected loadout?"""
        baseline = self._plain_gear_baseline(snapshot)
        if baseline is None:
            return False
        owned = OwnedEquipment("plain-gear-probe", item, "pack")
        signature = _loadout_value_signature(owned)
        # A selected item or an empty slot's keeper, and their copies in
        # another stack, stay.
        if signature in baseline["signatures"]:
            return False
        if item.tval == TVAL_BOW:
            return self._is_disposable_dominated_launcher(snapshot, item)
        if item.tval in {21, 22, 23}:
            reference = baseline["melee_reference"]
            if reference is None:
                return False
            exact, _, flags = _item_dominance_parts(owned)
            if not (exact[4] | flags).issubset(reference[1]):
                return False
            value = self._plain_gear_weapon_dps(
                snapshot, item, signature, baseline["calibration"])
            return value is not None and value <= reference[0]
        reference = baseline["armour"].get(self._plain_gear_armour_slot(item))
        if reference is None:
            return False
        # Owner 2026-11-09 「耐性の無い素の防具は不要」: plain armour the
        # optimizer did not select (the selected and keeper signatures returned
        # above) is not needed unless it has a special property the evaluator
        # values (BENEFICIAL_GEAR_FLAGS: resists, sustains, ESP, Free Action,
        # See Invisible, ...; the dominance parts' beneficial set).  The n1-b
        # life-359 rag and robe were shelved because the worn ego body
        # armour's (-1) to-hit outranked their 0 in the dominance comparison.
        if not _item_dominance_parts(owned)[2]:
            return True
        return self._plain_gear_armour_dominated(owned, reference)


    def _begin_pack_dominated_launcher_disposal(
        self, snapshot: Snapshot
    ) -> None:
        """Hand one dominated pack launcher to the normal disposal router."""
        if self._pending_disposal_item is not None:
            return
        candidate = next(
            (
                item
                for item in snapshot.inventory
                if self._is_disposable_dominated_launcher(snapshot, item)
            ),
            None,
        )
        if candidate is None:
            return
        self._pending_disposal_slot = candidate.slot
        self._pending_disposal_item = self._item_signature(candidate)
        self._disposal_store_attempts.clear()



    def _pending_disposal(self, snapshot: Snapshot) -> InventoryItem | None:
        if self._pending_disposal_slot is not None:
            item = next(
                (
                    it
                    for it in snapshot.inventory
                    if it.slot == self._pending_disposal_slot
                ),
                None,
            )
            if (
                item is not None
                and self._pending_disposal_item is not None
                and same_memory(self._item_signature(item), self._pending_disposal_item)
            ):
                return item
        if self._pending_disposal_item is None:
            return None
        item = item_identity.remembered_stack(
            (it for it in snapshot.inventory if it.slot),
            self._pending_disposal_item, self._item_signature,
        )
        if item is not None:
            self._pending_disposal_slot = item.slot
        return item

    def _home_candidate_waiting_stale(
        self, snapshot: Snapshot | None = None
    ) -> bool:
        """Whether the Home latch has no owner or executable scan this visit (pure).

        The departure gate's ``home_candidate_resolved`` reads this as well as the release:
        the observation re-arms the latch on every town board while Home holds an Identify
        scroll (``_home_identification_candidate_pending``), and the town key releases it
        only when it runs.  A gate read before the release (the store page's purchase
        selector) answered "unresolved" while the planner, reading after it, answered
        "resolved" (n1-a life-535 2026-11-22 16:44).
        """
        return bool(
            self._home_pending_item is None
            and not self._home_pending_batch
            and not self._home_batch_review_items
            and self._home_atomic_withdraw_pending is None
            and self._identification_need is None
            # A filed Home identification take is the latch's owner.
            and not (
                self._home_errand.active
                and self._home_errand.request is not None
                and self._home_errand.request.purpose == "identification-catalog"
            )
            and (
                self._equipment_catalog.home_scan_complete
                or (
                    snapshot is not None
                    and not self._home_catalog_routable(snapshot)
                )
            )
        )

    def _release_stale_home_candidate_waiting(
        self, snapshot: Snapshot | None = None
    ) -> None:
        """Release a Home latch with no owner or executable scan this visit."""
        if self._home_candidate_waiting and self._home_candidate_waiting_stale(snapshot):
            # 2026-07-28/29: a consumed candidate or an exhausted Home pass can
            # leave this visit-scoped latch with no claim capable of clearing it.
            self._home_candidate_waiting = False

    def _clear_pending_disposal(self) -> None:
        self._pending_disposal_slot = None
        self._pending_disposal_item = None
        self._disposal_store_attempts.clear()
        self._destroy_pending = False
        self._destroy_attempts = 0
        self._release_stale_home_candidate_waiting()






    def _effective_mining_run_target(self) -> int:
        if getattr(self, "_supply_stockout_gold_target", None) is not None:
            return 1
        return self._planned_mining_runs or MINING_RUNS_PER_SET

    def _activate_partial_mining_plan(self, snapshot: Snapshot) -> bool:
        """Use the mining runs supported by detection scrolls already carried."""
        remaining_cap = max(
            0, MINING_RUNS_PER_SET - self._mining_runs_completed
        )
        additional_runs = min(
            remaining_cap,
            self._count_treasure_detection_scrolls(snapshot),
        )
        if additional_runs < 1:
            return False
        planned_total = self._mining_runs_completed + additional_runs
        if planned_total >= self._effective_mining_run_target():
            return False
        self._planned_mining_runs = planned_total
        self._identify_staff_mining_plan = False
        self._recall_stockout_mining_plan = False
        self._fundraising_mode = "mine"
        return True





    def _observe_restock_supplier_page(self, snapshot: Snapshot) -> None:
        """Record a recall recheck only when the observed shelf is empty."""
        store = snapshot.store
        waiting_for = self._town_restock_waiting_for
        if not waiting_for or store is None or store.store_type not in waiting_for:
            return
        if restock_wait.recall_wait_installed(self):
            if not restock_wait.recall_wait_admissible(self, snapshot):
                # Price (or the pack, the weight), not turnover, is the blocker: the
                # cycle ends and the town end answers on the next board (restock_wait).
                # Until 2026-12-03 a price above the gold opened a one-run mining set
                # here (fundraising cause recall-price) whatever the recall carried and
                # whether a digger could be had: n1-b life-427 held 9 scrolls, could not
                # buy a digger and waited for one until town:blocked:stage-deadline:buy.
                restock_wait.drop_wait(self)
            elif not any(item.tval == TVAL_SCROLL and item.sval == SV_SCROLL_WORD_OF_RECALL
                         for item in store.items):
                self._town_restock_rechecked.add(store.store_type)
        elif self._next_purchase(snapshot) is None:
            self._town_restock_rechecked.add(store.store_type)

    def _restock_wait_reason(self, snapshot: Snapshot) -> str:
        stores = self._town_restock_waiting_for
        store_name = (
            STORE_RESTOCK_REASON_NAMES.get(stores[0], str(stores[0]))
            if stores
            else "unknown"
        )
        missing = None
        if self._fundraising_mode in {"prepare", "mine", "scavenge"}:
            if STORE_GENERAL in stores and not self._has_digging_tool(snapshot):
                missing = "digging-tool"
            elif (
                STORE_ALCHEMIST in stores
                and self._count_treasure_detection_scrolls(snapshot)
                < self._mining_detection_scroll_target(snapshot)
            ):
                missing = "treasure-detection"
            elif STORE_GENERAL in stores and not self._fundraising_light_ready(snapshot):
                missing = "oil-light"
        suffix = f":{missing}" if missing is not None else ""
        return f"town:wait-restock:{store_name}{suffix}"


    def _recall_restock_key(self, snapshot: Snapshot) -> str:
        """Pass time locally, then re-observe both recall suppliers.

        Only while the wait can end in a purchase the departure needs
        (restock_wait ``recall_wait_admissible``); otherwise the town end answers
        (n1-b life-427 2026-12-03 07:02, town:blocked:stage-deadline:buy).
        """
        if not restock_wait.recall_wait_admissible(self, snapshot):
            return restock_wait.unwaitable_key(self, snapshot)
        recall_stores = restock_wait.RECALL_STORES
        if (
            self._town_restock_wait_until is None
            and all(store in self._town_restock_rechecked for store in recall_stores)
        ):
            self._town_restock_waiting_for = ()
            stocked_stores = []
            for store_type in recall_stores:
                remembered = getattr(
                    self, "_town_supplier_stock", {}
                ).get(store_type)
                # Stocked = a Recall the composer pays for (``purchase_funded``: the gold above
                # the Outpost return fare), in a shop no route has settled this visit (n1-b
                # life-424 2026-11-29: 227 against 725 gold read as stocked with a 500 fare).
                if remembered is not None and not self._store_settled_for_visit(
                        store_type, snapshot) and any(
                        item.tval == TVAL_SCROLL
                        and item.sval == SV_SCROLL_WORD_OF_RECALL
                        and purchase_funded(self, snapshot, item, 1)
                        for item in remembered.items
                ):
                    stocked_stores.append(store_type)
                    self._town_store_attempted.pop(store_type, None)
                    self._town_visit_ledger.nonhome_attempted_without_effect.pop(
                        store_type, None)
            if stocked_stores:
                return self._released_restock_store_key(
                    snapshot, tuple(stocked_stores)
                )
            if not self._food_ready(snapshot):
                return self._released_restock_store_key(snapshot, recall_stores)
            # Owner 2026-11-17 「他の町に買いに行く。」: another town's suppliers
            # before the time-pass, while a town is left to try.
            if recall_stockout_travel.start(self, snapshot):
                travel = self._town_producer_entry(
                    "_cross_town_shopping_key",
                    lambda: self._cross_town_shopping_key(snapshot), family="cross-town")
                if travel is not None:
                    self._town_restock_rechecked.difference_update(recall_stores)
                    self._town_restock_wait_until = None
                    return travel
            # Prefer exactly one safely gated Yeek Cave 1F mining run.  Start
            # in preparation mode so the ordinary Home/shop owners can fetch
            # an owned kit instead of requiring it to be carried already.
            owned_kit = (
                self._has_withdrawable_digging_tool(snapshot)
                and self._has_withdrawable_treasure_detection(snapshot)
            )
            # A visit that closed a mining set it could not complete opens none again
            # (town_end_mining ``closed_unfinishable``, as force_visit_departure reads it).
            if owned_kit and not closed_unfinishable(self) and fundraising_route.open_set(
                    self, snapshot, fundraising_route.RECALL_STOCKOUT):
                self._planned_mining_runs = 1
                self._identify_staff_mining_plan = False
                self._recall_stockout_mining_plan = True
                self._mining_runs_completed = 0
                self._town_restock_rechecked.difference_update(recall_stores)
                self._town_store_attempted.clear()
                self._retire_town_errand_plan_for_rebuild()
                self.last_reason = "town:recall-stockout-mining"
                return WAIT_KEY
            self._town_restock_rechecked.difference_update(recall_stores)
            self._town_restock_wait_until = None
        released_store = self._retry_after_store_restock(
            snapshot, recall_stores, ware=restock_wait.RECALL)
        if released_store is not None:
            return self._released_restock_store_key(snapshot, recall_stores)
        self.last_reason = self._restock_wait_reason(snapshot)
        self._town_restock_last_wait_turn = snapshot.turn
        return RESTOCK_WAIT_MACRO

    def _start_unobtainable_recall_stockout_mining(
        self, snapshot: Snapshot
    ) -> bool:
        """Both suppliers disproved: another town's, else the one-run wait flow.

        Owner 2026-11-17 「他の町に買いに行く。」: the cross-town circuit
        (recall_stockout_travel) when a town is left to try; the one-run
        time-pass below only when none is.
        """
        if self._fundraising_mode in {"prepare", "mine", "scavenge"}:
            return False
        if recall_stockout_travel.leg_chosen_here(self, snapshot):
            return False
        if (
            not self._recall_stockout_persists(snapshot)
            or not self._food_ready(snapshot)
        ):
            return False
        if recall_stockout_travel.start(self, snapshot):
            self._town_restock_waiting_for = ()
            self._town_restock_wait_until = None
            self._town_restock_rechecked.difference_update(
                (STORE_TEMPLE, STORE_ALCHEMIST)
            )
            return True
        if not fundraising_route.open_set(self, snapshot, fundraising_route.RECALL_STOCKOUT):
            return False
        self._planned_mining_runs = 1
        self._identify_staff_mining_plan = False
        self._recall_stockout_mining_plan = True
        self._mining_runs_completed = 0
        self._town_restock_waiting_for = ()
        self._town_restock_wait_until = None
        self._town_store_attempted.clear()
        self._town_restock_rechecked.difference_update(
            (STORE_TEMPLE, STORE_ALCHEMIST)
        )
        self._cross_town_shopping = None
        self._retire_town_errand_plan_for_rebuild()
        return True

    def _recall_stockout_persists(self, snapshot: Snapshot) -> bool:
        """Whether recall is short for departure with no actionable supplier.

        Judged against the ordinary (non-fundraising) departure requirement:
        the one-run time-pass itself reshapes the in-run recall requirement
        (zero while mining), which is not the shortage it waits out.
        """
        with self._outside_fundraising():
            recall = self._supply_ledger(snapshot, self._planned_depth())["recall"]
        if recall.count >= recall.required_departure:
            return False
        if STORE_HOME not in recall.stores:
            return not recall.obtainable
        # Home holds scrolls: a supplier only when they cover the shortage.
        # The time-pass's own trip stows the carried scrolls in Home (zero
        # recall target while mining); counting them as a supplier ended the
        # run at the gold target, and the withdrawal brought the same
        # shortage back (n1-a life-508, 2026-11-11 00:40).
        # The rods count once across the pack and Home (_recall_supply_units).
        # A Home rod no visit can take (deferred) is no means.
        units = self._recall_supply_units([*snapshot.inventory, *(
            item for item in self._home_knowledge_items
            if not (item.is_recall_rod
                    and self._item_signature(item) in self._deferred_home_items))])
        if units >= recall.required_departure:
            return False
        return not self._supply_store_obtainable(
            snapshot, "recall", SUPPLY_STORES["recall"])


    def _identify_staff_procurement_impossible(self, snapshot: Snapshot) -> bool:
        """Whether both local, ordered Identify-staff suppliers are exhausted.

        Not while this visit's waiver departs without the staff (departure_leaf_classes
        ``waived_for_visit``): a mining run makes no pack room (town_pack_headroom
        ``waive_pack_refused_leaf``, n1-a life-546 2026-11-30 07:14).
        """
        from hengbot.departure_leaf_classes import waived_for_visit
        if (getattr(self, "_identify_staff_mining_plan", False)
                or "identify_staff_ready" in waived_for_visit(self)):
            return False
        return self._identify_staff_unbuyable(snapshot)

    def _identify_staff_unbuyable(self, snapshot: Snapshot) -> bool:
        """Whether Home and every supplier tried this visit hold no staff that helps and that this
        visit's composer takes or buys (``_home_take_composable``, ``_shelf_row_composable``)."""
        if (
            not self._home_knowledge_current
            and not self._town_store_blocked_under_applicable_bound(STORE_HOME, need="identify-staff")
        ):
            return False
        # User 2026-10-03: at most STAFF_IDENTIFY_MAX_COUNT carried staves, so
        # Home helps only up to the fullest four staves of pack plus Home.
        per_staff_charges = [
            max(0, item.charges)
            for item in (
                *(
                    it for it in snapshot.inventory
                    if it.tval == TVAL_STAFF
                    and it.aware
                    and it.sval == SV_STAFF_IDENTIFY
                ),
                *(
                    it for it in self._home_knowledge_items
                    if it.tval == TVAL_STAFF
                    and it.aware
                    and it.known
                    and it.sval == SV_STAFF_IDENTIFY
                    # A Home staff the composer refuses this visit (the pack's reserve, the
                    # weight) is no supplier (``_home_take_composable``, coordinator 2026-11-30).
                    and self._home_take_composable(snapshot, it)
                ),
            )
            for _ in range(max(1, item.count))
        ]
        reachable = sum(
            sorted(per_staff_charges, reverse=True)[:STAFF_IDENTIFY_MAX_COUNT]
        )
        if (
            self._home_knowledge_current
            and reachable >= STAFF_IDENTIFY_MIN_CHARGES
        ):
            return False
        # Judge the shelf on the same current-town pages the identify-staff
        # need registry routes to: a remembered page without this town's
        # observation has no owner, so it cannot keep procurement "possible"
        # (#76: an earlier 936-gold Magic page held off the stockout run).
        supplier_pages = {
            page.store_type: page
            for page in self._identify_staff_offer_pages(snapshot)
        }
        if any(
            any(
                item.tval == TVAL_STAFF
                and item.sval == SV_STAFF_IDENTIFY
                and self._shelf_row_composable(snapshot, item)
                # At the four-staff cap a shelf staff is a supplier only when
                # it is fuller than the emptiest carried one (the swap).
                and self._identify_staff_acquisition_worthwhile(
                    snapshot, max(item.charges, item.pval)
                )
                for item in page.items
            )
            for store_type in (STORE_MAGIC, STORE_BLACK)
            if (page := supplier_pages.get(store_type)) is not None
        ):
            return False
        # A supplier the need registry skips on its earlier shelf (the restock
        # window) is tried as well: n1-a life-453 (2026-11-01 00:57) waited
        # for a Black Market stop no owner would make and stopped.
        observed_suppliers = set(supplier_pages)
        return all(
            store_type in observed_suppliers
            or self._shelf_stop_tried(snapshot, store_type, "identify-staff")
            for store_type in (STORE_MAGIC, STORE_BLACK)
        )

    @claims(ClaimOwner.FUNDRAISING)
    def _identify_staff_stockout_key(self, snapshot: Snapshot) -> str | None:
        """Pass one Yeek Cave 1F mining run, then retry Home and Magic.

        None when no mining set opens (fundraising_route ``open_set``: the stay's runs could not
        wield their digger, unwieldable_digger): the board goes on to the town's other owners
        and the town end."""
        if not fundraising_route.open_set(
                self, snapshot, fundraising_route.IDENTIFY_STAFF_STOCKOUT):
            return None
        self._planned_mining_runs = 1
        self._identify_staff_mining_plan = True
        self._recall_stockout_mining_plan = False
        self._mining_runs_completed = 0
        self._town_store_attempted.clear()
        self._retire_town_errand_plan_for_rebuild()
        # n1-a life-512 (2026-11-12 07:20): the visit had spent Home's pass
        # bound before the set opened, with the run's diggers and detection on
        # Home's shelf.  The blocked Home hid the kit claim, prepare refused
        # (no digger, no detection), the open set made the town end a stop
        # under town:blocked:survival:identify_staff_ready.  The set's kit is
        # new work for Home, as for the other one-run sets (release_home_for_kit).
        release_home_for_kit(self, snapshot)
        self.last_reason = "town:identify-staff-stockout-mining"
        self._offer_execution(
            WAIT_KEY, producer="fundraising",
            work_id="fundraise:identify-staff-stockout",
            next_step="fundraising.prepare-one-mining-run",
            expected_effect="identify-staff-suppliers-rearmed",
        )
        return WAIT_KEY


    def _candidate_need(
        self,
        snapshot: Snapshot,
        category: str,
        ordering_class: str,
        occurrence: int,
    ) -> TownNeed | None:
        evaluated_snapshot = getattr(
            self, "_town_need_evaluation_snapshot", None
        )
        evaluated_candidates = getattr(
            self, "_town_need_evaluation_candidates", None
        )
        candidates = (
            evaluated_candidates
            if evaluated_snapshot is snapshot and evaluated_candidates is not None
            else claim_candidate_memo(
                self, snapshot,
                lambda: self._town_need_candidates(snapshot),
            )
        )
        matches = [
            need
            for need in candidates
            if need.category == category and need.ordering_class == ordering_class
        ]
        return matches[occurrence] if occurrence < len(matches) else None



    def _retire_actionless_equipment_failure(self, snapshot: Snapshot) -> bool:
        """Release a failed optimizer latch that has no in-town clearing owner."""
        if ((self.last_reason or "").startswith("equipment-transaction:")
                and not self._equipment_home_full_refused_this_visit()):
            return False
        preparation = equipment_target.loadout_target(self)
        home_full_equipment_closed = bool(
            self._equipment_home_full_refused_this_visit()
            and self._equipment_failure_unexecutable_this_visit(
                snapshot, preparation, require_confirmed=False)
            and not self._equipment_transaction_owned_items
            and not self._equipment_transaction_restoring
            and not self._equipment_transaction_restore_remainder
            and not self._equipment_transaction_restore_terminal
            and self._equipment_transaction_posted_catalog_update is None
            and self._optional_failure_current_loadout(snapshot, preparation)
        )
        if (not home_full_equipment_closed
                and not self._safe_optional_equipment_failure_departure(snapshot, preparation)):
            return False
        # Close the impossible equipment owner even while another Home owner
        # settles its operation. Staging is evidence only: the existing final
        # posting check still requires settled Home operations, the same worn
        # kit, and every ability at the actual entry/recall destination.
        self._stage_optional_equipment_failure_departure(
            snapshot, self._equipment_departure_destination_depth(snapshot))
        live_carried = OwnedEquipmentCatalog()
        live_carried.refresh_carried(snapshot.inventory, snapshot.equipment)
        self._equipment_retired_worn_item_ids = current_loadout(
            live_carried.items
        ).item_ids
        self._equipment_transaction_failed_items.clear()
        self._equipment_quarantine_second_chance_ids.clear()
        self._equipment_quarantine_readmitted_ids = ()
        equipment_target.set_unsearched_loadout_target(self, replace(
            preparation, blockers=()
        ))
        # Home-full equipment has its own impossible-work record. Let another
        # live owner (notably overload) retain its ordinary progress/stop path.
        self._town_liveness_claim_retired = not self._equipment_home_full_refused_this_visit()
        return True














    @staticmethod
    def _town_observable_effect_state(snapshot: Snapshot) -> tuple[object, ...]:
        """Project durable refusal evidence; ignore turn passage and walking."""
        workflow = HengbotPolicy._town_workflow_progress_state(snapshot)
        return (workflow[0], tuple(snapshot.messages), *workflow[1:])

    def _refresh_nonhome_effect_refusals(self, snapshot: Snapshot) -> None:
        """Release a refused route only after the game exposes different state."""
        state = self._town_observable_effect_state(snapshot)
        pending = self._town_visit_ledger.pending_nonhome_effect_observation
        if snapshot.store is None:
            for store_type in tuple(pending):
                self._town_visit_ledger.nonhome_attempted_without_effect[
                    store_type
                ] = state
                pending.discard(store_type)
        refused = self._town_visit_ledger.nonhome_attempted_without_effect
        for store_type, previous in tuple(refused.items()):
            if previous != state:
                refused.pop(store_type, None)









    def _remember_departure_price(
        self, category: str, price: int, units: int = 1
    ) -> None:
        if price <= 0 or units <= 0:
            return
        previous = self._observed_departure_prices.get(category)
        if previous is None or price * previous[1] < previous[0] * units:
            self._observed_departure_prices[category] = (price, units)

    def _observe_departure_prices(self, snapshot: Snapshot) -> None:
        """Retain only emitter-observed prices usable by the expedition gate."""
        store = snapshot.store
        if store is None:
            return
        for item in store.items:
            if item.is_recall_scroll:
                self._remember_departure_price("recall", item.price)
            if item.is_teleport_scroll:
                self._remember_departure_price("teleport", item.price)
            if item.tval == TVAL_POTION and item.sval == SV_POTION_CURE_CRITICAL:
                self._remember_departure_price("cure-critical", item.price)
            if item.is_oil:
                self._remember_departure_price("oil", item.price)
            if item.tval == TVAL_FOOD and item.sval >= FOOD_MIN_SVAL:
                self._remember_departure_price("food", item.price)
            if item.tval == TVAL_SCROLL and item.sval == SV_SCROLL_IDENTIFY:
                self._remember_departure_price(
                    "identification-source:normal", item.price
                )
            if item.tval == TVAL_SCROLL and item.sval == SV_SCROLL_STAR_IDENTIFY:
                self._remember_departure_price(
                    "identification-source:full", item.price
                )
            if item.tval == TVAL_STAFF and item.sval == SV_STAFF_IDENTIFY:
                charges = max(1, item.pval)
                self._remember_departure_price("identify-staff", item.price, charges)
            if (
                item.tval in {TVAL_WAND, TVAL_STAFF}
                and item.pval > 0
                and not (item.tval == TVAL_STAFF and item.sval == SV_STAFF_IDENTIFY)
            ):
                # Mana users' food stock is measured in charges and distinct
                # devices. Store prices are per item; pval is the stack's total
                # charges, so retain a per-device charge yield for the reserve.
                self._remember_departure_price(
                    "food", item.price, max(1, item.pval // max(1, item.count))
                )
            if item.tval == TVAL_LITE and item.sval in {
                SV_LITE_TORCH,
                SV_LITE_LANTERN,
            }:
                self._remember_departure_price("light", item.price)
            if item.tval == TVAL_SCROLL and item.sval == SV_SCROLL_REMOVE_CURSE:
                self._remember_departure_price("remove-curse", item.price)
            if item.tval == TVAL_SCROLL and item.sval == SV_SCROLL_STAR_REMOVE_CURSE:
                self._remember_departure_price("star-remove-curse", item.price)
                self._remember_departure_price("remove-curse", item.price)
            for stat, sval in RESTORE_POTION_SVAL_BY_STAT.items():
                if item.tval == TVAL_POTION and item.sval == sval:
                    self._remember_departure_price(
                        f"stat-restore:{stat}", item.price
                    )
        self._observe_cross_town_shelf(snapshot)









    def _carried_full_identify_targets(
        self, snapshot: Snapshot
    ) -> list[InventoryItem]:
        return [
            item
            for item in (*snapshot.inventory, *snapshot.equipment)
            if item.known
            and self._item_signature(item) not in self._deferred_home_items
            and item_requires_full_identification(item)
            and not item.fully_known
            and not best_case_gear.sold_unread(self, item)
        ]


    def _finish_morivant_full_identify(self) -> None:
        expedition = self._morivant_full_identify
        if expedition is None:
            return
        self._morivant_full_identify_attempted.add(expedition.target_signatures)
        expedition_targets = MemorySignatures(expedition.home_target_signatures)
        if self._home_pending_item in expedition_targets:
            self._home_pending_item = None
        self._home_pending_batch = MemorySignatureList(
            signature for signature in self._home_pending_batch
            if signature not in expedition_targets
        )
        self._home_candidate_waiting = False
        self._morivant_full_identify = None




    def _defer_identification_for_conquest(self, snapshot: Snapshot) -> None:
        """Keep unavailable identification from blocking a viable guardian run."""
        pending = self._pending_inventory_item(snapshot)
        if pending is not None:
            signature = self._item_signature(pending)
            self._defer_identification_candidate(signature, "full-identify-source-unavailable")
            self._unbuyable_full_identify_sigs.add(signature)
        elif self._identification_candidate is not None:
            self._defer_identification_candidate(
                self._identification_candidate, "identify-candidate-source-unavailable"
            )
            self._unbuyable_full_identify_sigs.add(
                self._identification_candidate
            )
        elif self._device_identification_candidate is not None:
            self._deferred_device_items.add(self._device_identification_candidate)
        self._home_pending_item = None
        self._home_pending_slot = None
        self._identification_need = None
        self._identification_candidate = None
        self._device_identification_candidate = None
        self._home_candidate_waiting = False

    def _opening_q34_holds_fundraising(self, snapshot: Snapshot) -> bool:
        """Whether the opening Q34 still buys its torches (no mining set)."""
        return (self._opening_q34_active(snapshot)
                and self._opening_q34_torch_shortage(snapshot) > 0)

    def _start_fundraising(
        self, snapshot: Snapshot, cause: str = fundraising_route.DEPARTURE_SHORTAGE,
    ) -> bool:
        """Open the poverty set (gold under FUNDRAISING_START_GOLD) for ``cause``.

        False also when ``cause`` dives for the gold (fundraising_route, owner 2026-11-25
        「帰還の深さ50F以上なら潜る」): no set opened, the caller's other remedies go on.  Every
        caller in the policy names its cause (scripts/fundraising_route_lint.py)."""
        if self._fundraising_mode in {"prepare", "mine", "scavenge"}:
            return True
        if self._opening_q34_holds_fundraising(snapshot):
            return False
        if snapshot.player.gold >= FUNDRAISING_START_GOLD:
            return False
        if home_cash_sale.pending(self, snapshot):
            # Owner 2026-11-18 「自宅に大量の換金用アイテムがあるので先に売る」: Home's
            # cash wares are sold first (the junk sweep); mining only if still poor.
            return False
        if not fundraising_route.open_set(self, snapshot, cause):
            return False
        self._planned_mining_runs = None
        self._identify_staff_mining_plan = False
        self._recall_stockout_mining_plan = False
        self._no_safe_destination_set = False
        self._town_store_attempted.clear()
        return True

    def _restart_fundraising_for_unaffordable_departure(
        self, snapshot: Snapshot
    ) -> bool:
        """Reopen mining preparation after an exhausted unaffordable shortage.

        The ordinary supply ledger is evaluated with fundraising mode cleared,
        so this cannot mistake a mining-specific relaxed target for a town
        departure shortage.  It deliberately leaves the run counter intact;
        food and return-ticket requirements still decide whether another trip
        can leave town.  A mining trip that passes its own gates
        (``_mining_departure_ready``) is not reopened: the ordinary shortage
        is what the trip's gold pays for on the next return.
        """
        if (
            not snapshot.in_town
            or self._fundraising_mode != "mine"
            or snapshot.player.gold >= FUNDRAISING_START_GOLD
            or getattr(self, "_equipment_transaction_owned_items", ())
            or getattr(self, "_equipment_transaction_session", None) is not None
            or self._home_atomic_withdraw_pending is not None
            or self._home_atomic_deposit_pending is not None
        ):
            return False
        plan = getattr(self, "_town_errand_plan", None)
        if plan is None or plan.index < len(plan.stops):
            return False
        with self._outside_fundraising():
            ledger = self._supply_ledger(snapshot, self._planned_depth())
        if not any(
            status.count < status.required_departure and not status.obtainable
            for status in ledger.values()
        ):
            return False
        if self._mining_departure_ready(snapshot):
            # Owner 2026-11-01 「採掘の要求品が優先」: a mining trip whose own
            # gates pass leaves; what only the ordinary departure needs waits
            # for the next return instead of reopening preparation.
            return False
        self._fundraising_mode = "prepare"
        self._town_store_attempted.clear()
        self._retire_town_errand_plan_for_rebuild()
        return True

    def _start_no_safe_destination_fundraising(
        self, snapshot: Snapshot, destination_depth: int, *,
        any_missing: bool = False, guardian_bounce: bool = False,
    ) -> bool:
        """Enter the ordinary fundraising set when no recall landing is safe.

        USER DECISION 2026-10-02 17:4x (no-safe-recall-fundraise-and-quests):
        「帰還先が全部条件不足の時は止めず ... イークの洞穴へ歩いて資金稼ぎ ...
        必要な能力の条件は緩めない」.  A ready fixed quest is chosen before
        this point (``_fixed_quest_key#2`` runs before ``_town_special_key``).

        It enters the same ``prepare`` set ``_start_fundraising`` opens, only
        without its poverty threshold.  USER DECISION 2026-10-19 (「金額に
        関係なく資金稼ぎ」): it opens whatever the gold, and the set is exempt
        from the gold set-end (``_end_fundraising_set_at_gold_target``); it
        ends by the ordinary run count (``_no_safe_destination_set``).  Only
        equipment abilities qualify: the *Destruction*, speed and max HP (2026-12-20)
        gates are not answered by gold.

        ``any_missing``: the recall-target depth gate, after the unsafe-recall
        fallback found no entered landing that meets the depth requirements.
        Owner 2026-11-10 (n1-b life-365, Castle 51 lacking *Destruction* and
        telepathy, three town:blocked stops in a row and retired):
        「どこも満たさなければ資金集め」 -- whatever ability is missing.

        ``guardian_bounce``: the landing is a guardian floor the kit cannot pass
        and no other landing, Yeek cave included, takes the character
        (guardian_bounce_fallback, supervisor 2026-12-07); no ability need be
        missing.
        """
        if self._fundraising_mode in {"prepare", "mine", "scavenge"}:
            return False
        missing = self._missing_required_abilities(snapshot, destination_depth, owned=True)
        if not guardian_bounce and (not missing or (
            not any_missing
            and missing & {DESTRUCTION_GATE_LABEL, *SPEED_GATE_LABELS, MAX_HP_GATE_LABEL}
        )):
            return False
        if self._opening_q34_active(snapshot):
            return False
        if not fundraising_route.open_set(self, snapshot, fundraising_route.NO_SAFE_DESTINATION):
            return False
        self._no_safe_destination_set = True
        self._planned_mining_runs = None
        self._identify_staff_mining_plan = False
        self._recall_stockout_mining_plan = False
        self._town_store_attempted.clear()
        self._retire_town_errand_plan_for_rebuild()
        release_home_for_kit(self, snapshot)
        return True

    def _start_identification_fundraising(self, snapshot: Snapshot) -> bool:
        """Enter fundraising to reach the post-mining Home-identification retry.

        The completed mining trip is the user-approved retry boundary that
        re-arms Home gear stranded in _processed_home_items. This fires only for
        that recoverable deadlock (see _identification_deadlock_recoverable) and
        only once every ordinary town errand is exhausted, so a routine visit is
        never diverted into mining.
        """
        if not self._identification_deadlock_recoverable(snapshot):
            return False
        if not fundraising_route.open_set(self, snapshot, fundraising_route.IDENTIFICATION_RETRY):
            return False
        self._planned_mining_runs = None
        self._identify_staff_mining_plan = False
        self._recall_stockout_mining_plan = False
        self._town_store_attempted.clear()
        return True

    def _retry_processed_home_identification(self, snapshot: Snapshot) -> bool:
        """Re-arm one exhausted Home-identification pass when mining is a no-op.

        The mining retry driver cannot run at or above its gold target.  In that
        state, an incomplete Home item already marked as processed otherwise
        leaves the equipment departure gate false with no remaining town errand.
        Permit one direct retry per item and town visit; a second failure becomes
        a visible terminal equipment blocker instead of town wandering.
        """
        if snapshot.player.gold < FUNDRAISING_GOLD_TARGET:
            return False
        preparation = self._prepare_equipment_optimization(snapshot)
        if (
            preparation is None
            or preparation.result is None
            or "incomplete-equipment-catalog" not in preparation.blockers
        ):
            return False
        catalog = {owned.id: owned for owned in self._equipment_catalog.items}
        signatures: set[tuple[str, int, int]] = set()
        for item_id in preparation.result.incomplete_item_ids:
            owned = catalog.get(item_id)
            if owned is None or owned.origin != "home":
                return False
            signature = self._item_signature(owned.item)
            if signature not in self._processed_home_items:
                return False
            if signature in self._retried_home_identification_items:
                return False
            signatures.add(signature)
        if not signatures:
            return False
        self._processed_home_items.difference_update(signatures)
        self._retried_home_identification_items.update(signatures)
        self._rearm_town_store_for_new_work(STORE_HOME)
        self._retire_town_errand_plan_for_rebuild()
        equipment_target.clear_loadout_target(self)
        return True

    def _owns_lantern(self, snapshot: Snapshot) -> bool:
        """Return whether the lantern requirement is met by it or a better light."""
        return self._owns_usable_permanent_light(snapshot) or any(
            it.is_lantern for it in (*snapshot.inventory, *snapshot.equipment)
        )

    def _count_oil(self, snapshot: Snapshot) -> int:
        return sum(it.count for it in snapshot.inventory if it.is_oil)

    def _oil_below_departure_target(self, snapshot: Snapshot) -> bool:
        oil = self._supply_ledger(snapshot, self._planned_depth())["oil"]
        return oil.count < oil.required_departure

    def _count_food(self, snapshot: Snapshot) -> int:
        """Whole Rations' worth of carried nutrition (food_supply, n1-a life-544:
        five Hard Biscuits are 2500 food, not five Rations' 25000)."""
        return food_supply.carried_rations(snapshot.inventory)

    def _needs_food_restock(self, snapshot: Snapshot) -> bool:
        # MANA races restock charged devices at the Magic shop. WATER/OIL/BLOOD
        # races (food_type 1/2/3) intentionally retain the normal-food fallback.
        return not self._food_ready(snapshot)
























    def _preferred_home_quest_launcher(
        self, snapshot: Snapshot, profile: StrategyProfile
    ) -> InventoryItem | StoreItem | None:
        # Owner 2026-11-18: no launcher when the device charges cover the rounds.
        force = quest_ranged_force.settled_force(self, snapshot, profile.required_force)
        if not isinstance(force.get("launcher"), dict):
            return None
        ammo_tval = self._quest_launcher_ammo(snapshot, force)
        selected_launcher = self._quest_uses_selected_launcher(force)
        equipped = self._equipped_launcher(snapshot)
        if self._quest_launcher_meets_force(equipped, force):
            return None
        home = [
            owned.item
            for owned in self._equipment_catalog.items
            if owned.origin == "home"
            and owned.item.tval == TVAL_BOW
            and (selected_launcher or owned.item.ammo_tval == ammo_tval)
            and self._quest_launcher_meets_force(owned.item, force)
        ]
        if not home:
            return None
        preferred = max(home, key=self._quest_launcher_quality)
        carried = [
            item for item in snapshot.inventory
            if item.tval == TVAL_BOW
            and (selected_launcher or item.ammo_tval == ammo_tval)
            and self._quest_launcher_meets_force(item, force)
        ]
        if carried and self._quest_launcher_quality(preferred) <= max(
            self._quest_launcher_quality(item) for item in carried
        ):
            return None
        return preferred



    def _stone_to_mud_wand(self, snapshot: Snapshot) -> InventoryItem | None:
        return self._first_item(
            snapshot,
            lambda item: item.tval == TVAL_WAND
            and item.sval == SV_WAND_STONE_TO_MUD
            and item.charges > 0,
        )

    @staticmethod
    def _has_charged_stone_to_mud(snapshot: Snapshot) -> bool:
        return any(
            item.tval == TVAL_WAND
            and item.sval == SV_WAND_STONE_TO_MUD
            and item.charges > 0
            for item in (*snapshot.inventory, *snapshot.equipment)
        )




























    def _entrance_travel_key(self, snapshot: Snapshot, goal: Position | None) -> str | None:
        """Native-travel leg of the surface walk to the dungeon entrance.

        Walking the ~100-tile town/wilderness leg costs one bot decision (a full
        snapshot round-trip) PER TILE; the travel command crosses it in one
        command, so prefer it whenever _descent_step is heading for a far
        surface goal. Progress is judged by distance-to-goal: an interruption
        (a monster, a nudge Escape) just re-issues travel, while
        TOWN_TRAVEL_STALL_LIMIT issues with no progress at all latch a
        fallback to BFS walking (the game rejects travel over an unknown
        approach — the existing explore-toward path handles that)."""
        if snapshot.dungeon_level != 0 or goal is None:
            return None
        if not self._dungeon_entry_allowed(
            snapshot,
            via_recall=False,
            destination_depth=self._dungeon_entry_depth(
                snapshot, self._active_dungeon_target(), via_recall=False
            ),
        ):
            return None
        entrance = snapshot.grids.get(goal)
        if entrance is None or not self._is_active_dungeon_entrance(entrance):
            return None
        if self.last_reason not in {"seek-downstairs", "approach-descent"}:
            return None
        if not self._has_light_equipped(snapshot):
            return None
        # The stall nudge has already waited COMMAND_RESPONSE_GRACE and sent
        # Escape before this duplicate snapshot is reconsidered. Reopening the
        # same entrance selector can therefore only repeat a rejected route.
        # Give the goal straight back to BFS walking after that first failure.
        state = self._town_travel_state
        if (
            state is not None
            and state.goal == goal
            and state.last_turn == snapshot.turn
            and snapshot.player.position.distance_to(goal) >= state.best_distance
        ):
            self._town_travel_fallback = goal
            self._release_town_travel_claim("town-travel:entrance-rejected")
            self._town_travel_state = None
            return None
        clear_traveler = self._town_clear_traveler_key(snapshot, goal)
        if clear_traveler is not None:
            return clear_traveler
        return self._town_travel_key(
            snapshot, goal, ENTRANCE_TRAVEL_MACRO, "town:travel-entrance"
        )



    def _active_dungeon_target(self) -> int:
        if self._fundraising_mode in {"mine", "scavenge"}:
            return DUNGEON_YEEK_CAVE
        return self._target_dungeon_id


    def _is_forgetting_maze(self, snapshot: Snapshot) -> bool:
        info = self._dungeon_knowledge.get(snapshot.floor_key[0])
        flags = getattr(info, "flags", frozenset()) if info is not None else frozenset()
        return "MAZE" in flags and "FORGET" in flags

    def _recall_unready_blockers(
        self, snapshot: Snapshot, destination: int
    ) -> list[str]:
        """Return safety regressions that can justify cancelling an active recall.

        Pack readiness has exactly one authority: _town_pack_space_ready.  It
        accepts the terminal four-slot certificate written by the town fallback
        and must never be re-derived here (2026-09-12: the duplicate arithmetic
        caused nine 237-gold recall replacements).  Other genuinely changed
        readiness facts may still justify cancellation.
        Optional surplus Home deposits deliberately gate neither departure nor
        an active recall; they wait for the next town visit.

        One source (recall-read-cancel-pingpong, 2026-09-25): every blocker is
        a leaf of ``_recall_town_departure_conjuncts`` -- the map the read
        point requires to be all true -- evaluated on
        ``_recall_departure_board``, the board the armed read was authorised
        on.  A recall the read point authorised therefore has no blocker until
        some leaf genuinely changes; the read's own consumption is not one.
        """
        landing_depth = snapshot.dungeon_recall_depths.get(destination, 0)
        # The one departure answer (``_departure_refusals``): a committed departure is held to
        # its minimum, never to the leaves it waived (n1-a life-545 2026-11-28 09:34).
        refused = set(self._departure_refusals(
            self._recall_departure_board(snapshot), landing_depth))
        leaves = {name: name not in refused for name in (
            "free_pack_slots_ready", "combat_weapon_ready", "equipment_departure_ready")}
        blockers: list[str] = []
        # Food gates a new town departure. An already armed recall belongs
        # to Hengband; the carried-only decision does not authorise cancelling
        # it for food alone (suitefix3 task, 2026-10-04).
        if not leaves["free_pack_slots_ready"] and self._recall_pack_fuller_than_read(snapshot):
            blockers.append("pack-too-full")
        if (
            snapshot.player.class_id >= 0
            and not leaves["combat_weapon_ready"]
        ):
            blockers.append("weapon-not-ready")
        if (landing_depth > 20 and not leaves["equipment_departure_ready"]
                and self._recall_worn_changed_since_read(snapshot)):
            blockers.append("deep-loadout-unconfirmed")
        return blockers

    @staticmethod
    def _recall_worn_identity(snapshot: Snapshot) -> tuple:
        """The worn kit as the read records it: each worn item's identity, by slot."""
        from hengbot.equipment_optimizer import equipment_identity
        return tuple(sorted((item.slot, repr(equipment_identity(item)))
                            for item in snapshot.equipment))

    def _recall_worn_changed_since_read(self, snapshot: Snapshot) -> bool:
        """Whether the worn kit differs from the one the armed read was authorised with.

        The loadout leaf is the equipment search's verdict, which a countdown step re-reads on a
        changed pack: n1-a life-545 2026-11-28 09:34 ate a Hard Biscuit during the countdown
        (``town:eat-before-travel``), the search's pack-space relief for its better loadout
        (``pack-space-unrelieved-current-loadout``) was read again, the leaf failed with the same
        kit worn, the canceller undid the recall, and the read point stopped under
        town:blocked:recall-readiness-contradiction.  A loadout the character already wears is the
        one the read authorised; only a changed kit is a regression.  A read this policy did not
        record keeps the leaf.
        """
        read_worn = getattr(self, "_town_recall_read_worn", None)
        return read_worn is None or self._recall_worn_identity(snapshot) != read_worn



    def _recall_pack_fuller_than_read(self, snapshot: Snapshot) -> bool:
        """Whether the pack holds more slots than when the armed read was
        authorised (town rebuild stage 3-3b, owner 2026-11-12 「出発の判断を1つに」).

        The read accepts four free slots on the terminal certificate, which
        signs the exact stacks, names included: a survival step during the
        countdown that changes a device's charges or a ration's count voids
        it although no slot was taken.  The canceller then undid the recall
        the departure had authorised, and the read point refused to read again
        (n1-c life-205 2026-11-13 06:31: a zombie Magic-Eater absorbed a wand,
        96 -> 95 charges; recall-readiness-contradiction).  The pack leaf is a
        regression only when the pack is fuller than at the read.  A read this
        policy did not record (a restored older checkpoint) keeps the leaf.
        """
        read_slots = getattr(self, "_town_recall_read_pack_slots", None)
        if read_slots is None:
            return True
        return len(self._recall_departure_board(snapshot).inventory) > read_slots

    @staticmethod
    def _has_cursed_equipment(snapshot: Snapshot) -> bool:
        return any(item.is_cursed for item in snapshot.equipment)

    def _has_normal_remove_curse_target(self, snapshot: Snapshot) -> bool:
        return any(
            item.is_cursed
            and not self._curse_unremovable(item)
            and self._item_signature(item) not in getattr(self, "_permanent_cursed_items", ())
            for item in snapshot.equipment
        )


    def _has_unremovable_curse_target(self, snapshot: Snapshot) -> bool:
        return any(
            item.is_cursed and self._curse_unremovable(item)
            and self._item_signature(item) not in getattr(self, "_permanent_cursed_items", ())
            for item in snapshot.equipment
        )

    def _normal_remove_curse_actionable_this_visit(self, snapshot: Snapshot) -> bool:
        if not self._has_normal_remove_curse_target(snapshot):
            return False
        if any(
            item.is_scroll and item.aware and item.sval == SV_SCROLL_REMOVE_CURSE
            for item in snapshot.inventory
        ):
            return True
        store = snapshot.store
        if store is not None and store.store_type in {STORE_ALCHEMIST, STORE_TEMPLE}:
            return any(
                item.tval == TVAL_SCROLL
                and item.sval == SV_SCROLL_REMOVE_CURSE
                and item.price <= snapshot.player.gold
                for item in store.items
            )
        suppliers = (STORE_ALCHEMIST, STORE_TEMPLE)
        if self._town_map_active(snapshot) and all(
            self._town_map.store_position(supplier) is None for supplier in suppliers
        ):
            return False
        return any(
            price <= snapshot.player.gold
            for supplier in suppliers
            for price, _units in self._town_visit_ledger.shelf_observations.get(
                (supplier, "remove-curse"), ())
        )


    @staticmethod
    def _carried_star_remove_curse_count(snapshot: Snapshot) -> int:
        return sum(
            item.count
            for item in snapshot.inventory
            if item.tval == TVAL_SCROLL
            and item.sval == SV_SCROLL_STAR_REMOVE_CURSE
        )


    def _observe_star_remove_curse_reserve_inflight(
        self, snapshot: Snapshot
    ) -> None:
        """Settle the reserve's purchase and deposit; the deposit is owed in town for every carried
        *Remove Curse* no worn curse reads (supervisor 2026-12-27): bought, found in the dungeon or
        carried across a restart (n1-b life-472 carried one through every dive).  Only the town
        reads the scroll, and the Home's copy is taken out when a curse is worn."""
        if snapshot.in_town and self._carried_star_remove_curse_count(snapshot):
            self._star_remove_curse_reserve_deposit_pending = (
                self._required_remove_curse_kind(snapshot) is None)
        buy_watch = self._star_remove_curse_reserve_buy_inflight
        if buy_watch is not None:
            signature, before_count = buy_watch
            if self._inventory_signature_count(snapshot, signature) > before_count:
                self._star_remove_curse_reserve_buy_inflight = None
            elif (
                snapshot.store is None
                or snapshot.store.store_type != STORE_TEMPLE
            ):
                self._star_remove_curse_reserve_buy_inflight = None

        deposit_watch = self._star_remove_curse_reserve_deposit_inflight
        if deposit_watch is not None:
            signature, before_count = deposit_watch
            if self._inventory_signature_count(snapshot, signature) < before_count:
                self._star_remove_curse_reserve_deposit_inflight = None
                self._star_remove_curse_reserve_deposit_pending = False
                self._home_star_remove_curse_count = (
                    self._home_star_remove_curse_count or 0
                ) + 1
            elif (
                snapshot.store is None
                or snapshot.store.store_type != STORE_HOME
            ):
                self._star_remove_curse_reserve_deposit_inflight = None

    def _observe_remove_curse(self, snapshot: Snapshot) -> None:
        cursed_signatures = {
            self._item_signature(item)
            for item in snapshot.equipment
            if item.is_cursed
        }
        self._heavy_cursed_items.intersection_update(cursed_signatures)
        self.__dict__.setdefault("_permanent_cursed_items", MemorySignatures()).intersection_update(
            cursed_signatures)
        watch = self._remove_curse_watch
        if watch is None:
            return
        self._remove_curse_watch = None
        signature, scroll_sval, previous_count = watch
        current_count = sum(
            item.count for item in snapshot.inventory
            if item.is_scroll and item.aware and item.sval == scroll_sval
        )
        # A disturbance can reject a queued read without consuming anything.
        # Only a confirmed inventory delta makes it an attempt.
        if current_count >= previous_count:
            return
        still_cursed = any(
            item.is_cursed and same_memory(self._item_signature(item), signature)
            for item in snapshot.equipment
        )
        if not still_cursed:
            self._heavy_cursed_items.discard(signature)
            return
        if scroll_sval == SV_SCROLL_REMOVE_CURSE:
            self._heavy_cursed_items.add(signature)
            self._heavy_curse_inscription_pending = signature
        elif scroll_sval == SV_SCROLL_STAR_REMOVE_CURSE:
            self._permanent_cursed_items.add(signature)

    @claims(ClaimOwner.EQUIPMENT_TXN)
    def _heavy_curse_inscription_key(self, snapshot: Snapshot) -> str | None:
        stale_tag = next(
            (
                item for item in snapshot.equipment
                if not item.is_cursed and HEAVY_CURSE_TAG in item.inscription
            ),
            None,
        )
        if stale_tag is not None:
            slot_key = EQUIPMENT_SLOT_KEY.get(stale_tag.slot)
            if slot_key is None:
                self._offer_execution_no_step(
                    producer="equipment-txn", work_id="heavy-curse-tag",
                    cause="tag-slot-unavailable",
                )
                return None
            self._heavy_cursed_items.discard(self._item_signature(stale_tag))
            cleaned = stale_tag.inscription.replace(HEAVY_CURSE_TAG, "").strip()
            if not cleaned:
                self.last_reason = "equipment:clear-heavy-curse-tag"
                key = self._town_item_command_entry_key(snapshot, "uninscribe-equipped", stale_tag, "equipment-txn", address=slot_key)
                if key is None:
                    return None
                self._offer_execution(
                    key, producer="equipment-txn", work_id="heavy-curse-tag",
                    next_step="equipment.clear-heavy-curse-tag",
                    expected_effect="stale-tag-removed",
                )
                return key
            self.last_reason = "equipment:remove-heavy-curse-tag"
            prefix = self._town_item_command_entry_key(snapshot, "inscribe-equipped", stale_tag, "equipment-txn", address=slot_key)
            if prefix is None:
                return None
            key = prefix + cleaned + "\r"
            self._offer_execution(
                key, producer="equipment-txn", work_id="heavy-curse-tag",
                next_step="equipment.remove-heavy-curse-tag",
                expected_effect="stale-tag-removed",
            )
            return key

        signature = self._heavy_curse_inscription_pending
        if signature is None or not snapshot.in_town:
            self._offer_execution_no_step(
                producer="equipment-txn", work_id="heavy-curse-tag",
                cause="no-town-heavy-curse-work",
            )
            return None
        target = next(
            (
                item for item in snapshot.equipment
                if item.is_cursed and same_memory(self._item_signature(item), signature)
            ),
            None,
        )
        if target is None or HEAVY_CURSE_TAG in target.inscription:
            self._heavy_curse_inscription_pending = None
            self._offer_execution_no_step(
                producer="equipment-txn", work_id="heavy-curse-tag",
                cause="tag-target-unavailable-or-complete",
            )
            return None
        if snapshot.store is not None:
            self.last_reason = "equipment:leave-store-to-mark-heavy-curse"
            self._offer_execution(
                LEAVE_STORE_KEY, producer="equipment-txn",
                work_id="heavy-curse-tag",
                next_step="store.leave-for-heavy-curse-tag",
                expected_effect="store-exited",
            )
            return LEAVE_STORE_KEY
        slot_key = EQUIPMENT_SLOT_KEY.get(target.slot)
        if slot_key is None:
            self._offer_execution_no_step(
                producer="equipment-txn", work_id="heavy-curse-tag",
                cause="target-slot-unavailable",
            )
            return None
        self._heavy_curse_inscription_pending = None
        # The initial inscription opens in overwrite mode. Ctrl-E moves to its
        # end and switches to insert mode before the persistent marker is added.
        suffix = "\x05 " + HEAVY_CURSE_TAG
        self.last_reason = "equipment:mark-heavy-curse"
        prefix = self._town_item_command_entry_key(snapshot, "inscribe-equipped", target, "equipment-txn", address=slot_key)
        if prefix is None:
            return None
        key = prefix + suffix + "\r"
        self._offer_execution(
            key, producer="equipment-txn", work_id="heavy-curse-tag",
            next_step="equipment.mark-heavy-curse-tag",
            expected_effect="heavy-curse-tag-added",
        )
        return key

    def _find_remove_curse_scroll(self, snapshot: Snapshot) -> InventoryItem | None:
        return self._first_item(
            snapshot,
            lambda it: it.is_scroll
            and it.aware
            and it.sval in {SV_SCROLL_REMOVE_CURSE, SV_SCROLL_STAR_REMOVE_CURSE},
        )




    def _observe_launcher_enchant(self, snapshot: Snapshot) -> None:
        watch = self._launcher_enchant_watch
        if watch is None:
            return
        self._launcher_enchant_watch = None
        sval, signature, previous_bonus = watch
        launcher = self._equipped_launcher(snapshot)
        if launcher is None or self._item_signature(launcher) != signature:
            return
        current_bonus = (
            launcher.to_h
            if sval == SV_SCROLL_ENCHANT_WEAPON_TO_HIT
            else launcher.to_d
        )
        # No increase means failure or a wrong target. The per-visit attempted
        # latch remains set, so either case is bounded instead of carouselling.
        if current_bonus <= previous_bonus:
            return
        self._launcher_enchant_attempted.discard(sval)



    def _needs_random_teleport_suppression(
        self, owned, selected_ids: frozenset[str]
    ) -> bool:
        item = owned.item
        return (
            item.is_equipment
            and item.known
            and not item.is_cursed
            and not owned.random_teleport_suppressed
            and (
                TR_TELEPORT in item.known_flags
                or (
                    owned.id in selected_ids
                    and owned.evaluable
                    and not item.fully_known
                    and item_requires_full_identification(item)
                )
            )
        )

    def _selected_random_teleport_suppressions(self, preparation) -> tuple:
        selected_ids = self._equipment_preparation_selected_ids(preparation)
        return tuple(
            owned
            for owned in self._equipment_catalog.items
            if owned.id in selected_ids
            and self._needs_random_teleport_suppression(owned, selected_ids)
        )

    def _has_selected_home_random_teleport_suppression(
        self, snapshot: Snapshot
    ) -> bool:
        preparation = self._prepare_equipment_optimization(snapshot)
        return any(
            owned.origin == "home"
            and not suppression_take.deferral_refuses(self, snapshot, owned)
            for owned in self._selected_random_teleport_suppressions(preparation)
        )

    def _random_teleport_suppression_actionable(
        self, snapshot: Snapshot, preparation
    ) -> bool:
        return any(
            self._random_teleport_suppression_producer_action(snapshot, owned)
            is not None
            for owned in self._selected_random_teleport_suppressions(preparation)
        )

    def _random_teleport_suppression_producer_action(
        self, snapshot: Snapshot, owned
    ) -> tuple[str, str | tuple[str, int, int]] | None:
        """Return the action the producer can emit for this selected target.

        Pack and equipped candidates pass through the same ownership-aware
        command serializer that the producer uses. Home candidates are
        actionable only when the producer can arm their ordinary withdrawal:
        outside, no other take pending, the visit's deferral not refusing it
        and the pack with room (suppression_take, the one answer the Home
        route's need and the loadout search read too).
        """
        from hengbot.policy_constants import EQUIPMENT_SLOT_KEY, LEAVE_STORE_KEY

        if owned.origin == "pack":
            prefix = reserved_item_command(
                self, snapshot, "inscribe", owned.item, "equipment-txn"
            )
            if prefix is None:
                return None
            return (
                "key",
                LEAVE_STORE_KEY if snapshot.store is not None
                else prefix + ".\r",
            )
        if owned.origin == "equipped":
            slot_key = EQUIPMENT_SLOT_KEY.get(owned.equipped_slot)
            if slot_key is None:
                return None
            prefix = reserved_item_command(
                self, snapshot, "inscribe-equipped", owned.item,
                "equipment-txn", address=slot_key,
            )
            if prefix is None:
                return None
            return (
                "key",
                LEAVE_STORE_KEY if snapshot.store is not None
                else prefix + ".\r",
            )
        if owned.origin == "home":
            signature = self._item_signature(owned.item)
            if (
                snapshot.store is None
                and self._home_pending_item is None
                and not suppression_take.deferral_refuses(self, snapshot, owned)
                and suppression_take.take_room(self, snapshot, owned)
            ):
                return ("home", signature)
        return None











    def departure_block_state(
        self, snapshot: Snapshot | None = None
    ) -> dict[str, object]:
        """Return only the departure block observed by the current decision.

        ``snapshot`` identifies the recorder call but is deliberately not
        evaluated here: departure evaluation can prepare the optimizer and
        publish a confirmed loadout.  A latch from an earlier decision is not
        an observation for this row.  The writer omits an empty result, so a
        missing ``departure_block`` can mean either "not evaluated this
        decision" or "evaluated and ready".  Consumers must not distinguish
        those byte-identical cases.
        """
        if (
            snapshot is not None
            and self._departure_block_sequence != self._decision_sequence
        ):
            return {}
        return self._departure_block

    def _equipped_digging_tool(self, snapshot: Snapshot) -> InventoryItem | None:
        return next((it for it in snapshot.equipment if it.is_digging_tool), None)

    def _pack_has_safe_melee_weapon(self, snapshot: Snapshot) -> bool:
        return any(
            item.is_melee_weapon
            and not self._equip_blocked_by_identification(item)
            and not item.is_broken
            and not self._blocks_teleport(item)
            for item in snapshot.inventory
        )

    def _combat_weapon_ready(self, snapshot: Snapshot) -> bool:
        """Pre-recall check: is a real weapon wielded? A mining digger (pickaxe) in the
        main hand is NOT a combat weapon — recalling into a fighting dungeon on it is what
        made the character churn supplies. Block the dive until the real weapon is re-armed
        (from the pack via _town_restore_weapon_key, or withdrawn from the Home — see
        _next_required_store_type routing). The streak backstop lets us dive anyway if we
        have been stuck in town this long unable to re-arm (we simply own no weapon)."""
        # The departure's question ends the mining run's lending of the hands (the digger
        # stays in hand through a visit a run came back to until the next set opens or a
        # departure asks for the weapon: mining_loadout.hands_lent).
        mining_loadout.departure_asks_weapon(self, snapshot)
        weapon = next(
            (item for item in snapshot.equipment if item.slot == "main_hand"), None
        )
        if weapon is not None and self._blocks_teleport(weapon):
            return False
        # An ordinary curse is actionable town work, not a usable combat
        # loadout. Reject it until Remove Curse succeeds. A confirmed heavy or
        # permanent curse remains the bounded exception because normal removal
        # has already been attempted and recorded persistently.
        if (
            weapon is not None
            and weapon.is_cursed
            and not self._curse_unremovable(weapon)
        ):
            return False
        if weapon is not None and weapon.is_melee_weapon:
            return True
        if mining_loadout.empty_main_hand_weapon(self, snapshot) is not None:
            # Owner 2026-10-31 「町でも持たせる」: the town re-arm wields it first.
            return False
        if self._equipped_digging_tool(snapshot) is None:
            return True
        return self._weapon_block_streak >= WEAPON_BLOCK_LIMIT






    @claims(ClaimOwner.DETECTORS)
    def _breakout_restore_weapon_key(self, snapshot: Snapshot) -> str | None:
        """Return the hand lent solely to a dig-to-stairs breakout's digger to the target's
        weapon, else any melee weapon carried (slot_lending, owner 2026-11-22 Q6)."""
        if self._breakout_dig_floor is None:
            return None
        if self._equipped_digging_tool(snapshot) is None:
            if mining_loadout.swap_in_progress(self, snapshot):
                # The weapon is off for the digger the swap wields next: not over.
                return None
            self._breakout_dig_floor = None
            return None
        weapon = slot_lending.return_item(self, snapshot, "main_hand")
        if weapon is None:
            return None
        self.last_reason = "breakout:restore-combat-weapon"
        key = slot_lending.wield_back(self, snapshot, "combat-loadout", weapon, "main_hand")
        if key is not None:
            self._equipment_mutation_post_commit = (key, "breakout-restore")
        return key



    def _finish_mining_floor(self, snapshot: Snapshot) -> str:
        return self._leave_fundraising_floor(
            snapshot,
            allow_recall=not (
                self._fundraising_mode == "mine"
                and self._breeder_breakthrough_floor == snapshot.floor_key
            ),
        )





    def _drop_mining_vein(self, vein: Position) -> None:
        """Give up on ONE vein without ending the floor run. The dropped set is
        what makes this stick: _observe re-adds any still-golden grid to
        _known_treasure every observation, so a bare discard would re-select
        the same failed vein instead of moving on to the next."""
        self._known_treasure.discard(vein)
        if vein not in self._mining_dropped_veins:
            self._mining_dropped_veins.add(vein)
            self._mining_veins_dropped += 1




    def _reset_mining_sweep_progress(self, snapshot: Snapshot) -> None:
        self._mining_sweep_steps = 0
        self._mining_sweep_no_progress = 0
        self._mining_sweep_revealed_grids = len(snapshot.grids)
        self._mining_sweep_goal = None
        self._mining_sweep_goal_distance = None
        self._mining_sweep_escape_pairs.clear()
        self._mining_target_distance = None
        self._mining_target_revealed_grids = len(snapshot.grids)
        self._mining_target_collected = self._mining_veins_collected



    def _nearest_upstairs(self, snapshot: Snapshot) -> Position | None:
        """Nearest tile known to hold up-stairs, reachable by walking or not."""
        return next(iter(self._upstairs_by_distance(snapshot)), None)

    def _upstairs_by_distance(self, snapshot: Snapshot) -> list[Position]:
        """Every tile known to hold up-stairs, nearest first (reachable or not)."""
        start = snapshot.player.position
        return sorted(
            (grid.position for grid in snapshot.grids.values()
             if self._is_upstairs_target(snapshot, grid) and grid.position != start),
            key=lambda p: (start.distance_to(p), p.y, p.x),
        )

    def _nearest_remembered_floor(self, snapshot: Snapshot) -> Position | None:
        """Nearest remembered walkable tile other than where we stand — the target to
        dig back toward when a mining pocket has no walkable neighbour left."""
        start = snapshot.player.position
        best: Position | None = None
        best_key: tuple[int, int, int] | None = None
        for y, x in self._remembered_floor_t:
            if (y, x) == (start.y, start.x):
                continue
            key = (start.distance_to(Position(y, x)), y, x)
            if best_key is None or key < best_key:
                best_key = key
                best = Position(y, x)
        return best

    def _treasure_step(self, snapshot: Snapshot) -> Position | None:
        # Dropped veins are excluded here even though _observe keeps re-adding
        # them to _known_treasure while their gold is visible — otherwise
        # "skip this vein" would immediately re-select it.
        # Every walker's one veto (policy _walk_veto, owner 2026-11-09 「退却・逃げ・狩り以外を揃える」).
        walk_veto = self._walk_veto(snapshot)
        candidates = self._known_treasure - self._mining_dropped_veins
        target = self._treasure_target
        if target is not None and target in candidates:
            step = self._treasure_target_step(snapshot, target)
            if step is not None:
                return step

        # Commit to the first reachable vein. Re-selecting the nearest vein on
        # every turn can reverse direction at a junction when detected terrain
        # or temporary blockers change, leaving several treasures uncollected.
        approaches: dict[Position, list[Position]] = {}
        for treasure in candidates:
            for dy, dx in NEIGHBOR_OFFSETS:
                approach = Position(treasure.y + dy, treasure.x + dx)
                approaches.setdefault(approach, []).append(treasure)

        start = snapshot.player.position
        seen = {start}
        queue: deque[tuple[Position, Position | None]] = deque([(start, None)])
        while queue:
            pos, first_step = queue.popleft()
            if pos != start and pos in approaches:
                selected = min(
                    approaches[pos], key=lambda item: (item.y, item.x)
                )
                if selected != self._treasure_target:
                    self._treasure_target = selected
                    self._mining_route_visits.clear()
                return first_step
            for neighbor in self._walkable_neighbors(snapshot, pos):
                # Avoided cells (latched warning grids, engagement retreats)
                # cost lethal-danger weight in every other routing BFS; a
                # mining route through one would repeat _step_toward's
                # refusal forever on this static floor.  Veins reachable only
                # through them are simply not selected.
                if neighbor in seen or neighbor in walk_veto:
                    continue
                seen.add(neighbor)
                queue.append(
                    (neighbor, neighbor if first_step is None else first_step)
                )
        if target not in candidates:
            self._release_claim_goal("treasure-no-route", target, owners=("fundraising",))
            self._treasure_target = None
        return None

    def _treasure_target_step(
        self, snapshot: Snapshot, target: Position
    ) -> Position | None:
        """Route beside a vein using remembered floor outside the current view."""
        # Every walker's one veto (policy _walk_veto, owner 2026-11-09 「退却・逃げ・狩り以外を揃える」).
        walk_veto = self._walk_veto(snapshot)
        start = snapshot.player.position
        seen = {start}
        queue: deque[tuple[Position, Position | None]] = deque([(start, None)])
        while queue:
            pos, first_step = queue.popleft()
            if pos != start and (
                pos.distance_to(target) == 1
            ):
                return first_step
            for neighbor in self._walkable_neighbors(snapshot, pos):
                # Same lethal-danger weight as every other routing BFS (see
                # _treasure_step): never route the mining walk through an
                # avoided cell.
                if neighbor in seen or neighbor in walk_veto:
                    continue
                seen.add(neighbor)
                queue.append(
                    (neighbor, neighbor if first_step is None else first_step)
                )
        return None



    def _position_target_step(
        self, snapshot: Snapshot, target: Position,
        *, through: frozenset[tuple[int, int]] = frozenset(),
        avoid: frozenset[Position] = frozenset(),
    ) -> Position | None:
        # Every walker's one veto (policy _walk_veto, owner 2026-11-09 「退却・逃げ・狩り以外を揃える」).
        walk_veto = self._walk_veto(snapshot)
        start = snapshot.player.position
        seen = {start}
        queue: deque[tuple[Position, Position | None]] = deque([(start, None)])
        while queue:
            pos, first_step = queue.popleft()
            if pos == target:
                return first_step
            for neighbor in self._walkable_neighbors(snapshot, pos, through=through):
                if neighbor in seen or neighbor in walk_veto or neighbor in avoid:
                    continue
                seen.add(neighbor)
                queue.append(
                    (neighbor, neighbor if first_step is None else first_step)
                )
        return None

    def _current_floor_item_key(
        self,
        snapshot: Snapshot,
        *,
        pickup_reason: str,
        trigger_reason: str,
        step_off: bool = True,
    ) -> str | None:
        """The action on the pile underfoot, else None.  ``step_off`` False: no step off the cell
        when the player has not moved (the climb's one action on the cell, deep_climb
        ``underfoot_key``, owner 2026-11-23 「品の方へ寄り道はしない」)."""
        # Every walker's one veto (policy _walk_veto, owner 2026-11-09 「退却・逃げ・狩り以外を揃える」).
        walk_veto = self._walk_veto(snapshot)
        # Owner 2026-11-16 「取り込み回数99なら杖を拾わず壊す」: no pack slot is needed.
        destroy = me_capped_pickup.destroy_key(self, snapshot)
        if destroy is not None:
            return destroy
        # Owner 2026-11-17 「今のまま取りに行き、床の上で鑑定」: a plain unidentified weapon or
        # armour is identified where it lies; the pick rules destroy it there (floor_identify).
        identify = floor_identify.key(self, snapshot)
        if identify is not None:
            return identify
        if len(snapshot.inventory) >= PACK_CAPACITY:
            return None
        here = snapshot.grid_at(snapshot.player.position)
        if here is None or here.object_count <= 0:
            return None
        if not permits(snapshot, here.object_count):
            return None
        if self._floor_pile_is_junk(snapshot, here):
            return None
        if here.position in self._deferred_loot:
            return None
        # The full Home's dive leaves a pile that needs a new slot and holds nothing it must take
        # (home_full_dive, coordinator 2026-12-22 decision A).
        if home_full_dive.kept_out(self, snapshot, here.position):
            return None
        if not self._position_changed and step_off:
            # Avoided cells (latched warning grids, engagement retreats) are
            # excluded up front: this static wiggle re-picks the same
            # min-visit neighbour every decision, so an avoided pick would
            # repeat _step_toward's refusal forever.  With no admissible
            # neighbour the pickup below is the exit.
            neighbors = [
                neighbor
                for neighbor in self._walkable_neighbors(
                    snapshot, snapshot.player.position
                )
                if neighbor not in walk_veto
            ]
            if neighbors:
                step = min(neighbors, key=lambda pos: self._visit_counts[pos])
                self.last_reason = trigger_reason
                return self._step_toward(snapshot, step)
        self.last_reason = pickup_reason
        if pickup_reason == "pickup":
            self.prompt_owner_handoff = "seek-loot"
        self._pending_loot_pickup = (
            snapshot.floor_key,
            here.position,
            here.object_count,
        )
        if here.object_count > 1:
            return PICKUP_KEY + ("a" * here.object_count)
        return PICKUP_KEY

    @claims(ClaimOwner.FLOOR_LOOT)
    def _victory_loot_key(self, snapshot: Snapshot) -> str | None:
        if not self._yeek_victory_loot or snapshot.floor_key[0] != DUNGEON_YEEK_CAVE:
            return None
        if len(snapshot.inventory) >= PACK_CAPACITY:
            triage = self._full_pack_loot_triage_key(snapshot)
            if triage is not None:
                return triage
            return_start.start(self)
            return self._return_to_town_key(
                snapshot, self._strategic_hostiles(snapshot)
            )
        current_loot = self._current_floor_item_key(
            snapshot,
            pickup_reason="victory:pickup",
            trigger_reason="victory:trigger-autodestroy",
        )
        if current_loot is not None:
            return current_loot
        step = self._loot_step(snapshot)
        if step is not None:
            self.last_reason = "victory:seek-loot"
            self._declare_reach(self._loot_target)
            return self._step_toward(snapshot, step)
        return_start.start(self)
        return self._return_to_town_key(
            snapshot, self._strategic_hostiles(snapshot)
        )


    def approved_quest_strategy(self, quest_id: int) -> StrategyProfile | None:
        """Return only a user-approved, executable profile; a skipped quest has none."""
        if self.fixed_quest_skipped(quest_id):
            return None
        profile = self._quest_strategies.get(quest_id)
        return profile if profile is not None and profile.execution_eligible else None

    def fixed_quest_skipped(self, quest_id: int) -> bool:
        """The instance skips this optional fixed quest (strategy_profile.quest_skipped)."""
        return strategy_profile.quest_skipped(
            self._instance_profile, quest_id, self._quest_knowledge.get(quest_id))

    def fixed_quest_supported(self, quest_id: int) -> bool:
        """A fixed quest the bot plays: allowlisted and not skipped by the instance."""
        return quest_id in FIXED_QUEST_ALLOWLIST and not self.fixed_quest_skipped(quest_id)


    def _visible_engagement_is_immobile_ranged_less(
        self, hostiles: list[MonsterState]
    ) -> bool:
        """Return whether every visible hostile must stay put and use melee."""
        visible = [
            monster
            for monster in hostiles
            if monster.perception != "detected"
        ]
        return bool(visible) and all(
            (knowledge := self._monrace_knowledge.get(monster.race_id)) is not None
            and "NEVER_MOVE" in knowledge.flags
            and knowledge.max_ranged_damage <= 0
            for monster in visible
        )






    def _immediate_quest_targets(
        self,
        profile: StrategyProfile,
        hostiles: list[MonsterState],
    ) -> list[MonsterState]:
        """Return visible targets that must preempt the current quest phase."""
        priority_races = tuple(
            int(race_id)
            for race_id in profile.engagement_plan.get(
                "immediate_priority_targets", ()
            )
        )
        for race_id in priority_races:
            targets = [
                monster for monster in hostiles
                if monster.race_id == race_id
            ]
            if targets:
                return targets
        return []





    # Kept as a narrow tactical probe for downstream policy integrations. Floor
    # dispatch never calls it: QuestFloorNavigator is the sole on-floor owner.
    def _approved_quest_strategy_key(
        self,
        snapshot: Snapshot,
        hostiles: list[MonsterState],
        adjacent: list[MonsterState],
    ) -> str | None:
        return self._quest_execute_key(snapshot, hostiles, adjacent)





    def _strategy_measured_dps(self, snapshot: Snapshot, force: dict) -> float:
        """The worn main weapon's expected damage at ``force``'s reference AC."""
        weapon = next((it for it in snapshot.equipment if it.slot == "main_hand"), None)
        # New strategy profiles must declare their target scale.  The fallback
        # preserves old third-party profiles without silently changing them.
        reference_ac = force_reference_ac(force)
        dps = (
            weapon_expected_dps(
                snapshot,
                weapon,
                reference_ac,
                self._validated_character_calibration(snapshot),
                current_proficiency=True,  # readiness: the worn weapon now (D50)
            )
            if weapon is not None else 0.0
        )
        # Readiness evaluates the weapon that is already wielded.  Unlike a
        # hypothetical loadout comparison, that score does not require us to
        # reconstruct natural stats: the emitter exposes the resulting blows
        # and hand bonuses directly.  Fresh CL1 characters have not completed
        # a current character calibration yet, so use those observed combat results as a
        # conservative unbranded score instead of calling a real weapon 0 DPS.
        if dps is None and weapon is not None:
            blows = max(0, snapshot.player.main_hand_blows)
            if snapshot.player.melee_displayed_totals:
                from hengbot.warrior_equipment_evaluator import displayed_melee_hit_chance
                chance = (displayed_melee_hit_chance(
                    snapshot.player.melee_skill, snapshot.player.main_hand_to_h, reference_ac
                ) if snapshot.player.main_hand_to_h is not None else 0.0)
            else:
                hand_to_h = snapshot.player.main_hand_to_h - weapon.to_h
                chance = melee_hit_chance(
                    snapshot.player.melee_skill,
                    hand_to_h,
                    weapon.to_h,
                    reference_ac,
                )
            average_dice = (
                weapon.damage_dice_num * (weapon.damage_dice_sides + 1) / 2.0
            )
            damage = (max(0.0, average_dice + snapshot.player.main_hand_to_d)
                      if snapshot.player.main_hand_to_d is not None else 0.0)
            dps = blows * chance * damage
        return float(dps or 0.0)

    def _approved_strategy_force_ready(
        self, snapshot: Snapshot, profile: StrategyProfile
    ) -> bool:
        force = self._strategy_force_for_snapshot(snapshot, profile)
        reference_ac = force_reference_ac(force)
        per_action = self._strategy_measured_dps(snapshot, force)
        # A class that fights this quest with thrown lit torches (QUEST_1
        # class 16) is measured by that output; melee is its fallback once
        # the carried torches are gone, never the gate (#47 n1-c life-058).
        # Owner 2026-11-19 「攻撃力の判定を1行動あたりではなく、10ゲームターンあたりのダメージで
        # 評価して」: the floors are per 10 game turns at the speed the force fights at
        # (quest_force_rows.row_damage).
        melee_dps = quest_force_rows.row_damage(self, snapshot, force, force, per_action)
        # A profile's absorbed_attack row (QUEST_34, owner 2026-11-29 「魔道具術師は開始直後に
        # マジックミサイルを取り込むだけでQ34をクリアできる」): the absorbed attack meets the floor too.
        offence = max(per_action, torch_throw_output(force, snapshot.player.class_id),
                      quest_absorbed_attack.per_action(self, snapshot, force))
        dps = quest_force_rows.row_damage(self, snapshot, force, force, offence)
        carry_status = self._quest_carry_status(snapshot, force)
        # Owner 2026-11-19 「魔道具術師でテレパシーがあるなら盲目でも戦闘に支障はない。また、恐怖攻撃は
        # ヒーローの薬で対処する決まりが既にある。」: fear is the heroism carry, blindness a Magic-Eater's
        # telepathy (resist_alternatives).
        carry_status.update(resist_alternatives.carry_status(
            force, self._profile_resistance_name, snapshot))
        carries_ready = all(bool(item["ready"]) for item in carry_status.values())
        resists_ready = all(
            resist_alternatives.resist_met(
                force, self._profile_resistance_name(str(name)), snapshot)
            for name in force.get("resists", ())
        )
        speed_count = self._exact_potion_count(snapshot, SV_POTION_SPEED)
        speed_required = me_capability.force_count(self, snapshot, force, "speed_potions")
        # The HP floors read the maximum HP without the timed additions (permanent_max_hp):
        # n1-b life-415 accepted Q18 at 706, the Heroism's +10 on 696, against the row's 700.
        max_hp = permanent_max_hp(snapshot.player)
        healing = self._strategy_heal_potion_count(snapshot, force)
        details = {
            "reference_ac": reference_ac,
            "dps": {"measured": dps, "required": acceptance_dps_floor(force, snapshot.player.class_id),
                    "per_action": offence},
            "hp": {"measured": max_hp, "required": acceptance_hp_floor(force, snapshot.player.class_id)},
            "carries": carry_status,
            "speed_potions": {"measured": speed_count, "required": speed_required},
            "heal_potions": {"measured": healing, "required": int(force.get("heal_potions", 0))},
            "resists": {"ready": resists_ready, "required": list(force.get("resists", ()))},
        }
        if quest_ranged_force.ranged_requirement(force) is not None:
            details["ranged"] = quest_ranged_force.details(self, snapshot, force)
        if quest_one_turn_kill.requirement(force) is not None:
            details["one_turn_kill"] = quest_one_turn_kill.details(self, snapshot, force)
        if dps != melee_dps:
            details["melee_dps"] = melee_dps
        lit_torch = carry_status.get("throwing_items.lit_torch")
        if lit_torch is not None:
            details["lit_torch"] = {
                "measured": lit_torch["measured"],
                "required": lit_torch["required"],
            }
        self._fixed_quest_readiness["strategy_force"] = details
        if not carries_ready or not resists_ready:
            details["failed"] = [
                name for name, item in carry_status.items()
                if not bool(item["ready"])
            ]
            if not resists_ready:
                details["failed"].append("resists")
            if not quest_one_turn_kill.met(self, snapshot, force):
                details["failed"].append("one_turn_kill")
            return False
        no_heal = force.get("no_healing_tier")
        if isinstance(no_heal, dict) and (
            max_hp >= acceptance_hp_floor(no_heal, snapshot.player.class_id)
            and dps >= acceptance_dps_floor(no_heal, snapshot.player.class_id)
        ):
            details["failed"] = []
            return True
        details["failed"] = [
            name for name, ready in (
                ("hp", max_hp >= acceptance_hp_floor(force, snapshot.player.class_id)),
                ("dps", dps >= acceptance_dps_floor(force, snapshot.player.class_id)),
                ("speed_potions", speed_count >= speed_required),
                ("heal_potions", healing >= int(force.get("heal_potions", 0))),
                ("absorbed_speed_charges", not force.get(quest_force_rows.ABSORBED_SHORT)),
                ("ranged", quest_ranged_force.ready(self, snapshot, force)),
                # QUEST_32 (owner 2026-11-19): one player turn kills the summoner.
                ("one_turn_kill", quest_one_turn_kill.met(self, snapshot, force)),
            ) if not ready
        ]
        return not details["failed"]


    @claims(ClaimOwner.QUEST_REQUEST)
    def _telmora_q2_travel_key(
        self, snapshot: Snapshot, quest: QuestState
    ) -> str | None:
        """Use the inn service for the approved Q2 errand, never wilderness.

        The inn exists only in a town.  On a dungeon floor the game still
        exports the last town as ``town_id`` (0 for the Outpost), so without
        this guard the errand read the floor as the Outpost and answered a
        short fare with a standing wait that displaced the floor's mining
        and return owners (#47 n1-c life-065: 33 x
        fixedquest:q2-travel-needs-funds on Yeek cave 1F, loop-detected).
        """
        if not snapshot.in_town:
            return None
        if self._defer_town_errand(
                "quest-request", "q2-travel", preserve_home_hold=False):
            return None
        if not verdict_quest_work(gather_quest_work(self, snapshot)).admitted:
            return None
        if snapshot.visited_town_ids is None or 1 not in snapshot.visited_town_ids:
            return None
        if (
            self._effective_town_id(snapshot) == 1
            and self._telmora_q2_errand
            and quest.status in {QUEST_STATUS_REWARDED, QUEST_STATUS_FINISHED}
            # The finished errand's way home waits for a trip that came here for
            # the shops (_cross_town_trip_holds_town).
            and not self._cross_town_trip_holds_town(snapshot)
        ):
            key = self._town_teleport_key(snapshot, 0, producer="quest-request", reason="fixedquest:q2-teleport")
            if key is not None:
                self.last_reason = "fixedquest:q2-teleport"
            return key
        if self.approved_quest_strategy(2) is None:
            return None
        if self._effective_town_id(snapshot) == 0 and quest.status in {
            QUEST_STATUS_UNTAKEN, QUEST_STATUS_TAKEN, QUEST_STATUS_COMPLETED
        }:
            if 2 not in EXECUTABLE_QUEST_STRATEGY_IDS:
                return None
            if quest.status == QUEST_STATUS_UNTAKEN and not self._fixed_quest_ready(snapshot, 2):
                return None
            if snapshot.player.gold < RUMOR_GOLD_RESERVE + 1000:
                if not fundraising_route.open_set(self, snapshot, fundraising_route.Q2_TRAVEL):
                    # Owner 2026-11-25 「帰還の深さ50F以上なら潜る」: the ordinary departure dives
                    # for the fare; Q2 is asked again on the next town board.
                    return None
                self.last_reason = "fixedquest:q2-travel-needs-funds"
                return WAIT_KEY
            self._telmora_q2_errand = True
            key = self._town_teleport_key(snapshot, 1, producer="quest-request", reason="fixedquest:q2-teleport")
            if key is not None:
                self.last_reason = "fixedquest:q2-teleport"
            return key
        return None


    def _active_fixed_quest_id(self, snapshot: Snapshot) -> int | None:
        """Return the allowlisted TAKEN fixed quest whose floor we occupy."""
        quest_id = snapshot.floor_key[2]
        if not self.fixed_quest_supported(quest_id):
            return None
        quest = snapshot.quests.get(quest_id)
        if quest is None or quest.status != QUEST_STATUS_TAKEN:
            return None
        return quest_id

    def _active_kill_quest_id(self, snapshot: Snapshot) -> int | None:
        """Return an incomplete runtime kill quest occupying the current floor."""
        dungeon_id, level, floor_quest_id = snapshot.floor_key
        for quest, quest_dungeon, quest_level in self._incomplete_kill_quests(snapshot):
            if (
                floor_quest_id == quest.id
                or (
                    quest_dungeon is not None
                    and dungeon_id == quest_dungeon
                    and level == quest_level
                )
            ):
                return quest.id
        return None

    def _incomplete_kill_quests(self, snapshot: Snapshot):
        """Yield each taken, incomplete kill quest with its dungeon and level."""
        for quest in snapshot.quests.values():
            info = self._quest_knowledge.get(quest.id)
            quest_type = info.type if info is not None else quest.type
            target = self._kill_quest_completion_target(quest, info)
            quest_dungeon = (
                info.dungeon if info is not None else quest.dungeon_id
            )
            quest_level = info.level if info is not None else quest.level
            if (
                quest.status == QUEST_STATUS_TAKEN
                and quest_type
                in {
                    QUEST_TYPE_KILL_LEVEL,
                    QUEST_TYPE_KILL_NUMBER,
                    QUEST_TYPE_RANDOM,
                }
                and (
                    quest.cur_num is None
                    or target is None
                    or quest.cur_num < target
                )
            ):
                yield quest, quest_dungeon, quest_level

    def _active_quest_id(self, snapshot: Snapshot) -> int | None:
        """Return any active fixed, kill, or random quest on this floor."""
        return self._active_fixed_quest_id(snapshot) or self._active_kill_quest_id(
            snapshot
        )


    def _visible_unviable_quest_target(
        self, snapshot: Snapshot, hostiles: list[MonsterState]
    ) -> bool:
        quest_id = self._active_kill_quest_id(snapshot)
        if quest_id is None or self.approved_quest_strategy(quest_id) is not None:
            return False
        race_id = self._quest_target_race_id(snapshot.quests[quest_id])
        if race_id is None or race_id <= 0:
            return False
        targets = [
            monster for monster in hostiles if monster.race_id == race_id
        ]
        if len(targets) != 1:
            return False
        weapon = next(
            (
                item
                for item in snapshot.equipment
                if item.slot == "main_hand"
            ),
            None,
        )
        if (
            weapon is None
            or snapshot.player.main_hand_blows <= 0
            or self._main_hand_dps(snapshot, weapon) <= 0
        ):
            # No projection inputs means "unknown", not an unwinnable verdict.
            return False
        target = targets[0]
        if (
            self._unique_fight_projection(
                snapshot,
                hostiles,
                target,
                player_speed=snapshot.player.speed,
            )
            is not None
        ):
            return False
        return not speed_dose.available(self, snapshot) or self._unique_fight_projection(
            snapshot,
            hostiles,
            target,
            player_speed=snapshot.player.speed + SPEED_POTION_BONUS,
            extra_turns=1,
        ) is None

    def _latch_unviable_quest_return(
        self, snapshot: Snapshot, hostiles: list[MonsterState]
    ) -> None:
        """Delegate an unwinnable runtime quest to the return owner: a visible target the
        duel projection cannot beat, or a target shown in sight or by detection as a T1
        (hunt_target.quest_target_unbeatable, owner 2026-11-13 「階を諦めて帰還する」).

        Not on the 99F/100F floors of the finale's expedition: Oberon and the Serpent are the
        battle's (angband_finale_battle), which alone decides the leave (n1-c life-217
        2026-11-21 12:29:06: Oberon detected as a T1 latched this return on 99F)."""
        from hengbot import angband_finale_battle  # import cycle
        if angband_finale_battle.applies(self, snapshot):
            return
        if (
            self._unviable_quest_floor != snapshot.floor_key
            and (self._visible_unviable_quest_target(snapshot, hostiles)
                 or hunt_target.quest_target_unbeatable(self, snapshot))
        ):
            self._unviable_quest_floor = snapshot.floor_key
        if self._unviable_quest_floor != snapshot.floor_key:
            return
        return_start.start(self, "quest-unviable")



    def _deepest_floor_escape_kit_empty(self, snapshot: Snapshot) -> bool:
        """Return whether this deepest floor has no usable scroll escape rung."""
        recall_max_depth = snapshot.dungeon_recall_depths.get(
            snapshot.floor_key[0], snapshot.dungeon_level
        )
        return (
            snapshot.player.class_id >= 0
            and snapshot.dungeon_level >= recall_max_depth
            and self._find_phase_scroll(snapshot) is None
            and self._count_teleport_scrolls(snapshot) == 0
        )


    def _locked_kill_quest_targets(
        self, snapshot: Snapshot, hostiles: list[MonsterState]
    ) -> list[MonsterState]:
        """Return visible runtime quest targets that ordinary combat should own."""
        quest_id = self._active_kill_quest_id(snapshot)
        if (
            quest_id is None
            or not self._quest_floor_exit_locked(snapshot)
            or self.approved_quest_strategy(quest_id) is not None
        ):
            return []
        race_id = self._quest_target_race_id(snapshot.quests[quest_id])
        if race_id is None or race_id <= 0:
            return []
        return [monster for monster in hostiles if monster.race_id == race_id]

    def _floor_navigation_exit_locked(self, snapshot: Snapshot) -> bool:
        """Gate exhausted-floor stair navigation for every active quest kind."""
        return (
            self._active_fixed_quest_id(snapshot) is not None
            or self._quest_floor_exit_locked(snapshot)
        )




    def _known_fixed_quests(self, snapshot: Snapshot) -> dict[int, QuestState]:
        """Join disclosed fixed-quest state with sanctioned static knowledge."""
        key = (
            tuple(sorted(snapshot.quests.items())),
            id(self._quest_knowledge),
            self._instance_profile,
        )
        known = decision_memo(
            self,
            "known-fixed-quests",
            snapshot,
            key,
            lambda: self._build_known_fixed_quests(snapshot),
        )
        # Preserve the historical fresh-dictionary result for every caller.
        return dict(known)

    def _build_known_fixed_quests(
        self, snapshot: Snapshot
    ) -> dict[int, QuestState]:
        """Build the snapshot join; decision memoization wraps this pure step.

        A quest the instance skips (``fixed_quest_skipped``) is left out in every status: never
        requested, travelled to or entered, and nothing in town waits or buys for it."""
        known = {
            quest_id: quest for quest_id, quest in snapshot.quests.items()
            if not (quest.fixed and self.fixed_quest_skipped(quest_id))
        }
        for quest_id in FIXED_QUEST_ALLOWLIST:
            if quest_id in known or self.fixed_quest_skipped(quest_id):
                continue
            info = self._quest_knowledge.get(quest_id)
            if info is None or info.flags & QUEST_FLAG_SILENT:
                continue
            # The emitter exports TAKEN, COMPLETED, TOWER STAGE_COMPLETED,
            # FINISHED, FAILED, and FAILED_DONE quests.  Therefore a missing,
            # non-silent allowlisted quest from the static table can only be
            # UNTAKEN.  Exported state always wins above, in every status.
            known[quest_id] = QuestState(
                id=quest_id,
                name=info.name,
                status=QUEST_STATUS_UNTAKEN,
                type=info.type,
                level=info.level,
                flags=info.flags,
                fixed=True,
            )
        return known






    def fixed_quest_readiness_state(self) -> dict:
        state = dict(self._fixed_quest_readiness)
        verdicts = quest_value.facts(self)
        if verdicts:
            state["quest_value"] = verdicts
        failure = getattr(self, "_opening_q1_failure", None)
        if failure is not None:
            state["opening_route_failure"] = failure
        return state









    def _bounty_cashout_key(self, snapshot: Snapshot) -> str | None:
        """Redeem every known wanted remain before ordinary town maintenance."""
        if not snapshot.in_town:
            return None
        bounties = [item for item in snapshot.inventory if item.is_bounty]
        if not bounties:
            return None

        def offer(key):
            self._offer_execution(
                key, producer="quest-request", work_id="normal-step4-bounty",
                next_step="bounty.resume", continuation="bounty.resume",
                expected_effect="bounty-removed", budget_ref="quest-request",
            )
            return key

        if not self._bounty_office_in_town(snapshot):
            # Building numbers are per town (lib/edit/towns): only the Outpost
            # has the Hunter's office as building 13; Morivant's 13 is the
            # Trump Tower, whose menu has no 'c' (D34 bounty:cashout).  The
            # remains keep, like an unreachable office.
            self._offer_execution_no_step(
                producer="quest-request", work_id="normal-step4-bounty",
                cause="bounty-office-not-in-town",
            )
            return None

        office_pos = (
            self._town_map.building_position(HUNTER_OFFICE_BUILDING_TYPE)
            if self._town_map_active(snapshot)
            else None
        )
        here = snapshot.grid_at(snapshot.player.position)
        on_office = (
            here is not None and here.building_type == HUNTER_OFFICE_BUILDING_TYPE
        ) or (office_pos is not None and snapshot.player.position == office_pos)
        if on_office:
            # Walking onto the office opens its menu; standing on it is a no-op,
            # so a path-to-self returns nothing and the office reads as "missing".
            # Hop to an adjacent tile and let the next approach walk back on to
            # cash out the remaining bounties (mirrors the store re-entry hop).
            neighbors = self._walkable_neighbors(snapshot, snapshot.player.position)
            if neighbors:
                self.last_reason = "bounty:step-off"
                self._declare_reach(neighbors[0])
                return offer(self._step_toward(snapshot, neighbors[0]))
            self._offer_execution_no_step(
                producer="quest-request", work_id="normal-step4-bounty",
                cause="bounty-office-step-off-unavailable",
            )
            return None

        self._claim_target_capture = []
        try:
            step = self._nearest_goal_step(
                snapshot,
                lambda grid: grid.building_type == HUNTER_OFFICE_BUILDING_TYPE,
            )
        finally:
            step_target = self._take_claim_target()
        if step is None and office_pos is not None:
            step = self._town_map_goal_step(snapshot, office_pos)
        if step is None:
            # The remains keep. An unavailable office must not strand other
            # town errands behind a sticky block, even after the bounty goes.
            self._offer_execution_no_step(
                producer="quest-request", work_id="normal-step4-bounty",
                cause="bounty-office-route-unavailable",
            )
            return None

        self.last_reason = "bounty:approach"
        self._declare_reach(office_pos if office_pos is not None else step_target)
        grid = snapshot.grid_at(step)
        enters_office = (
            grid is not None
            and grid.building_type == HUNTER_OFFICE_BUILDING_TYPE
        ) or (office_pos is not None and step == office_pos)
        if enters_office:
            self.last_reason = "bounty:cashout"
            return offer(self._step_toward(
                snapshot,
                step,
                tail="c" + ("y" * len(bounties)) + LEAVE_STORE_KEY,
            ))
        # The game's travel to the office's side (town_travel); the office's
        # own continuation (bounty.resume) stays the declared work.
        travel = town_travel.building_key(
            self, snapshot, office_pos if office_pos is not None else step_target,
            "bounty:approach")
        if travel is not None:
            return offer(travel)
        return offer(self._step_toward(snapshot, step))

    def _observe_navigation_commitments(self, snapshot: Snapshot) -> None:
        """Charge a committed loot goal after each step of its own walk until it expires.

        Only the board after the loot walk's own step (``_loot_walked_target``) is charged: a
        decision another owner took did not pursue the goal, so it does not stall it.  The
        ledger charged the goal on every decision whoever took it, and an owner that holds
        the player still for long spent the walk's budget: n1-c life-205 (Orc cave 23F,
        2026-11-13 19:17:22) deferred a polearm three cells away for the floor on the 32nd
        board of an ``anaguma:hold`` in the pocket beside it, and the visit returned by
        ``stuck:recall-escape`` with it on the floor (13:26 the same with a choke hold, for
        which ``_set_aside_loot_goal`` was added to that one owner).
        """
        committed_loot = self._loot_target
        walked = self.__dict__.get("_loot_walked_target")
        self._loot_walked_target = None
        previous_position = self._recent[-2] if len(self._recent) >= 2 else None
        jumped = (
            previous_position is not None
            and previous_position.distance_to(snapshot.player.position) > 1
        )
        if (
            committed_loot is not None
            and jumped
            and committed_loot not in self._loot_ledger_rearmed
        ):
            self._loot_ledger_rearmed.add(committed_loot)
            self._nav_ledger.rearm(
                "loot", committed_loot,
                distance=snapshot.player.position.distance_to(committed_loot),
            )
        if committed_loot is not None and snapshot.player.position == committed_loot:
            # Standing on the committed loot is its arrival: the pickup on
            # this board decides it, not the stall budget.  n1-b life-377
            # (2026-11-12 11:13, Outpost Home): the walk reached the armour
            # pile once (best distance 0) while the Home errands took the
            # board, the town errands then walked the budget out, and every
            # later arrival counted as one more stalled decision: the pile
            # was deferred on the cell itself, the pickup refused, the Home
            # approach stepped back, and seek-loot walked out again from the
            # entrance until owner-retired-burst.
            self._nav_ledger.release("loot", committed_loot)
        elif committed_loot is not None and not jumped and walked == committed_loot:
            self._nav_ledger.observe(
                "loot",
                committed_loot,
                snapshot.player.position.distance_to(committed_loot),
            )
            if self._nav_ledger.is_expired("loot", committed_loot):
                self._deferred_loot.add(committed_loot)
                self._nav_ledger_deferred_loot.add(committed_loot)
                if not (self._known_loot - self._deferred_loot):
                    self._loot_defer_blocker = "navigation-ledger:loot"
                elif self._loot_defer_blocker == "navigation-ledger:loot":
                    self._loot_defer_blocker = None
                if self._loot_target == committed_loot:
                    self._release_claim_goal(
                        "loot-navigation-expired", committed_loot, owners=CLAIM_LOOT_OWNERS
                    )
                    self._loot_target = None
        identity = self._explore_goal_identity
        if identity is not None:
            kind = f"explore:{identity.kind.value}"
            self._nav_ledger.observe(
                kind,
                identity.position,
                snapshot.player.position.distance_to(identity.position),
            )
            if self._nav_ledger.is_expired(kind, identity.position):
                self._retire_explore_goal(identity)

        guarded = self._guarded_paralyzers(snapshot, self._strategic_hostiles(snapshot))
        for monster in guarded:
            self._nav_ledger.observe(
                "paralyzer-guard",
                monster.position,
                snapshot.player.position.distance_to(monster.position),
            )
            if self._nav_ledger.is_expired("paralyzer-guard", monster.position):
                guarded_loot = {
                    loot for loot in self._known_loot
                    if loot.distance_to(monster.position) <= 1
                }
                self._deferred_loot.update(guarded_loot)
                self._safety_deferred_loot.update(guarded_loot)


    @safety_watch.watched("policy._loot_before_recall_calm")  # record only (owner 2026-11-15 Q9)
    def _loot_before_recall_calm(self, snapshot: Snapshot) -> bool:
        """Nothing on this board threatens the player.

        User decision 2026-09-23 (topic loot-before-recall):
        「見えている分は全部拾う」, narrowed by the follow-up answer
        「待ち時間だけに統一（推奨）」 — reading the Word of Recall is never
        delayed; the countdown it starts (randint0(21) + 15 game turns, see
        recall_player in src/spell-kind/spells-world.cpp) is spent collecting
        the visible floor loot instead of standing still.  Danger returning
        sends the bot straight back to the wait/survival behaviour, so the
        whole condition is re-decided on every board rather than latched.

        Owner 2026-11-18 (「見える敵がいなければ拾う」): 「テレパシーで感じている
        敵だけの敵は数えない。見える敵がいず、HP が低くなければ、待ちの残りで
        届く品を拾う。見える敵が出たら今のとおりすぐやめる。」  Only the visible
        hostiles close the gate; a monster known only through telepathy or
        detection (``detected_monsters``) no longer does.  Until then it did,
        and with telepathy on 50F+ every wait board with an item in reach and
        nothing in view was refused (pdca deep-efficiency-after-1118: 362 such
        decisions, one ``return:seek-loot`` in 2.7 hours x 2 characters).  The
        reach stays recall_wait_reach's (owner 2026-11-17), and the read itself
        is never delayed.  The prediction is the same quantity the decision log
        prints as ``threat_prediction.total``, over the visible hostiles; on a
        board that passes the emptiness check it is zero by construction, and
        it is evaluated (not assumed) so the gate fails first if the list ever
        admits a monster.
        """
        if snapshot.in_town:
            return False
        # Below the low-HP walk threshold (user 2026-10-03) the board is not
        # calm, monsters or not:
        # live Forest 32F 2026-10-03 03:46:39, return:seek-loot at HP 108/731
        # right after an emergency teleport away from unseen casters.
        if snapshot.player.hp < self._low_hp_walk_threshold(snapshot.player.max_hp):
            return False
        # Supervisor 2026-12-10 (n1-e life-007, Angband 83F): an unseen caster's Fire Ball hit the
        # player on the board the Recall was read (5809537); the wait then walked four
        # ``return:seek-loot-unknown`` steps and the next two unseen hits killed it.  On 80F+ an
        # unseen hit that still stands (threat_projection ``pressure_hits``: on this floor, within
        # PRESSURE_PLAYER_TURNS, within spell range of here) leaves the board to the ladder.
        if snapshot.dungeon_level >= UNSEEN_HIT_CALM_DEPTH:
            from hengbot import threat_projection  # import cycle
            if threat_projection.pressure_hits(self, snapshot):
                return False
        hostiles = [
            monster for monster in snapshot.visible_monsters if monster.hostile
        ]
        if hostiles:
            return False
        return self.threat_prediction(snapshot, hostiles)["total"] == 0

    def _rearm_navigation_ledger_loot(self) -> None:
        """Hand ledger-expired loot one fresh budget, once per floor visit.

        A calm recall countdown is a distinct opportunity to collect an item
        previously abandoned after a genuine pursuit stall. Relocation and
        recall share one fresh budget per position for the floor visit.
        """
        for position in sorted(
            self._nav_ledger_deferred_loot - self._loot_ledger_rearmed,
            key=lambda item: (item.y, item.x),
        ):
            self._loot_ledger_rearmed.add(position)
            self._nav_ledger_deferred_loot.discard(position)
            self._nav_ledger.rearm("loot", position)
            self._deferred_loot.discard(position)
        if (
            self._loot_defer_blocker == "navigation-ledger:loot"
            and not self._nav_ledger_deferred_loot
        ):
            self._loot_defer_blocker = None

    def _has_usable_ranged_option(self, snapshot: Snapshot) -> bool:
        return self._matching_ammo(snapshot) is not None or any(
            item.is_torch and item.fuel > 0
            and 1 <= snapshot.dungeon_level <= TORCH_THROW_MAX_DEPTH
            for item in snapshot.inventory
        )


    def _nearest_position_step(
        self, snapshot: Snapshot, targets: set[Position]
    ) -> Position | None:
        if not targets:
            return None
        start = snapshot.player.position
        seen = {start}
        queue: deque[tuple[Position, Position | None]] = deque([(start, None)])
        # For the town hold (rev 9.3 R2): see ``_nearest_goal_step``.
        capture = self.__dict__.get("_claim_target_capture")
        refused = walk_vetoes.retreat_left(self, snapshot)
        while queue:
            position, first_step = queue.popleft()
            if position != start and position in targets:
                if capture is not None:
                    capture.append(position)
                return first_step
            for neighbor in self._walkable_neighbors(snapshot, position):
                # Same lethal-danger weight as every other routing BFS: a
                # device-recovery route through an avoided cell would repeat
                # _step_toward's refusal forever on this static floor.
                if neighbor in seen or neighbor in refused:
                    continue
                seen.add(neighbor)
                queue.append(
                    (neighbor, neighbor if first_step is None else first_step)
                )
        return None

    def loot_state(self, snapshot: Snapshot) -> dict:
        """Decision telemetry for visible, remembered, and blocked floor loot."""
        hostiles = self._strategic_hostiles(snapshot)
        defer_blocker = getattr(self, "_loot_defer_blocker", None)
        visible = [
            {
                "position": {"y": grid.position.y, "x": grid.position.x},
                "count": grid.object_count,
                "unsafe": grid.unsafe,
                "distance": snapshot.player.position.distance_to(grid.position),
            }
            for grid in snapshot.grids.values()
            if grid.object_count > 0 and grid.passable
        ]
        return {
            "visible": visible,
            "known": [
                {"y": position.y, "x": position.x}
                for position in sorted(self._known_loot, key=lambda pos: (pos.y, pos.x))
            ],
            "target": (
                {"y": self._loot_target.y, "x": self._loot_target.x}
                if self._loot_target is not None
                else None
            ),
            "deferred": [
                {"y": position.y, "x": position.x}
                for position in sorted(
                    self._deferred_loot | self._unseen_deferred_loot,
                    key=lambda pos: (pos.y, pos.x),
                )
            ],
            "blocker": (
                self._loot_block_reason(snapshot, hostiles)
                or defer_blocker
            ),
        }


    def _find_recall_scroll(self, snapshot: Snapshot) -> InventoryItem | None:
        # Owner 2026-11-20 「帰還による離脱は成功時と魔力復活の薬を予定の倍以上使ったときのみ」: on the
        # 99F/100F floors of the finale's expedition no other rule finds a Word of Recall to
        # read (finale_prep ``recall_closed``; n1-b life-411 2026-11-21 09:02:18 read one under
        # deep-teleport:recall, 09:07:45 summoner:recall, 09:14:53 esp-threat:leave-recall).
        if finale_prep.recall_closed(self, snapshot):
            return None
        return self._recall_in_hand(snapshot)

    def _recall_in_hand(self, snapshot: Snapshot) -> InventoryItem | None:
        """What a recall read uses now, the finale's closure aside, else None: a carried scroll;
        with none, the dungeon's charged Rod of Recall (``_recall_rod_means``); else the caster's
        Word of Recall (the supervisor 2026-11-27, ``_recall_spell_means``); last, in a dungeon, a
        Magic-Eater's absorbed Rod of Recall (relocation_means ``absorbed_recall``).  ``_read_key``
        reads, zaps or casts it.  The one answer of ``_find_recall_scroll``, the sensed T1 leave
        (threat_tiers) and the tiers' escape means (threat_escape).

        n1-d life-025 (Quest 33, 2026-12-27 13:27:09): its Recall scrolls and Healing spent, 85
        absorbed teleports to the death, the absorbed Recall charged (7 of 7, 96%) and unread."""
        from hengbot import relocation_means  # import cycle

        return (self._first_item(snapshot, lambda it: it.is_recall_scroll)
                or self._recall_rod_means(snapshot)
                or self._recall_spell_means(snapshot)
                or relocation_means.absorbed_recall(self, snapshot))

    def _recall_rod_means(self, snapshot: Snapshot) -> InventoryItem | None:
        """The charged Rod of Recall as the dungeon's read once no scroll is left, else None.

        The rod calls the scroll's recall_player (cmd-zaprod.cpp SV_ROD_RECALL).  In town and on
        the surface it stays the departure's read (``_town_recall_device``).  A rod below
        teleport_away_carry ``USABLE_MIN_SUCCESS`` is no means (owner 2026-11-16 「成功率50%未満は
        使える手に数えない」).  n1-b life-472 (Warrior-Mage Lv34, Angband 35F, 2026-12-25): fire
        burnt its Recall scrolls and every spell book; the rod (98%) stayed unused in the pack
        until the loop detector stopped the bot twice."""
        from hengbot import destruction_means, teleport_away_carry  # import cycle

        if snapshot.dungeon_level <= 0:
            return None
        rod = self._carried_recall_rod(snapshot, charged=True)
        if rod is None or destruction_means.device_success(
                snapshot.player, "rod", RECALL_ROD_LEVEL) < teleport_away_carry.USABLE_MIN_SUCCESS:
            return None
        return rod

    def _recall_spell_means(self, snapshot: Snapshot):
        """The caster's Word of Recall castable now (realm_spells.recall_means), else None: the
        one place a recall read finds the spell (``_find_recall_scroll``, the threat rungs'
        recall means)."""
        from hengbot import realm_spells
        return realm_spells.recall_means(self, snapshot)

    def _recall_spell_unit(self, snapshot: Snapshot) -> int:
        """1 when the caster holds Word of Recall (realm_spells.recall_held: learned, its book
        carried, reliable, within the maximum mana), else 0: one recall unit as a Rod of Recall
        is (``_count_recall_means``, ``_dungeon_recall_units``)."""
        from hengbot import realm_spells
        return int(realm_spells.recall_held(self, snapshot))

    def _dungeon_recall_units(self, snapshot: Snapshot) -> int:
        """The recall reads the dungeon has to go home with: the carried scrolls and the held
        Word of Recall (``_recall_spell_unit``).  The gates that asked for a carried scroll
        (the entry, the shortage retreat, the walk home) read this."""
        return self._count_recall_scrolls(snapshot) + self._recall_spell_unit(snapshot)

    def _town_recall_device(self, snapshot: Snapshot) -> InventoryItem | None:
        """What the town departure reads Recall with: a charged Rod of Recall, then the caster's
        Word of Recall, before a scroll (the rod and the spell are the departure's read,
        ``_count_recall_means``; the scrolls stay for the way home)."""
        return (self._carried_recall_rod(snapshot, charged=True)
                or (self._recall_spell_means(snapshot)
                    if not finale_prep.recall_closed(self, snapshot) else None)
                or self._find_recall_scroll(snapshot))

    def _town_recall_device_key(
        self, snapshot: Snapshot, device: InventoryItem, selection: str
    ) -> str | None:
        """Read the scroll, or zap the rod, answering choose_dungeon with ``selection``."""
        if device.is_recall_rod:
            return reserved_item_command(self, snapshot, "rod", device, suffix=selection)
        return self._read_key(snapshot, device, selection)



    def _track_idle_items(
        self, snapshot: Snapshot, previous_floor: tuple[int, int, int] | None
    ) -> None:
        # Per item signature, count consecutive dives it went unused — never consumed
        # (its carried count dropped: quaffed / read / eaten / wielded away). Used
        # items reset to 0; anything carried through >= UNUSED_DIVE_LIMIT whole dives
        # untouched is dead weight the Home-deposit routine can stash (see
        # _home_deposit_candidate). Runs every observe; the town<->dungeon edges drive
        # the accounting.
        cur_counts: dict[tuple[str, int, int], int] = {}
        for it in snapshot.inventory:
            sig = self._item_signature(it)
            cur_counts[sig] = cur_counts.get(sig, 0) + it.count
        prev_dungeon = previous_floor[0] if previous_floor else 0
        if not snapshot.in_town:
            if prev_dungeon == 0:  # a fresh dive begins
                self._dive_used_sigs = set()
            else:
                for sig, count in self._prev_inv_counts.items():
                    if cur_counts.get(sig, 0) < count:
                        self._dive_used_sigs.add(sig)  # consumed or wielded away = used
        elif prev_dungeon != 0:  # a dive just ended
            self._item_idle_dives = {
                sig: (
                    0
                    if sig in self._dive_used_sigs
                    else self._item_idle_dives.get(sig, 0) + 1
                )
                for sig in cur_counts  # drop signatures we no longer carry
            }
        self._prev_inv_counts = cur_counts

    def _resistance_depth_limit(self, snapshot: Snapshot) -> int:
        # The deepest floor the character can dive without a lethal resistance gap:
        # the first floor with a missing gate ends it (DEPTH_ABILITY_REQUIREMENTS).
        limit = 0
        for depth in range(1, 128):
            if self._missing_required_abilities(snapshot, depth):
                break
            limit = depth
        return limit


    def _guardian_descent_blocked(self, snapshot: Snapshot) -> bool:
        return self._guardian_floor_blocked(
            snapshot, snapshot.floor_key[0], snapshot.dungeon_level
        )

    def _guardian_floor_blocked(
        self, snapshot: Snapshot, dungeon_id: int, depth: int
    ) -> bool:
        """Whether ``depth`` of ``dungeon_id`` is a guardian floor the kit cannot pass.

        The guardian floor is the dungeon's last (``max_depth``; the game places the
        final guardian there).  Owner 2026-11-11 (PLAN-50F C2, P5): 「50F以降の探索方法を
        見直す。能力的には64Fから成果を得るのに十分である。」 -- the floor above it (the
        Castle's 64F) is explored like any other; only the descent onto the guardian
        floor is refused while the kit cannot pass it (descent callers ask with the
        stair's destination).

        The standing floor's form is ``_guardian_descent_blocked`` (the
        ``guardian-kit-insufficient`` return); ``_pick_alternate_dungeon`` asks
        the same question of a candidate's recall landing before switching to it.

        While the finale is prepared (owner 2026-11-26 「守護者は追わない」, finale_prep
        ``forbids_hunting``) an unconquered guardian floor is refused whatever the kit: going
        down onto it is going to its guardian.
        """
        info = self._dungeon_knowledge.get(dungeon_id)
        return bool(
            info is not None
            and info.guardian_id > 0
            and dungeon_id not in snapshot.conquered_dungeon_ids
            and depth >= info.max_depth
            and (finale_prep.forbids_hunting(self, snapshot)
                 or not self._guardian_fight_viable(snapshot, info))
        )




    def _surface_recall_selection(self, snapshot: Snapshot) -> str | None:
        """The choose_dungeon letter of the established recall destination."""
        dungeon_id = self._pending_recall_dungeon_id
        if dungeon_id is None:
            destination, dungeon_id = self._town_recall_destination(snapshot)
            if destination is None:
                return None
        return self._recall_selection_key(snapshot, dungeon_id)

    @staticmethod
    def _recall_selection_key(snapshot: Snapshot, dungeon_id: int) -> str | None:
        """The Recall menu letter of ``dungeon_id``: its place in the entered list the menu shows
        (choose_dungeon), else None.  Never dungeon 0 (Wilderness, dungeon_knowledge
        ``WILDERNESS_DUNGEON_ID``), even when the game lists it; the other letters keep their
        places."""
        if dungeon_id == WILDERNESS_DUNGEON_ID:
            return None
        if snapshot.entered_dungeon_ids:
            try:
                index = snapshot.entered_dungeon_ids.index(dungeon_id)
            except ValueError:
                return "a" if snapshot.recall_dungeon_id == dungeon_id else None
            return chr(ord("a") + index)
        if snapshot.recall_dungeon_id == dungeon_id:
            return "a"
        return None






    def _next_depth_supply_shortage(self, snapshot: Snapshot) -> bool:
        return self._depth_supply_shortage(snapshot, snapshot.dungeon_level + 1)

    def _depth_supply_shortage(self, snapshot: Snapshot, depth: int) -> bool:
        """Whether the agreed return supplies fall short for landing on ``depth``."""
        if (
            snapshot.player.class_id < 0
            or snapshot.in_town
            or snapshot.dungeon_level < 1
        ):
            return False
        ledger = self._supply_ledger(snapshot, depth)
        return any(
            status.kind != "recall"
            and status.count < status.required_return
            and (status.obtainable or depth > WALK_OUT_MAX_DEPTH)
            for status in ledger.values()
        )


    def _on_global_wilderness_map(self, snapshot: Snapshot) -> bool:
        """Classify the measured global-map command space."""
        global_map = self._wilderness_map
        return (
            global_map is not None
            and snapshot.width == global_map.width
            and snapshot.height == global_map.height
            and snapshot.town_id == -1
            and snapshot.town_index == 0
            and not snapshot.in_town
        )





    @claims(ClaimOwner.DETECTORS)
    def _bound_escape_wait(self, snapshot: Snapshot, key: str) -> str:
        """Let registered escape WAITs spend their policy budget, then stop.

        Counts are floor-scoped and are intentionally not reset by intervening
        ladder rungs: an escape ladder that alternates WAIT with rejected moves
        must still reach its visible terminal.
        """
        reason = self.last_reason
        limit = ESCAPE_BUDGETED_WAIT_LIMITS.get(reason)
        if key != WAIT_KEY or limit is None:
            return key
        if self._escape_wait_budget_floor != snapshot.floor_key:
            self._escape_wait_budget_floor = snapshot.floor_key
            self._escape_wait_decisions.clear()

        if reason == "combat:disengage-wait":
            used = self._fruitless_disengage_decisions
        else:
            self._escape_wait_decisions[reason] += 1
            used = self._escape_wait_decisions[reason]
        remaining = max(0, limit - used)
        self.escape_ladder_telemetry = {
            "ladder": reason.split(":", 1)[0],
            "rung": reason,
            "budget_remaining": remaining,
            "owner": self._escape_state.owner,
        }
        if reason == "combat:disengage-wait":
            # The next policy decision emits the ladder's established visible
            # terminal, combat:fruitless. Preserve that public reason.
            self.escape_ladder_telemetry["reason"] = reason
            return key
        if used >= limit:
            self.last_reason = "livelock:exhausted"
            self.escape_ladder_telemetry["reason"] = self.last_reason
        else:
            self.escape_ladder_telemetry["reason"] = reason
        return key

    def _update_navigation_progress(self, snapshot: Snapshot) -> None:
        """Advance the mode-independent no-progress invariant (R1).

        Called once per decision, after _decide. "Progress" is defined by
        observable outcomes, not by which mode produced the decision — reason
        exemption lists are exactly how the 41-cell descent triad evaded every
        earlier detector.
        """
        if snapshot.in_town or snapshot.store is not None:
            self._nav_stall_count = 0
            self._nav_exhausted = False
            self._nav_escape_steps = 0
            return
        coverage = len(self._remembered_marked_t)
        marker = (
            snapshot.player.gold,
            len(snapshot.inventory),
            len(snapshot.equipment),
        )
        progress = (
            coverage > self._nav_known_high
            or self._nav_ledger.improved_this_decision
            or marker != self._nav_progress_marker
            or snapshot.player.recalling
            # Stepped onto a first-visit tile this decision: any walk over
            # fresh ground (a long return backtrack aside) is real locomotion,
            # not a loop. Standing still never counts (position unchanged).
            or (
                self._position_changed
                and self._visit_counts[snapshot.player.position] <= 1
            )
            # Combat counts only when actually ENGAGED — adjacency or a
            # fighting decision. A monster merely visible across the floor
            # (unreachable, feared, asleep behind glass) must not reset the
            # counter, or a varied livelock with a spectator never trips.
            or (
                self._combat_fruitful
                and (
                    bool(self._physical_adjacent_hostiles(snapshot))
                    or self.last_reason.startswith(
                        ("melee", "ranged", "flee", "hunt", "emergency", "quest:")
                    )
                )
            )
        )
        self._nav_known_high = max(self._nav_known_high, coverage)
        self._nav_progress_marker = marker
        if progress:
            self._nav_stall_count = 0
            return
        self._nav_stall_count += 1
        if self._nav_stall_count >= NAV_NO_PROGRESS_LIMIT:
            self._nav_exhausted = True
            self._window_edge_fallback_pending = True


    def _productive_choke_hold(self, snapshot: Snapshot) -> bool:
        """A choke kill is progress and must not arm or dispatch walk-out."""
        if (
            not self.last_reason.startswith("melee:choke")
            or self._open_neighbor_count(snapshot, snapshot.player.position)
            > SUMMONER_CHOKE_NEIGHBORS - 1
            or not self._combat_outcomes
            or snapshot.floor_key != self._combat_outcome_floor
        ):
            return False
        previous = self._combat_outcomes[-1]
        # Visibility churn is not a kill: rear breeders routinely move behind
        # walls at a corridor mouth.  Use only engine-backed reward progress so
        # a kill-less shuffling swarm still reaches the bounded walk-out.
        return bool(
            snapshot.player.exp > previous[0]
            or snapshot.player.gold > previous[1]
        )


    @claims(ClaimOwner.ESCAPE)
    def _fruitless_disengage_key(
        self, snapshot: Snapshot, hostiles: list[MonsterState]
    ) -> str | None:
        if self._fruitless_disengage_floor != snapshot.floor_key:
            return None
        if (
            not hostiles
            and any(
                monster.hostile and self._is_weak_breeder(snapshot, monster)
                for monster in snapshot.visible_monsters
            )
        ):
            self._fruitless_disengage_floor = None
            self._fruitless_disengage_decisions = 0
            if (self._last_return_trigger is None
                    and not self._mining_abort_latched(snapshot)):
                self._returning_to_town = False
                self._note_return_end()
            if self._escape_state.owner == "disengage":
                self._escape_state.release()
            return None

        breeders = [monster for monster in hostiles if monster.can_multiply]
        mining_preemption = (
            self._fundraising_mode in {"prepare", "mine", "scavenge"}
            and snapshot.floor_key[0] == DUNGEON_YEEK_CAVE
            and snapshot.dungeon_level == 1
        )
        mining_threat_survivable = mining_preemption and (
            not hostiles
            or self.threat_prediction(snapshot, hostiles, 3)[
                "operational_total"
            ]
            * 2
            < snapshot.player.hp
        )
        if (
            mining_preemption
            and mining_threat_survivable
            and (
                (
                    breeders
                    and self._breeder_engagement_score
                    < BREEDER_CONTAINMENT_WINDOW + FRUITLESS_DISENGAGE_LIMIT
                )
                or (
                    not breeders
                    and self._breeder_engagement_score
                    < BREEDER_CONTAINMENT_WINDOW
                )
            )
        ):
            # Mining owns a bounded first attempt at clearing weak multipliers.
            # The engagement score keeps advancing while breeders remain visible,
            # so a swarm whose count never trends down still falls back to the
            # unchanged disengage episode and its visible terminal. Once genuine
            # absence decays the score below the declaration threshold, the stale
            # latch no longer blocks mining.  A run the ruled-out unique ended
            # (_mining_unbeatable_unique_abort_key) is not this latch's to
            # release: n1-c life-193 (Yeek cave 1F, 2026-11-10 19:3x) took the
            # abort's one step toward the up stairs, this branch cleared the
            # return on the next board, and the run went back to seek-loot
            # beside the sleeping Greater Hell-Beast until the loop detector.
            if not self._mining_abort_latched(snapshot):
                self._returning_to_town = False
                self._note_return_end()
            self._escape_state.release()
            return None
        if not breeders and self._fruitless_fight_is_winnable(snapshot, hostiles):
            return None
        threats = breeders or hostiles
        nearby_threat = bool(threats) and min(
            monster.distance for monster in threats
        ) <= 4
        quest_locked = self._floor_navigation_exit_locked(snapshot)

        # A quest floor cannot be abandoned, but once local retreat has broken
        # contact the disengage latch must not own every turn with WAIT.  Let
        # the ordinary quest objective continue until the swarm closes again;
        # only actual local-retreat attempts consume the bounded budget.
        if quest_locked and not nearby_threat:
            return None

        marked_now = len(self._remembered_marked_t)
        productive_walk_out = (
            self.last_reason == "combat:disengage-explore"
            and marked_now > self._fruitless_disengage_marked_high
        )
        self._fruitless_disengage_marked_high = max(
            self._fruitless_disengage_marked_high, marked_now
        )
        if (
            self._fruitless_disengage_decisions >= FRUITLESS_DISENGAGE_LIMIT
            and not productive_walk_out
        ):
            self.last_reason = "combat:fruitless"
            self._escape_state.release()
            return WAIT_KEY
        if not productive_walk_out and nearby_threat:
            # Productive walk-out steps do not spend the fruitless allowance.
            # Neither do decisions after contact has genuinely broken.
            # Termination is preserved because marked growth is bounded by the
            # finite floor; later zero-growth decisions under threat consume.
            self._fruitless_disengage_decisions += 1
            self._fruitless_disengage_spent_this_decision = True
        self._escape_state.budgets["fruitless-disengage"] = (
            self._fruitless_disengage_decisions
        )
        self._escape_state.enter("disengage", "combat:disengage")
        return_start.start(self)

        # On an ordinary floor, the latched return is the single owner of the
        # escape transaction.  Previously local retreat ran first whenever a
        # monster stayed within four cells, so it could starve recall issuance,
        # ignore an active recall countdown, and oscillate forever with a
        # pursuing monster.  Quest floors cannot use this exit path and retain
        # their bounded local-retreat behavior below.
        if snapshot.floor_key[2] == 0 and not quest_locked:
            # Once recall is active, local relocation can no longer starve the
            # recall transaction.  Do not stand still while breeders multiply
            # around the player merely because their attacks happen to deal no
            # damage: break contact first and let the existing countdown keep
            # running at the landing position.
            if snapshot.player.recalling and breeders and nearby_threat:
                if not snapshot.player.confused:
                    # *Destruction* is used blind too (owner 2026-11-08 「盲目でも使う」); the scroll needs sight.
                    if (used := destruction_use.key(self, snapshot)) is not None:
                        return used
                    scroll = None if snapshot.player.blind else self._escape_scroll(snapshot)
                    if scroll is not None:
                        reason = (
                            "emergency:teleport"
                            if scroll.is_teleport_scroll
                            else "emergency:phase"
                        )
                        return self._issue_emergency_consumable(
                            snapshot, scroll, reason
                        )
                # Recall is already counting down. Against a survivable swarm,
                # standing still costs nothing and holding avoids retreating into
                # a corner and ping-ponging there until recall lands. Only leave
                # the tile if staying is actually lethal, and then via a
                # non-oscillating move.
                threat = self.threat_prediction(
                    snapshot, hostiles, 3
                )["operational_total"]
                if threat * 2 < snapshot.player.hp:
                    self.last_reason = "combat:disengage-hold"
                    return WAIT_KEY
                move = self._disengage_move_or_escalate(
                    snapshot, breeders, hostiles
                )
                if move is not None:
                    return move
            key = self._return_to_town_key(snapshot, hostiles)
            if key is not None:
                if self.last_reason.startswith("return:"):
                    self.last_reason = (
                        "combat:disengage-" + self.last_reason[7:]
                    )
                self._escape_state.enter("disengage", self.last_reason)
                return key

        if nearby_threat:
            move = self._disengage_move_or_escalate(snapshot, threats, hostiles)
            if move is not None:
                return move

        # Quest floors must never be abandoned by the fruitless-combat escape
        # path.  Keep attempting local retreat until the visible stop lets an
        # operator resolve the encounter without silently failing the quest.
        if snapshot.floor_key[2] == 0:
            key = self._return_to_town_key(snapshot, hostiles)
            if key is not None:
                if self.last_reason.startswith("return:"):
                    self.last_reason = "combat:disengage-" + self.last_reason[7:]
                self._escape_state.enter("disengage", self.last_reason)
                return key
        self.last_reason = "combat:disengage-wait"
        return WAIT_KEY


    def _unprofitable_unique_disengage_key(
        self, snapshot: Snapshot, hostiles: list[MonsterState]
    ) -> str | None:
        """Leave a non-objective floor instead of grinding an inert unique."""
        if snapshot.in_town or snapshot.floor_key[2] != 0:
            return None
        if self._floor_navigation_exit_locked(snapshot):
            # A taken dungeon kill quest cannot leave or recall from its target
            # floor. Arming the floor-level disengage here transfers every turn
            # to local retreat; pursuing quest monsters then turn that retreat
            # into a damaging oscillation. Fight through the nearby pack (and
            # the harmless unique if it remains adjacent) instead.
            return None

        dungeon_id, level, _ = snapshot.floor_key
        dungeon = self._dungeon_knowledge.get(dungeon_id)
        objective_guardian_id = (
            dungeon.guardian_id
            if (
                dungeon is not None
                and dungeon_id == self._target_dungeon_id
                and level == dungeon.max_depth
            )
            else 0
        )
        candidates: list[MonsterState] = []
        for monster in hostiles:
            knowledge = self._monrace_knowledge.get(monster.race_id)
            if (
                knowledge is None
                or "UNIQUE" not in knowledge.flags
                or monster.race_id == objective_guardian_id
                or monster.can_summon
                or monster.can_multiply
                or knowledge.can_summon
                or knowledge.can_multiply
                or max(monster.max_melee_damage, knowledge.max_melee_damage) > 0
                or max(monster.max_ranged_damage, knowledge.max_ranged_damage) > 0
            ):
                continue
            if self._unique_fight_projection(
                snapshot,
                hostiles,
                monster,
                player_speed=snapshot.player.speed,
            ) is None:
                candidates.append(monster)

        if not candidates:
            return None

        self._fruitless_disengage_floor = snapshot.floor_key
        self._fruitless_disengage_decisions = self._escape_state.budgets[
            "fruitless-disengage"
        ]
        return_start.start(self)
        key = self._fruitless_disengage_key(snapshot, hostiles)
        if self.last_reason == "combat:fruitless":
            # The renamed wait's budget (FRUITLESS_DISENGAGE_LIMIT) is spent: a named stop, not
            # the driver's loop-detected one (owner 2026-11-23 (b)-1).
            self.last_reason = UNPROFITABLE_UNIQUE_FRUITLESS_REASON
            return key
        if self.last_reason.startswith("combat:disengage-"):
            self.last_reason = self.last_reason.replace(
                "combat:disengage-",
                "combat:avoid-unprofitable-unique-",
                1,
            )
        return key

    def has_edible(self, snapshot: Snapshot) -> bool:
        """Return whether the current character can eat something in the pack."""
        return self._find_edible(snapshot) is not None

    def _escape_scroll(
        self, snapshot: Snapshot, *, teleport_only: bool = False,
        beside_followers: bool = False,
    ) -> InventoryItem | None:
        # Reading needs sight and a clear head (cmd-read.cpp: cmd_limit_blind,
        # cmd_limit_confused refuse the read without using a turn; D31 n1-a
        # life-418 re-posted the refused read until the stalled-command stop).
        # A full teleport is preferred over a short phase.  ``teleport_only``
        # is for a rung that requires a teleport: owner 2026-11-02
        # 「ショートテレポートはテレポートの代替にならない」.
        player = snapshot.player
        if player.blind or player.confused or not self._can_read_scrolls(snapshot):
            return None
        # Owner 2026-11-09 「*破壊*>テレポートアウェイ>戦闘」: an adjacent monster that follows
        # the teleport (teleport_follower) makes no Teleportation or Phase Door an escape.
        # ``beside_followers``: the pack rung reads it anyway (teleport_follower.pack_teleport_key,
        # owner 2026-11-12: 3 or more followers, lethal).
        if not beside_followers and teleport_follower.followed(self, snapshot):
            return None
        teleport = self._find_teleport_scroll(snapshot)
        if teleport is None:
            # Owner 2026-11-26 「盗賊は魔法を使える」: with no Teleportation scroll carried, the
            # caster's Teleport stands in for it, then Short Teleport for a missing Phase Door
            # (realm_spells; a scroll never fails, so a carried one is read first).
            teleport = self._spell_escape_means(snapshot, SV_SCROLL_TELEPORT)
        # Coordinator 2026-12-16 (n1-c life-240): the absorbed Teleportation with no Teleportation
        # scroll left, and before the scroll off an urgent board (relocation_means, the one owner).
        from hengbot import relocation_means  # import cycle
        teleport = relocation_means.relocation_choice(self, snapshot, teleport)
        if teleport is not None or teleport_only:
            return teleport
        return (self._find_phase_scroll(snapshot)
                or self._spell_escape_means(snapshot, SV_SCROLL_PHASE_DOOR))

    def _spell_escape_means(self, snapshot: Snapshot, scroll_sval: int):
        """The caster's spell standing in for an escape scroll of ``scroll_sval`` (the finders'
        own refusals hold for it: a quest that forbids teleport, a refused relocation, the 50F+
        rule's no means), else None."""
        from hengbot.class_roles import casts_realm_spells
        if not casts_realm_spells(snapshot.player.class_id):
            return None
        if (quest_no_teleport.forbids(self, snapshot) or self._relocation_refused(snapshot)
                or deep_teleport.no_means(self, snapshot)):
            return None
        from hengbot import realm_spells
        return realm_spells.escape_means(self, snapshot, scroll_sval)


    def _consumable_fight_target(
        self, snapshot: Snapshot, monster: MonsterState
    ) -> bool:
        knowledge = self._monrace_knowledge.get(monster.race_id)
        if knowledge is not None and "UNIQUE" in knowledge.flags:
            return True
        quest_id = self._active_kill_quest_id(snapshot)
        if quest_id is None:
            return False
        quest = snapshot.quests.get(quest_id)
        race_id = self._quest_target_race_id(quest) if quest is not None else None
        return race_id is not None and race_id > 0 and monster.race_id == race_id


    def _committed_unique_fight_viable(
        self, snapshot: Snapshot, hostiles: list[MonsterState]
    ) -> bool:
        """Whether a committed supplied fight is still on (it is not fled, nor left by the
        3-turn lethal).  Where the tiers act it is the selected supply fight of threat tiers
        plan step 7 (``threat_tiers.committed_supply_fight_viable``); elsewhere today's
        supplied unique fight."""
        if threat_tiers.supply_fight_applies(self, snapshot):
            return threat_tiers.committed_supply_fight_viable(self, snapshot, hostiles)
        race_id = self._unique_combat_committed_race_id
        if race_id is None:
            return False
        targets = [
            monster
            for monster in hostiles
            if monster.race_id == race_id and monster.distance <= 1
        ]
        if (
            len(targets) != 1
            or snapshot.player.afraid
            or snapshot.player.blind
            or snapshot.player.confused
            or snapshot.player.paralyzed
            or any(monster.can_multiply for monster in hostiles)
            or any(
                monster.can_summon and monster.index != targets[0].index
                for monster in hostiles
            )
        ):
            return False
        return (
            self._unique_fight_projection(
                snapshot,
                hostiles,
                targets[0],
                player_speed=snapshot.player.speed,
            )
            is not None
        )





    @claims(ClaimOwner.QUEST_SWEEP)
    def _q22_opening_consumable_before_escape(
        self,
        snapshot: Snapshot,
        profile: StrategyProfile | None,
    ) -> str | None:
        """Preserve Q22's reviewed speed -> one teleport opening order.

        Emergency handling runs before the approved quest executor.  Without
        this narrow bridge, a dangerous first frame can spend an ordinary
        teleport before the executor gets a chance to quaff Speed.
        """
        if profile is None or profile.quest_id != 22:
            return None
        reposition = profile.engagement_plan.get("opening_reposition")
        if not isinstance(reposition, dict):
            return None
        phase = self._quest_strategy_opening_phase.get(profile.quest_id, 0)
        if phase == 0 and bool(reposition.get("speed_first", False)):
            speed = speed_dose.key(
                self, snapshot, "quest-strategy:q22-opening-speed",
                rearm=("_quest_strategy_opening_phase", profile.quest_id, 0))
            if speed is not None:
                self._quest_strategy_opening_phase[profile.quest_id] = 1
                return speed
        if phase == 1 and bool(reposition.get("teleport_once", False)):
            teleport = self._find_teleport_scroll(snapshot)
            if teleport is not None:
                self._quest_strategy_opening_phase[profile.quest_id] = 2
                self.last_reason = "quest-strategy:q22-opening-teleport"
                return self._read_key(snapshot, teleport)
        return None

    def _q22_reposition_active(
        self, profile: StrategyProfile | None
    ) -> bool:
        return (
            profile is not None
            and profile.quest_id == 22
            and self._quest_strategy_opening_phase.get(profile.quest_id, 0) == 2
        )

    def _q22_reposition_recovery_before_escape(
        self,
        snapshot: Snapshot,
        profile: StrategyProfile | None,
        hostiles: list[MonsterState],
    ) -> InventoryItem | None:
        """Apply Q22's sole HP-healing rule while routing to a goal cell.

        Movement owns this phase.  Healing may interrupt it only below the
        profile threshold with an adjacent enemy, and only when the potion's
        effective healing covers the next turn's expected damage.  In
        particular, three-turn operational lethality is not a healing trigger.
        """
        if not self._q22_reposition_active(profile):
            return None
        if not any(monster.distance <= 1 for monster in hostiles):
            return None
        heal_ratio = float(
            profile.consumable_plan.get(
                "heal_threshold_ratio", FIXED_QUEST_HEAL_HP_RATIO
            )
        )
        if snapshot.player.hp_ratio >= heal_ratio:
            return None
        expected_damage = self._predicted_damage(
            snapshot, hostiles, turns=1, expected=True
        )
        return self._find_heal_potion(snapshot, expected_damage=expected_damage)

    @staticmethod
    def _emergency_recall_leaves_danger(snapshot: Snapshot) -> bool:
        """Whether an emergency Word of Recall read escapes to the town.

        Only underground does recall return to the town.  On the surface
        (town or wilderness) spells-world.cpp recall_player asks which
        dungeon to recall *to* and, 15-35 turns later, lands the low-HP
        player on that dungeon's deepest floor: never an escape (D22,
        n1-c life-010 2026-10-30 08:28 read it beside a town monster at
        HP 14/129).

        Owner 2026-11-08 for the open wilderness: 「帰還は命が危ない時だけ、
        条件を満たす帰還先へ読む。」  There the emergency read is allowed and
        lands on a gated destination (``_wilderness_recall_selection``); the
        town keeps the D22 refusal.
        """
        return snapshot.dungeon_level >= 1 or bool(snapshot.on_open_wilderness)

    def _issue_emergency_consumable(
        self, snapshot: Snapshot, item: InventoryItem, reason: str
    ) -> str:
        # The 50F+ rule's substitute (deep_teleport) before the read is latched or watched.
        if (instead := deep_teleport.scroll_substitute(self, snapshot, item)) is not None:
            return instead
        # Quest 33's absorbed Teleportation before its scroll (owner 2026-11-19, n1-b life-418).
        from hengbot import quest_summon_answer  # it imports the policy's quest modules

        if (absorbed := quest_summon_answer.emergency_scroll_substitute(self, snapshot, item, reason)) is not None:
            return absorbed
        if (takeoff := self._anti_teleport_takeoff_key(snapshot, item)) is not None:
            # The piece first: no escape is read (or counted) on this decision.
            return takeoff
        self._emergency_return_active = True
        self._latch_repeat_emergency_return(snapshot, reason)
        signature = self._item_signature(item)
        pre_use_count = sum(
            candidate.count
            for candidate in snapshot.inventory
            if self._item_signature(candidate) == signature
        )
        item_kind = (
            "recall"
            if item.is_recall_scroll or item.is_recall_rod
            else "teleport"
            if item.is_teleport_scroll
            else "phase"
        )
        self._emergency_consumable_issue_watch = (
            snapshot.floor_key,
            snapshot.turn,
            snapshot.player.position,
            signature,
            pre_use_count,
            item_kind,
        )
        self.last_reason = reason
        self._post_owner_expectation(
            snapshot, reason, "inventory", "position", "recalling", "floor"
        )
        return self._read_key(snapshot, item)

    def _latch_repeat_emergency_return(self, snapshot: Snapshot, reason: str) -> None:
        """The dive's EMERGENCY_RETURN_COUNT-th emergency escape read starts the
        town return, whichever rung reads it.

        The observation counts every read under an EMERGENCY_ESCAPE_REASONS
        reason (``_dive_emergencies``), but only ``_emergency_item`` latched the
        return before its read.  n1-b life-325 (2026-11-06, 城33階): the low-HP
        walk gate read Teleportation as the dive's second emergency, no return
        was latched, and the next board walked one summoner:retreat step at HP
        155/386 (owner 2026-11-06 「2回目の緊急で町へ戻る判断が付かない点…も直す」).
        A return already running keeps its own trigger.

        A read the count will not count latches nothing either: the count's one answer
        (escape_count.joins; the emergency reads join whenever sent, coordinator 2026-12-04,
        n1-c life-230).

        Owner 2026-11-22 「上りの間は即死以外でもテレポートを許すが」: nor on a climb floor of
        the held climb switch (escape_count.returns_on).
        """
        if (
            snapshot.in_town
            or reason not in EMERGENCY_ESCAPE_REASONS
            or self._dive_emergencies + 1 < EMERGENCY_RETURN_COUNT
            or getattr(self, "_returning_to_town", False)
            or not escape_count.joins(self, snapshot, reason)
            or not escape_count.returns_on(self, snapshot, snapshot.floor_key)
        ):
            return
        return_start.start(self, "emergency-repeat")


    def _unresisted_melee_status_threats(
        self,
        snapshot: Snapshot,
        hostiles: list[MonsterState],
        *,
        turns: int = 3,
        latched: frozenset[tuple[int, int]] = frozenset(),
    ) -> list[MonsterState]:
        """Find awake melee attackers that can soon confuse or paralyze us.

        ``latched`` holds the (index, race_id) of monsters that already
        triggered the status-threat escape on this floor; a latched mover
        stays a threat at any reachable path distance.

        HP-only prediction undervalues these blows: confusion disables aimed
        movement and scroll reading, while paralysis removes whole turns.  Treat
        either effect as a retreat trigger unless the corresponding intrinsic is
        present.  Reachability mirrors the melee portion of threat_prediction.
        """
        missing_confusion_resistance = not ability_sources.has_ability(snapshot.player, "resist_conf")
        missing_free_action = not self._has_state_based_free_action(snapshot)
        if not missing_confusion_resistance and not missing_free_action:
            return []

        threats: list[MonsterState] = []
        for monster in hostiles:
            if monster.asleep:
                continue
            knowledge = self._monrace_knowledge.get(monster.race_id)
            if knowledge is None:
                continue
            effects = {blow.effect for blow in knowledge.blows}
            if not (
                (missing_confusion_resistance and "CONFUSE" in effects)
                or (missing_free_action and "PARALYZE" in effects)
            ):
                continue
            path_distance = self._monster_path_distance(snapshot, monster.position)
            if path_distance is None:
                continue
            actions = self._monster_actions(
                monster.speed, snapshot.player.speed, turns
            )
            never_moves = "NEVER_MOVE" in knowledge.flags
            attacks = (
                actions
                if path_distance <= 1
                else 0
                if never_moves
                else max(0, actions - (path_distance - 1))
            )
            if attacks > 0 or (
                not never_moves and (monster.index, monster.race_id) in latched
            ):
                threats.append(monster)
        return threats







    def _post_emergency_return_trigger(
        self, snapshot: Snapshot, hostiles: list[MonsterState]
    ) -> str | None:
        player = snapshot.player
        if player.hp_ratio <= EMERGENCY_RETURN_HP_RATIO:
            return "emergency-low-hp"
        if player.blind or player.confused or player.cut:
            return "emergency-status"
        if (self._dive_emergencies >= EMERGENCY_RETURN_COUNT
                # Owner 2026-11-22: no count's return on a climb floor (escape_count.returns_on).
                and escape_count.returns_on(self, snapshot, snapshot.floor_key)):
            return "emergency-repeat"
        # Owner 2026-11-14 「当てはめる」: only a summoner or breeder that can summon or
        # multiply before the player's next action (the 10-03 rule, material_threat).
        if material_threat.present(self, snapshot, hostiles):
            return "emergency-material-threat"
        return None

    def _target_guardian_floor_id(self, snapshot: Snapshot) -> int | None:
        """The final guardian's race when this is the target dungeon's final floor.

        None while the finale is prepared (owner 2026-11-26 「守護者は追わない」, finale_prep
        ``forbids_hunting``): neither the hunt of the unseen guardian (hunt_target) nor the
        guardian rung's reposition seeks it out."""
        info = self._dungeon_knowledge.get(snapshot.floor_key[0])
        if (
            finale_prep.forbids_hunting(self, snapshot)
            or info is None
            or snapshot.floor_key[0] != self._target_dungeon_id
            or snapshot.dungeon_level != info.max_depth
            or info.guardian_id <= 0
        ):
            return None
        return info.guardian_id

    def _viable_target_guardian_visible(
        self, snapshot: Snapshot, hostiles: list[MonsterState]
    ) -> bool:
        guardian_id = self._target_guardian_floor_id(snapshot)
        if guardian_id is None:
            return False
        guardians = [m for m in hostiles if m.race_id == guardian_id]
        return len(guardians) == 1 and self._guardian_fight_viable(
            snapshot, self._dungeon_knowledge[snapshot.floor_key[0]]
        )


    def _aggregate_ranged_percentile(
        self,
        knowledge: MonraceKnowledge,
        *,
        actions: int,
        selection_context: SpellSelectionContext,
        selection_probabilities: dict[str, float],
        flags: frozenset,
        player_hp: int,
        blind: bool,
        saving_skill: int,
        monster_hp: int | None = None,
    ):
        """Value-keyed, cross-decision cache around aggregate_ranged_damage_percentile.

        The convolution costs ~0.3-1s per deep-floor caster and its inputs are
        coarse: the frozen race knowledge, the action count, the selection
        context (which fully determines selection_probabilities — key the
        CONTEXT, not the derived dict, so enriching the context later cannot
        silently under-key), the player's resist/reflect flags, blindness, and
        saving skill. player_hp feeds ONLY HAND_DOOM, so it joins the key just
        for races that have it. A standoff or kiting fight therefore pays for
        one computation and reuses it for the rest of the engagement.
        monster_hp (the caster's health-band estimate) feeds only the breaths
        and the rocket, so it joins the key just for races that have one.
        """
        hp_scaled = any(ability in BREATH or ability == "ROCKET"
                        for ability in knowledge.abilities)
        key = (
            knowledge,
            actions,
            selection_context,
            flags,
            blind,
            saving_skill,
            player_hp if "HAND_DOOM" in knowledge.abilities else None,
            monster_hp if hp_scaled else None,
        )
        cached = self._aggregate_ranged_cache.get(key)
        if cached is None:
            cached = aggregate_ranged_damage_percentile(
                knowledge,
                actions=actions,
                selection_probabilities=selection_probabilities,
                flags=flags,
                player_hp=player_hp,
                blind=blind,
                saving_skill=saving_skill,
                monster_hp=monster_hp if hp_scaled else None,
            )
            if len(self._aggregate_ranged_cache) >= AGGREGATE_RANGED_CACHE_LIMIT:
                self._aggregate_ranged_cache.clear()
            self._aggregate_ranged_cache[key] = cached
        return cached


    @staticmethod
    def _maximum_melee_blow_damage(
        snapshot: Snapshot, effect: str, damage: int
    ) -> int:
        if effect in NON_HP_DAMAGE_BLOW_EFFECTS:
            return 0
        abilities = ability_sources.held_abilities(snapshot.player)
        if effect in {"HURT", "SHATTER", "SUPERHURT"}:
            damage -= damage * min(snapshot.player.ac, 150) // 250
            if effect == "SUPERHURT":
                damage *= 2
        resistance = {
            "ACID": "resist_acid",
            "ELEC": "resist_elec",
            "FIRE": "resist_fire",
            "COLD": "resist_cold",
        }.get(effect)
        if resistance is not None and OPPOSITION_ABILITY in abilities:
            damage = damage * 34 // 100
        if resistance in abilities:
            damage = damage * 34 // 100
        elif effect in {"POISON", "DISEASE"}:
            # The resistance and the opposition each make one layer (owner 2026-11-11 「毒の打撃
            # の軽減」): calc_blow_poison takes calc_nuke_damage_rate, (2 * per + 2) / 5 per
            # layer (100 -> 40 -> 16; monster-attack-switcher.cpp:55, player-status-resist.cpp:
            # 208-219); calc_blow_disease multiplies by (1d4 + 4) / 9 per layer, at most 8/9
            # (monster-attack-lose.cpp:23-29).
            layers = ("resist_pois" in abilities) + (OPPOSITION_ABILITY in abilities)
            if effect == "POISON":
                rate = 100
                for _ in range(layers):
                    rate = (2 * rate + 2) // 5
                damage = damage * rate // 100
            else:
                for _ in range(layers):
                    damage = damage * 8 // 9
        return max(0, damage)



    @classmethod
    def _monster_actions(cls, monster_speed: int, player_speed: int, turns: int) -> int:
        monster_energy = cls._speed_energy(monster_speed)
        player_energy = cls._speed_energy(player_speed)
        ratio_actions = (turns * monster_energy + player_energy - 1) // player_energy
        # Runtime energy phase is intentionally not emitted. In the worst phase
        # the monster can squeeze in one action beyond the steady-state ratio.
        # Within one player-turn interval, however, it can take at most the
        # floor of the energy ratio plus one boundary-phase action. Summing
        # that physical cap over the prediction window prevents the phase
        # margin from inventing a third action for a 1.5x-speed monster.
        per_turn_cap = monster_energy // player_energy + 1
        # The cap above treats every action as 100 energy; the game draws each from randnor(100, 25)
        # (core/speed-table.h:6), so a faster monster takes more actions in a share of the player's
        # (action_count: +60 against +14 takes 3 in 21%, the cap's 2).  Supervisor 2026-11-29: the
        # one count reads the p95 of that law (n1-b life-423's death to three rockets of
        # せっかくだから『コンバット越前』 between two player actions).
        # A monster no faster than the player keeps the cap (supervisor 2026-11-29 「a faster
        # monster's actions」: a slower one's second action at p95 would raise every even fight).
        per_turn = (action_count.p95_by_energy(monster_energy, player_energy)
                    if monster_energy > player_energy else 0)
        counted = max(1, min(ratio_actions + 1, turns * max(per_turn_cap, per_turn)))
        return max(counted, per_turn) if turns == 1 else counted

    def _summoner_cover_in_one_step(
        self, snapshot: Snapshot, summoners: Iterable[MonsterState] = ()
    ) -> bool:
        """One step reaches a cell where no summoner may summon at the player.

        Owner 2026-11-06 「壁の隣で召喚の緊急が消える点も直す」: n1-b life-325
        (城33階) stood at (17,56) beside the wall row y=18, so a neighbour
        "touched a wall" and the summoner emergency was dropped with the
        hasted 智天使 in view.  A neighbour beside a wall is cover only when
        none of ``summoners`` could summon at the player standing there before
        the player's next action (``_summoner_may_summon_at``: projection to
        the cell or a cell next to it, after the summoner's own moves).  The
        caller names the summoners only below the low-HP line; with none named
        the wall beside the step alone is the cover, as before.
        """
        summoners = list(summoners)
        for neighbor in self._walkable_neighbors(snapshot, snapshot.player.position):
            # A clipped visibility/snapshot edge can look artificially narrow.
            # Count it as cover only when an observed wall or closed door creates
            # the narrowing.
            if any(
                (grid := snapshot.grid_at(Position(neighbor.y + dy, neighbor.x + dx)))
                is not None
                and (grid.wall or grid.is_closed_door)
                for dy, dx in NEIGHBOR_OFFSETS
            ) and not any(
                self._summoner_may_summon_at(snapshot, summoner, neighbor)
                for summoner in summoners
            ):
                return True
        return False


    def choke_engagement_state(self) -> dict[str, object]:
        plan = self._choke_engagement_plan
        if plan is None:
            return {}
        return {
            "phase": plan.phase,
            "floor": list(plan.floor),
            "destination": {"y": plan.destination.y, "x": plan.destination.x},
            "covered_retreat_direction": list(plan.covered_retreat_direction),
            "trigger_hostiles": [
                {
                    "index": index,
                    "last_seen": {"y": position.y, "x": position.x},
                }
                for index, position in sorted(plan.trigger_last_seen.items())
            ],
            "sight_loss_decisions": plan.sight_loss_decisions,
            "no_progress_decisions": plan.no_progress_decisions,
            "closest_destination_distance": plan.closest_destination_distance,
            "decisions_consumed": plan.decisions_consumed,
            "start_breeder_count": plan.start_breeder_count,
            "release_cause": plan.release_cause,
        }


    def _release_choke_plan(self, cause: str) -> None:
        plan = self._choke_engagement_plan
        if plan is None:
            return
        if plan.start_breeder_count > 0:
            self._breeder_choke_attempt_ended_floor = plan.floor
        if cause == "engagement-stall-bound":
            released = getattr(self, "_choke_stall_released", None)
            triggers = frozenset(plan.trigger_last_seen)
            if released is not None and released[0] == plan.floor:
                triggers |= released[1]
            self._choke_stall_released = (plan.floor, triggers)
        # S2b.1b, for the town hold: the plan's reposition walk (``melee:choke-
        # reposition``, a Reach on ``plan.destination``) ends with the plan.
        self._release_claim_goal(
            f"choke-plan-released:{cause}",
            plan.destination,
            owners=(ClaimOwner.POSITIONING,),
        )
        plan.phase = "breakthrough" if cause == "breeder-breakthrough" else "release"
        plan.release_cause = cause



    def _inherit_choke_outcome_budget(
        self, snapshot: Snapshot, plan: ChokeEngagementPlan
    ) -> None:
        if self._choke_outcome_floor != snapshot.floor_key:
            self._choke_outcome_floor = snapshot.floor_key
            self._choke_outcome_budgets.clear()
        key = self._choke_outcome_key(plan)
        marker = self._choke_outcome_marker(
            snapshot, len(plan.trigger_last_seen), plan.start_breeder_count
        )
        spent, high = self._choke_outcome_budgets.get(key, (0, marker))
        plan.no_progress_decisions = spent
        self._choke_outcome_budgets[key] = (spent, high)

    def _spend_choke_outcome_budget(
        self,
        snapshot: Snapshot,
        plan: ChokeEngagementPlan,
        trigger_count: int,
        breeder_count: int,
    ) -> None:
        """Charge one decision unless an observable beneficial outcome improved."""
        key = self._choke_outcome_key(plan)
        marker = self._choke_outcome_marker(snapshot, trigger_count, breeder_count)
        spent, high = self._choke_outcome_budgets.get(key, (0, marker))
        improved = any(current > previous for current, previous in zip(marker, high))
        if improved:
            spent = 0
            high = tuple(max(current, previous) for current, previous in zip(marker, high))
        else:
            spent += 1
        plan.no_progress_decisions = spent
        self._choke_outcome_budgets[key] = (spent, high)

    @claims(ClaimOwner.EXPLORE)
    def _immobile_breeder_giveup_key(self, snapshot: Snapshot) -> str | None:
        plan = self._choke_engagement_plan
        if (
            plan is None
            or plan.floor != snapshot.floor_key
            or plan.release_cause not in {
                "immobile-breeder-growth",
                "breeder-outcome-bound",
            }
        ):
            return None
        breeders = self._engagement_breeder_population(snapshot)
        self._claim_engagement_avoid_cells(
            [*plan.trigger_last_seen.values(), *(monster.position for monster in breeders)],
            owner="breeder-giveup")
        if any(step in self._engagement_avoid_cells for step in self._explore_path):
            self._clear_explore_path(ExplorationPathOutcome.INVALIDATE)
        step = self._explore_step(snapshot)
        if step is not None:
            self.last_reason = (
                "explore:breeder-giveup"
                if plan.release_cause == "breeder-outcome-bound"
                else "explore:immobile-breeder-giveup"
            )
            return self._step_toward(snapshot, step)
        return None

    def _validated_choke_route(
        self, snapshot: Snapshot, hostiles: list[MonsterState],
        admit: Callable[[Position], bool] | None = None,
    ) -> tuple[Position, Position] | None:
        """Return a first step and an observed terrain-only openness-2 goal.

        ``admit`` narrows the goals (the summoner hold keeps out of fire)."""
        origin = snapshot.player.position
        origin_distance = min(
            origin.distance_to(monster.position) for monster in hostiles
        )
        queue: deque[Position] = deque([origin])
        previous: dict[Position, Position | None] = {origin: None}
        candidates: list[tuple[int, int, Position]] = []
        while queue:
            position = queue.popleft()
            if position != origin:
                grid = snapshot.grid_at(position)
                distance = position.distance_to(origin)
                if (
                    grid is not None
                    and grid.currently_observed
                    and self._open_neighbor_count(snapshot, position)
                    <= SUMMONER_CHOKE_NEIGHBORS - 1
                    and min(
                        position.distance_to(monster.position)
                        for monster in hostiles
                    )
                    >= origin_distance
                    and (admit is None or admit(position))
                ):
                    candidates.append(
                        (
                            distance,
                            self._open_neighbor_count(snapshot, position),
                            position,
                        )
                    )
            for neighbor in self._walkable_neighbors(snapshot, position):
                if neighbor not in previous and not self._warning_step_refused(
                    snapshot, neighbor
                ):
                    previous[neighbor] = position
                    queue.append(neighbor)
        if not candidates:
            return None
        destination = min(candidates, key=lambda candidate: candidate[:2])[2]
        step = destination
        while previous[step] != origin:
            parent = previous[step]
            if parent is None:
                return None
            step = parent
        return destination, step


    def _quest_plan_owns_detected(
        self, snapshot: Snapshot, monsters: list[MonsterState]
    ) -> bool:
        """Whether the approved quest plan owns every monster: the Q2 phase strategy's plan names
        each one, or the floor is a room sweep that answers each summon itself (Quest 33,
        quest_summon_answer.never_abandons): its walk, its fight and its survival rungs answer what
        is sensed (owner 2026-11-07 「作戦が先・即死だけ例外」).

        n1-a life-537 (Quest 33, 2026-11-25 16:05-16:09, the floor-dwell stop
        ``stall:floor-dwell:quest-strategy:retake-hold``): the sweep walked to its stop 20 (Fang's
        locked room, stand [25,6]); the clones of Fang sensed by telepathy behind the door made this
        retreat walk back to a choke ([19,13]), the cells it left refused the sweep's walk
        (left_cells), the fixed quest's hold walked back to [13,39] and held, and the sweep walked
        out again, round after round until the stop."""
        profile = self.approved_quest_strategy(snapshot.floor_key[2])
        if profile is None or not monsters:
            return False
        if profile.quest_id == 2:
            return all(
                monster.race_id in profile.priority_targets
                for monster in monsters
            )
        from hengbot import quest_summon_answer  # it imports the policy's quest modules

        return quest_summon_answer.never_abandons(self, snapshot)

    def _town_hunt_owns_detected(
        self, snapshot: Snapshot, monsters: list[MonsterState]
    ) -> bool:
        """Whether the town hunt (``_town_kill_mob_key``) owns every monster: in town,
        each one is a town monster this character defeats (not a pet, not unbeatable)."""
        return (
            snapshot.in_town
            and snapshot.dungeon_level == 0
            and bool(monsters)
            and all(
                not monster.pet and not self._town_monster_unbeatable(snapshot, monster)
                for monster in monsters
            )
        )

    @staticmethod
    def _visible_channel_answers(monster: MonsterState) -> bool:
        """An awake hostile in view that the visible-monster channel can act on or be hit by:
        within arrow range, or a caster or summoner within its own range of the player."""
        if monster.asleep:
            return False
        if monster.distance <= RANGED_MAX_DISTANCE:
            return True
        return (monster.max_ranged_damage > 0 or monster.can_summon) and monster.distance <= MONSTER_SPELL_MAX_RANGE

    @claims(ClaimOwner.POSITIONING)
    def _detected_threat_preparation_key(
        self, snapshot: Snapshot, visible_hostiles: list[MonsterState]
    ) -> str | None:
        """Anticipate detected threats without treating them as attack targets."""
        perceived = self._perceived_hostiles(snapshot)
        if perceived and all(self._summoner_never_approaches(snapshot, m) for m in perceived):
            self._detected_threat_hold = None
            self._detected_threat_hold_position = None
            self._detected_threat_route = None
            return None
        hold = getattr(self, "_detected_threat_hold", None)
        if hold is not None and hold[0] != snapshot.floor_key:
            self._detected_threat_hold = None
            self._detected_threat_hold_position = None
            hold = None
        route = getattr(self, "_detected_threat_route", None)
        if route is not None and route[0] != snapshot.floor_key:
            self._release_claim_goal("choke-floor-changed", route[1], owners=("positioning",))
            self._detected_threat_route = route = None
        # A hostile in view hands the episode to the visible-monster channel.  A
        # sleeper does not: it does not converge, the visible channel owns no
        # board of it the walkers do not (its reach is the routes' veto in and
        # out of sight, sleeper_reach_memory), and its sight's edge flipped the
        # owner every step.  n1-b life-355 (Angband 71F, 2026-11-09 04:01): a
        # sleeping 石ドラゴン (race 1048) shown at (35,118) released the retreat
        # from a detected pack of フローラのアイリッシュ犬 and seek-loot stepped
        # '3' to (36,119), out of its sight, where the retreat stepped '7' back,
        # until the loop detector -- the fourth stop of this owner-pair shape
        # (09-23 committed, 10-02 quest plan, 10-23 no covered cell below).
        # Nor does an awake hostile out of every reach: nothing in the visible
        # channel answers it, so the turn went to loot.  n1-b life-370 (Orc cave
        # 23F, 2026-11-11 15:32): hill orcs 20 cells down the corridor, in view
        # from (20,124) only, released the retreat one step from its cell, cleared
        # the hold's latch, and seek-loot walked back to the wall behind which two
        # awake scaven warriors re-opened the window.
        if any(self._visible_channel_answers(monster) for monster in visible_hostiles):
            self._detected_threat_hold = None
            self._detected_threat_hold_position = None
            if route is not None:
                self._release_claim_goal("choke-hostile-visible", route[1], owners=("positioning",))
            self._detected_threat_route = None
            return None
        # 50F+: the one answer to "walk on, or hold a choke here" (deep_t1_verdict ``walk_on``:
        # the verdict moves, or the free attacks win the pack in the open, T3).  The hold and
        # the retreat are given up and the walk meets the pack (n1-a life-546 90F, 2026-12-04:
        # the stuck walk '9' and this retreat '1' between (38,9) and (37,10) to the loop guard).
        from hengbot import deep_t1_verdict  # import cycle

        if deep_t1_verdict.walk_on(self, snapshot, perceived):
            self._detected_threat_hold = None
            self._detected_threat_hold_position = None
            if route is not None:
                self._release_claim_goal("choke-deep-walk-on", route[1], owners=("positioning",))
            self._detected_threat_route = None
            return None
        if (
            hold is not None
            and snapshot.turn - hold[1]
            > DETECTED_THREAT_HOLD_MAX_GAME_TURNS
        ):
            # Expiry releases this anticipatory owner for the rest of the
            # floor.  Keep the expired episode as the latch until a visible
            # hostile or a floor change supplies the only re-arm stimulus;
            # the pack it waited out arms no later wait on this floor
            # (summoner_wait.record_outwaited).
            summoner_wait.record_outwaited(self, snapshot, hold[1])
            if route is not None:
                self._release_claim_goal("choke-hold-expired", route[1], owners=("positioning",))
            self._detected_threat_route = None
            return None
        if (
            hold is not None
            and getattr(self, "_detected_threat_hold_position", None)
            == snapshot.player.position
        ):
            # Keep the bounded choke owner ahead of loot if the unseen pack's
            # distances briefly leave the convergence window.
            return hold_key(self, snapshot, perceived, continuing=True)
        detected = [
            monster
            for monster in self._perceived_hostiles(snapshot)
            if monster.perception == "detected"
            and not self._summoner_never_approaches(snapshot, monster)
            and not summoner_wait.outwaited(self, snapshot, monster)
        ]
        if not detected:
            if hold is None:
                self._detected_threat_hold_position = None
            if route is not None:
                self._release_claim_goal("choke-threat-undetected", route[1], owners=("positioning",))
            self._detected_threat_route = None
            return None

        # Keep the lower-certainty channel in the normal damage model, but do
        # not pass it to melee, ranged, line-of-fire, or blocker-clearing code.
        self.threat_prediction(snapshot, detected, turns=3)
        converging = [
            monster
            for monster in detected
            if not monster.asleep and monster.distance <= SWARM_LOOKAHEAD
        ]
        breeders = [
            monster for monster in converging if monster.can_multiply
        ]
        melee_threats = [
            monster
            for monster in converging
            if monster.max_ranged_damage <= 0
        ]
        # The pack this owner is already retreating from, still perceived.  Its
        # own step widens the gap, so re-deciding the convergence gate from the
        # cell it just reached hands the decision straight back to looting or
        # exploration, which walks the step back and re-opens the gate: two
        # owners one cell apart until the loop detector stops the bot (live
        # 2026-09-23 06:00:17-18, seek-loot '4' <-> detected:prepare-choke '6').
        # A started retreat therefore keeps the decision until the player
        # reaches the cell it chose (progress) or the stimulus retires below.
        committed = (
            [monster for monster in detected if monster.index in route[2]]
            if route is not None
            else []
        )
        if self._quest_plan_owns_detected(
            snapshot, [*breeders, *melee_threats, *committed]
        ):
            # Inside the Sewer (Q2) the approved phase strategy owns every
            # monster its plan names, breeders included (formation P1-P9).
            # Retreating from them here only hands the turn back to that
            # strategy one cell later, which walks back into the window: two
            # owners alternating until the loop detector stopped the bot
            # (live 2026-10-02 14:15:27-14:16:21, detected gremlins 153).
            self._detected_threat_hold = None
            if route is not None:
                self._release_claim_goal("choke-quest-plan-owns", route[1], owners=("positioning",))
            self._detected_threat_route = None
            return None
        if self._town_hunt_owns_detected(
            snapshot, [*breeders, *melee_threats, *committed]
        ):
            # In town the hunt approaches and kills every town monster this
            # character defeats (_town_kill_mob_key).  Retreating from them when
            # they leave sight handed the turn back to the hunt as soon as one came
            # into view again: n1-a life-525 (2026-11-15 13:24-13:31, Lv37 Warrior,
            # 857 HP) walked town:kill-mob-approach toward two 殺人蜂 and
            # detected:prepare-choke back to a choke whenever they flew out of
            # sight, for 200 boards, until the town-errand owner retired without
            # progress and the town block stopped the bot.
            self._detected_threat_hold = None
            if route is not None:
                self._release_claim_goal("choke-town-hunt-owns", route[1], owners=("positioning",))
            self._detected_threat_route = None
            return None
        if not breeders and len(melee_threats) < 2 and not committed:
            self._detected_threat_hold = None
            if route is not None:
                self._release_claim_goal("choke-threat-dispersed", route[1], owners=("positioning",))
            self._detected_threat_route = None
            return None
        if (
            self._open_neighbor_count(snapshot, snapshot.player.position)
            <= SUMMONER_CHOKE_NEIGHBORS - 1
            and not damaging_ground.hurts_here(self, snapshot)
        ):
            # The visible-monster channel keeps ownership after reaching its
            # choke and waits there instead of letting ordinary navigation
            # immediately pull the player back into the open.  Detected melee
            # packs need the same hand-off boundary: the convergence gates
            # above release this hold when the pack disappears, becomes
            # visible, sleeps, moves out of range, or drops below its count.
            # Standing at a choke is the retreat's own goal: the episode is
            # handed to the bounded hold, which owns it from here.
            if route is not None:
                self._complete_claim_goal("choke-reached", route[1], owners=("positioning",))
            self._detected_threat_route = None
            hold = self._detected_threat_hold
            if hold is None or hold[0] != snapshot.floor_key:
                hold = (snapshot.floor_key, snapshot.turn)
                self._detected_threat_hold = hold
                self._detected_threat_hold_position = snapshot.player.position
            elif getattr(self, "_detected_threat_hold_position", None) is None:
                # Restored policies with the former timer-only state retain
                # its start turn and learn the choke position on re-entry.
                self._detected_threat_hold_position = snapshot.player.position
            if snapshot.turn - hold[1] <= DETECTED_THREAT_HOLD_MAX_GAME_TURNS:
                return hold_key(self, snapshot, converging)
            return None
        if route is not None and committed:
            if snapshot.player.position != route[1]:
                # Its own walk passes the cells it left (left_cells.walking_as).
                with left_cells.walking_as(self, "detected:prepare-choke"):
                    step = self._position_target_step(snapshot, route[1])
                if step is not None:
                    self.last_reason = "detected:prepare-choke"
                    self._declare_reach(route[1])
                    # the committed pack this retreat is from, still perceived
                    self._declare_triggers(committed)
                    # The cell left, until the pack is gone (left_cells).
                    left_cells.leave(self, snapshot, (snapshot.player.position,),
                                     owner=self.last_reason, threats=committed, step=step)
                    return self._step_toward(snapshot, step)
            # Arrived at the chosen cell without it being a choke any more, or
            # it is no longer reachable: the commitment is spent either way.
            # Re-derive one below from what is perceived now.
            if snapshot.player.position == route[1]:
                self._complete_claim_goal("choke-cell-reached", route[1], owners=("positioning",))
            else:
                self._release_claim_goal("choke-cell-unreachable", route[1], owners=("positioning",))
            self._detected_threat_route = route = None
            committed = []
        threats = breeders or melee_threats
        if not threats:
            self._detected_threat_route = None
            return None
        with left_cells.walking_as(self, "detected:prepare-choke"):
            destination, step = self._summoner_retreat_route(
                snapshot, threats, detected
            )
        if destination is None:
            # Owner 2026-10-23: with no covered cell reachable the preparation
            # does not retreat at all (no flee step, no wait in the open); the
            # ordinary producers act.  The one-step flee handed the decision
            # straight back and loot walked it back into the window (live
            # 2026-10-23 14:26, Angband 20F, a Large kobold pack behind a wall).
            self._detected_threat_route = None
            return None
        # A committed destination is a shortest-path goal, so each decision of
        # the episode stands strictly closer to it: the retreat leg ends by
        # arriving, and the hold above then bounds the wait.  The flee fallback
        # names no cell and commits to nothing.
        self._detected_threat_route = (
            None
            if destination is None or destination == snapshot.player.position
            else (
                snapshot.floor_key,
                destination,
                frozenset(monster.index for monster in threats),
            )
        )
        self.last_reason = "detected:prepare-choke"
        if self._detected_threat_route is not None:
            self._declare_reach(self._detected_threat_route[1])
        # Design 5.4.1: the look-ahead set -- the detected hostiles within
        # SWARM_LOOKAHEAD with no ranged damage (or the converging breeders),
        # the same selection the route above retreats from.
        self._declare_triggers(threats)
        if step is not None:
            # The cell left, until the pack is gone (left_cells).
            left_cells.leave(self, snapshot, (snapshot.player.position,),
                             owner=self.last_reason, threats=threats, step=step)
        return self._step_toward(snapshot, step)








    def _monster_can_approach(
        self, snapshot: Snapshot, monster: MonsterState
    ) -> bool:
        """Whether a visible melee monster can close from its present terrain."""
        if monster.distance <= 1:
            return True
        knowledge = self._monrace_knowledge.get(monster.race_id)
        if knowledge is None:
            return True
        if "NEVER_MOVE" in knowledge.flags:
            return False
        if "AQUATIC" not in knowledge.flags:
            return True
        monster_grid = snapshot.grid_at(monster.position)
        if monster_grid is None or monster_grid.terrain_id < 0:
            return True
        water_terrain = monster_grid.terrain_id
        return any(
            (grid := snapshot.grid_at(position)) is not None
            and grid.terrain_id == water_terrain
            for position in (
                snapshot.player.position,
                *(
                    Position(
                        snapshot.player.position.y + dy,
                        snapshot.player.position.x + dx,
                    )
                    for dy, dx in NEIGHBOR_OFFSETS
                ),
            )
        )

    def _monster_path_distance(
        self, snapshot: Snapshot, origin: Position
    ) -> int | None:
        target = snapshot.player.position
        queue = deque([(origin, 0)])
        seen = {origin}
        while queue:
            position, distance = queue.popleft()
            if position == target:
                return distance
            for dy, dx in NEIGHBOR_OFFSETS:
                neighbor = Position(position.y + dy, position.x + dx)
                if neighbor in seen:
                    continue
                grid = snapshot.grid_at(neighbor)
                if neighbor != target and (grid is None or not grid.enterable):
                    continue
                if grid is not None and grid.is_door and dy != 0 and dx != 0:
                    continue
                seen.add(neighbor)
                queue.append((neighbor, distance + 1))
        return None


    def _escape_by_stairs(self, snapshot: Snapshot) -> str | None:
        """The stair underfoot as the escape from a threat, else None.

        An up stair: diving to flee onto a new floor just leads somewhere more dangerous.  This
        is called only after a threat triggered fleeing, so a landing staircase is used at once.
        A down stair only when it is the stair back to the saved floor the bot left quietly by
        stairs (fled_floor_stairs ``quiet_way_back``, coordinator 2026-12-17, n1-b life-459): the
        game loads that floor as it was left, with no failure rate and no random landing, so it
        goes before *Destruction* and the teleport as the up stair does.  The depth gates of a
        new descent (``_down_stairs_underfoot_key``: the Angband cap, the guardian floor, the
        depth's required abilities) are not asked: the floor is the one the bot stood on a turn
        ago (n1-b life-459: 89F's required abilities refused the last-resort descent).  A quest
        floor (``_quest_floor_exit_locked``, a fixed quest) and a stair that asks a question are
        still refused.  The way back notes the flight, so the up stair it lands on is not taken
        back into the pack: neither escape takes a stair back to a floor an escape left
        (``_is_upstairs_target``; else the two stairs would carry the bot between the pack and
        the quiet floor).  Neither while Recall counts down on a dungeon floor (recall_stairs
        ``refuses``)."""
        if self._quest_floor_exit_locked(snapshot) or recall_stairs.refuses(self, snapshot):
            return None
        here = snapshot.grid_at(snapshot.player.position)
        if here is not None and self._is_upstairs_target(snapshot, here):
            self._defer_descent(snapshot)
            return UP_STAIRS_KEY
        if (here is not None and here.has_down_stairs and not here.has_quest_enter
                and fled_floor_stairs.quiet_way_back(self, snapshot)
                and self._active_fixed_quest_id(snapshot) is None
                and not self._step_raises_unintended_confirm(snapshot, here.position)):
            fled_floor_stairs.note_flight(self, snapshot)
            return DOWN_STAIRS_KEY
        return None

    def _down_stairs_underfoot_key(self, snapshot: Snapshot, reason: str) -> str | None:
        """The down staircase under the player, the last escape before a WAIT.

        Owner 2026-11-07 「足元の下り階段を最後の逃げ道に入れる。」  n1-c life-156
        (2026-11-07 23:08, 迷宮10階): the up-shaft from 12F landed it blind on a
        '>' and it waited there, punched and clubbed by unseen attackers, from
        HP 171 to death; ``_escape_by_stairs`` takes only an up-stair.  '>'
        works blind (cmd-move.cpp do_cmd_go_down).  Only when the player is
        blind, hit or facing a hostile; never on a quest floor, onto a quest
        entrance, onto a guardian floor the kit cannot pass, into a held random-quest floor or a
        depth whose required abilities the character lacks.
        Nor while Recall counts down on a dungeon floor (recall_stairs ``refuses``).
        """
        player = snapshot.player
        if (snapshot.in_town or snapshot.store is not None or snapshot.inside_arena
                or snapshot.dungeon_level < 1
                or recall_stairs.refuses(self, snapshot)
                or not (player.blind or getattr(self, "_took_damage", False)
                        or self._physical_hostiles(snapshot))
                or self._quest_floor_exit_locked(snapshot)
                or self._active_fixed_quest_id(snapshot) is not None):
            return None
        here = snapshot.grid_at(player.position)
        if here is None or not here.has_down_stairs or here.has_quest_enter:
            return None
        destination = down_destination(snapshot.dungeon_level, here)
        if (self._step_raises_unintended_confirm(snapshot, here.position)
                or not self._kill_quest_descent_allowed(snapshot, here)
                or random_quest_hold.crossing_held(
                    self, snapshot, snapshot.floor_key[0], snapshot.dungeon_level, destination)
                or self._guardian_floor_blocked(snapshot, snapshot.floor_key[0], destination)
                # Owner 2026-11-19: never past the Angband cap, an escape neither (angband_cap).
                or angband_cap.capped(snapshot, destination, self)
                or self._missing_required_abilities(snapshot, destination)):
            return None
        # An escape by stairs: the up stair it lands on leads back here (fled_floor_stairs,
        # n1-a life-535), and the return does not take it.
        fled_floor_stairs.note_flight(self, snapshot)
        self.last_reason = reason
        return DOWN_STAIRS_KEY

    def _defer_descent(self, snapshot: Snapshot) -> None:
        self._descent_blocked = True
        self._descent_block_countdown = DESCENT_BLOCK_DECISIONS
        # 「逃げた階に戻らないための決定」 (owner 2026-10-31): the stair this escape lands on
        # leads back to the saved floor it leaves (fled_floor_stairs).
        fled_floor_stairs.note_flight(self, snapshot)


    def _deep_stair_refused(self, snapshot: Snapshot, destination: int) -> bool:
        """A stair down from a dungeon floor onto ``destination`` of 50F+ without the means, or
        onto a floor whose trap door would land on 50F+ unadmitted without a trap detection
        (deep_admission's ``stairs``; the means read as the depth gate's label, the fall as
        deep_fall_guard.descent_exposed; owner 2026-11-23 (b)-2 「入らない」)."""
        return (snapshot.dungeon_level > 0 and not deep_admission.verdict(
            snapshot.floor_key[0], destination, "stairs",
            lambda: DESTRUCTION_GATE_LABEL not in self._missing_required_abilities(
                snapshot, destination),
            exposed=lambda: deep_fall_guard.descent_exposed(
                self, snapshot, destination)).admitted)

    def _is_descent_target(self, snapshot: Snapshot, grid: GridState) -> bool:
        if not grid.is_descent:
            return False
        # No stair while Recall counts down on a dungeon floor (recall_stairs: the game's
        # dungeon-0 floor bug, n1-e life-019 2026-12-18).
        if recall_stairs.refuses(self, snapshot):
            return False
        # Owner 2026-11-05: no way into Angband from the surface before Q2.
        if snapshot.dungeon_level == 0 and random_quest_hold.entry_refused(
                snapshot, surface_dungeon(grid), self):
            return False
        destination = down_destination(snapshot.dungeon_level, grid)
        # The saved floor an escape by stairs left (fled_floor_stairs, owner 2026-10-31
        # 「逃げた階に戻らないための決定」): another stair of this floor is a new floor.
        if fled_floor_stairs.leads_back(self, snapshot, grid.position):
            return False
        # #102: QUEST_ENTER carries DOWN_STAIRS, but arriving on it (or '>'
        # there) asks the quest-entry question that no descent owner answers.
        if self._step_raises_unintended_confirm(snapshot, grid.position):
            return False
        if not self._kill_quest_descent_allowed(snapshot, grid):
            return False
        # Yeek Cave shares the Outpost wilderness tile. A remembered entrance
        # at the same local coordinates in another town/wilderness region is
        # not a valid walking route to it.
        if (
            grid.has_entrance
            and self._active_dungeon_target() == DUNGEON_YEEK_CAVE
            and snapshot.town_id not in {-1, 0}
        ):
            return False
        # Town entrances are also emitted as downstairs.  Reject an entrance
        # for another dungeon before quest-depth steering: that steering may
        # decide whether to go deeper on the current quest route, but it must
        # never turn an unrelated town entrance into that route.
        if (
            snapshot.in_town
            and grid.has_entrance
            and not self._is_active_dungeon_entrance(grid)
        ):
            return False
        if self._active_fixed_quest_id(snapshot) is not None or self._quest_floor_exit_locked(snapshot):
            return False
        # Owner 2026-11-02 「下り階段を先に使う」: a downstairs reachable outside
        # an avoided immobile summoner's line of fire, never one inside it.
        if grid.position in getattr(self, "_immobile_summoner_avoid_cells", ()):
            return False
        # Owner 2026-11-02: no stairs into a pending random quest floor before Q2.
        if snapshot.dungeon_level > 0 and random_quest_hold.crossing_held(
            self, snapshot, snapshot.floor_key[0],
            snapshot.dungeon_level, destination,
        ):
            return False
        # Owner 2026-11-19 「準備ができるまで鉄獄95Fで探索」: no stair past the Angband cap,
        # before any quest-depth steering (angband_cap).
        if angband_cap.capped(snapshot, destination, self):
            return False
        # Owner 2026-11-18 「破壊を持っていないのに50F以降にいるのが不具合」 (the 2026-11-22 net,
        # deep_climb): no stair into 50F+ without the means, before any quest-depth steering;
        # owner 2026-11-22 「そもそも50Fに降りない方をしっかり作ること」: nor onto a floor whose trap
        # door would land on 50F+ without the means, unless the traps can be detected there
        # (deep_fall_guard.descent_exposed).  One answer: deep_admission's ``stairs``.
        if self._deep_stair_refused(snapshot, destination):
            return False
        # Preserve the pre-existing UNTAKEN quest-depth steering.  The TAKEN
        # overshoot invariant is owned solely by _kill_quest_descent_allowed.
        untaken_kill_target = next(
            (
                info
                for quest in snapshot.quests.values()
                if self.fixed_quest_supported(quest.id)
                and quest.status == QUEST_STATUS_UNTAKEN
                and (info := self._quest_knowledge.get(quest.id)) is not None
                and info.type in {QUEST_TYPE_KILL_LEVEL, QUEST_TYPE_KILL_NUMBER}
                and info.dungeon == snapshot.floor_key[0]
            ),
            None,
        )
        if (
            untaken_kill_target is not None
            and snapshot.dungeon_level <= untaken_kill_target.level
        ):
            return destination <= untaken_kill_target.level
        if snapshot.player.class_id < 0:
            return True
        if snapshot.in_town and grid.has_entrance:
            if not self._is_active_dungeon_entrance(grid):
                return False
            # A deep, non-fundraising run returns by Word of Recall (see
            # _town_special_key) instead of walking to the entrance, so the town
            # entrance stops being a descent goal past RECALL_MIN_DEPTH. Fundraising
            # keeps walking in — it mines level 1, where recall would overshoot.
            if self._fundraising_mode in {"mine", "scavenge"}:
                return True
            if self._taken_kill_quest_requires_walk_in(snapshot):
                return True
            return (self._deepest_level < RECALL_MIN_DEPTH
                    or self._recall_cannot_reach(snapshot, self._active_dungeon_target()))
        if self._fundraising_mode in {"mine", "scavenge"}:
            return False
        # Never onto a guardian floor the kit cannot pass (a shaft lands two floors down).
        if self._guardian_floor_blocked(snapshot, snapshot.floor_key[0], destination):
            return False
        # Owner 2026-11-15 「城29F、山29Fをターゲットにして、浅いところから潜って辿り着く。」:
        # a dive to the fallback floor stops at its target (dive_floor).
        if dive_floor.capped(self, snapshot, destination):
            return False
        # Depth-requirement gate (AGENTS.md): never descend into a floor whose
        # mandatory resistances the character lacks — confusion / poison / chaos /
        # nether etc. at depth are lethal without the resistance. Applies to the
        # in-dungeon stairs, at the floor this stair lands on.
        if self._descent_ability_refused(snapshot, destination):
            return False
        # _descent_is_blocked asked for the next floor; a shaft lands below it.
        if (destination > snapshot.dungeon_level + 1
                and self._depth_supply_shortage(snapshot, destination)):
            return False
        return True

    def _taken_dungeon_kill_level_quest(
        self, snapshot: Snapshot
    ) -> tuple[QuestState, QuestInfo] | None:
        """Return the incomplete TAKEN KILL_LEVEL quest for this dungeon."""
        dungeon_id = snapshot.floor_key[0]
        for quest in snapshot.quests.values():
            info = self._quest_knowledge.get(quest.id)
            if (
                info is not None
                and info.type == QUEST_TYPE_KILL_LEVEL
                and info.dungeon == dungeon_id
                and quest.status == QUEST_STATUS_TAKEN
                and (
                    quest.cur_num is None
                    or quest.cur_num < self._kill_quest_completion_target(quest, info)
                )
            ):
                return quest, info
        return None



    @claims(ClaimOwner.QUEST_REQUEST)
    def _start_kill_quest_regeneration(self, snapshot: Snapshot) -> str | None:
        """Start UP-then-DOWN regeneration at the existing exhausted-floor seam."""
        active = self._taken_dungeon_kill_level_quest(snapshot)
        if active is None:
            return None
        quest, info = active
        if snapshot.dungeon_level != info.level:
            return None
        if any(
            monster.race_id == info.monrace_id
            for monster in snapshot.visible_monsters
        ):
            return None
        # Owner 2026-11-21 「感知で回る・作り直した階でも一巡する」: on a 99F/100F floor the stairs
        # regenerate it only after the detection lap covered it once without the target
        # (quest_target_search ``finale_swept``; n1-c life-217 2026-11-21 12:29:04 took them
        # with the floor unsearched).
        from hengbot import angband_finale_battle  # import cycle
        if (angband_finale_battle.applies(self, snapshot)
                and not quest_target_search.finale_swept(self, snapshot)):
            return None
        if self._quest_regen_exhausted_floor == snapshot.floor_key:
            self.last_reason = "quest:regen:exhausted"
            return WAIT_KEY
        if self._quest_regen_phase == "ascend":
            pass
        elif self._quest_regen_id == quest.id:
            if quest.cur_num == self._quest_regen_kills_before:
                self._quest_regen_zero_rounds += 1
            else:
                self._quest_regen_zero_rounds = 0
            if self._quest_regen_zero_rounds >= 3:
                self._quest_regen_exhausted_floor = snapshot.floor_key
                self._quest_regen_phase = None
                self.last_reason = "quest:regen:exhausted"
                return WAIT_KEY
        else:
            self._quest_regen_zero_rounds = 0
        self._quest_regen_id = quest.id
        self._quest_regen_phase = "ascend"
        self._quest_regen_kills_before = quest.cur_num
        here = snapshot.grid_at(snapshot.player.position)
        if here is not None and self._is_upstairs_target(snapshot, here):
            self.last_reason = "quest:regen:ascend"
            return UP_STAIRS_KEY
        step = self._nearest_goal_step(snapshot, self._upstairs_goal(snapshot))
        if step is not None:
            self.last_reason = "quest:regen:ascend"
            return self._step_toward(snapshot, step)
        return None

    def _all_known_descents_blocked_by_next_depth_requirements(
        self, snapshot: Snapshot
    ) -> bool:
        """Report when every known forward stair fails the next-depth gate."""
        if snapshot.in_town or self._returning_to_town:
            return False
        if (
            self._active_fixed_quest_id(snapshot) is not None
            or self._quest_floor_exit_locked(snapshot)
            or self._fundraising_mode in {"mine", "scavenge"}
            or self._guardian_descent_blocked(snapshot)
        ):
            # These veto owners must not acquire a resistance-return latch.  In
            # particular, an incomplete quest may reject the resulting return.
            return False
        if not self._missing_required_abilities(
            snapshot, snapshot.dungeon_level + 1
        ):
            return False
        visible = {
            grid.position
            for grid in snapshot.grids.values()
            if grid.is_descent
        }
        if not visible:
            return False
        expired = self._nav_ledger.expired_targets("descend")
        remembered_only = self._remembered_downstairs - visible - expired
        if remembered_only or any(
            position not in expired
            and self._is_descent_target(snapshot, snapshot.grids[position])
            for position in visible
        ):
            return False
        return True





    def _clear_unseen_retreat(self) -> None:
        if self._unseen_retreat_direction is not None:
            self._unseen_loot_direction = self._unseen_retreat_direction
        if self._escape_state.owner == "unseen":
            self._escape_state.release()
        self._unseen_retreat_floor = None
        self._unseen_retreat_direction = None
        self._unseen_retreat_target = None
        self._unseen_choke_position = None
        self._unseen_choke_started_turn = None
        self._unseen_retreat_blind_only = False
        self._unseen_retreat_loss = 0
        # The retreat retired: the cells it left are a way again (left_cells).
        left_cells.lift(self, UNSEEN_REVERSE_REASON)

    @staticmethod
    def _is_unseen_spell_message(message: str) -> bool:
        return any(
            fragment in message
            for fragment in (
                "呪文を唱え",
                "呪文を念じた",  # the storms (mspell-ball.cpp:95-116; n1-a life-474)
                "ブレスを吐いた",
                "を放った",
                "つぶやいた",
                "身振りをした",
                "を指さして",
                "叫んだ",
                "を射った",
                "を発射した",
                "を投げた",
                " casts ",
                " breathes",
                " fires ",
                " mumbles",
                " gestures ",
                " invokes ",
                " shoots ",
                " throws ",
                " points at ",
                " screams ",
                " tries to cast ",
            )
        )

    @staticmethod
    def _is_unseen_attack_message(message: str) -> bool:
        """Whether a monster attack names Hengband's hidden actor.

        The finite method text comes from monster-attack-describer.cpp:64-229.
        monster-attack-player.cpp:297-310 joins the actor to that text, while
        monster-describer.cpp:39-53,91 supplies 何か / it / something when the
        attacking monster is hidden. Spell wording comes from mspell-bolt.cpp,
        mspell-ball.cpp, mspell-breath.cpp and mspell-curse.cpp.
        """
        message = game_messages.line_text(message)
        # mspell-util.cpp formats the hidden actor through monster_name().
        # The spell tables use many different verbs and spell names; keep the
        # actor anchor, then accept the spell/breath/shot families they emit.
        if message.startswith("何か") and HengbotPolicy._is_unseen_spell_message(
            message
        ):
            return True
        if message.startswith(("It ", "Something ")) and HengbotPolicy._is_unseen_spell_message(
            message
        ):
            return True
        japanese_subject_acts = (
            "は請求書をよこした。",
            "が体の上を這い回った。",
            "は爆発した。",
            "が XXX4 を発射した。",
        )
        english_acts = (
            "hits you.",
            "touches you.",
            "punches you.",
            "kicks you.",
            "claws you.",
            "bites you.",
            "stings you.",
            "slashes you.",
            "butts you.",
            "crushes you.",
            "engulfs you.",
            "charges you.",
            "crawls on you.",
            "drools on you.",
            "spits on you.",
            "explodes.",
            "gazes at you.",
            "wails at you.",
            "releases spores at you.",
            "projects XXX4's at you.",
            "begs you for money.",
        )
        return (
            message in {f"何かに{act}" for act in unseen_strike.JA_BLOW_ACTS}
            or message in {f"何か{act}" for act in japanese_subject_acts}
            or message
            in {
                f"{actor} {act}"
                for actor in ("It", "Something")
                for act in english_acts
            }
        )

    def _recent_reverse_direction(self, origin: Position) -> tuple[int, int] | None:
        recent = list(self._recent)
        # Movement from before the player's own teleport points back across
        # the jump, at the place it teleported away from (Forest 32F
        # 2026-10-03 11:11:13: (-1, 75), a 100+ cell walk back to the attack).
        landing = getattr(self, "_recent_since_teleport", None)
        if landing is not None and landing[0] == self._floor_key:
            recent = recent[-landing[1]:] if landing[1] > 0 else []
        for position in reversed(recent):
            if position != origin:
                return (
                    position.y - origin.y,
                    position.x - origin.x,
                )
        return None




    @claims(ClaimOwner.ESCAPE)
    def _blocking_escape_melee_key(
        self,
        snapshot: Snapshot,
        hostiles: list[MonsterState],
        goal: Callable[[GridState], bool],
        reason: str = "combat:disengage-clear-path",
        blow: Callable | None = None,
    ) -> str | None:
        """Bump a weak adjacent blocker when it is the door to an escape route.

        The bump leaves by the blow's one exit (``combat_answer.armed_blow_key``: the re-arm first
        while a digger is in a weapon hand) under the caller's ``reason``; ``blow`` sends it."""
        player = snapshot.player
        hostiles = self._physical_hostiles(snapshot)
        candidates = [
            monster for monster in hostiles
            if monster.distance <= 1 and self._weak_blocker(snapshot, hostiles, monster)
        ]
        best: tuple[int, MonsterState] | None = None
        for monster in candidates:
            queue: deque[tuple[Position, int]] = deque([(monster.position, 0)])
            seen = {player.position, monster.position}
            distance_to_goal: int | None = None
            while queue:
                position, distance = queue.popleft()
                cell = snapshot.grid_at(position)
                if cell is not None and goal(cell):
                    distance_to_goal = distance
                    break
                for dy, dx in NEIGHBOR_OFFSETS:
                    neighbor = Position(position.y + dy, position.x + dx)
                    if neighbor in seen:
                        continue
                    cell = snapshot.grid_at(neighbor)
                    if cell is None or not cell.passable:
                        continue
                    if cell.has_monster and neighbor != monster.position:
                        occupant = next(
                            (
                                hostile
                                for hostile in hostiles
                                if hostile.position == neighbor
                            ),
                            None,
                        )
                        if occupant is None or not self._weak_blocker(
                            snapshot, hostiles, occupant
                        ):
                            continue
                    seen.add(neighbor)
                    queue.append((neighbor, distance + 1))
            if distance_to_goal is not None and (
                best is None or distance_to_goal < best[0]
            ):
                best = (distance_to_goal, monster)
        if best is None or not self._can_fight_in_dungeon(snapshot.floor_key[0]):
            return None
        return combat_answer.armed_blow_key(self, snapshot, best[1], reason, blow)

    def _weak_blocker(
        self,
        snapshot: Snapshot,
        hostiles: list[MonsterState],
        monster: MonsterState,
    ) -> bool:
        """A blocker the walk-out bumps: no ranged attack, and an easy kill.

        Also retreat_enclosure's reading of a weak enemy in walled-off ground."""
        return (
            monster.max_ranged_damage <= 0
            and self._escape_blocker_is_easy_kill(snapshot, hostiles, monster)
        )

    def _escape_blocker_is_easy_kill(
        self,
        snapshot: Snapshot,
        hostiles: list[MonsterState],
        monster: MonsterState,
    ) -> bool:
        """Use the combat projection, not monster size, to approve a bump.

        The blows' damage is melee's one answer against this monster (attack_expectation
        ``melee``: its race's armour, both hands, fear and touch auras), not the main hand's
        against the reference armour (AC_REFERENCE 100).  n1-b life-439 (Mindflayer Magic-Eater
        Lv7, Yeek cave 1F, 2026-12-08, turn 108653): walking out with giant white mice (AC 4,
        1d3 HP) filling the corridor to the up-stair, the short sword read 0.2 a blow at AC 100
        (3.6 at the mice's AC 4), so no mouse was a weak blocker and the walk-out turned away
        into the long way round, where the swarm cornered and killed it."""
        from hengbot import attack_expectation
        damage = attack_expectation.melee(self, snapshot, monster)
        if damage <= 0:
            return False
        turns = max(1, ceil(monster.hp / damage))
        incoming = self.threat_prediction(
            snapshot, hostiles, turns=turns
        )["operational_total"]
        return incoming < snapshot.player.hp

    def _summoner_retreat_route(
        self,
        snapshot: Snapshot,
        summoners: list[MonsterState],
        hostiles: list[MonsterState],
    ) -> tuple[Position | None, Position | None]:
        """Return (covered cell to retreat to, first step toward it).

        The destination is the cell this search actually chose, so an owner can
        commit to it across decisions.  The flee fallback has no destination: it
        is a direction away from the hostiles, not a place.

        The covered cell is where the summoner hold then waits (hold_key), so it is chosen
        as the hold would keep it: never a cell an owner left while its reason holds
        (left_cells.refused: the hold's own record of a shot point among them; this search is
        one of the walkers that route on their own), and, where one is reachable, a cell no
        visible hostile reaches (summoner_wait.unfit_hold_point, owner 2026-11-02
        「撃たれる場所は待つポイントとして不適当なので撃たれない場所で待つ」).  n1-c life-207
        (Glass castle 60F, 2026-11-13 23:37): at [41,106] this search chose the shot choke
        [41,107] one step back, which summoner:hold-reposition had just left and recorded;
        the hold stepped off it again and the two walked [41,106]/[41,107] 25 times until
        the loop detector stopped the bot.
        """
        origin = snapshot.player.position
        origin_distance = min(origin.distance_to(monster.position) for monster in summoners)
        refused = left_cells.refused(self, snapshot)
        seen = {origin}
        queue: deque[tuple[Position, Position | None, int]] = deque([(origin, None, 0)])
        candidates: list[tuple[int, int, int, Position, Position]] = []

        while queue:
            position, first_step, path_distance = queue.popleft()
            if position != origin and first_step is not None:
                openness = self._open_neighbor_count(snapshot, position)
                summoner_distance = min(
                    position.distance_to(monster.position) for monster in summoners
                )
                if (
                    openness <= SUMMONER_CHOKE_NEIGHBORS - 1
                    and summoner_distance >= origin_distance
                    and position not in refused
                    # The wait there would be a step off it (damaging_ground).
                    and not damaging_ground.hurts_at(self, snapshot, position)
                ):
                    candidates.append(
                        (
                            path_distance,
                            openness,
                            -summoner_distance,
                            first_step,
                            position,
                        )
                    )
            for neighbor in self._walkable_neighbors(snapshot, position):
                if neighbor in seen or self._warning_step_refused(snapshot, neighbor):
                    continue
                seen.add(neighbor)
                queue.append(
                    (
                        neighbor,
                        neighbor if first_step is None else first_step,
                        path_distance + 1,
                    )
                )

        if candidates:
            # Nearest first; the first the hold would keep, else the nearest (still cover
            # out of the open, the hold's own move or teleport answers its fire there).
            candidates.sort(key=lambda candidate: candidate[:3])
            chosen = next((candidate for candidate in candidates
                           if not unfit_hold_point(self, snapshot, candidate[4])),
                          candidates[0])
            return chosen[4], chosen[3]
        return None, self._flee_step(snapshot, hostiles)

    def _summoner_retreat_step(
        self,
        snapshot: Snapshot,
        summoners: list[MonsterState],
        hostiles: list[MonsterState],
    ) -> Position | None:
        return self._summoner_retreat_route(snapshot, summoners, hostiles)[1]

    def _summoner_shelter_applies(
        self, snapshot: Snapshot, hostiles: list[MonsterState]
    ) -> bool:
        """The summoner rungs of ``_decide_dungeon`` that shelter rather than leave would answer:
        the cover step out of open ground (summoner:stairs / summoner:retreat, owner 2026-11-06
        「above the low-HP line the wall beside the step stays the cover」) or the wait at a choke
        (hold_key, owner 2026-10-27 / 11-02).  Owner 2026-11-09 「前からの2つを先に」:
        「遮蔽に隠れる・通路で待つが使える場面ではそれを使い、使えない時だけ離れる。」  The same
        tests as those rungs, without their side effects (threat_tiers.leave_due reads it)."""
        player = snapshot.player
        # Owner 2026-11-26 「期待値の高い方（殴る）」: a plan's summoner the walk and the blows
        # out-damage is walked to by the plan, not shot (quest_summoner_light ``walks_to``).
        summoners = [
            monster for monster in hostiles
            if monster.can_summon and not monster.asleep
            and not self._summoner_never_approaches(snapshot, monster)
            and not quest_summoner_light.walks_to(self, snapshot, monster)
        ]
        if not summoners:
            return False
        corridor_threats = summoners
        if self._active_kill_quest_id(snapshot) is not None:
            corridor_threats = hostiles
        adjacent = any(player.position.distance_to(monster.position) <= 1
                       for monster in corridor_threats)
        if (not adjacent
                and self._open_neighbor_count(snapshot, player.position)
                >= SUMMONER_EXPOSED_NEIGHBORS
                and not any(
                    (shots := self._summoner_shots_to_kill(snapshot, monster))
                    is not None and shots <= SUMMONER_RANGED_KILL_SHOTS
                    and self._summoner_ranged_attack_available(snapshot, monster)
                    for monster in summoners)):
            current = snapshot.grid_at(player.position)
            if (current is not None and self._is_upstairs_target(snapshot, current)
                    and not self._quest_floor_exit_locked(snapshot)):
                return True
            if self._summoner_retreat_step(snapshot, corridor_threats, hostiles) is not None:
                return True
        # The choke wait (hold_key) answers summoners that all keep their distance.
        return all(monster.distance > 2 for monster in summoners)


    def _avoid_engagement_key(
        self, snapshot: Snapshot, hostiles: list[MonsterState]
    ) -> str | None:
        """The step out of an engagement's area, else None."""
        step = self._town_producer_entry("_flee_step#4", lambda: self._flee_step(snapshot, hostiles))
        if step is None:
            return None
        # Treat the retreat as a navigation veto, not a one-turn move.
        # A committed explore path otherwise walks straight back here --
        # unless the veto would be the only way out of where the step goes
        # (engagement_avoid_seal, n1-c life-153 Labyrinth 13F).
        if not engagement_avoid_seal.seals(
                self, snapshot, snapshot.player.position, step):
            self._claim_engagement_avoid_cells(
                (snapshot.player.position,), snapshot=snapshot, threats=hostiles,
                owner="threat:avoid-engagement")
        self._clear_explore_path(ExplorationPathOutcome.INVALIDATE)
        self.last_reason = "threat:avoid-engagement"
        self._declare_reach(step)
        self._declare_triggers(hostiles)
        return self._town_producer_entry("_step_toward:positioning", lambda: self._step_toward(snapshot, step), family="positioning")

    def _material_melee_engagement(
        self, snapshot: Snapshot, monster: MonsterState
    ) -> bool:
        return monster.distance <= HUNT_RANGE and self._material_melee_fight(snapshot, monster)

    def _material_melee_fight(
        self, snapshot: Snapshot, monster: MonsterState
    ) -> bool:
        """Its melee is material, whatever its distance now."""
        # A weak never-moving monster is fought, not retreated from (owner
        # 2026-11-02, immobile_threat_memory.fought_normally).
        return (self._kept_away_melee(snapshot, monster)
                and not immobile_threat_memory.fought_normally(self, snapshot, monster))

    def _kept_away_melee(self, snapshot: Snapshot, monster: MonsterState) -> bool:
        """The engagement retreat keeps away from this monster's melee.

        Awake: its melee is material (``_material_melee_damage``).  Asleep (owner 2026-11-07
        「眠っていても強い敵（勝てない・脅威が高い）からは離れる」, read 2026-11-17 「脅威度の段で
        読む」): the tiers' decided side (threat_tier_memory ``leave_side``: T1, T2 with no selected
        target, a worsening leave), so a sleeping T3 is no strong monster; where the tiers hold
        no reading of it (they do not act here, or it was never in a reading) today's material
        test stands.  The 11-05 disenchanter rule keeps its own keep-away (disenchant_avoid, read
        first inside ``_material_melee_damage``).  n1-c life-216 (Angband 62F, 2026-11-17): a
        sleeping 百足龍虫 read T3 (leave false) sealed both doors of the landing room by its reach."""
        if not monster.asleep or disenchant_avoid.avoided(self, snapshot, monster):
            return self._material_melee_damage(snapshot, monster)
        leave = threat_tier_memory.leave_side(self, snapshot, monster)
        return self._material_melee_damage(snapshot, monster) if leave is None else leave

    def _stuck_escape_permitted(
        self, snapshot: Snapshot, forgetting_maze: bool,
        completed_forgetting_maze: bool,
    ) -> bool:
        """The floor may be left by the stuck escape (dig, recall, teleport)."""
        player = snapshot.player
        return (
            not snapshot.in_town
            and (not forgetting_maze or completed_forgetting_maze)
            # Leaving an active quest floor can permanently fail a random quest.
            # Keep searching for its target instead of treating the floor as a
            # disposable bad generation.
            and snapshot.floor_key[2] == 0
            and not player.recalling
            and not player.blind
            and not player.confused
        )

    def _stuck_escape_key(self, snapshot: Snapshot) -> str | None:
        """Leave a floor whose walkable ways forward are gone, else None."""
        melt = sealed_pocket.key(self, snapshot)
        if melt is not None:
            return melt
        # Owner 2026-11-13 「価値に関係なく溶かす」: sensed loot in a walled pocket first.
        loot = sealed_loot.key(self, snapshot)
        if loot is not None:
            return loot
        # A known descent can be sealed behind ordinary diggable veins even
        # after every walkable frontier has been exhausted.  Recompute the
        # augmented route on every decision: successful tunnelling changes
        # the map, while the mode-independent navigation ledger eventually
        # takes over and recalls if repeated digs make no observable progress.
        if self._has_digging_tool(snapshot) and not self._nav_exhausted:
            dig = self._town_producer_entry("_dig_to_known_downstairs_key", lambda: self._dig_to_known_downstairs_key(snapshot), family="departure")
            if dig is not None:
                if self._equipped_digging_tool(snapshot) is None:
                    wield = self._town_producer_entry("_wield_digging_tool_key", lambda: self._wield_digging_tool_key(
                        snapshot, "breakout:wield-digging-tool"
                    ), family="equipment-txn")
                    if wield is not None:
                        self._breakout_dig_floor = snapshot.floor_key
                        return wield
                self.last_reason = "breakout:dig-to-stairs"
                return dig
            restore = self._town_producer_entry("_breakout_restore_weapon_key#2", lambda: self._breakout_restore_weapon_key(snapshot))
            if restore is not None:
                return restore
        # 50F+ off the 即死 board no teleport leaves (owner 2026-11-14), and the
        # stuck floor is dug out with Stone to Mud, else left by Recall (owner
        # 2026-11-15 「岩石溶解で掘る・だめなら帰還」; n1-b life-397, 79F: the
        # Teleportation below landed beside a dragon pit).
        if deep_teleport.movement_refused(self, snapshot):
            return deep_teleport.stuck_key(self, snapshot)
        # The 99F/100F battle's floors (and the regeneration's relay floor): no generic
        # Teleportation or Recall; the walk or Stone to Mud toward a frontier or stair only
        # (angband_finale_battle ``keeps_scrolls``; n1-b life-416, Angband 99F 2026-11-23:
        # 15 of the 39 scrolls went to the stuck escapes).
        from hengbot import angband_finale_battle  # import cycle
        if angband_finale_battle.keeps_scrolls(self, snapshot):
            return deep_teleport.stuck_key(self, snapshot, recall=False)
        # After the player's own *Destruction* on this floor, Teleportation comes
        # before Recall (owner 2026-11-04 「治して階の探索を続ける」; n1-b life-367
        # recalled at full HP from 17 of 41 dives from 46F on, 2026-11-10).
        destroyed = sealed_pocket.destroyed_leave_key(self, snapshot)
        if destroyed is not None:
            return destroyed
        # n1-b life-345 (2026-11-08 08:13:43): the Zul trip's ambush board read
        # Recall here; the trip leaves an ambush by the map edge instead.
        recall = None if zul_trip.holds_surface_recall(self, snapshot) else self._find_recall_scroll(snapshot)
        if recall is not None and self._can_read_scrolls(snapshot):
            self._stuck_escape_streak = 0
            return_start.start(self)
            self.last_reason = "stuck:recall-escape"
            return self._town_producer_entry("_read_dungeon_recall_scroll_key", lambda: self._read_dungeon_recall_scroll_key(snapshot, recall), family="departure")
        teleport = self._find_teleport_scroll(snapshot)
        if teleport is not None and self._can_read_scrolls(snapshot):
            self._stuck_escape_streak = 0
            self.last_reason = "stuck:teleport-escape"
            return self._read_key(snapshot, teleport)
        return None

    def _engagement_route_veto(self, snapshot: Snapshot) -> frozenset[Position]:
        """The cells every walker keeps off for the engagement retreat.

        The danger cells (``_engagement_danger_cells``) with a kept-away disenchanter's
        area out of sight (disenchant_avoid.remembered_cells), also while the danger cells
        are empty inside an awake one's area.  One veto for the explore, descent and loot
        walks: n1-c life-171 (Angband 80F, 2026-11-08 16:59) retreated '3' from a Warp
        demon (race 812, UN_BONUS) remembered out of sight to [8,50], and the loot walk,
        which kept off only the retreats' own vetoes, stepped '7' straight back to [7,49]
        until the loop detector stopped the bot."""
        return self._engagement_danger_cells(snapshot) | disenchant_avoid.remembered_cells(
            self, snapshot, immobile_threat_memory.ringed)

    def _walk_veto(self, snapshot: Snapshot) -> frozenset[Position]:
        """The cells no walk steps on: the engagement retreats' own cells and the routes'
        engagement veto (``_engagement_route_veto``).

        One answer for every walker, so two walkers never disagree about a cell: the goal
        walks (``goal_route``: stairs, chests, stores, shelters) kept off the retreats'
        own cells only while the explore, descent and loot walks kept off the veto too.
        n1-c life-183 (Angband 49F, 2026-11-09 20:33): with an 古代レッド・ドラゴン remembered at
        [37,108], at [37,117] (9 cells, outside its area) the explore had no frontier off
        its area and ``stuck:seek-stairs`` stepped '7' into it to [36,116], where the area
        shrank to the cells nearer it and the explore stepped '3' straight back; at 20:44
        to 20:45 ``chest:approach`` walked toward a chest the loot walk kept off, between
        [4,38] and [5,39], until the loop detector stopped the bot three more times."""
        return walk_vetoes.walk(self, snapshot)

    def _engagement_danger_cells(self, snapshot: Snapshot) -> frozenset[Position]:
        """The cells where the engagement retreat would fire again.

        ``threat:avoid-engagement`` retreats while a perceived monster is a
        material melee engagement (``_material_melee_engagement``: within
        HUNT_RANGE).  Once the player stands outside every such area,
        exploration and descent route around it instead of walking back
        in and retreating again (n1-c life-103: step back, re-approach,
        step back, until its own vetoed cells boxed it in).  Empty while
        the player is inside an awake one's area: the retreat owns that board.  A
        never-moving monster whose ring already leaves the routes is passed
        around by the ring alone, and one no avoidance applies to is fought
        (immobile_threat_memory).

        Inside the area of a sleeping one the retreat owns no board it cannot
        step farther from (it does not close in), so the cells nearer it than
        the player are the routes' veto there: n1-b life-341 (Angband 49F,
        2026-11-08 04:18) stood 5 cells from a sleeping 混沌の落とし子 (race 574)
        with no step farther, and the explore stepped to 4, the retreat back
        to 5, until the loop detector stopped the bot (owner 2026-11-07
        「眠っている敵でも強い敵からは離れる」)."""
        areas = self._engagement_danger_areas(snapshot)
        if areas is None:
            return frozenset()
        cells: set[Position] = set()
        for _monster, area in areas:
            cells |= area
        # A kept-away disenchanter out of sight keeps its area for the window
        # (disenchant_avoid.remembered_cells, n1-b life-339 Angband 30F: one
        # step out of sight the explore walked straight back).
        cells |= disenchant_avoid.remembered_cells(
            self, snapshot, immobile_threat_memory.ringed)
        return frozenset(cells)

    def _engagement_danger_areas(
        self, snapshot: Snapshot
    ) -> tuple[tuple[MonsterState, frozenset[Position]], ...] | None:
        """Each hostile's own part of ``_engagement_danger_cells`` as (monster, cells); None
        while the player is inside an awake one's area (the retreat owns that board).  The one
        reading of whose area a danger cell is: the danger cells are their union, and the sealed
        exits' *Destruction* (retreat_enclosure ``route_veto_sealed_key``, owner 2026-11-17)
        leaves the monsters whose areas seal them."""
        player = snapshot.player.position
        areas: list[tuple[MonsterState, frozenset[Position]]] = []
        # A hostile out of sight is judged at its last shown cell as a sleeper is
        # (sleeper_reach_memory, n1-b life-348 Orc cave 23F: one step out of sight the
        # explore walked back; owner 2026-11-09 「起きた敵も最後の位置を覚える」: an awake one
        # too, also a latched status threat, n1-b life-346 Angband 18F's ゲイザー).
        remembered = sleeper_reach_memory.remembered(self, snapshot)
        unseen = {id(monster) for monster in remembered}
        for monster in (*self._strategic_hostiles(snapshot), *remembered):
            out_of_sight = id(monster) in unseen
            if (immobile_threat_memory.ringed(self, monster)
                    or immobile_threat_memory.fought_normally(self, snapshot, monster)
                    or not (self._kept_away_melee(snapshot, monster)
                            or out_of_sight and sleeper_reach_memory.avoided_out_of_sight(
                                self, snapshot, monster))):
                continue
            distance = player.distance_to(monster.position)
            if distance <= HUNT_RANGE:
                if not monster.asleep and not out_of_sight:
                    return None
                reach = distance - 1
                areas.append((monster, frozenset(
                    Position(monster.position.y + dy, monster.position.x + dx)
                    for dy in range(-reach, reach + 1)
                    for dx in range(-reach, reach + 1))))
                continue
            areas.append((monster, frozenset(
                Position(monster.position.y + dy, monster.position.x + dx)
                for dy in range(-HUNT_RANGE, HUNT_RANGE + 1)
                for dx in range(-HUNT_RANGE, HUNT_RANGE + 1))))
        return tuple(areas)

    def _material_melee_damage(
        self, snapshot: Snapshot, monster: MonsterState
    ) -> bool:
        """Its melee over the engagement horizon is a material share of HP, or the
        owner keeps away from it whatever its damage (disenchant_avoid)."""
        if disenchant_avoid.avoided(self, snapshot, monster):
            return True
        if monster.max_melee_damage <= 0:
            return False
        horizon = 3
        weapon = next(
            (
                item for item in snapshot.equipment
                if item.slot == "main_hand" and item.is_melee_weapon
            ),
            None,
        )
        if weapon is not None and snapshot.player.main_hand_blows > 0:
            melee_output = self._main_hand_dps(snapshot, weapon)
            if melee_output > 0:
                # A weak monster that dies in one or two player actions cannot
                # deliver three full turns of theoretical maximum melee. The
                # old fixed horizon classified a 4d6 Large brown snake as a
                # material threat to a full-HP level-seven warrior.
                horizon = min(horizon, max(1, ceil(monster.hp / melee_output)))
        actions = self._monster_actions(
            monster.speed, snapshot.player.speed, turns=horizon
        )
        return (
            monster.max_melee_damage * actions
            >= snapshot.player.hp * ENGAGEMENT_AVOID_DAMAGE_RATIO
        )

    # ------------------------------------------------------------- pathfinding

    def _walkable_neighbors(
        self,
        snapshot: Snapshot,
        pos: Position,
        *,
        allow_damaging: bool | None = None,
        goal: Callable[[GridState], bool] | None = None,
        through: frozenset[tuple[int, int]] = frozenset(),
    ) -> list[Position]:
        floor = self._floor_t | through if through else self._floor_t
        door = self._door_t
        rubble = self._rubble_t
        grids = snapshot.grids
        y = pos.y
        x = pos.x
        # The board's step refusals (_walk_step_memo) and its hazard answers: the
        # _is_avoidable_hazard_grid cache read in place, the method asked on a miss.
        refusals = None
        entry = _walk_step_memo.get(self)
        if (entry is not None and entry[0] is self._map_predicate_snapshot
                and decision_caches_enabled()):
            board = entry[1].get(id(snapshot))
            if board is None or board[0] is not snapshot:
                board = (snapshot, {})
                entry[1][id(snapshot)] = board
            refusals = board[1].setdefault(explicit_pickup_cells_now(), {})
        hazards = self._hazard_cache if self._map_predicate_snapshot is not None else None
        neighbors: list[Position] = []
        for dy, dx in NEIGHBOR_OFFSETS:
            ny = y + dy
            nx = x + dx
            key = (ny, nx)
            if key in floor:
                neighbor = Position(ny, nx)
                grid = grids.get(neighbor)
                refused = None if refusals is None else refusals.get(neighbor)
                if refused is None:
                    refused = not floor_step_fits(self, snapshot, neighbor) or (
                        self._on_town_border(snapshot, neighbor)
                        and not (grid is not None and grid.has_entrance)
                    )
                    if refusals is not None:
                        refusals[neighbor] = refused
                if refused:
                    continue
                if allow_damaging is False:
                    hazard = (
                        hazards.get(grid.position)
                        if hazards is not None and grid is not None else None
                    )
                    if hazard is None:
                        hazard = self._is_avoidable_hazard_grid(grid)
                    if hazard and not (
                        grid is not None and goal is not None and goal(grid)
                    ):
                        continue
                neighbors.append(neighbor)
            elif key in door:
                neighbors.append(Position(ny, nx))
            elif (dy == 0 or dx == 0) and key in rubble:
                # Rubble is tunnelled from an orthogonally adjacent tile.
                neighbors.append(Position(ny, nx))
        if allow_damaging is None:
            safe = []
            for neighbor in neighbors:
                grid = grids.get(neighbor)
                hazard = (
                    hazards.get(grid.position)
                    if hazards is not None and grid is not None else None
                )
                if hazard is None:
                    hazard = self._is_avoidable_hazard_grid(grid)
                if not hazard:
                    safe.append(neighbor)
            # Immediate movement selectors prefer every safe option, but retain
            # emergency/corridor progress when all available steps are harmful.
            return safe or neighbors
        return neighbors

    def _breakout_step(self, snapshot: Snapshot, avoid_key: str) -> Position | None:
        """A guaranteed-valid floor step (never a wall/door), avoiding the key
        that just failed. Prefers orthogonal, then least-visited."""
        origin = snapshot.player.position
        orthogonal: list[Position] = []
        diagonal: list[Position] = []
        for dy, dx in NEIGHBOR_OFFSETS:
            neighbor = Position(origin.y + dy, origin.x + dx)
            grid = snapshot.grids.get(neighbor)
            # Guaranteed-valid = plain passable floor (not a door: doors reject a
            # diagonal move and only open on an orthogonal step).
            if grid is None or grid.has_monster or not grid.passable or grid.is_door:
                continue
            if dungeon_shop.entrance(snapshot, grid):
                continue
            if self._direction_key(origin, neighbor) == avoid_key:
                continue
            if self._warning_step_refused(snapshot, neighbor):
                # The weapon warning refused this grid; only the sanctioned
                # forced walk (predicate False) may still pick it.
                continue
            (orthogonal if (dy == 0 or dx == 0) else diagonal).append(neighbor)
        pool = orthogonal or diagonal
        if not pool:
            return None
        safe = [
            candidate
            for candidate in pool
            if not self._is_avoidable_hazard_grid(snapshot.grids.get(candidate))
        ]
        pool = safe or pool
        return min(pool, key=lambda p: self._visit_counts[p])










    def _retire_explore_goal(
        self, identity: ExplorationGoalIdentity
    ) -> None:
        self._release_claim_goal("explore-goal-retired", identity.position, owners=CLAIM_EXPLORE_GOAL_OWNERS)
        self._clear_explore_path(ExplorationPathOutcome.INVALIDATE)
        self._explore_goal_identity = None

    def _declare_explore_goal(self) -> None:
        """For the town hold: the explore producer's committed goal cell."""
        identity = self._explore_goal_identity
        if identity is not None:
            self._declare_reach(identity.position)

    def _release_explore_walk(self, label: str) -> None:
        """For the town hold (S2b.1b): the walk to the explore goal stops here.

        The oscillation branch of ``_decide`` stops walking because the walk
        circles, and probes or searches in place instead; the walk toward the
        committed goal ends on that board (the planner may pick the same goal
        again later: a new claim).  The goal itself is kept by the planner.
        """
        identity = getattr(self, "_explore_goal_identity", None)
        self._release_claim_goal(
            label,
            identity.position if identity is not None else None,
            owners=CLAIM_EXPLORE_GOAL_OWNERS,
        )

    def _route_to_explore_goal(
        self,
        snapshot: Snapshot,
        goal: Position,
        *,
        avoid: set[Position] | None = None,
    ) -> list[Position]:
        route = self._route_to_explore_goal_pass(
            snapshot, goal, allow_damaging=False, avoid=avoid
        )
        if route:
            return route
        return self._route_to_explore_goal_pass(
            snapshot, goal, allow_damaging=True, avoid=avoid
        )

    def _route_to_explore_goal_pass(
        self,
        snapshot: Snapshot,
        goal: Position,
        *,
        allow_damaging: bool,
        avoid: set[Position] | None,
    ) -> list[Position]:
        # Every walker's one veto (policy _walk_veto, owner 2026-11-09 「退却・逃げ・狩り以外を揃える」).
        walk_veto = self._walk_veto(snapshot)
        start = snapshot.player.position
        avoided = (avoid or set()) - {start, goal}
        queue: deque[Position] = deque([start])
        parent: dict[Position, Position | None] = {start: None}
        while queue:
            position = queue.popleft()
            if position == goal:
                break
            neighbors = self._walkable_neighbors(
                snapshot, position, allow_damaging=allow_damaging
            )
            if (
                position.distance_to(goal) == 1
                and (goal.y, goal.x) in self._remembered_floor_t
                and goal not in neighbors
            ):
                # Live monsters are excluded from the immediate floor index.
                # Permit only the committed goal as the final route step so
                # exploration approaches it and combat can engage.
                neighbors.append(goal)
            for neighbor in neighbors:
                if (
                    neighbor in parent
                    or neighbor in avoided
                    or neighbor in walk_veto
                ):
                    continue
                parent[neighbor] = position
                queue.append(neighbor)
        if goal not in parent:
            return []
        path: list[Position] = []
        node: Position | None = goal
        while node is not None and node != start:
            path.append(node)
            node = parent[node]
        path.reverse()
        return path

    def _record_explore_goal(
        self,
        snapshot: Snapshot,
        kind: ExplorationGoalKind,
        position: Position,
    ) -> None:
        self._explore_goal_identity = ExplorationGoalIdentity(
            kind=kind,
            position=position,
            evidence_signature=self._explore_goal_signature(
                snapshot.grid_at(position)
            ),
        )
        self._explore_path_outcome = None

    def _clear_explore_path(self, outcome: ExplorationPathOutcome) -> None:
        self._explore_path = []
        self._explore_path_outcome = outcome


    def _remember_one_step_explore(
        self, snapshot: Snapshot, origin: Position, goal: Position
    ) -> None:
        self._pending_one_step_explore = (
            origin,
            goal,
            self._explore_goal_signature(snapshot.grid_at(goal)),
        )

    def _observe_one_step_explore(self, snapshot: Snapshot) -> None:
        for goal, retired_signature in list(
            self._unenterable_explore_goals.items()
        ):
            signature = self._explore_goal_signature(snapshot.grid_at(goal))
            if signature != retired_signature:
                del self._unenterable_explore_goals[goal]
                self._one_step_explore_failures.pop(goal, None)
                self._one_step_explore_signatures.pop(goal, None)

        pending = self._pending_one_step_explore
        self._pending_one_step_explore = None
        if pending is None:
            return
        origin, goal, attempted_signature = pending
        if snapshot.player.position == goal:
            self._explore_path_outcome = ExplorationPathOutcome.SUCCESS
            self._one_step_explore_failures.pop(goal, None)
            self._one_step_explore_signatures.pop(goal, None)
            return
        signature = self._explore_goal_signature(snapshot.grid_at(goal))
        if signature != attempted_signature:
            self._one_step_explore_failures.pop(goal, None)
            self._one_step_explore_signatures.pop(goal, None)
            return
        if self._one_step_explore_signatures.get(goal) != signature:
            self._one_step_explore_failures[goal] = set()
            self._one_step_explore_signatures[goal] = signature
        failures = self._one_step_explore_failures.setdefault(goal, set())
        failures.add(origin)
        if len(failures) >= 3:
            self._unenterable_explore_goals[goal] = signature
            self._clear_explore_path(ExplorationPathOutcome.INVALIDATE)
            if (
                self._explore_goal_identity is not None
                and self._explore_goal_identity.position == goal
            ):
                self._explore_goal_identity = None




    def _is_damaging_grid(self, grid: GridState | None) -> bool:
        """The grid's terrain can damage some player: the map's view of hazard ground.

        This is deliberately not ``damaging_ground.hurts_at``, which asks whether the
        ground damages this player now.  The two differ on purpose:

        - Player state.  ``hurts_at`` clears ground for an invulnerable player, for a
          levitating one over shallow (non-DEEP) ground, and for one immune to the
          ground's element (hp-mp-processor.cpp process_player_hp_mp, deal_damege_by_feat).
          Those protections can be temporary (a potion, a spell, swapped gear), and a
          route planned over the ground they clear may still be walked after they end.  Navigation
          keeps off every damaging terrain whatever the player's state, so this takes no
          snapshot, and ``_is_avoidable_hazard_grid`` caches its answer by position only.
        - Deep water.  ``_damaging_terrain_ids`` also holds WATER + DEEP terrain, which
          TerrainType::can_damage_player() lists (and the game's run stops at) because an
          overloaded non-swimmer drowns there; ``hurts_at`` reads the standing-damage
          table, where deep water has no element and never hurts.

        ``damaging_ground`` relies on this split: its safe cells are the ones this
        predicate (through ``_is_avoidable_hazard_grid``) clears, so a step off ground
        that hurts the player lands on ground that would not hurt it even without a
        protection.  Delegating to ``hurts_at`` would change those routes and step-off
        targets (the maintainability review of 2026-11-09, problem 10, kept them).
        """
        return (
            grid is not None
            and grid.terrain_id >= 0
            and grid.terrain_id in self._damaging_terrain_ids
        )

    def _is_avoidable_hazard_grid(self, grid: GridState | None) -> bool:
        """A visible hazard excluded by the primary navigation pass."""
        if grid is not None and self._map_predicate_snapshot is not None:
            if grid.position in self._hazard_cache:
                return self._hazard_cache[grid.position]
        result = self._is_damaging_grid(grid) or (
            grid is not None and grid.trap
        )
        if grid is not None and self._map_predicate_snapshot is not None:
            self._hazard_cache[grid.position] = result
        return result

    def _is_step_open(
        self,
        snapshot: Snapshot,
        start: Position,
        pos: Position,
        *,
        allow_damaging: bool = True,
    ) -> bool:
        grid = snapshot.grids.get(pos)
        if grid is None or grid.has_monster:
            return False
        if not allow_damaging and self._is_avoidable_hazard_grid(grid):
            return False
        if grid.is_door:
            # A door given up after DOOR_OPEN_LIMIT picks is a wall, for a route
            # committed before it was given up too (n1-c life-123 picked one 30
            # times on the committed descent route).
            return grid.passable or (
                grid.is_closed_door
                and (grid.position.y, grid.position.x) not in self._blocked_doors
            )
        # Rubble is only tunnelled from an orthogonally adjacent tile.
        if grid.is_rubble:
            return (pos.y == start.y or pos.x == start.x) and (
                (grid.position.y, grid.position.x) not in self._blocked_rubble
            )
        return grid.passable



    def _record_wall_search(self, position: Position) -> None:
        walls = self._undersearched_walls(position)
        if not walls:
            return
        self._search_counts[(position.y, position.x)] += 1
        for key in walls:
            self._wall_search_counts[key] += 1




    def _forget_wall_search(self, position: Position) -> None:
        """The search rounds spent at ``position`` and on its walls start again."""
        self._search_counts.pop((position.y, position.x), None)
        for dy, dx in NEIGHBOR_OFFSETS:
            self._wall_search_counts.pop((position.y + dy, position.x + dx), None)

    def _is_frontier(self, snapshot: Snapshot, grid: GridState) -> bool:
        # A fully-remembered static town (Outpost map loaded) has nothing left
        # to explore: without this, unlit night WALL tiles are absent from the
        # emitted map, so every walkable tile borders an 'unknown' wall and reads
        # as a frontier — the bot then 'explore's the town aimlessly instead of
        # shopping/recalling.
        if self._town_map_active(snapshot):
            return False
        # A closed door hides new ground behind it — unless we've given up trying
        # to open it, in which case it is effectively a wall.
        if grid.is_closed_door:
            return (
                (grid.position.y, grid.position.x) not in self._blocked_doors
                and self._passage_hides_ground(snapshot, grid.position)
            )
        # Rubble caps a passage (often a dead-end); tunnelling it opens the way, so
        # treat it as a frontier worth reaching until we give up digging it.
        if grid.is_rubble:
            return (
                (grid.position.y, grid.position.x) not in self._blocked_rubble
                and self._passage_hides_ground(snapshot, grid.position)
            )
        if not grid.passable or dungeon_shop.entrance(snapshot, grid):
            return False
        # A floor tile we keep standing on that never stops being a frontier has an
        # unrevealable neighbour (dark-room flicker) — stop chasing it so we move on
        # to real frontiers instead of oscillating in place.
        if self._visit_counts[grid.position] >= FRONTIER_EXHAUST_VISITS:
            self._write_off_frontier(snapshot, grid.position, "visits-exhausted")
            return False
        if grid.position in self._probed_frontiers:
            return False
        # Stood on as the goal without its unknown neighbours showing (unrevealed_frontier).
        if unrevealed_frontier.written_off(self, snapshot, grid.position):
            return False
        return self._borders_unexplored(snapshot, grid.position)

    def _write_off_frontier(self, snapshot: Snapshot, position: Position, cause: str) -> None:
        """Write ``position`` off as a frontier, its cause kept in the floor's ledger
        (exploration_ledger ``note_writeoff``) for a stop's diagnosis."""
        self._probed_frontiers.add(position)
        self._note_writeoff(snapshot, position, cause)

    def _note_writeoff(self, snapshot: Snapshot, position, cause: str) -> None:
        ledger = getattr(self, "_exploration_ledger", None)
        if ledger is not None and ledger.floor_key == snapshot.floor_key:
            ledger.note_writeoff(position, cause, snapshot.turn)

    def _borders_unexplored(self, snapshot: Snapshot, position: Position) -> bool:
        """A neighbour is unexplored ground: not a known tile (``_marked_t``:
        seen, game-marked, or explored by a magic mapping) and not an unknown
        tile already probed to the limit and found a wall (blocked).

        Crucially, a tile beyond the *map edge* (out of bounds) is void, not
        frontier — otherwise the bot circles an open town/wilderness
        perimeter forever.
        """
        marked = self._marked_t
        blocked = self._blocked_unknown
        height = snapshot.height
        width = snapshot.width
        bounded = width > 0 and height > 0
        y = position.y
        x = position.x
        for dy, dx in NEIGHBOR_OFFSETS:
            ny = y + dy
            nx = x + dx
            key = (ny, nx)
            if key not in marked and key not in blocked:
                if not bounded or (0 <= ny < height and 0 <= nx < width):
                    return True
        return False

    def _passage_hides_ground(self, snapshot: Snapshot, position: Position) -> bool:
        """A closed door or rubble may hide new ground, unless a magic mapping
        covered it and showed both sides (owner 2026-11-01 「部屋だけ見て回る」:
        a door between mapped corridors is not walked to; one beside an
        unseen room or the unmapped area still is)."""
        return not mapped_area.covers(
            self, (position.y, position.x)
        ) or self._borders_unexplored(snapshot, position)

    def _is_remembered_frontier(self, snapshot: Snapshot, position: Position) -> bool:
        """Frontier test that also works after a reachable tile leaves view."""
        grid = snapshot.grids.get(position)
        if grid is not None:
            return self._is_frontier(snapshot, grid)
        if self._town_map_active(snapshot):
            return False

        key = (position.y, position.x)
        if key in self._door_t or key in self._rubble_t:
            return self._passage_hides_ground(snapshot, position)
        if key not in self._floor_t:
            return False
        if self._visit_counts[position] >= FRONTIER_EXHAUST_VISITS:
            self._write_off_frontier(snapshot, position, "visits-exhausted")
            return False
        if position in self._probed_frontiers:
            return False
        if unrevealed_frontier.written_off(self, snapshot, position):
            return False
        return self._borders_unexplored(snapshot, position)


    def _least_visited_neighbor(self, snapshot: Snapshot, *, walk_veto: bool = False) -> Position | None:
        """The least visited walkable neighbour off the retreats' vetoes and the left-cell
        registry; with ``walk_veto``, off the walks' whole veto (``_walk_veto``)."""
        refused = (self._walk_veto(snapshot) if walk_veto
                   else walk_vetoes.retreat_left(self, snapshot))
        candidates = [
            candidate
            for candidate in self._walkable_neighbors(
                snapshot, snapshot.player.position
            )
            if candidate not in refused
            and (
                not snapshot.in_town
                or (
                    (grid := snapshot.grid_at(candidate)) is not None
                    and grid.store_number < 0
                    and grid.building_type < 0
                )
            )
        ]
        if not candidates:
            return dungeon_shop.only_way(self, snapshot)
        # The square we last stood on that is not this one.  ``_recent`` also
        # records stationary decisions (searches), so ``_recent[-2]`` is often
        # this very square and cannot name where we came from.
        here = snapshot.player.position
        previous = next(
            (position for position in reversed(self._recent) if position != here),
            None,
        )

        def score(pos: Position) -> tuple[int, int, int]:
            # In town, never wander onto the border ring (it exits into the open
            # wilderness); then never bounce straight back while another
            # neighbour exists, then prefer least-visited.  The border penalty is
            # first, so an edge tile is chosen only if every neighbour is an edge
            # (which cannot happen in the interior).  Bouncing back ranks above
            # visits: a dead-end square is always the least visited one, so
            # visits alone walked '8'/'2' between a corridor's last two squares
            # (Castle 20F, 2026-10-02 13:03:47, decisions 3580-3589).
            border = 1 if self._on_town_border(snapshot, pos) else 0
            return (border, 1 if pos == previous else 0, self._visit_counts[pos])

        return min(candidates, key=score)

    # --------------------------------------------------------------- utilities
    # ------------------------------------------------------- warning grids
    def _warning_supplies_exhausted(self, snapshot: Snapshot) -> bool:
        """物資が全て尽きている (user spec, verbatim), scoped by the user's
        ruling 「移動に関するルールなのでテレポート／ショート・テレポート／
        帰還の巻物に限定する」: this is a movement rule, so only the movement
        consumables count — the relocation reads (Teleport, Teleport Level,
        Phase Door) and the floor-escape read (Word of Recall).  Healing and
        status-cure potions are deliberately NOT part of the ledger.  Every
        finder requires ``aware`` — an unidentified copy cannot be
        deliberately read, so it is not a supply; food and stairs are not
        consumable supplies either.

        A Recall in hand counts where the finale closes its read too (finale_prep
        ``recall_closed`` refuses the use, not the supply), and so does the absorbed
        Teleportation the escapes cast now (relocation_means ``absorbed_teleportation``), at the
        reliability line (``absorbed_reliable``).
        n1-d life-028 (Angband 100F, 2026-12-29 03:20:53): 10 Recall scrolls and 65 absorbed
        teleports in hand read as nothing left, and the stand walk answered its warning 'y'."""
        from hengbot import relocation_means  # import cycle
        return (
            self._find_teleport_scroll(snapshot) is None
            and self._find_phase_scroll(snapshot) is None
            and self._recall_in_hand(snapshot) is None
            and (relocation_means.absorbed_teleportation(self, snapshot) is None
                 or not relocation_means.absorbed_reliable(self, snapshot))
        )

    def _claim_engagement_avoid_cells(
        self, cells: Iterable[Position], *, snapshot: Snapshot | None = None,
        threats: Iterable[MonsterState] = (), owner: str = "engagement-claim",
    ) -> None:
        """Record an engagement/status-threat avoidance claim with ownership: the
        left-cell registry's retreat lifetime (left_cells.leave).

        The engagement owner's claims are tracked separately so the warning
        owner's exhaustion withdrawal can never remove them from the shared
        routing set.  A retreat names the ``threats`` it fled, and the claim
        is lifted once they are gone (retreat_veto_life); without them it
        stays for the floor visit."""
        left_cells.leave(self, snapshot, cells, owner=owner, threats=threats, shared=True)


    def _warning_prompt_response_key(self, snapshot: Snapshot) -> str | None:
        """Answer a TR_WARNING entry prompt reported by this snapshot.

        Snapshots are emitted only from the command loop
        (player-processor.cpp:312), so by the time the prompt's message is
        visible the blocking input_check has already been dismissed — by the
        CLI's stall nudge Escape (input_check treats Escape as "no"), or by
        a key from the walk's own composed tail.  input_check accepts only
        y/n/Escape; every other queued key rings the bell and the prompt
        keeps waiting, so which of those outcomes happened depends entirely
        on what was queued — suffix ownership (see _step_toward) is the
        safety-critical invariant, not any claimed harmlessness of stray
        keys.  This handler makes the disposition DELIBERATE:

        * player back on the walk's origin — the entry was refused; latch
          the grid (a monster could have warned) or answer its trap
          (trap_warning), and let routing choose the action.  The executor
          answers every live warning inline.  At the ordinary command loop,
          'n' invokes repeat_check and replays the warning-causing command.
          Therefore the policy must never post 'n' for the stale message
          retained in the snapshot buffer.
        * player standing on the walk's target — the crossing happened.  If
          it was the sanctioned forced walk, the message is just its
          record.  Otherwise a composed tail answered the prompt the caller
          never anticipated: for a monster's warning latch the grid so the
          unsanctioned crossing happens at most once per floor, and let the
          decision continue.
        """
        self._warning_prompt_stops_decision = False
        trap_warning.forget_crossed(self, snapshot)
        if not any(
            home_page_message_body(message).startswith(
                WARNING_PROMPT_MESSAGE_PREFIXES
            )
            for message in snapshot.messages
        ):
            return None
        self._warning_prompt_stops_decision = True
        pending = self._warning_step_pending
        self._warning_step_pending = None
        if pending is not None:
            sequence, floor_key, origin, target, sanctioned = pending
            attributable = (
                sequence == self._decision_sequence - 1
                and floor_key == snapshot.floor_key
            )
            if attributable and snapshot.player.position == target:
                self._warning_prompt_stops_decision = False
                if not sanctioned:
                    # An unsanctioned crossing: the warning prompt was
                    # answered by a queued tail key, not by the exhausted-
                    # supplies forced walk.  Record the grid so it is
                    # avoided from now on; the crossing itself cannot be
                    # undone, so the decision proceeds normally.
                    trap_warning.note_warned(self, snapshot, target)
                return None
            if attributable and snapshot.player.position == origin:
                trap_warning.note_warned(self, snapshot, target)
                self._warning_prompt_stops_decision = False
                return None
        # With no attributable step there is no target cell to record, but
        # the already-dismissed prompt must not suppress every remaining rung.
        self._warning_prompt_stops_decision = False
        return None


    @claims(ClaimOwner.COMBAT)
    def _direction_key(self, origin: Position, target: Position) -> str:
        dy = max(-1, min(1, target.y - origin.y))
        dx = max(-1, min(1, target.x - origin.x))
        return DIRECTION_KEYS[(dy, dx)]



# Backwards-compatible alias for existing callers.
ConservativePolicy = HengbotPolicy
