from __future__ import annotations
from hengbot.class_roles import plays_as_warrior
from hengbot.home_full_relief import relief_of
from hengbot import ability_sources, deep_climb, equipment_target, game_messages, home_cap
from hengbot import angband_finale, anti_magic_watch, finale_prep, mana_storm, realm_attack_spells, realm_spells
from hengbot import approach_answer, depth_gap_gear, destination_band_floor, home_pass_charge, home_take_admission, item_need, launcher_upgrade, spare_gear
from hengbot import equipment_rules, equipment_visit_journal, haste_sustain
from hengbot import item_fate, town_pack_headroom
from hengbot import suppression_take
from hengbot import finale_hold, finale_owned_answer, loadout_memory
from hengbot.item_identity import display_signature
from hengbot.equipment_class_profile import EQUIPMENT_CLASS_PROFILES
from hengbot.item_reservation import reserved_item_command, reservation_verdict
from hengbot.item_reservation import item_available
from hengbot.town_pack_budget import home_take_fits

from hengbot.town_arbiter import ClaimOwner, claims
from hengbot.town_hold import open_execution_delegation as town_open_execution_delegation
from hengbot.policy_identification import IDENTIFY_ITEM_PROMPT, SOURCE_PROMPT
from hengbot.ammo_carry import is_plain_store_ammo
from hengbot import consumable_policy, equipment_swap_weight, lamp_fuel, mining_loadout, quest_ranged_force, slot_lending
from hengbot.magic_eater_devices import PLAYER_CLASS_MAGIC_EATER
from hengbot.me_loadout_offense import held_magic_eater_powers

from collections import Counter, deque
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field, replace
from heapq import heappop, heappush
from itertools import count
from math import ceil
import json
import time
import re
from enum import Enum
from typing import Callable, Iterable, Literal
from pathlib import Path
from hengbot.latch_onset_capture import (
    CAPTURE_DECISIONS_AFTER_ONSET,
    assignment_provenance,
    checkpoint as latch_capture_checkpoint,
    decision_record as latch_capture_decision_record,
    write_window as write_latch_capture_window,
)
from hengbot.town_maps import TownMap
from hengbot.baseitem_knowledge import item_base_cost
from hengbot.wilderness_map import WildernessMap
from hengbot.dungeon_knowledge import DungeonInfo
from hengbot.speed_valuation import loadout_speed
from hengbot.equipment_optimizer import (
    ABILITY_FLAG,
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
    current_loadout,
    divable_depth,
    equipment_identity,
    equipment_move_identity,
    loadout_abilities,
    operational_equipment_candidate,
    optimizer_item_projection,
    random_teleport_is_suppressed,
    slot_for,
)
from hengbot.equipment_rules import ordinary_launcher_yields_to_light_crossbow
from hengbot.equipment_transaction_session import (
    EquipmentTransactionObservation,
    EquipmentTransactionSession,
    observe_equipment_transactions,
    planned_item,
)
from hengbot.equipment_transaction_planner import (
    PHASE_EQUIP,
    PHASE_HOME_FINALIZE,
    PHASE_HOME_PREPARE,
    EquipmentTransaction,
    EquipmentTransactionPlan,
    _EQUIP_ORDER as EQUIP_ORDER,
    needs_new_home_row,
)
from hengbot.equipment_capacity import (
    plan_equipment_transactions, probe_board, release_unaffordable_session,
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
from hengbot.equipment_mutation import EquipmentMutationExecutor, EquipmentMutationResult
from hengbot.policy_types import (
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
)
from hengbot.policy_constants import (
    AMMO_CARRY_TARGET,
    ANGBAND_EXCHANGE_PACK_RETAINED,
    HOME_FULL_ROUTE_CLOSURE,
    HOME_ROUTE_REPEAT_CLOSURE,
    DEEP_FLOOR_DEPTH,
    DESTRUCTION_GATE_LABEL,
    FUNDRAISING_START_GOLD,
    SPEED_GATE_DEPTH,
    SPEED_GATE_LABEL,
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
    HEAL_POTION_SVALS,
    HUNT_HP_RATIO,
    HUNT_MAX_HOSTILES,
    HUNT_RANGE,
    QUAFF_KEY,
    RANGED_SLEEPER_MAX_DISTANCE,
    RANGED_TARGET_FAILURE_LIMIT,
    SUMMONER_EXPOSED_NEIGHBORS,
    SUMMONER_RANGED_KILL_SHOTS,
    SWARM_COUNT,
    SWARM_LOOKAHEAD,
    THREAT_PREDICTION_MEMO_LIMIT,
    THROW_KEY,
    TORCH_THROW_MAX_DEPTH,
    UNIQUE_COMBAT_HP_RESERVE_RATIO,
    BARREN_FLOOR_SKIP_THRESHOLD,
    BREEDER_CONTAINMENT_WINDOW,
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
    TORCH_REFILL_FUEL,
    BUY_KEY,
    CARDINAL_OFFSETS,
    CHARACTER_DUMP_MACRO,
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
    ENTER_DUNGEON_MACRO,
    EQUIPMENT_TRANSACTION_CONFIRMATION_LIMIT,
    EQUIPMENT_TRANSACTION_FINAL_STOP_REASONS,
    EAT_KEY,
    ExplorationPathOutcome,
    FOOD_MIN_SVAL,
    FOOD_TYPE_MANA,
    HEAVY_CURSE_TAG,
    LOW_VALUE_POTION_SVALS,
    FULL_IDENTIFY_DISMISS_SUFFIX,
    FUNDRAISING_GOLD_TARGET,
    FUNDRAISING_DETECTION_BASE_PRICE,
    FUNDRAISING_DIGGER_BASE_PRICE,
    FUNDRAISING_KIT_MARGIN,
    FUNDRAISING_KIT_RESERVE,
    IDENTIFY_FAIL_LIMIT,
    IDENTIFY_PRESSURE_FREE_SLOTS,
    LEAVE_STORE_KEY,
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
    NEIGHBOR_OFFSETS,
    PACK_CAPACITY,
    PROBE_LIMIT,
    RANGED_MAX_DISTANCE,
    READ_KEY,
    RECALL_MIN_DEPTH,
    REFILL_KEY,
    SEARCH_KEY,
    SEARCH_LIMIT,
    SELL_KEY,
    STAFF_IDENTIFY_MIN_SUCCESS,
    STORE_RESTOCK_WAIT_TURNS,
    STORE_STUCK_LIMIT,
    STUCK_ESCAPE_LIMIT,
    TERMINAL_NUDGE_LIMIT,
    TOWN_TRAVEL_STORE_SYMBOLS,
    TOWN_STOP_PASS_LIMIT,
    TOWN_TRAVEL_STALL_LIMIT,
    TOWN_TRAVEL_TURN_STALL_LIMIT,
    STAIR_OBSERVATION_WAIT_LIMIT,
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
    USE_STAFF_KEY,
    WAIT_KEY,
    SPEED_ENERGY_90,
    ZAP_ROD_KEY,
)
from hengbot.policy_constants import (
    AIM_WAND_KEY,
    EQUIPMENT_SLOT_KEY,
    EXECUTABLE_QUEST_STRATEGY_IDS,
    FIXED_QUEST_ALLOWLIST,
    FIXED_QUEST_ALWAYS_OFFERED,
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
    UNIQUE_COMBAT_MAX_ATTACKS,
    WIN_QUEST_IDS,
)
from hengbot.town_arbiter import TownArbiterMixin, TownTurnArbiter
from hengbot.quest_knowledge import (
    QUEST_FLAG_ONCE,
    QUEST_FLAG_SILENT,
    QUEST_TYPE_KILL_LEVEL,
    QUEST_TYPE_KILL_NUMBER,
    QUEST_TYPE_RANDOM,
    QuestInfo,
)
from hengbot.quest_strategies import StrategyProfile
from hengbot.quest_navigator import PICKUP_KEY, QuestFloorNavigator
from hengbot.monster_ranged_evaluator import (
    SpellSelectionContext,
    aggregate_ranged_damage_percentile,
    ability_selection_probabilities,
    cause_damage_percentile,
    evaluate_ability_effect,
    expected_ability_hp_damage,
    maximum_ability_hp_damage,
)
from hengbot.projection_path import projection_path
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
    optimization_blockers,
    prepare_warrior_optimization,
    save_character_calibration,
    save_confirmed_loadout,
    warrior_optimizer_input_key,
    warrior_optimizer_knowledge_key,
    weapon_expected_dps,
    # warrior_optimization owns the per-source supersede rule; policy consumes it.
    _effective_intrinsic_abilities,
)
from hengbot.launcher_damage import launcher_average_damage, snapshot_plain_ammo_turn_damage
from hengbot.warrior_loadout_search import disposable_dominated_item_ids
from hengbot.warrior_equipment_evaluator import AC_REFERENCE, melee_hit_chance
from hengbot.town_hold import standing_claim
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
    SV_POTION_SLEEP,
    SV_POTION_SPEED,
    SV_POTION_CURE_CRITICAL,
    SV_POTION_HEALING,
    SV_POTION_RESIST_COLD,
    SV_SCROLL_PHASE_DOOR,
    SV_SCROLL_TELEPORT,
    RESTORE_POTION_SVAL_BY_STAT,
    STAT_GAIN_POTION_SVALS,
    SV_ROD_IDENTIFY,
    SV_ROD_LITE,
    SV_SCROLL_IDENTIFY,
    SV_SCROLL_DETECT_INVISIBLE,
    SV_SCROLL_DETECT_TRAP,
    SV_SCROLL_DETECT_ITEM,
    SV_SCROLL_DETECT_DOOR,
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


# cmd-equipment.cpp do_cmd_takeoff: the answer to taking off a cursed item.
CURSED_TAKEOFF_REFUSALS = frozenset({
    "ふーむ、どうやら呪われているようだ。", "Hmmm, it seems to be cursed.",
})
# The feelings item-entity.cpp is_cursed_feeling() counts as a curse, which
# sense_curse() gives a worn item the game found cursed.
CURSED_PSEUDO_FEELINGS = frozenset({"cursed", "terrible", "worthless"})


# Set while a pure observer (cli._PolicyObserverScope: the decision-row facts)
# evaluates the policy.  Every write the observer makes is discarded on exit,
# a fresh optimizer search included, so a search there was redone by the next
# decision's facts again: n1-b life-368 (2026-11-11 01:48-02:12) paid one
# full search (13-35 s on the viewing server) in the facts of every town
# decision whose own choose_key did not consult the optimizer.  The observer
# reports the decision's memo instead (``_prepare_equipment_optimization``).
_OBSERVER_DEFERS_OPTIMIZER_SEARCH: ContextVar[bool] = ContextVar(
    "_OBSERVER_DEFERS_OPTIMIZER_SEARCH", default=False)


@contextmanager
def observer_defers_optimizer_search():
    """Within the block a memo miss republishes the memo instead of searching."""
    token = _OBSERVER_DEFERS_OPTIMIZER_SEARCH.set(True)
    try:
        yield
    finally:
        _OBSERVER_DEFERS_OPTIMIZER_SEARCH.reset(token)


# The launchers' comparison basis, in the memo key: a memo restored from a checkpoint made
# before the plain-store-round comparison (owner 2026-11-22) is searched again.
LAUNCHER_BASIS = "plain-store-round"


def obtainable_ammunition_signature(ammunition) -> tuple:
    """What the optimizer reads of the obtainable ammunition, for its memo.

    ``optimize_loadout`` reads only each stack's tval with a positive count
    (a usable launcher), never the dice, to-dam or name: launchers are compared
    with the plain store round (launcher_damage.plain_ammo_turn_damage, owner
    2026-11-22).  The names carry the game's ``(N/shot N/turn)`` figures,
    which follow the worn launcher, the stats and the level: in the key they
    re-ran the whole search when a fight in town moved them (n1-b life-368
    2026-11-11 02:08, decision 18196, 30 s).
    """
    return (LAUNCHER_BASIS, tuple(sorted({item.tval for item in ammunition if item.count > 0})))


# The stage helpers of ``_prepare_equipment_optimization`` return this when the decision goes on
# to the next stage (``None`` is a result of its own: no search in this context).
_SEARCH_PROCEEDS = object()


def _visit_context(finale_key, destination_floor, gate_floor, has_destruction, staff_gate) -> tuple:
    """The visit target's context (equipment_target ``VisitTarget.context``): (finale,
    destination floor, gate floor, rules version, *Destruction* means).  The one composer: the
    visit's census (``_visit_census``) and the unstarted session's question
    (``_unstarted_session_yields``) read the same tuple."""
    return (finale_key, destination_floor, gate_floor, equipment_rules.RULES_VERSION,
            equipment_target.destruction_means_key(has_destruction, staff_gate))


@dataclass(frozen=True)
class EquipmentSearchCandidates:
    """One decision's search candidates and the rules applied to them.

    ``_collect_equipment_candidates`` builds it from the owned catalogue (worn / pack / Home):
    the quarantine's release and readmission, what the transaction preserves and what the
    search leaves out.  The search memo's signature, the optimizer's inputs (also read by the
    shelf evaluation, ``_shelf_candidate_worn``) and the publication read it."""

    operational_catalog: tuple
    catalog: tuple
    search_catalog: tuple
    # ``max(1, depth_override)``; None for the town search (its destination floor instead).
    optimization_depth: int | None
    curse_pinned: frozenset
    me_powers: tuple
    # The stored target's blockers, read before this decision writes the target.
    cached_blockers: object
    has_destruction: bool
    staff_gate: object
    required_launcher_ammo: object
    required_launcher_available: bool
    destination_floor: int | None
    # The first floor of the unmet speed row (depth_gap_gear.gate_floor); None for a fixed depth.
    gate_floor: int | None
    preserve: frozenset
    search_excluded: frozenset
    identification_exempt: frozenset
    finale_key: tuple | None


# The visit closures a named event of the visit's target ends (``_pack_space_closure_redecided``).
REDECIDED_CLOSURES = frozenset({"pack-space-home-full", HOME_FULL_ROUTE_CLOSURE,
                                HOME_ROUTE_REPEAT_CLOSURE})


class EquipmentMixin:
    def _equipment_transaction_owns_town_relocation(
        self, snapshot: Snapshot
    ) -> bool:
        """Whether this decision began with equipment locomotion ownership."""
        return bool(
            snapshot.in_town
            and getattr(self, "_decision_context", None) is not None
            and self._decision_context.equipment_transaction_owned
        )

    def _equipment_transaction_home_work(self) -> bool:
        """A Home route is needed only for an executable, unposted Home action.

        Posted actions own observation, and outside equip/takeoff owns the
        character where it stands. Neither is another Home visit.
        """
        session = self._equipment_transaction_session
        return bool(session is not None and session.executable
                    and session.current_action is not None
                    and session.required_context == "home")

    def _equipment_ownership_release_due(self, snapshot: Snapshot) -> None:
        """Release transaction ownership freshly satisfied by worn observations."""
        had_owned_items = bool(self._equipment_transaction_owned_items)
        equipped = {
            (identity, item.slot)
            for item in snapshot.equipment
            for identity in (
                equipment_move_identity(item),
                equipment_identity(item),
            )
        }
        self._equipment_transaction_owned_items = [
            owned
            for owned in self._equipment_transaction_owned_items
            if owned not in equipped
        ]
        if had_owned_items and not self._equipment_transaction_owned_items:
            self._complete_observed_effect(
                "equipment-transaction-restored",
                owners=("equipment-txn",), sources=("transaction",),
            )

    def _retire_replaced_equipment_transaction_owned_items(
        self, snapshot: Snapshot, session: EquipmentTransactionSession,
    ) -> None:
        """A confirmed swap discharges the items it deliberately took off.

        A takeoff records the old item so an interrupted swap can restore it.
        Once the plan has equipped its replacement, restoring the old item
        would undo that successful swap and restart the optimizer indefinitely.
        """
        if not session.complete or self._equipment_transaction_restoring:
            return
        equipped = {
            item.slot: (equipment_move_identity(item), equipment_identity(item))
            for item in snapshot.equipment if item.is_equipment
        }
        retired = {
            (identity, action.target_slot)
            for action in session.plan.actions
            if action.kind == "takeoff"
            for identity in (action.move_identity or action.item_identity,
                             action.item_identity)
            if identity not in equipped.get(action.target_slot, ())
        }
        if retired:
            self._equipment_transaction_owned_items = [
                owned for owned in self._equipment_transaction_owned_items
                if owned not in retired
            ]

    def _retire_slots_filled_by_abandoned_session(
        self, snapshot: Snapshot | None,
        session: EquipmentTransactionSession | None,
    ) -> None:
        """An abandoned session's confirmed wear keeps its slot; nothing restores over it.

        The restoration puts taken-off gear back into a slot the failure left
        empty.  A slot the session already filled with its planned item holds
        the visit's target loadout, and restoring the old item there undoes the
        swap (owner 2026-11-22 Q6: after a temporary swap the visit's target
        weapon is worn).  n1-c life-219 2026-11-22 01:34: the transaction took
        the mining シャベル pair off, wore ★ノートゥング and the shield, and
        failed at its second shovel deposit (the first had stored the stack of
        two); the restoration withdrew a shovel and wore it over ノートゥング,
        main_hand A, B, A (town:blocked:equipment-slot-flipflop:main_hand).
        """
        if (snapshot is None or session is None
                or self._equipment_transaction_restoring
                or not self._equipment_transaction_owned_items):
            return
        worn = {
            item.slot: {equipment_move_identity(item), equipment_identity(item)}
            for item in snapshot.equipment if item.is_equipment
        }
        filled = {
            action.target_slot
            for action in session.plan.actions[:session.index]
            if action.kind in {"equip", "reposition"}
            and action.target_slot is not None
            and (action.move_identity or action.item_identity)
            in worn.get(action.target_slot, ())
        }
        if filled:
            self._equipment_transaction_owned_items = [
                owned for owned in self._equipment_transaction_owned_items
                if owned[1] not in filled
            ]

    # Stores whose shelves carry plain launcher ammunition, in errand order:
    # the Weapon Smith first, the General Store when the Weapon Smith cannot
    # supply it (the 012442 live pages show plain bolts in both).
    LAUNCHER_AMMO_SUPPLIERS = (STORE_WEAPON, STORE_GENERAL)

    def _current_town_supplier_page(
        self, snapshot: Snapshot, store_type: int
    ) -> StoreState | None:
        """The supplier page observed in this town visit, or None.

        Same freshness as the other observed-shelf consumers: the open page,
        or a remembered page whose observation is in this town and younger
        than the restock turnover. Observations are cleared on a town change
        and on every fresh town visit (policy_observation).
        """
        if snapshot.store is not None and snapshot.store.store_type == store_type:
            return snapshot.store
        observation = self._town_supplier_stock_observations.get(store_type)
        page = self._town_supplier_stock.get(store_type)
        if (
            page is None
            or observation is None
            or observation[0] != self._effective_town_id(snapshot)
            or observation[1] > snapshot.turn
            or snapshot.turn - observation[1] >= STORE_RESTOCK_WAIT_TURNS
        ):
            return None
        return page

    def _launcher_ammo_offers(
        self,
        snapshot: Snapshot,
        store_type: int,
        ammo_tval: int | None = None,
        *,
        remembered: bool = False,
    ) -> tuple[StoreItem, ...]:
        """Affordable plain ammunition on a supplier page.

        The page is the current-town one (``_current_town_supplier_page``), or
        this town's last sight of the shop while its stock cannot have changed
        (``launcher_upgrade.shelf_page``); with ``remembered`` the last
        remembered page of that store also
        counts, like ``_quest_carry_remembered_affordable``.  Plain is what
        the ``tail:ammo`` rung buys (``is_plain_store_ammo``); affordable
        means a positive purchasable quantity (count > 0 and one unit's price
        within the carried gold).
        """
        page = (self._current_town_supplier_page(snapshot, store_type)
                or launcher_upgrade.shelf_page(self, snapshot, store_type))
        if page is None and remembered:
            page = self._town_supplier_stock.get(store_type)
        if page is None:
            return ()
        return tuple(
            item
            for item in page.items
            if item.is_ammo
            and (ammo_tval is None or item.tval == ammo_tval)
            and item.count > 0
            and item.price <= snapshot.player.gold
            and is_plain_store_ammo(item)
        )

    def _weapon_smith_lacks_launcher_ammo(
        self, snapshot: Snapshot, ammo_tval: int
    ) -> bool:
        """The current-town Weapon Smith page shows no affordable plain ammo."""
        return (
            self._current_town_supplier_page(snapshot, STORE_WEAPON) is not None
            and not self._launcher_ammo_offers(snapshot, STORE_WEAPON, ammo_tval)
        )

    def _launcher_ammo_errand_store(
        self, snapshot: Snapshot, ammo_tval: int
    ) -> int | None:
        """The supplier the ammo errand walks to.

        The Weapon Smith (unless already attempted this visit), exactly as
        before.  Only when its page observed in this town visit shows no
        affordable plain ammunition of the type, the General Store was not
        attempted this visit, and its page (current or remembered) shows an
        affordable plain stack of the type, does the errand go to the General
        Store instead.
        """
        if (
            self._weapon_smith_lacks_launcher_ammo(snapshot, ammo_tval)
            and STORE_GENERAL not in self._town_store_attempted
            and self._launcher_ammo_offers(
                snapshot, STORE_GENERAL, ammo_tval, remembered=True
            )
        ):
            return STORE_GENERAL
        return None if STORE_WEAPON in self._town_store_attempted else STORE_WEAPON

    def _obtainable_launcher_ammunition(
        self, snapshot: Snapshot
    ) -> tuple[InventoryItem | StoreItem, ...]:
        """Ammunition the optimizer counts as obtainable for a launcher.

        Carried and Home stacks, plus - only for the ammunition type of an
        owned launcher (worn, carried or in Home) that has no owned stack of
        its type - affordable plain ammunition on the launcher-ammo suppliers'
        pages observed in this town visit (the same offers the ammo errand
        routes to).  Store evidence thus only turns an otherwise unusable
        launcher usable; launchers with owned ammunition are ranked by it as
        before.  Swapping INTO a Light Crossbow needs such evidence; an
        equipped one is kept regardless
        (equipment_optimizer.yields_to_light_crossbow).

        The Home part is the equipment catalogue's, the same content knowledge
        its Home launchers come from: the page-address knowledge a Home
        command discards would leave the launchers without their rounds.
        n1-c life-184 2026-11-09: after each Home deposit the Home arrows
        dropped out of this list while the Home Light Crossbow stayed in the
        catalogue, so the optimizer took the crossbow out over the equipped
        bow, and the next ``~9`` scan swapped the bow back, without end.
        """
        home = self._equipment_catalog
        owned = tuple(
            item
            for item in (*snapshot.inventory, *home.home_ammunition)
            if item.is_ammo and item.count > 0
        )
        owned_tvals = {item.tval for item in owned}
        unsupplied_tvals = {
            launcher.ammo_tval
            for launcher in (
                *snapshot.equipment,
                *snapshot.inventory,
                *(kept.item for kept in home.items if kept.origin == "home"),
            )
            if launcher.ammo_tval is not None
            and launcher.ammo_tval not in owned_tvals
        }
        stocked = tuple(
            item
            for store_type in self.LAUNCHER_AMMO_SUPPLIERS
            for item in self._launcher_ammo_offers(snapshot, store_type)
            if item.tval in unsupplied_tvals
        )
        return owned + stocked

    @staticmethod
    def _launcher_average_damage(item: InventoryItem | StoreItem | None) -> float:
        return launcher_average_damage(item)

    def _equipment_optimization_depth(self, snapshot: Snapshot) -> int:
        """Return the depth classified from the optimized owned loadout."""
        return self._equipment_optimization_last_depth or 19

    def _withdrawable_digging_tool_count(self, snapshot: Snapshot) -> int:
        count = self._digging_tool_count(snapshot) + sum(
            owned.item.count
            for owned in self._equipment_catalog.items
            if owned.origin == "home" and owned.item.is_digging_tool
            and not self._equip_blocked_by_identification(owned.item)
            and self._item_signature(owned.item) not in self._deferred_home_items
        )
        if (
            self._store_buy_inflight is not None
            and self._store_buy_inflight[1][1] == TVAL_DIGGING
        ):
            count += 1
        return count

    @claims(ClaimOwner.HOME_VISIT)
    def _queue_standing_home_digger(self, snapshot: Snapshot) -> str | None:
        """Bind Home stock for a mining departure's two-digger carry target."""
        # Owner 2026-11-04 「採掘に行かない時はシャベルも仕舞う」: a mining set,
        # or the next quest's wall_breach carry.
        mining = self._fundraising_mode in spare_gear.MINING_MODES
        if not mining and spare_gear.quest_digger_at_home(self, snapshot) is None:
            return None
        if self._defer_town_errand("home-visit", "queue-digging-tool-withdraw"):
            return None
        store = snapshot.store
        if (
            store is None
            or store.store_type != STORE_HOME
            or (mining and self._digging_tool_count(snapshot) >= 2)
        ):
            return None
        def best(stock):
            return max(
                (
                    item
                    for item in stock
                    if item.is_digging_tool
                    and (mining or self._is_quest_wall_breach_item(item))
                    and not self._equip_blocked_by_identification(item)
                    and self._item_signature(item) not in self._deferred_home_items
                ),
                key=lambda item: item.sval,
                default=None,
            )

        digger = best(store.items)
        # A pass that found no digger in the whole Home tried the kit's digger
        # take (home_pass_charge): only such a pass, or one binding the take,
        # spends the claim's attempts.  The open page is only the first of the
        # Home's: n1-c life-174 (2026-11-09 02:20) held nine diggers past it,
        # and each pass that saw none spent the claim until it retired with
        # the town stopped on survival:recall_departure_ready.  A take the
        # pack budget refuses now is not tried either: the pass's other owner
        # (a deposit) may make the room.
        if digger is None and (
                best(self._home_knowledge_items) is None if self._home_knowledge_current
                else self._open_home_page_is_complete(snapshot)):
            home_pass_charge.note_filed(self, home_pass_charge.DIGGER)
        # The outside composer takes it only through the town pack budget
        # (store_item_key) and the take's own admission (home_take_admission:
        # a stack deposited this visit is not taken out again, home_round_trip);
        # a take either refuses re-enters Home forever.  n1-c life-227
        # 2026-11-30 07:2x: the shovel shelved at the visit's start (no mining
        # then) was queued again when the mining set opened, the take refused it
        # as a round trip, and the queue was filed on every Home pass.
        if (digger is None
                or not home_take_fits(snapshot, digger, digger.count, policy=self)
                or not home_take_admission.admit(self, snapshot, digger, digger.count)):
            return None
        home_pass_charge.note_filed(self, home_pass_charge.DIGGER)
        self._home_digger_seen_pages.clear()
        self._home_pending_item = self._item_signature(digger)
        self._requeue_home_withdrawal(self._home_pending_item)
        self._home_digger_withdraw_pending = True
        self._home_withdrawal_queued = True
        self.last_reason = "home:queue-digging-tool-withdraw"
        return LEAVE_STORE_KEY

    @staticmethod
    def _equipment_exclusion_telemetry(
        catalog: tuple,
        reasons_by_id: dict[str, list[str]],
    ) -> dict[str, object]:
        """Bounded, human-readable diagnostics for a search exclusion set."""
        display_cap = 25
        by_id = {item.id: item for item in catalog}
        details = [
            {
                "id": item_id,
                "name": getattr(by_id[item_id].item, "name", ""),
                "identity": equipment_identity(by_id[item_id].item),
                "reasons": reasons_by_id[item_id],
            }
            for item_id in sorted(reasons_by_id)
            if item_id in by_id
        ]
        return {
            "total": len(details),
            "display_cap": display_cap,
            "truncated": len(details) > display_cap,
            "items": details[:display_cap],
        }

    @staticmethod
    def _equipment_slot_candidate_counts(
        catalog: tuple, excluded_ids: frozenset[str]
    ) -> dict[str, int]:
        """Count candidates that enter enumeration, before its pruning steps."""
        counts: Counter[str] = Counter({
            slot: 0
            for slot in (
                *FIXED_SLOTS,
                SLOT_MAIN_HAND,
                SLOT_SUB_HAND,
                SLOT_MAIN_RING,
                SLOT_SUB_RING,
            )
        })
        for owned in catalog:
            if not owned.exploration_legal or owned.id in excluded_ids:
                continue
            item = owned.item
            slot = slot_for(item)
            if slot is not None:
                counts[slot] += 1
            elif item.tval in {21, 22, 23}:
                counts[SLOT_MAIN_HAND] += 1
                counts[SLOT_SUB_HAND] += 1
            elif item.tval == 34:
                counts[SLOT_SUB_HAND] += 1
            elif item.tval == 45:
                counts[SLOT_MAIN_RING] += 1
                counts[SLOT_SUB_RING] += 1
        return dict(sorted(counts.items()))

    def _offer_optimizer_result(self, preparation, *, source: str) -> None:
        """Declare the optimizer's result before its caller selects a key."""
        work_id = f"equipment:optimizer:{source}"
        session = self._equipment_transaction_session
        action = None if session is None else getattr(session, "current_action", None)
        if action is not None:
            self._offer_execution(
                None, producer="equipment-opt", work_id=work_id,
                next_step="equipment.next-action",
                arguments=(action.kind, action.item_identity),
                expected_effect=f"equipment-effect:{action.kind}",
                continuation="equipment.optimize",
            )
            return
        if preparation is None:
            self._offer_execution_no_step(
                producer="equipment-opt", work_id=work_id,
                cause=f"{source}:no-preparation",
            )
            return
        blockers = getattr(preparation, "blockers", ())
        # A preparation owns a tuple of blockers.  A mocked optimizer result
        # has no such field; Mock synthesizes an attribute that is not iterable.
        if not isinstance(blockers, tuple):
            blockers = ()
        if blockers:
            self._offer_execution_no_step(
                producer="equipment-opt", work_id=work_id,
                cause=f"{source}:blocked:{','.join(blockers)}",
            )
            return
        self._offer_execution_done(
            producer="equipment-opt", work_id=work_id,
            evidence=f"{source}:loadout-selected",
        )

    def _ready_equipment_transaction_target(
        self, current: Loadout, target: Loadout, catalog: tuple
    ) -> Loadout:
        """Stage ready slots without changing the optimizer's selected loadout.

        Identification and Home deferral belong to individual physical items.
        Keep their worn replacements in place until those items are actionable;
        coupled hand moves and moves using a retained source wait together
        to avoid assigning one physical item to two slots. Departure still compares against the full selected set.

        The stage never takes off a depth ability (equipment_optimizer ``loadout_abilities``) that
        both the worn kit and the selected set hold: a slot whose worn piece gives one the stage
        would lack waits too, so the piece stays on until the waiting piece that replaces it is
        worn.  n1-a life-550 2026-12-16 16:22 (decisions 19174-19199): the band-90 set wore the
        Home's unidentified バジリスクの金の冠 {r毒} on the head, which waited for its *Identify*;
        the body went ahead, 全耐性の強化鎖かたびら {r毒乱} was stowed and the worn kit lost
        resist_pois for the 70F landing.
        """
        if not catalog:
            return target
        selected_ids = target.item_ids
        actual = {owned.id: owned for owned in catalog}
        waiting_slots = {
            slot for slot, selected in target.slots
            for owned in (actual.get(selected.id, selected),)
            if (
                (owned.origin == "home"
                 and self._item_signature(owned.item) in self._deferred_home_items)
                or (self._equip_blocked_by_identification(owned.item)
                    and not owned.unidentified_wear_allowed)
                or self._needs_random_teleport_suppression(owned, selected_ids)
            )
            and owned.id != getattr(current.item_at(slot), "id", None)
        }
        if not waiting_slots:
            return target
        kept = loadout_abilities(current) & loadout_abilities(target)
        while True:
            self._close_waiting_slots(current, target, waiting_slots)
            staged = self._staged_loadout(current, target, waiting_slots)
            lost = {ABILITY_FLAG[name] for name in kept - loadout_abilities(staged)}
            holders = {
                slot for slot, worn in current.slots
                if slot not in waiting_slots and worn.flags & lost
            }
            if not holders:
                return staged
            waiting_slots.update(holders)

    @staticmethod
    def _close_waiting_slots(current: Loadout, target: Loadout, waiting_slots: set) -> None:
        """Add to ``waiting_slots`` the slots whose target piece is a worn piece a waiting slot
        keeps, and both hands when either hand waits."""
        while waiting_slots:
            retained_ids = {
                worn.id for slot in waiting_slots
                for worn in (current.item_at(slot),) if worn is not None
            }
            dependent_slots = {
                slot for slot, owned in target.slots
                if owned.id in retained_ids
            }
            if waiting_slots & {SLOT_MAIN_HAND, SLOT_SUB_HAND}:
                dependent_slots.update({SLOT_MAIN_HAND, SLOT_SUB_HAND})
            if dependent_slots <= waiting_slots:
                return
            waiting_slots.update(dependent_slots)

    @staticmethod
    def _staged_loadout(current: Loadout, target: Loadout, waiting_slots: set) -> Loadout:
        """``target`` with each waiting slot holding what ``current`` wears there."""
        slots = dict(target.slots)
        for slot in waiting_slots:
            worn = current.item_at(slot)
            if worn is None:
                slots.pop(slot, None)
            else:
                slots[slot] = worn
        return Loadout(
            tuple(sorted(slots.items())),
            current.hand_mode
            if waiting_slots & {SLOT_MAIN_HAND, SLOT_SUB_HAND}
            else target.hand_mode,
        )

    def _angband_finale_order(self) -> bool:
        """The worn loadout's search is in the finale's rank: from the preparation phase's loadout
        step on (finale_prep ``dedicated_order``; owner 2026-11-20 「上限を外す時に初めて着け替える」);
        its input key and its search read this one."""
        return finale_prep.dedicated_order(self)

    def _operational_equipment_catalog(self, snapshot: Snapshot) -> tuple:
        """The owned pieces the town search may wear (before quarantine and Home deferral)."""
        oil_carried = self._first_item(
            snapshot, lambda item: item.is_oil and item.fuel > 0
        ) is not None
        # An unidentified lantern the board showed out is as empty as a known
        # one at 0 turns: without carried oil it is no light to choose (n1-b
        # life-330, the optimizer took the torch off for it 26 times).
        operational = tuple(
            item
            for item in self._equipment_catalog.items
            if operational_equipment_candidate(item, oil_carried=oil_carried)
            and not (
                not oil_carried
                and item.origin in {"pack", "equipped"}
                and lamp_fuel.unidentified_lantern_seen_out(self, item.item)
            )
        )
        # A carried torch or lantern spent with no refill (lamp_fuel ``spent_without_refill``,
        # the light ranker's fuel question) is no light to choose while a carried light that is
        # not spent can take the slot: the search would wear it for its abilities and the ranker
        # take it off for its fuel (n1-b life-441 2026-12-08, the ego 不朽の眼の松明 at 89 turns
        # over the 真鍮のランタン at 5112).  With no such light it stays: the slot is not emptied.
        spent = {
            item.id for item in operational
            if item.origin in {"pack", "equipped"}
            and isinstance(item.item, InventoryItem) and item.item.is_light
            and lamp_fuel.spent_without_refill(
                item.item, snapshot.inventory, worn=item.origin == "equipped")
        }
        if spent and any(
            item.origin in {"pack", "equipped"} and item.id not in spent
            and isinstance(item.item, InventoryItem) and item.item.is_light
            and self._is_usable_light(item.item)
            for item in operational
        ):
            operational = tuple(item for item in operational if item.id not in spent)
        return operational

    def _usable_unidentified_candidate(self, owned: OwnedEquipment) -> bool:
        """An unidentified piece this town cannot identify now (allowed unidentified)."""
        return self._item_signature(owned.item) in self._town_unidentifiable_carried_sigs

    def _visit_candidate_census(self, catalog) -> tuple[tuple, tuple]:
        """(equipment_target ``candidate_counts``, ``candidate_pieces``) of ``catalog``."""
        return (equipment_target.candidate_counts(catalog, self._usable_unidentified_candidate),
                equipment_target.candidate_pieces(catalog, self._usable_unidentified_candidate))

    def _unstarted_session_yields(self, snapshot: Snapshot) -> bool:
        """Whether the visit's not yet started transaction yields to a gained candidate.

        The session applies the visit's target; a piece the owned set gained since the target
        was decided (equipment_target ``candidate-gained``: bought, picked up, withdrawn; the
        owner's Q1 event), or one it knows better (``candidate-identified``), decides the target
        again before the session moves anything.  n1-c
        life-220 2026-11-22 07:45 (the body round trip): the session planned at the visit's
        start waited behind Quest 25's reward and two *Identify*s; it then wore the target's
        胴丸 over the オログのローブ, and only its completion let the search see the reward's
        耐混乱の指輪 and the identified スピードの硬革ブーツ, whose target put the robe back on.
        A session that has moved something runs to its end as before.

        It yields to every named event of the visit's target (equipment_target
        ``redecide_events``, the question the search asks), the context's too: the finale phase,
        the destination's band, the rules and the *Destruction* means gained.  n1-a life-546
        2026-12-06 04:56 (Amberite Rogue Lv50, the Home): the session the visit planned with an
        empty *破壊*の杖 (band 49: wear the ★ロング・ボウ in the empty bow slot) waited behind the
        Tower of Sorcery's recharge; the staff charged, the session withdrew and wore the bow, and only
        its completion let the search see the means (band 91), whose target took the bow off and
        put it back on the Home's shelf -- the board of the session's first withdrawal again,
        which the town arbiter retired as a recurrence (livelock:exhausted)."""
        session = self._equipment_transaction_session
        if session is None or session.started:
            return False
        return self._held_visit_target_redecides(snapshot)

    def _pack_space_closure_redecided(self, snapshot: Snapshot, closure: dict) -> bool:
        """The visit's pack-space closure ends when its target is decided again: True, and the
        closure is cleared, when a named event arrived since (``_held_visit_target_redecides``).

        The closure departs the worn kit of the target it closed; a later event (the *Destruction*
        means gained, a new candidate) is a new target the closure never saw.  The same for the
        closures of a refused Home route (``REDECIDED_CLOSURES``): they close the swap they
        refused, and the new target is planned once (its own refusal closes it again; the held
        target is then the new one, so no event repeats).  n1-a life-546
        2026-12-11: the staff bought after the visit's first plan made band 91 (the Home's
        テレパシーのアミュレット) the target the Angband gate waited for."""
        if (closure.get("reason") not in REDECIDED_CLOSURES
                or not self._held_visit_target_redecides(snapshot)):
            return False
        self._equipment_transaction_visit_closure = None
        pending = self._equipment_optional_failure_pending
        if pending is not None and str(pending.get("reason", "")).startswith("pack-space-home-full"):
            self._equipment_optional_failure_pending = None
        return True

    def _held_visit_target_redecides(self, snapshot: Snapshot) -> bool:
        """Whether a named event (equipment_target ``redecide_events``) arrived since the visit's
        held target was decided: the question ``_unstarted_session_yields`` and the visit's
        pack-space closure (``_equipment_optimization_unavailable``) ask."""
        held = equipment_target.visit_target(self, self._town_visit_epoch)
        if held is None:
            return False
        catalog = self._operational_equipment_catalog(snapshot)
        candidates, pieces = self._visit_candidate_census(catalog)
        calibration = self._validated_character_calibration(snapshot)
        # Without a calibration no search runs (``_calibration_required_preparation``): the
        # context's events wait for it, the owned set's are read as before.
        context = held.context if calibration is None else _visit_context(
            self._equipment_finale_key(snapshot),
            destination_band_floor.floor(self, snapshot),
            depth_gap_gear.gate_floor(self, snapshot),
            *self._optimizer_destruction_means(snapshot, catalog, calibration))
        return bool(equipment_target.redecide_events(held, candidates, context, pieces))

    def _prepare_equipment_optimization(
        self, snapshot: Snapshot, *, depth_override: int | None = None
    ) -> WarriorOptimizationPreparation | None:
        """The loadout target of this decision (``_prepare_equipment_optimization_stages``),
        planned with the pack's reserve open when the worn kit lacks a depth ability of the
        departure (equipment_capacity ``survival_room``: the recovery of a missing ability is the
        visit's first equipment work)."""
        from hengbot.equipment_capacity import survival_room
        with survival_room(self._equipment_survival_room(snapshot)):
            return self._prepare_equipment_optimization_stages(
                snapshot, depth_override=depth_override)

    def _equipment_survival_room(self, snapshot: Snapshot) -> bool:
        """The worn kit misses a depth ability of the departure's landing (the departure
        minimum's ``depth_abilities``: deep_climb ``departure_gaps``) that a carried or Home piece
        the loadout search may wear gives (ability_sources ``owned_unworn_sources``), in town.  A
        gap no owned piece closes (the speed ceiling's row, a *Destruction* means) opens
        nothing."""
        if not snapshot.in_town and snapshot.store is None:
            return False
        try:
            depth = self._equipment_departure_destination_depth(snapshot)
        except (AttributeError, TypeError, ValueError):
            return False
        if not depth or depth < 1:
            return False
        worn = deep_climb.departure_gaps(self, snapshot, depth) | self._diverted_angband_worn_gaps(
            snapshot)
        if not worn:
            return False
        return any(ability_sources.owned_unworn_sources(self, ability) for ability in worn)

    def _diverted_angband_worn_gaps(self, snapshot: Snapshot) -> frozenset:
        """The depth abilities the worn kit lacks at the Angband landing while the departure goes
        elsewhere: the Angband gate refused that landing (alternate_lease ``angband_qualifies``),
        so the destination's own gaps (``departure_gaps``) never name them.  n1-a life-546
        2026-12-11: after the staff purchase only telepathy (a Home テレパシーのアミュレット) kept
        the Angband gate shut, the destination stayed the Mountain, and no swap recovering it
        opened the pack's reserve."""
        from hengbot.model import DUNGEON_ANGBAND
        if (not getattr(snapshot, "angband_recall_unlocked", False)
                or self._target_dungeon_id == DUNGEON_ANGBAND):
            return frozenset()
        try:
            landing = int(self._dungeon_entry_depth(snapshot, DUNGEON_ANGBAND, via_recall=True) or 0)
        except (AttributeError, TypeError, ValueError):
            return frozenset()
        if landing <= 0:
            return frozenset()
        return frozenset(self._missing_required_abilities(snapshot, landing))

    def _prepare_equipment_optimization_stages(
        self, snapshot: Snapshot, *, depth_override: int | None = None
    ) -> WarriorOptimizationPreparation | None:
        """The loadout target of this decision, in stages (maintainability review 11-23 (a)-10).

        1. no search here: ``_equipment_optimization_unavailable`` (no class profile or out of
           town, a running session, a closed visit), ``_calibration_required_preparation`` and
           ``_retired_worn_loadout_preparation``;
        2. the candidates and the rules applied to them: ``_collect_equipment_candidates``;
        3. the search memo's key: ``_equipment_search_signature`` (equipment_rules.RULES_VERSION)
           and the optimizer's inputs ``_equipment_optimizer_inputs`` (also the shelf's);
        4. a memo hit, the visit's timeout, an observer: ``_equipment_search_memo_return``;
        5. the visit's fixed target (equipment review E3) or a fresh search:
           ``_equipment_visit_redecision``, ``_run_equipment_search``;
        6. the publication: ``_publish_equipment_search`` (the target's writers, the visit's
           target, the journal of why the search ran)."""
        # A probe board's extra stack never drops the swap (n1-a life-550's 17:44 town 2026-12-25: 19 of
        # 23 slots, the Home page then left with the swap planned and never begun).
        if not probe_board(self, snapshot):
            release_unaffordable_session(self, snapshot)
        unavailable = self._equipment_optimization_unavailable(snapshot)
        if unavailable is not _SEARCH_PROCEEDS:
            return unavailable
        # Missing observations skip optimization. The existing periodic dump
        # path refreshes equipped constants without owning movement or gear.
        calibration = self._validated_character_calibration(snapshot)
        if calibration is None:
            return self._calibration_required_preparation(snapshot)
        live_current = current_loadout(self._equipment_catalog.items)
        retired = self._retired_worn_loadout_preparation(live_current)
        if retired is not None:
            return retired
        candidates = self._collect_equipment_candidates(
            snapshot, depth_override, calibration, live_current)
        signature = self._equipment_search_signature(snapshot, candidates)
        # The search's inputs, read by the fresh search below and by the read-only shelf
        # evaluation (``_shelf_candidate_worn``, equipment review E4b) of this decision.
        optimizer_inputs = self._equipment_optimizer_inputs(snapshot, candidates, calibration)
        self._equipment_shelf_search = (
            self._decision_sequence, snapshot, signature, candidates.search_catalog,
            {**optimizer_inputs, "loadout_report_path": None},
            self._angband_finale_order(), angband_finale.lifted(self))
        memo = self._equipment_search_memo_return(
            snapshot, candidates, signature, calibration, depth_override)
        if memo is not _SEARCH_PROCEEDS:
            if depth_override is None:   # the town search's own inputs (no depth's probe)
                self._fix_memo_visit_target(candidates, signature, memo)
            return memo
        self._record_equipment_optimizer_input_key(snapshot, candidates, calibration)
        visit_census, redecide, held_preparation = self._equipment_visit_redecision(
            snapshot, candidates, calibration)
        self._record_equipment_search_telemetry(snapshot, candidates, held_preparation)
        if held_preparation is not None:
            preparation = held_preparation
        else:
            preparation = self._run_equipment_search(snapshot, candidates, optimizer_inputs)
        return self._publish_equipment_search(
            snapshot, candidates, signature, calibration, depth_override, preparation,
            held_preparation, visit_census, redecide)

    def _equipment_optimization_unavailable(self, snapshot: Snapshot):
        """The target without a search (``_SEARCH_PROCEEDS`` when the search goes on).

        No class profile or out of town (None), a session still running (its target), a visit
        whose Home work closed (the closure's failure)."""
        if snapshot.player.class_id not in EQUIPMENT_CLASS_PROFILES or not snapshot.in_town:
            self._equipment_optimization_telemetry[
                "search_telemetry_freshness"
            ] = "stale-republished"
            self._offer_execution_no_step(
                producer="equipment-opt", work_id="equipment:optimizer",
                cause="optimizer-context-unavailable",
            )
            return None
        if (
            self._equipment_transaction_session is not None
            and not self._equipment_transaction_session.complete
            and not self._unstarted_session_yields(snapshot)
        ):
            self._equipment_optimization_telemetry["result_source"] = (
                "in-flight-session-return"
            )
            self._equipment_optimization_telemetry[
                "search_telemetry_freshness"
            ] = "current-inputs"
            self._offer_optimizer_result(
                equipment_target.loadout_target(self),
                source="in-flight-session",
            )
            return equipment_target.loadout_target(self)
        closure = getattr(self, "_equipment_transaction_visit_closure", None)
        if (
            snapshot.in_town
            and closure is not None
            and closure.get("epoch") == self._town_visit_epoch
            and not self._equipment_transaction_restoring
            and not self._pack_space_closure_redecided(snapshot, closure)
        ):
            if closure.get("reason") == "pack-space-home-full":
                preparation = equipment_target.loadout_target(self)
                if preparation is not None:
                    self._offer_execution_no_step(
                        producer="equipment-opt", work_id="equipment:visit-closed",
                        cause="pack-space-home-full",
                    )
                    return preparation
            # The remaining Home work already failed a live feasibility check
            # this visit. Keep the record, but do not regenerate the same plan.
            self._equipment_optimization_telemetry["result_source"] = (
                "town-visit-transaction-closed"
            )
            self._equipment_optimization_telemetry[
                "search_telemetry_freshness"
            ] = "current-inputs"
            self._offer_execution_no_step(
                producer="equipment-opt", work_id="equipment:visit-closed",
                cause=str(closure.get("reason", "home-work-unexecutable")),
            )
            return self._closed_visit_failure_preparation()
        return _SEARCH_PROCEEDS

    def _calibration_required_preparation(
        self, snapshot: Snapshot
    ) -> WarriorOptimizationPreparation:
        """The unsearched target of a character without a valid calibration (or a take-off)."""
        # Owner Q7 2026-11-22 「先に外してから探索する」: a worn banned piece comes off before the
        # search that cannot run now (the departure no longer waits on the worn kit for it).
        takeoff = self._banned_gear_takeoff_preparation(snapshot)
        if takeoff is not None:
            return takeoff
        self._equipment_optimization_telemetry = {
            "result_source": "calibration-required-return",
            "search_telemetry_freshness": "current-inputs",
        }
        self._equipment_optimization_search_surviving_ids = frozenset()
        preparation = WarriorOptimizationPreparation(
            current_loadout(self._equipment_catalog.items),
            None,
            None,
            ("calibration-required",),
        )
        equipment_target.set_unsearched_loadout_target(self, preparation)
        self._offer_execution(
            None, producer="equipment-opt",
            work_id="equipment:optimizer:calibration",
            next_step="calibration.acquire",
            expected_effect="character-calibration-valid",
            continuation="equipment.optimize",
        )
        return preparation

    def _retired_worn_loadout_preparation(
        self, live_current: Loadout
    ) -> WarriorOptimizationPreparation | None:
        """The prior target on the worn set a retired session left (None: search as usual)."""
        retired_worn_item_ids = getattr(
            self, "_equipment_retired_worn_item_ids", frozenset()
        )
        if (
            retired_worn_item_ids
            and live_current.item_ids == retired_worn_item_ids
        ):
            prior = equipment_target.loadout_target(self)
            result = getattr(prior, "result", None)
            best = getattr(result, "best", None)
            if best is not None and isinstance(
                getattr(best, "loadout", None), Loadout
            ):
                # The worn set's own figures when the prior search evaluated it (its chosen
                # band's sets, its top candidates); else the searched best's, as before.
                worn = next((entry for entry in (*getattr(result, "chosen_band_entries", ()),
                                                 *getattr(result, "top_candidates", ()))
                             if getattr(getattr(entry, "loadout", None), "item_ids", None)
                             == live_current.item_ids), None)
                result = replace(result, best=replace(
                    best, loadout=live_current,
                    metrics=best.metrics if worn is None else worn.metrics))
                preparation = WarriorOptimizationPreparation(
                    live_current,
                    result,
                    EquipmentTransactionPlan((), (), 0),
                    (),
                )
                equipment_target.set_unsearched_loadout_target(self, preparation)
                self._set_equipment_transaction_session(None)
                self._offer_optimizer_result(
                    preparation, source="retired-worn-loadout",
                )
                return preparation
        return None

    def _collect_equipment_candidates(
        self, snapshot: Snapshot, depth_override: int | None, calibration,
        live_current: Loadout,
    ) -> EquipmentSearchCandidates:
        """The owned candidates (worn / pack / Home) and the rules applied to them.

        The quarantine's release and readmission (``_quarantine_filtered_catalog``), the 50F+
        means, the quest's launcher, what the transaction preserves
        (``_equipment_preserved_ids``) and what the search leaves out
        (``_equipment_search_excluded_ids``)."""
        operational_catalog, catalog, curse_pinned, me_powers = (
            self._quarantine_filtered_catalog(snapshot, depth_override, live_current))
        cached_blockers = equipment_target.loadout_target_blockers(self)
        has_destruction, staff_gate = self._optimizer_destruction_means(
            snapshot, catalog, calibration)
        quest_strategy = (
            self._carry_procurement_strategy(snapshot)
            or self._quest_strategy_for_errand_or_floor(snapshot)
        )
        # Owner 2026-11-18: the launcher the device charges leave the quest (quest_ranged_force).
        quest_force = quest_ranged_force.settled_force(
            self, snapshot, getattr(quest_strategy, "required_force", {}))
        required_launcher_ammo = (
            self._quest_launcher_ammo(snapshot, quest_force)
            if isinstance(quest_force, dict)
            else None
        )
        required_launcher_available = (
            not self._quest_uses_selected_launcher(quest_force)
            and
            required_launcher_ammo is not None
            and any(
                item.item.tval == TVAL_BOW
                and item.item.ammo_tval == required_launcher_ammo
                for item in catalog
            )
        )
        optimization_depth = max(1, depth_override) if depth_override is not None else None
        # The town search knows the destination: its band is the free descent's floor
        # (destination_band_floor; equipment review E4, owner Q4).
        destination_floor = (destination_band_floor.floor(self, snapshot)
                             if optimization_depth is None else None)
        # The unmet speed row's band is taken like the destination's (depth_gap_gear,
        # supervisor 2026-11-28: n1-b life-419 held at 80F with a second Ring of Speed at Home).
        gate_floor = (depth_gap_gear.gate_floor(self, snapshot)
                      if optimization_depth is None else None)
        preserve = self._equipment_preserved_ids(snapshot, catalog)
        search_excluded = self._equipment_search_excluded_ids(
            snapshot, catalog, optimization_depth, required_launcher_ammo,
            required_launcher_available)
        search_catalog = tuple(
            replace(item, random_teleport_suppressed=True)
            if (
                item.evaluable
                and not item.item.fully_known
                and item_requires_full_identification(item.item)
            )
            else item
            for item in catalog
        )
        identification_exempt = frozenset(
            item.id
            for item in search_catalog
            if item.identification_incomplete
            or self._item_signature(item.item)
            in self._town_unidentifiable_carried_sigs
        )
        finale_key = self._equipment_finale_key(snapshot)
        return EquipmentSearchCandidates(
            operational_catalog=operational_catalog,
            catalog=catalog,
            search_catalog=search_catalog,
            optimization_depth=optimization_depth,
            curse_pinned=curse_pinned,
            me_powers=me_powers,
            cached_blockers=cached_blockers,
            has_destruction=has_destruction,
            staff_gate=staff_gate,
            required_launcher_ammo=required_launcher_ammo,
            required_launcher_available=required_launcher_available,
            destination_floor=destination_floor,
            gate_floor=gate_floor,
            preserve=preserve,
            search_excluded=search_excluded,
            identification_exempt=identification_exempt,
            finale_key=finale_key,
        )

    def _equipment_finale_key(self, snapshot: Snapshot):
        """The preparation phase (finale_prep): the finale's order of the worn loadout's search,
        the read-only search of its check step and the swap's fixed target; the search memo's
        signature and the visit's target (equipment_target, ``finale-phase``) read it."""
        return (
            (finale_prep.dedicated_order(self), angband_finale.lifted(self),
             angband_finale.feasibility_due(self, snapshot),
             tuple(sorted(finale_prep.phase(self).target or ())))
            if angband_finale.preparing(snapshot) else None)

    def _quarantine_filtered_catalog(
        self, snapshot: Snapshot, depth_override: int | None, live_current: Loadout,
    ) -> tuple[tuple, tuple, frozenset, tuple]:
        """(the operational catalogue, the search's catalogue, the curse-pinned ids, the
        Magic-Eater's powers): the visit's quarantine applied, its last sources released."""
        optimization_depth = depth_override
        operational_catalog = self._operational_equipment_catalog(snapshot)
        eligible_catalog = tuple(
            item
            for item in operational_catalog
            if not (
                item.origin == "home"
                and self._item_signature(item.item) in self._deferred_home_items
            )
        )
        # A failed transaction remains quarantined for this town visit unless it
        # has become every owned source of a mandatory equipment flag.  Keeping
        # that last source suppressed would make departure (which clears the
        # visit quarantine) impossible, so release the failed sources of the
        # missing flag and let the normal transaction machinery make progress.
        # A release is a SECOND CHANCE: an id quarantined again after being
        # released is burned and never released again this visit, so the
        # candidate set shrinks monotonically instead of cycling.
        required_flags = ability_sources.ability_flags(
            required_depth_gates(optimization_depth)
            if optimization_depth is not None else ()
        )
        released_failed_ids: set[str] = set()
        for required_flag in required_flags:
            if any(
                required_flag in item.flags
                and not self._equipment_memory_contains(
                    self._equipment_transaction_failed_items, item
                )
                for item in eligible_catalog
            ):
                continue
            released_failed_ids.update(
                item.id
                for item in eligible_catalog
                if required_flag in item.flags
                and self._equipment_memory_contains(
                    self._equipment_transaction_failed_items, item
                )
                and not self._equipment_memory_contains(
                    self._equipment_quarantine_burned_ids, item
                )
            )
        # A bodyless warrior must be able to retry the last usable armour
        # source.  A failed physical action may quarantine a source, but it
        # cannot turn an otherwise legal body slot into an empty target.
        if live_current.item_at(SLOT_BODY) is None and not any(
            slot_for(item.item) == SLOT_BODY
            and item.exploration_legal
            and not self._equipment_memory_contains(
                self._equipment_transaction_failed_items, item
            )
            for item in eligible_catalog
        ):
            body_sources = sorted(
                (
                    item for item in eligible_catalog
                    if slot_for(item.item) == SLOT_BODY
                    and item.exploration_legal
                    and self._equipment_memory_contains(
                        self._equipment_transaction_failed_items, item
                    )
                    and not self._equipment_memory_contains(
                        self._equipment_quarantine_burned_ids, item
                    )
                ),
                key=lambda item: item.id,
            )
            if body_sources:
                released_failed_ids.add(body_sources[0].id)
        if released_failed_ids:
            for item in eligible_catalog:
                if item.id in released_failed_ids:
                    keys = self._equipment_memory_keys(item)
                    self._equipment_transaction_failed_items.difference_update(keys)
                    self._equipment_quarantine_second_chance_ids.update(keys)
        # A worn item seen cursed stays in the view however its takeoff failed:
        # left out, the search would plan the same refused takeoff again.
        curse_pinned = self._equipment_curse_pinned_ids()
        # Class 16's held absorbed attack and survival powers
        # (me_loadout_offense, owner 2026-11-08); empty for every other class.
        me_powers = (
            held_magic_eater_powers(getattr(self, "_me_device_lists", None))
            if snapshot.player.class_id == PLAYER_CLASS_MAGIC_EATER
            else ()
        )
        catalog = tuple(
            item
            for item in eligible_catalog
            if item.id in curse_pinned
            or not self._equipment_memory_contains(
                self._equipment_transaction_failed_items, item
            )
        )
        # INVARIANT: no quarantine (a stall-failed item id, a deferred Home
        # signature, or both at once) may remove the LAST owned source of a
        # flag this optimization depth requires while an untried source
        # remains.  The 2026-08-02 20:06 stop proved the release valve above
        # cannot see an item the deferred filter already removed from
        # eligible_catalog: quarantining the only resist_chaos source produced
        # no-valid-loadout at depth 31 with no bot-reachable exit.  Readmit
        # ONE such source per missing flag to the optimizer's VIEW without
        # mutating either quarantine set — never the whole hidden equivalence
        # class, so a stall of the readmitted item burns it (see
        # _abandon_blocked_equipment_transaction) and the next pass advances
        # to a different source instead of repeating the same failed
        # withdrawal.  When every source has been burned the state is an
        # honest no-valid-loadout and the pre-existing depth fallback and
        # town-ledger exits own it.
        catalog_ids = {item.id for item in catalog}
        readmitted_ids: set[str] = set()
        for required_flag in required_flags:
            if any(required_flag in item.flags for item in catalog):
                continue
            candidates = sorted(
                item.id
                for item in operational_catalog
                if required_flag in item.flags
                and item.id not in catalog_ids
                and not self._equipment_memory_contains(
                    self._equipment_quarantine_burned_ids, item
                )
            )
            if candidates:
                readmitted_ids.add(candidates[0])
        if readmitted_ids:
            catalog += tuple(
                item
                for item in operational_catalog
                if item.id in readmitted_ids
            )
            for item in operational_catalog:
                if item.id in readmitted_ids:
                    self._equipment_quarantine_second_chance_ids.update(
                        self._equipment_memory_keys(item)
                    )
        self._equipment_quarantine_readmitted_ids = tuple(sorted(readmitted_ids))
        if optimization_depth is None:
            # Quarantine and deferred-routing state govern whether a selected
            # target can be applied; they must never choose a different target.
            catalog = operational_catalog
            self._equipment_quarantine_readmitted_ids = ()
        return operational_catalog, catalog, curse_pinned, me_powers

    def _equipment_preserved_ids(self, snapshot: Snapshot, catalog: tuple) -> frozenset:
        """The ids the transaction keeps where they are (worn by a restoration, pack holds)."""
        # Keep pack weapons that the ordinary town policy has already classified
        # as sale loot out of the optimizer's Home staging deposits.  Otherwise
        # the optimizer stores them, Home processing immediately withdraws them
        # for the Weapon Smith, and the next optimization stores them again.
        # This produced a live deposit/withdraw carousel without changing gold.
        restoration_owned = set(self._equipment_transaction_owned_items)
        preserve = frozenset(
            item.id
            for item in catalog
            if (
                item.origin == "equipped"
                and item.equipped_slot is not None
                and any(
                    (identity, item.equipped_slot) in restoration_owned
                    for identity in (
                        equipment_move_identity(item.item),
                        equipment_identity(item.item),
                    )
                )
            )
            or (
                item.origin == "pack"
                and (
                self._identification_flow_owns(item.item)
                or launcher_upgrade.is_waiting(self, snapshot, item.item)
                # Abandonment quarantines the failed physical action for this
                # town visit.  Deposits are not target-loadout members, so the
                # selector's failed-target check cannot suppress a stale
                # deposit by itself.  Preserve that pack item explicitly or a
                # fresh plan recreates the same deposit immediately after the
                # old session releases ownership.
                or self._equipment_memory_contains(
                    self._equipment_transaction_failed_items, item
                )
                or self._retention_reservation(snapshot, item.item) > 0
                or self._digging_tool_stays_carried(snapshot, item.item)
                or (
                    self._equipped_weapon_high_grade(snapshot)
                    and self._weapon_is_inferior(item.item)
                )
                # The full-Home relief's taken ware is the relief's to sell or destroy:
                # depositing it again was a take/deposit round trip (n1-a life-532).
                or self._home_full_relief_holds_carried(snapshot, item.item)
                )
            )
        )
        return preserve

    def _equipment_search_excluded_ids(
        self, snapshot: Snapshot, catalog: tuple, optimization_depth: int | None,
        required_launcher_ammo, required_launcher_available: bool,
    ) -> frozenset:
        """The ids the search leaves out (quest reservations at a fixed depth, the finale's swap)."""
        # Quest replenishment is a pack-supply count target, not equipment
        # search input. Lit throwing torches happen to have an equipment tval;
        # exclude their reserved physical stacks from loadout candidacy while
        # retaining them in the catalog for transaction preservation.
        search_excluded = frozenset(
            item.id
            for item in catalog
            if item.identification_incomplete
            or (
                item.origin == "pack"
                and item.item.is_torch
                and self._retention_reservation(snapshot, item.item) > 0
            )
            or (
                required_launcher_available
                and item.item.tval == TVAL_BOW
                and item.item.ammo_tval != required_launcher_ammo
            )
        )
        if optimization_depth is None:
            # Supply/quest reservations are expedition plans, not owned-loadout
            # quality. They may preserve an item during planning but cannot
            # remove it from target selection.
            search_excluded = frozenset()
        # The preparation phase's swap: every owned piece but its fixed target's is out of the
        # search, so the transaction composes the keys toward that set only (finale_prep).
        search_excluded |= finale_prep.excluded_ids(self, catalog)
        # A piece the barrier message revealed as anti-magic (anti_magic_watch, 2026-11-29).
        search_excluded |= anti_magic_watch.excluded_ids(self, snapshot, catalog)
        # A Home piece waiting for its inscription whose take failed this visit
        # (suppression_take): the search chooses a set without it instead of waiting for it.
        search_excluded |= suppression_take.search_excluded_ids(self, catalog, snapshot)
        return search_excluded

    def _equipment_search_signature(
        self, snapshot: Snapshot, candidates: EquipmentSearchCandidates
    ) -> tuple:
        """The search memo's key (equipment_target ``loadout_search_signature``).

        The selector memo is the owned equipment multiset plus knowledge completeness. Origin
        and worn slot are transport state, so they are stripped from the normal projection;
        gold, pack occupancy, recall progress and town intent never enter this key."""
        curse_pinned, me_powers = candidates.curse_pinned, candidates.me_powers
        staff_gate, finale_key = candidates.staff_gate, candidates.finale_key
        destination_floor = candidates.destination_floor
        signature = (
            tuple(sorted(
                (
                    (projection[0], *projection[3:])
                    for item in candidates.search_catalog
                    for projection in (optimizer_item_projection(item),)
                ),
                key=lambda projection: projection[0],
            )),
            tuple(sorted(candidates.identification_exempt)),
            self._equipment_catalog.home_scan_complete,
            # Worn state is an optimizer input even though moving an item
            # between equipment and pack does not change the owned multiset.
            # Keep it explicit instead of depending on origin-bearing catalogue
            # ids as an accidental cache invalidator.
            tuple(sorted(
                (item.slot, equipment_identity(item))
                for item in snapshot.equipment
                if item.is_equipment and item.tval not in AMMUNITION_TVALS
            )),
            obtainable_ammunition_signature(
                self._obtainable_launcher_ammunition(snapshot)),
        ) + ((("curse-pinned", tuple(sorted(curse_pinned))),) if curse_pinned else ()) + (
            (("magic-eater-powers", me_powers),) if me_powers else ()) + (
            # The owned *Destruction* staff's gate (device_skill.StaffGate): the
            # 50F+ band of a loadout depends on it.
            (("staff-gate", staff_gate.key()),) if staff_gate is not None else ()) + (
            # The search catalogue treats an item awaiting *Identify* as
            # suppressed, so its inscription never reached the key and a hit
            # kept the pending-random-teleport-suppression blocker after the
            # '.' was inscribed (n1-b life-356 2026-11-09 04:41,
            # town:blocked:unmet:equipment_departure_ready).
            ("random-teleport-suppressed", tuple(sorted(
                item.id for item in candidates.catalog
                if item.random_teleport_suppressed))),) + (
            # The preparation phase (finale_prep): the finale's order of the worn loadout's
            # search, the read-only search of its check step and the swap's fixed target are
            # inputs too: a hit kept the ordinary result across the switch.
            (("angband-finale", *finale_key),)
            if finale_key is not None else ()) + (
            # The descent's floor, the destination's band (destination_band_floor).
            (("destination-floor", destination_floor),)
            if destination_floor is not None else ()) + (
            # The unmet speed row's floor (depth_gap_gear.gate_floor).
            (("gate-floor", candidates.gate_floor),)
            if candidates.gate_floor is not None else ())
        # The owner's equipment rules (equipment_rules.RULES_VERSION): a search memo restored from
        # before a rule change is stale.
        signature += (("equipment-rules", equipment_rules.RULES_VERSION),)
        # The culprits the barrier message revealed (anti_magic_watch): the search leaves them out.
        if (culprits := anti_magic_watch.search_key(self)):
            signature += (("anti-magic-culprits", culprits),)
        # The Home pieces whose inscription take failed (suppression_take): the search leaves
        # them out.
        if (failed := suppression_take.search_excluded_ids(self, candidates.catalog, snapshot)):
            signature += (("suppression-take-failed", tuple(sorted(failed))),)
        # The sustained Speed doses (haste_sustain ``sustained``): the 70-90F band's sets.
        signature += (("haste-sustained", haste_sustain.sustained(self, snapshot)),)
        # The character's own abilities (the board's permanent sources, the search's
        # ``intrinsic_abilities``): a race or class ability gained at a level (a Zombie's resist
        # cold at CL5, race-info-table.cpp) changes every band's gates and the see-invisible
        # utility (2026-11-26), so a memo of the search without it is stale.
        signature += (("intrinsic-abilities", tuple(sorted(_effective_intrinsic_abilities(
            snapshot.player, frozenset())))),)
        # The mining fundraise's lending of the hands holds the swap (``_equipment_swap_held``):
        # its end must re-plan the held target into a swap, so it is an input of the memo (the
        # visit's target itself is not decided again: equipment_target, no named event).
        if mining_loadout.hands_lent(self, snapshot):
            signature += (("hands-lent", True),)
        return signature

    def _equipment_optimizer_inputs(
        self, snapshot: Snapshot, candidates: EquipmentSearchCandidates, calibration
    ) -> dict:
        """The keyword inputs of ``prepare_warrior_optimization`` (the search and the shelf's)."""
        return dict(
            depth=candidates.optimization_depth,
            home_scan_complete=self._equipment_catalog.home_scan_complete,
            # The 50F+ gate (_optimizer_destruction_means): the absorbed power,
            # or an owned staff in a loadout whose device skill makes it reliable.
            # A hard-coded False here rejected EVERY 50F+ loadout and blocked
            # departure even when the character already carried the means.
            has_destruction=candidates.has_destruction,
            staff_gate=candidates.staff_gate,
            preserve_pack_item_ids=candidates.preserve,
            search_excluded_item_ids=candidates.search_excluded,
            identification_exempt_item_ids=candidates.identification_exempt,
            loadout_report_path=self._loadout_report_path,
            evaluator_cache=self._warrior_evaluator_cache,
            calibration=calibration,
            obtainable_ammunition=self._obtainable_launcher_ammunition(snapshot),
            curse_pinned_item_ids=candidates.curse_pinned,
            magic_eater_powers=candidates.me_powers,
            destination_floor=candidates.destination_floor,
            gate_floor=candidates.gate_floor,
            # The 70-90F speed row read as the gate reads it (haste_sustain ``row_met_by``).
            haste_sustained=haste_sustain.sustained(self, snapshot),
            # A SPELL character's finale search only (the owned set of its readiness).
            storm_cost=realm_spells.cost(self, mana_storm.SPELL_ID),
        )

    def _record_equipment_optimizer_input_key(
        self, snapshot: Snapshot, candidates: EquipmentSearchCandidates, calibration
    ) -> None:
        """``_equipment_optimizer_input_key`` of this decision's search inputs."""
        if self._equipment_optimizer_knowledge_key is None:
            self._equipment_optimizer_knowledge_key = warrior_optimizer_knowledge_key(
                self._monrace_knowledge
            )
        self._equipment_optimizer_input_key = warrior_optimizer_input_key(
            snapshot,
            candidates.search_catalog,
            self._monrace_knowledge,
            depth=candidates.optimization_depth,
            home_scan_complete=self._equipment_catalog.home_scan_complete,
            has_destruction=candidates.has_destruction,
            preserve_pack_item_ids=candidates.preserve,
            search_excluded_item_ids=candidates.search_excluded,
            identification_exempt_item_ids=candidates.identification_exempt,
            calibration=calibration,
            knowledge_key=self._equipment_optimizer_knowledge_key,
            curse_pinned_item_ids=candidates.curse_pinned,
            magic_eater_powers=candidates.me_powers,
            staff_gate=candidates.staff_gate,
            finale=self._angband_finale_order(),
            cap_lifted=angband_finale.lifted(self),
            destination_floor=candidates.destination_floor,
            gate_floor=candidates.gate_floor,
            haste_sustained=haste_sustain.sustained(self, snapshot),
        )

    def _equipment_search_memo_return(
        self, snapshot: Snapshot, candidates: EquipmentSearchCandidates, signature: tuple,
        calibration, depth_override: int | None,
    ):
        """The stored target without a search (``_SEARCH_PROCEEDS`` when the search goes on).

        A memo hit (re-planned when the pack's size moved), the visit's search timeout, a pure
        observer's deferred search."""
        has_destruction, staff_gate = candidates.has_destruction, candidates.staff_gate
        catalog, curse_pinned = candidates.catalog, candidates.curse_pinned
        if (
            signature == equipment_target.loadout_search_signature(self)
            and self._equipment_optimization_pack_items == len(snapshot.inventory)
        ):
            cached_best = getattr(
                equipment_target.loadout_target_result(self),
                "best",
                None,
            )
            if (
                isinstance(getattr(cached_best, "loadout", None), Loadout)
                and isinstance(
                    getattr(getattr(cached_best, "metrics", None), "speed_bonus", None),
                    int,
                )
            ):
                cached_result = equipment_target.loadout_target(self).result
                self._equipment_optimization_last_depth = (
                    getattr(cached_result, "chosen_depth", None)
                    if getattr(cached_result, "chosen_depth", None) is not None
                    else self._effective_divable_depth(
                        snapshot,
                        cached_best.loadout,
                        calibration,
                        has_destruction=has_destruction,
                        player_speed=loadout_speed(cached_best.metrics),
                        staff_gate=staff_gate,
                        haste_sustained=haste_sustain.sustained(self, snapshot),
                    )
                )
            self._equipment_optimization_telemetry["result_source"] = (
                "signature-cache-hit"
            )
            self._equipment_optimization_telemetry[
                "search_telemetry_freshness"
            ] = "current-inputs"
            self._offer_optimizer_result(
                equipment_target.loadout_target(self),
                source="signature-cache-hit",
            )
            return equipment_target.loadout_target(self)
        cached_blockers = candidates.cached_blockers
        if (
            depth_override is None
            and self._equipment_optimization_timed_out_this_visit
            and equipment_target.loadout_target(self) is not None
            and isinstance(cached_blockers, (tuple, list, set, frozenset))
            and "optimization-timeout" in cached_blockers
        ):
            # The fast semantic signature changed, so the previous input key is
            # not evidence about this state. Avoid repeating the bounded search
            # but fail closed rather than re-publishing a stale key.
            self._equipment_optimizer_input_key = None
            self._equipment_optimization_telemetry["result_source"] = (
                "town-visit-timeout-return"
            )
            self._equipment_optimization_telemetry[
                "search_telemetry_freshness"
            ] = "stale-republished"
            self._offer_optimizer_result(
                equipment_target.loadout_target(self),
                source="town-visit-timeout",
            )
            return equipment_target.loadout_target(self)
        if signature == equipment_target.loadout_search_signature(self):
            self._equipment_optimization_telemetry["result_source"] = (
                "signature-cache-hit"
            )
            self._equipment_optimization_telemetry[
                "search_telemetry_freshness"
            ] = "current-inputs"
            preparation = equipment_target.loadout_target(self)
            if (
                preparation is not None
                and (self._equipment_optimization_pack_items != len(snapshot.inventory)
                     or (self._equipment_survival_room(snapshot) and preparation.blockers
                         and all(blocker.startswith("pack-space-required:")
                                 for blocker in preparation.blockers)))
                and preparation.result is not None
                and preparation.result.best is not None
                and preparation.transaction is not None
            ):
                transaction = plan_equipment_transactions(
                    catalog,
                    preparation.current,
                    self._ready_equipment_transaction_target(
                        preparation.current, preparation.result.best.loadout, catalog
                    ),
                    current_pack_items=len(snapshot.inventory),
                    home_scan_complete=self._equipment_catalog.home_scan_complete,
                    preserve_pack_item_ids=candidates.preserve,
                    home_deposit_available=not self._equipment_home_full(snapshot),
                    retain_item_identities=self._transaction_retain_identities(
                        snapshot,
                        preparation.current,
                        preparation.result.best.loadout,
                    ),
                    curse_pinned_item_ids=curse_pinned,
                )
                preparation = replace(
                    preparation,
                    transaction=transaction,
                    blockers=transaction.blockers + tuple(
                        blocker for blocker in preparation.blockers
                        if blocker == "pending-random-teleport-suppression"
                    ),
                )
                equipment_target.replace_loadout_target(self, preparation)
                self._set_equipment_transaction_session(
                    None if self._equipment_swap_held(snapshot)
                    else self._equipment_transaction_session_for_preparation(preparation)
                )
            self._equipment_optimization_pack_items = len(snapshot.inventory)
            self._record_equipment_optimizer_input_key(snapshot, candidates, calibration)
            self._offer_optimizer_result(
                equipment_target.loadout_target(self),
                source="signature-cache-replanned",
            )
            return equipment_target.loadout_target(self)
        if _OBSERVER_DEFERS_OPTIMIZER_SEARCH.get():
            # A pure observer: its search would be discarded on exit and redone
            # by the next observer (see _OBSERVER_DEFERS_OPTIMIZER_SEARCH).
            self._equipment_optimization_telemetry["result_source"] = (
                "observer-search-deferred"
            )
            self._equipment_optimization_telemetry[
                "search_telemetry_freshness"
            ] = "stale-republished"
            self._offer_optimizer_result(
                equipment_target.loadout_target(self),
                source="observer-search-deferred",
            )
            return equipment_target.loadout_target(self)
        return _SEARCH_PROCEEDS

    def _fix_memo_visit_target(self, candidates: EquipmentSearchCandidates, signature: tuple,
                               memo) -> None:
        """A visit whose inputs are the stored search's (a memo hit on its signature) has that
        search as its target when none is fixed yet: the search answered these very inputs.

        Without it a visit that only hit the memo (the stored search an earlier visit's) never
        decided its target, and the shelf evaluation (``_shelf_candidate_worn``) answered False
        for the whole visit: n1-c life-228's 13:06 visit (2026-12-03, the third short visit in a
        row) held the 12:59 visit's target, and the Q33 reward path (quest_reward_item) asks there
        (supervisor 2026-12-03)."""
        if (signature != equipment_target.loadout_search_signature(self)   # a timeout or an observer
                or equipment_target.visit_target(self, self._town_visit_epoch) is not None):
            return
        self._fix_searched_visit_target(
            getattr(memo, "result", None), getattr(memo, "blockers", ()), self._visit_census(candidates))

    def _visit_census(self, candidates: EquipmentSearchCandidates) -> tuple:
        """(candidates, pieces, context) of this visit for ``fix_visit_target`` (equipment review E3)."""
        visit_candidates, visit_pieces = self._visit_candidate_census(candidates.search_catalog)
        visit_context = _visit_context(candidates.finale_key, candidates.destination_floor,
                                       candidates.gate_floor, candidates.has_destruction,
                                       candidates.staff_gate)
        return visit_candidates, visit_pieces, visit_context

    def _fix_searched_visit_target(self, result, blockers, visit_census: tuple) -> None:
        """A search that chose a loadout (no timeout) is the visit's target until a named event
        (equipment_target): the one place the town search fixes it, a fresh search's or a memo
        hit's (``_fix_memo_visit_target``)."""
        if not isinstance(getattr(getattr(result, "best", None), "loadout", None), Loadout):
            return
        if "optimization-timeout" in (blockers or ()):
            return
        visit_candidates, visit_pieces, visit_context = visit_census
        equipment_target.fix_visit_target(
            self, self._town_visit_epoch, visit_candidates, visit_context, result, visit_pieces)

    def _equipment_visit_redecision(
        self, snapshot: Snapshot, candidates: EquipmentSearchCandidates, calibration
    ) -> tuple[tuple, tuple, WarriorOptimizationPreparation | None]:
        """(the visit's census, the re-decide events, the held preparation or None).

        Equipment review E3 (owner Q1 2026-11-22 「基本的にはそれで良い。99F100Fもそれでバグらず
        行けるか確認」): the visit decides its target once; a changed signature searches again
        only on a named event (equipment_target.REDECIDE_EVENTS), else the visit's target is
        read again on this board's ids and its transaction planned as a search's is.  The
        census is (candidates, pieces, context) for ``fix_visit_target``."""
        search_catalog = candidates.search_catalog
        visit_candidates, visit_pieces, visit_context = self._visit_census(candidates)
        held_target = equipment_target.visit_target(self, self._town_visit_epoch)
        redecide = (
            (equipment_target.VISIT_START,) if held_target is None
            else equipment_target.redecide_events(
                held_target, visit_candidates, visit_context, visit_pieces))
        held_preparation = None
        if not redecide:
            refused = optimization_blockers(
                snapshot, search_catalog, self._monrace_knowledge,
                home_scan_complete=self._equipment_catalog.home_scan_complete,
                calibration=calibration)
            if refused:
                # The board a search would refuse (a Home census to read again, say): refused
                # the same way, the visit's target kept for the next board.
                held_preparation = WarriorOptimizationPreparation(
                    current_loadout(search_catalog), None, None, refused)
            else:
                # A Home piece whose inscription take failed (suppression_take) is no longer one
                # the visit's target may wear: the target loses it and the visit searches again.
                failed = suppression_take.search_excluded_ids(self, candidates.catalog, snapshot)
                held_result, redecide = equipment_target.mapped_visit_target(
                    held_target,
                    tuple(owned for owned in search_catalog if owned.id not in failed),
                    candidates.curse_pinned)
                if held_result is not None:
                    held_preparation = WarriorOptimizationPreparation(
                        current_loadout(search_catalog), held_result,
                        EquipmentTransactionPlan((), (), 0), ())
        return (visit_candidates, visit_pieces, visit_context), redecide, held_preparation

    def _record_equipment_search_telemetry(
        self, snapshot: Snapshot, candidates: EquipmentSearchCandidates,
        held_preparation: WarriorOptimizationPreparation | None,
    ) -> None:
        """The search's telemetry (why each item was preserved or left out) and survivors."""
        catalog, search_catalog = candidates.catalog, candidates.search_catalog
        preserve, search_excluded = candidates.preserve, candidates.search_excluded
        preserve_reasons: dict[str, list[str]] = {}
        search_excluded_reasons: dict[str, list[str]] = {}
        for owned in catalog:
            if owned.id in preserve:
                reasons: list[str] = []
                if self._identification_flow_owns(owned.item):
                    reasons.append("identification-flow")
                if self._retention_reservation(snapshot, owned.item) > 0:
                    reasons.append("retention-reservation")
                if (
                    self._digging_tool_stays_carried(snapshot, owned.item)
                ):
                    reasons.append("digging-tool-for-mining")
                if (
                    self._equipped_weapon_high_grade(snapshot)
                    and self._weapon_is_inferior(owned.item)
                ):
                    reasons.append("inferior-weapon")
                if self._home_full_relief_holds_carried(snapshot, owned.item):
                    reasons.append("home-full-relief-take")
                preserve_reasons[owned.id] = reasons
            if owned.id in search_excluded:
                reasons = []
                if owned.identification_incomplete:
                    reasons.append("identification-incomplete")
                if (
                    owned.origin == "pack"
                    and owned.item.is_torch
                    and self._retention_reservation(snapshot, owned.item) > 0
                ):
                    reasons.append("torch-retention-reservation")
                if (
                    candidates.required_launcher_available
                    and owned.item.tval == TVAL_BOW
                    and owned.item.ammo_tval != candidates.required_launcher_ammo
                ):
                    reasons.append("launcher-ammo-mismatch")
                search_excluded_reasons[owned.id] = reasons
        self._equipment_optimization_telemetry = {
            "result_source": "fresh-search" if held_preparation is None else "visit-target-held",
            "search_telemetry_freshness": "current-inputs",
            "search_catalog_items": len(search_catalog),
            "search_catalog_origins": {
                origin: sum(item.origin == origin for item in search_catalog)
                for origin in ("equipped", "pack", "home")
            },
            "preserve_pack_items": self._equipment_exclusion_telemetry(
                catalog, preserve_reasons
            ),
            "search_excluded_items": self._equipment_exclusion_telemetry(
                catalog, search_excluded_reasons
            ),
            "search_slot_candidate_counts": self._equipment_slot_candidate_counts(
                search_catalog, search_excluded
            ),
        }
        self._equipment_optimization_search_surviving_ids = frozenset(
            item.id
            for item in search_catalog
            if item.exploration_legal and item.id not in search_excluded
        )

    def _run_equipment_search(
        self, snapshot: Snapshot, candidates: EquipmentSearchCandidates, optimizer_inputs: dict
    ) -> WarriorOptimizationPreparation:
        """A fresh search (and the finale's read-only feasibility search, its phase's target)."""
        search_started = time.perf_counter()
        search_catalog = candidates.search_catalog
        # Score safe partial-ID candidates as they will exist after `{.}` is
        # applied. If one wins, the pending blocker below prevents transaction
        # creation until the town suppression step has changed the real item
        # (``optimizer_inputs``: built above, before the search memo's check).
        # Owner 2026-11-20 「上限を外す時に初めて着け替える」: the finale's loadout order only on
        # the visit that switches to 99F/100F (angband_finale ``switching``).
        # The remembered searches (loadout_memory: the background search's answers of the
        # dungeon, owner 2026-11-24 and 2026-12-17) answer or seed each search here.
        memory_inputs = self._loadout_memory_inputs()
        preparation = prepare_warrior_optimization(
            snapshot, search_catalog, self._monrace_knowledge, **optimizer_inputs,
            finale=self._angband_finale_order(),
            cap_lifted=angband_finale.lifted(self), **memory_inputs(),
        )
        # Before that visit, whether the owned gear CAN meet the finale's conditions: the same
        # search in the finale's order, its result only read (no report, no transaction).
        self._angband_finale_feasibility = (
            prepare_warrior_optimization(
                snapshot, search_catalog, self._monrace_knowledge,
                **{**optimizer_inputs, "loadout_report_path": None},
                finale=True, cap_lifted=True, **memory_inputs())
            if angband_finale.feasibility_due(self, snapshot) else None
        )
        # The report's owned set (angband_finale ``owned_best``): the check step's search, the
        # worn loadout's own search once it is in the finale's rank, else a question of its own
        # once a visit while the character prepares.
        if self._angband_finale_feasibility is not None:
            angband_finale.keep_owned_best(self, snapshot, self._angband_finale_feasibility)
        elif self._angband_finale_order():
            angband_finale.keep_owned_best(self, snapshot, preparation)
        elif angband_finale.owned_report_due(self, snapshot, search_catalog):
            # A played finale's set is read from the background search's answers, never searched
            # here (finale_owned_answer); a melee candidate's, which it does not compute, and a
            # policy without the memory's file search as before.
            memory = memory_inputs()
            remembered = bool(memory) and angband_finale.preparing(snapshot)
            owned_answer = prepare_warrior_optimization(
                snapshot, search_catalog, self._monrace_knowledge,
                **{**optimizer_inputs, "loadout_report_path": None},
                finale=True, cap_lifted=True, memory_only=remembered, **memory)
            if remembered:
                finale_owned_answer.keep_visit_answer(
                    self, snapshot, owned_answer, memory["search_memory"], search_catalog)
                if (angband_finale.memory(self).owned_source == "none"
                        and finale_hold.applies(self, snapshot)):
                    # Angband's recall refused (96F+): no dive follows, so no background answer
                    # comes, and the worn gear's rows would stop the town (finale_owned_answer).
                    angband_finale.keep_owned_best(self, snapshot, prepare_warrior_optimization(
                        snapshot, search_catalog, self._monrace_knowledge,
                        **{**optimizer_inputs, "loadout_report_path": None},
                        finale=True, cap_lifted=True, **memory_inputs()))
            else:
                angband_finale.keep_owned_best(self, snapshot, owned_answer)
        # The phase's check step ends on its search (no decision holds the swap after it), and
        # its loadout step: this search (in the finale's rank) chooses its fixed target.
        finale_prep.check_done(self, snapshot)
        finale_prep.fix_target(self, snapshot, preparation)
        loadout_memory.note_town_search(time.perf_counter() - search_started)
        return preparation

    def _loadout_memory_inputs(self, file_name: str | None = None):
        """The memory keywords of one ``prepare_warrior_optimization`` call (a fresh
        ``SearchMemory`` each: it says how that search was answered); none without the memory's
        file (tests, a policy without a runtime directory).  ``file_name``: a memory of its own
        beside it (the shelf evaluations, whose many keys would push the owned searches'
        answers out of the main one)."""
        path = getattr(self, "_loadout_memory_path", None)
        if path is None:
            return dict
        if file_name is not None:
            path = Path(path).with_name(file_name)
        if self._equipment_optimizer_knowledge_key is None:
            self._equipment_optimizer_knowledge_key = warrior_optimizer_knowledge_key(
                self._monrace_knowledge)
        knowledge_key = self._equipment_optimizer_knowledge_key
        return lambda: {"search_memory": loadout_memory.SearchMemory(Path(path)),
                        "knowledge_key": knowledge_key}

    def _note_equipment_search_result(
        self, snapshot: Snapshot, candidates: EquipmentSearchCandidates, calibration,
        result,
    ) -> None:
        """The result's telemetry (the search strategy, the band descent) and its depth."""
        chosen_depth = None
        if result is not None:
            search_catalog = candidates.search_catalog
            # Observation-only mirror of warrior_optimization's search-factory
            # selection.  A coupling test patches the real factories and pins
            # these names to the factory that was actually called.
            incremental_search = (
                len(search_catalog) >= INCREMENTAL_SEARCH_CATALOG_THRESHOLD
            )
            search_seed_loadout = current_loadout(search_catalog)
            band_decisions = getattr(result, "band_decisions", ())
            if not isinstance(band_decisions, (tuple, list)):
                band_decisions = ()
            chosen_depth = getattr(result, "chosen_depth", None)
            if not isinstance(chosen_depth, int):
                chosen_depth = None
            self._equipment_optimization_telemetry.update({
                "search_strategy": (
                    "enumerate_single_slot_variants"
                    if incremental_search
                    else "enumerate_warrior_loadouts"
                ),
                "search_catalog_threshold": INCREMENTAL_SEARCH_CATALOG_THRESHOLD,
                "search_catalog_threshold_crossed": incremental_search,
                "search_seed": "current-loadout" if incremental_search else "catalog",
                "current_loadout_slots": len(search_seed_loadout.slots),
                "current_loadout_empty": not search_seed_loadout.slots,
                "band_descent": [
                    {
                        "band": decision.band,
                        "satisfying_set_existed": decision.satisfying_set_existed,
                        "melee": decision.melee,
                        "melee_free": decision.melee_free,
                        "refusal_reason": decision.refusal_reason,
                        "ratio": decision.ratio,
                    }
                    for decision in band_decisions
                ],
                "chosen_band": chosen_depth,
                "chosen_ratio": (
                    result.chosen_decision.ratio
                    if getattr(result, "chosen_decision", None) is not None
                    else None
                ),
            })
        best = getattr(result, "best", None)
        if (
            best is not None
            and isinstance(getattr(best, "loadout", None), Loadout)
            and isinstance(getattr(getattr(best, "metrics", None), "speed_bonus", None), int)
        ):
            self._equipment_optimization_last_depth = (
                chosen_depth
                if chosen_depth is not None
                else self._effective_divable_depth(
                    snapshot,
                    best.loadout,
                    calibration,
                    has_destruction=candidates.has_destruction,
                    player_speed=loadout_speed(best.metrics),
                    staff_gate=candidates.staff_gate,
                    haste_sustained=haste_sustain.sustained(self, snapshot),
                )
            )

    def _apply_selection_blockers(
        self, snapshot: Snapshot, candidates: EquipmentSearchCandidates,
        preparation: WarriorOptimizationPreparation, loadout, selected_ids: frozenset,
    ) -> WarriorOptimizationPreparation:
        """The selected target's transaction and what blocks it on this visit.

        A pending random-teleport suppression of a selected piece, a selected piece of a failed
        transaction, a Home deposit this visit already found unavailable."""
        catalog = candidates.catalog
        if (
            isinstance(loadout, Loadout)
            and isinstance(preparation.current, Loadout)
            and preparation.transaction is not None
        ):
            transaction = plan_equipment_transactions(
                catalog,
                preparation.current,
                self._ready_equipment_transaction_target(
                    preparation.current, loadout, catalog
                ),
                current_pack_items=len(snapshot.inventory),
                home_scan_complete=self._equipment_catalog.home_scan_complete,
                preserve_pack_item_ids=candidates.preserve,
                home_deposit_available=not self._equipment_home_full(snapshot),
                retain_item_identities=self._transaction_retain_identities(
                    snapshot, preparation.current, loadout
                ),
                curse_pinned_item_ids=candidates.curse_pinned,
            )
            preparation = replace(
                preparation, transaction=transaction, blockers=transaction.blockers
            )
        if any(
            item.id in selected_ids
            and not item.item.fully_known
            and item_requires_full_identification(item.item)
            and self._needs_random_teleport_suppression(item, selected_ids)
            for item in catalog
        ):
            # An actionable inscription is the next step of the selected
            # loadout itself. Do not start a Home session for a projection
            # that still retains the old hand configuration (live27). Only
            # an unavailable suppression, such as a deferred Home item, may
            # release the independent ready slots while identification waits.
            preparation = replace(
                preparation,
                transaction=(
                    None
                    if self._random_teleport_suppression_actionable(snapshot, preparation)
                    else preparation.transaction
                ),
                blockers=("pending-random-teleport-suppression",),
            )
        elif any(
            item.id in selected_ids
            and self._equipment_memory_contains(
                self._equipment_transaction_failed_items, item
            )
            for item in catalog
        ):
            salvage = self._failed_item_depth_salvage(
                snapshot, candidates, preparation, loadout)
            preparation = replace(
                preparation,
                transaction=salvage,
                blockers=(salvage.blockers if salvage is not None
                          else ("equipment-transaction-failed",)),
            )
        elif (
            self._equipment_home_deposit_unavailable(
                snapshot, getattr(preparation, "transaction", None))
            and not self._equipment_transaction_restoring
            and needs_new_home_row(
                getattr(getattr(preparation, "transaction", None), "actions", ()))
        ):
            # This visit already recorded Home as unavailable (e.g. a refused
            # deposit into a full Home). A re-planned swap that needs a new Home
            # entry is not executable here either: report the visit's failure so
            # the user's 10-03 rule departs on the confirmed current loadout
            # instead of re-opening another Home session.  A net-zero exchange
            # (each deposit into the entry a withdrawal of the plan freed,
            # planner ``needs_new_home_row``) fits the full Home and is kept:
            # n1-a life-546 2026-12-11, the band-91 target after the staff
            # purchase (the テレパシーのアミュレット) was discarded here.
            preparation = replace(
                preparation,
                transaction=None,
                blockers=("equipment-transaction-failed",),
            )
        return preparation

    def _failed_item_depth_salvage(
        self, snapshot: Snapshot, candidates: EquipmentSearchCandidates,
        preparation: WarriorOptimizationPreparation, loadout,
    ) -> EquipmentTransactionPlan | None:
        """The selected target's slot changes that restore a depth ability of the departure and
        do not move a piece of this visit's failed transaction, as their own plan, or None.

        A target holding a failed piece is not planned again (``equipment-transaction-failed``),
        and the visit departs on the worn kit only when that kit has no depth gap (deep_climb
        ``departure_gaps``).  n1-a life-546 2026-12-04 02:23 (build bot-9279c5c02): the target's
        hand swap failed (sub-hand-requires-main-hand), the war hammer was marked failed, and the
        same target's ドラゴン・ブーツ {r乱} was never worn; the worn kit lacked resist_conf at
        50F and the town end stopped on town:blocked:survival:depth_abilities.  The slots that
        hold or receive a failed piece keep the worn piece (both hands as one, the two-hand rule
        of the planner); the rest of the target is planned when it adds a missing flag."""
        current = preparation.current
        if not isinstance(loadout, Loadout) or not isinstance(current, Loadout):
            return None
        try:
            depth = self._equipment_departure_destination_depth(snapshot)
            gaps = deep_climb.departure_gaps(self, snapshot, depth)
        except (AttributeError, TypeError, ValueError):
            return None
        gap_flags = frozenset(
            flag for flag in (ability_sources.ability_flag(name) for name in gaps)
            if flag is not None)
        if not gap_flags:
            return None
        failed = frozenset(
            item.id for item in candidates.catalog
            if self._equipment_memory_contains(self._equipment_transaction_failed_items, item))
        worn = dict(current.slots)
        target = dict(loadout.slots)
        held = {slot for slot in set(worn) | set(target)
                if (worn.get(slot) is not None and worn[slot].id in failed)
                or (target.get(slot) is not None and target[slot].id in failed)}
        if held & {"main_hand", "sub_hand"}:
            held |= {"main_hand", "sub_hand"}
        slots = {slot: item for slot, item in target.items() if slot not in held}
        slots.update({slot: item for slot, item in worn.items() if slot in held})
        placed = [item.id for item in slots.values()]
        if len(placed) != len(set(placed)):
            return None
        reduced = Loadout(tuple(sorted(slots.items())), current.hand_mode)
        if not (gap_flags & (reduced.flags - current.flags)):
            return None
        transaction = plan_equipment_transactions(
            candidates.catalog, current, reduced,
            current_pack_items=len(snapshot.inventory),
            home_scan_complete=self._equipment_catalog.home_scan_complete,
            preserve_pack_item_ids=candidates.preserve,
            home_deposit_available=not self._equipment_home_full(snapshot),
            retain_item_identities=self._transaction_retain_identities(
                snapshot, current, reduced),
            curse_pinned_item_ids=candidates.curse_pinned,
        )
        if not transaction.actions:
            return None
        return transaction

    def _publish_equipment_search(
        self, snapshot: Snapshot, candidates: EquipmentSearchCandidates, signature: tuple,
        calibration, depth_override: int | None,
        preparation: WarriorOptimizationPreparation,
        held_preparation: WarriorOptimizationPreparation | None,
        visit_census: tuple, redecide: tuple,
    ) -> WarriorOptimizationPreparation:
        """The searched (or held) target published: its writers, the visit's target, the journal.

        ``record_loadout_search`` stores the target and the memo's signature; a fresh search
        that chose a loadout is the visit's target (``fix_visit_target``, equipment review E3)
        until a named event; the visit's journal (E0) records why the search ran."""
        result = getattr(preparation, "result", None)
        self._note_equipment_search_result(snapshot, candidates, calibration, result)
        best = getattr(result, "best", None)
        loadout = getattr(best, "loadout", None)
        selected_ids = getattr(loadout, "item_ids", frozenset())
        if not isinstance(selected_ids, (set, frozenset)):
            selected_ids = frozenset()
        selected_ids = frozenset(selected_ids)
        preparation = self._apply_selection_blockers(
            snapshot, candidates, preparation, loadout, selected_ids)
        previous_signature = equipment_target.loadout_search_signature(self)
        self._equipment_optimization_pack_items = len(snapshot.inventory)
        equipment_target.record_loadout_search(self, signature, preparation)
        preparation_blockers = getattr(preparation, "blockers", ())
        if (
            depth_override is None
            and
            isinstance(preparation_blockers, (tuple, list, set, frozenset))
            and "optimization-timeout" in preparation_blockers
        ):
            self._equipment_optimization_timed_out_this_visit = True
        self._set_equipment_transaction_session(
            # No swap before the preparation phase's own swap step (finale_prep), nor while
            # the mining set holds the hands (mining_loadout.hands_lent).
            None if self._equipment_swap_held(snapshot)
            else self._equipment_transaction_session_for_preparation(preparation)
        )
        if held_preparation is not None:
            equipment_visit_journal.note_held(self, snapshot, previous_signature, signature)
            self._offer_optimizer_result(preparation, source="visit-target-held")
            return preparation
        # This search is the visit's target until a named event (equipment_target).
        self._fix_searched_visit_target(result, preparation_blockers, visit_census)
        previous_target_ids = self._equipment_fresh_search_target_ids
        current_target_ids = frozenset(selected_ids)
        session = self._equipment_transaction_session
        self._equipment_optimization_telemetry["fresh_search_transition"] = {
            "target_loadout_id": (
                session.target_loadout_id if session is not None else None
            ),
            "item_ids": sorted(current_target_ids)[:10],
            "added_ids": sorted(current_target_ids - previous_target_ids)[:10],
            "removed_ids": sorted(previous_target_ids - current_target_ids)[:10],
            "trigger_reason": self.last_reason,
        }
        self._equipment_fresh_search_target_ids = current_target_ids
        # Equipment review 2026-11-22 E0: the visit's record of why the search ran.
        equipment_visit_journal.note_search(
            self, snapshot, previous_signature, signature,
            previous_target_ids, current_target_ids, events=redecide)
        self._offer_optimizer_result(preparation, source="fresh-search")
        return preparation

    @staticmethod
    def _equipment_transaction_session_for_preparation(
        preparation: WarriorOptimizationPreparation,
    ) -> EquipmentTransactionSession | None:
        """Create one Home-owned session, including pack-space deposits."""
        transaction = preparation.transaction
        if not isinstance(transaction, EquipmentTransactionPlan) or not transaction.actions:
            return None
        plan = transaction
        partial_identification = (
            not preparation.ready
            and preparation.blockers == ("pending-random-teleport-suppression",)
            and transaction.executable
        )
        if not preparation.ready and not partial_identification:
            blockers = tuple(preparation.blockers)
            if not blockers or not all(
                blocker.startswith("pack-space-required:") for blocker in blockers
            ):
                return None
            deposits = tuple(
                action
                for action in transaction.actions
                if action.phase == PHASE_HOME_PREPARE and action.kind == "deposit"
            )
            if not deposits:
                return None
            # The complete swap may still need temporary slots, but these first
            # actions only remove carried equipment.  Execute them independently;
            # their confirmed inventory delta invalidates and rebuilds the plan.
            plan = EquipmentTransactionPlan(
                deposits,
                (),
                max(0, transaction.peak_pack_items - len(deposits)),
            )
        return EquipmentTransactionSession(
            plan,
            max_unconfirmed_observations=EQUIPMENT_TRANSACTION_CONFIRMATION_LIMIT,
            physical_context=(
                "home"
                if any(
                    action.phase == PHASE_HOME_PREPARE
                    for action in plan.actions
                )
                # A staged plan stores one slot's old item before changing the
                # next slot.  Run it inside Home so no slot is carried empty
                # through town and Home is not re-entered once per slot.
                or any(
                    earlier.phase == PHASE_HOME_FINALIZE
                    and later.phase == PHASE_EQUIP
                    for index, earlier in enumerate(plan.actions)
                    for later in plan.actions[index + 1:]
                )
                else "legacy"
            ),
        )

    @staticmethod
    def _equipment_memory_keys(item: OwnedEquipment) -> frozenset[str]:
        """Keys for visit-scoped memory across pack/equipped origin changes."""
        return frozenset((
            item.id,
            f"identity:{equipment_identity(item.item)}",
        ))

    @staticmethod
    def _equipment_action_memory_keys(
        action: EquipmentTransaction,
    ) -> frozenset[str]:
        keys = {action.item_id}
        if action.item_identity:
            keys.add(f"identity:{action.item_identity}")
        return frozenset(keys)

    def _equipment_restore_refusals(
        self, action: EquipmentTransaction | None, failed_before: frozenset[str],
    ) -> frozenset[str]:
        """Failed-item memory that refuses restoring a taken-off item.

        A failed deposit refused only Home's shelf, not wearing the item: the
        abandoned swap still restores what it took off.  n1-a life-464
        2026-11-02: the session took off 西方国のダガー (the only Free Action
        source) to deposit it, Home was full, the abandonment dropped its
        restoration with the deposit's failure, and the 23F departure lost
        free_action (town:blocked:survival:depth_abilities).
        """
        failed = frozenset(self._equipment_transaction_failed_items)
        if action is None or action.kind != "deposit":
            return failed
        return failed_before | (failed - self._equipment_action_memory_keys(action))

    def _equipment_memory_contains(
        self, memory: set[str], item: OwnedEquipment
    ) -> bool:
        return not memory.isdisjoint(self._equipment_memory_keys(item))

    def _equipment_curse_refused_keys(self) -> set[str]:
        """Worn items whose takeoff the game refused as cursed this visit."""
        return self.__dict__.setdefault("_equipment_curse_refused_ids", set())

    def _observe_equipment_curse_refusal(self, snapshot: Snapshot) -> bool:
        """Settle a posted takeoff the game answered 「呪われているようだ」.

        cmd-equipment.cpp do_cmd_takeoff refuses a cursed item with 「ふーむ、
        どうやら呪われているようだ。」 and changes nothing; n1-c life-154
        (2026-11-06 20:53) waited out the confirmation budget for that takeoff
        four times until town:blocked:owner-retired-burst.  The item is
        remembered for the visit (it stays pinned in its slot) and the
        transaction is abandoned at once.
        """
        session = self._equipment_transaction_session
        action = None if session is None else session.pending_action
        if (
            action is None
            or action.kind != "takeoff"
            or not any(game_messages.line_text(message) in CURSED_TAKEOFF_REFUSALS
                       for message in snapshot.messages)
        ):
            return False
        self._equipment_curse_refused_keys().update(
            self._equipment_action_memory_keys(action)
        )
        self._abandon_blocked_equipment_transaction(snapshot)
        return True

    def _worn_banned_pieces(self) -> tuple:
        """(slot, OwnedEquipment) of every worn piece no loadout may hold (equipment_rules)."""
        return tuple(
            (slot, owned) for slot, owned in current_loadout(self._equipment_catalog.items).slots
            if equipment_rules.loadout_banned(owned.flags))

    def _banned_gear_stuck(self, pieces=None) -> str | None:
        """The slot of a worn banned piece that cannot come off (cursed, or seen cursed)."""
        pinned = self._equipment_curse_pinned_ids()
        return next((slot for slot, owned in (self._worn_banned_pieces() if pieces is None
                                              else pieces)
                     if owned.item.is_cursed or owned.id in pinned), None)

    def _banned_gear_takeoff_preparation(self, snapshot: Snapshot):
        """The take-off of the worn banned pieces while the search cannot run, or None.

        Equipment review E3, owner Q7 2026-11-22 (禁止の品を着ていて探索が走れない時は): 「先に外して
        （代わりがあれば着けて）から探索する。外せない時は名指しで止める」.  Before, a missing
        calibration was "no target: the worn kit stays" (``blocker_leaves_no_target``) and the
        twilight robe stayed on (n1-b life-411 2026-11-21 12:41).  The transaction takes every worn
        banned piece off; the slot gets this visit's target's piece for it when the visit decided
        one (equipment_target), else it stays empty and the search that runs next fills it (no
        other rule chooses gear here).  A piece that cannot come off is the named stop
        (``_banned_gear_stuck_stop``) and gets no plan."""
        pieces = self._worn_banned_pieces()
        if not pieces or self._banned_gear_stuck(pieces) is not None:
            return None
        items = self._equipment_catalog.items
        current = current_loadout(items)
        pinned = self._equipment_curse_pinned_ids()
        held = equipment_target.visit_target(self, self._town_visit_epoch)
        held_result = (None if held is None
                       else equipment_target.mapped_visit_target(held, items, pinned)[0])
        held_loadout = getattr(getattr(held_result, "best", None), "loadout", None)
        slots = dict(current.slots)
        for slot, _owned in pieces:
            replacement = None if held_loadout is None else held_loadout.item_at(slot)
            if replacement is None or equipment_rules.loadout_banned(replacement.flags):
                slots.pop(slot)
            else:
                slots[slot] = replacement
        target = Loadout(tuple(sorted(slots.items())), current.hand_mode)
        # Only the take-off (and the visit target's piece for the slot): the pack's gear stays
        # where it is and the banned piece stays in the pack (no Home staging of either).  A pack
        # without the room for it stages through the Home as any swap does (the planner's
        # deposits of the gear the target does not wear).
        for staged in (False, True):
            transaction = plan_equipment_transactions(
                items, current, target,
                current_pack_items=len(snapshot.inventory),
                home_scan_complete=self._equipment_catalog.home_scan_complete,
                preserve_pack_item_ids=(frozenset() if staged else frozenset(
                    owned.id for owned in items if owned.origin == "pack")),
                retain_item_identities=(frozenset() if staged else frozenset(
                    equipment_identity(owned.item) for _slot, owned in pieces)),
                home_deposit_available=not self._equipment_home_full(snapshot),
                curse_pinned_item_ids=pinned,
            )
            if not any(blocker.startswith("pack-space-required:")
                       for blocker in transaction.blockers):
                break
        preparation = WarriorOptimizationPreparation(
            current, None, transaction, transaction.blockers)
        self._equipment_optimization_telemetry = {
            "result_source": "banned-gear-takeoff",
            "search_telemetry_freshness": "current-inputs",
        }
        self._set_equipment_transaction_session(
            self._equipment_transaction_session_for_preparation(preparation))
        # Every reader still sees what it saw: no target, the search waiting on the calibration
        # (the departure waits while the take-off's session runs: ``blocker_leaves_no_target``).
        preparation = replace(preparation, blockers=("calibration-required",))
        equipment_target.set_unsearched_loadout_target(self, preparation)
        self._offer_optimizer_result(preparation, source="banned-gear-takeoff")
        self._offer_execution(
            None, producer="equipment-opt",
            work_id="equipment:optimizer:calibration",
            next_step="calibration.acquire",
            expected_effect="character-calibration-valid",
            continuation="equipment.optimize",
        )
        return preparation

    def _equipment_swap_held(self, snapshot: Snapshot) -> bool:
        """No swap of the visit's target starts: before the 99F/100F phase's own swap step
        (finale_prep), or while the combat hands are lent to the mining set (its town boards
        between the set's floors; the set's end lets the swap wear the target,
        mining_loadout.hands_lent, owner 2026-11-22 Q6)."""
        return finale_prep.holds_swap(self) or mining_loadout.hands_lent(self, snapshot)

    def _banned_gear_stuck_stop(self, snapshot: Snapshot) -> str | None:
        """Owner Q7 2026-11-22 「外せない時は名指しで止める」: in town, the search cannot run (no
        calibration) and a worn banned piece cannot come off -- the named stop's reason."""
        if (snapshot.player.class_id not in EQUIPMENT_CLASS_PROFILES
                or not (snapshot.in_town or snapshot.store is not None)
                or self._character_calibration is not None
                or not equipment_rules.wears_loadout_banned(snapshot)):
            return None
        slot = self._banned_gear_stuck()
        return None if slot is None else equipment_visit_journal.BANNED_STUCK_PREFIX + slot

    def _equipment_curse_pinned_ids(self) -> frozenset[str]:
        """Worn catalog items seen cursed although the board's is_cursed is unset.

        The emitter reports is_cursed only for an identified item
        (bot-json-output.cpp); for an unidentified one the player sees a cursed
        pseudo feeling (sense_curse marks it {呪われている} once the game
        refuses to take it off) or the refusal itself.
        """
        refused = self._equipment_curse_refused_keys()
        return frozenset(
            item.id
            for item in self._equipment_catalog.items
            if item.origin == "equipped"
            and not item.item.known
            and (
                getattr(item.item, "pseudo_feeling", None) in CURSED_PSEUDO_FEELINGS
                or self._equipment_memory_contains(refused, item)
            )
        )

    def _prepare_equipment_transaction_command(
        self,
        session: EquipmentTransactionSession,
        action: EquipmentTransaction,
        observation: EquipmentTransactionObservation,
        key: str,
        context_identity: tuple[object, ...],
    ) -> bool:
        previous = getattr(self, "_terminal_equipment_command", None)
        self._terminal_equipment_command = (session, action, observation, key, context_identity)
        try:
            accepted = self._town_producer_entry(
                "_equipment_transaction_home_key" if observation.in_home
                else "_equipment_transaction_town_key#1",
                lambda: session.prepare(action, observation, key, context_identity),
                family="equipment-txn")
        finally:
            self._terminal_equipment_command = previous
        if not accepted:
            return False
        self._equipment_transaction_prepared_key = key
        producer = (
            'equipment-txn'
        )
        self._offer_execution(
            key, producer=producer,
            work_id=f"equipment:{session.target_loadout_id}:{session.index}",
            next_step="equipment.next-action",
            arguments=(action.kind, action.target_slot, action.item_identity),
            expected_effect=f"equipment-effect:{action.kind}:{action.target_slot}",
            continuation="equipment.next-action",
            budget_ref="equipment-session",
        )
        return True

    def _abandon_blocked_equipment_transaction(
        self, snapshot: Snapshot | None = None
    ) -> None:
        session = self._equipment_transaction_session
        if session is not None:
            self._release_claim_goal('equipment-transaction-abandoned', owners=('equipment-txn',), kinds=('Observe',), sources=('transaction',))
        if self._store_visit is not None:
            target_store_type = (
                STORE_HOME
                if session is not None and session.required_context == "home"
                else self._store_visit.store_type
            )
            if self._store_visit.store_type != target_store_type:
                self._close_store_visit("equipment-transaction-foreign-visit")
            else:
                self._store_visit.outcome = "abandoned-with-restore"
        action = (
            None
            if session is None
            else session.pending_action or session.current_action
        )
        route_blocked = bool(
            action is not None
            and "home-route-unavailable" in getattr(session, "blockers", ())
        )
        owner_retired = bool(
            action is not None
            and "town-owner-retired" in getattr(session, "blockers", ())
        )
        if not route_blocked:
            # A non-route abandonment disproves the pending assertion that an
            # identical Home route failed twice without an observed change.
            self._equipment_transaction_route_terminal_pending = False
        if self._equipment_home_full_refused_this_visit():
            self._equipment_transaction_route_terminal_pending = False
        elif route_blocked and session is not None and snapshot is not None:
            route_abandonment = (
                session.target_loadout_id,
                "home-route-unavailable",
                (
                    snapshot.floor_key,
                    None if snapshot.store is None else snapshot.store.store_type,
                    snapshot.player.gold,
                    tuple(sorted(
                        (equipment_identity(item), item.count, item.slot)
                        for item in snapshot.inventory
                    )),
                    tuple(sorted(
                        (item.slot, equipment_identity(item))
                        for item in snapshot.equipment
                    )),
                ),
            )
            if route_abandonment == self._equipment_transaction_route_abandonment:
                self._equipment_transaction_route_terminal_pending = True
            else:
                self._equipment_transaction_route_abandonment = route_abandonment
                self._equipment_transaction_route_terminal_pending = False
        failed_before = frozenset(self._equipment_transaction_failed_items)
        if action is not None:
            if route_blocked and snapshot is not None:
                # The ledger ceiling normally abandons an active Home session
                # when its last pass is charged.  This call is already inside
                # that abandonment seam, so hide the retiring session while
                # reporting to avoid recursively abandoning it.
                self._equipment_transaction_session = None
                try:
                    self._report_town_stop_pass(
                        snapshot, STORE_HOME, goal_satisfied=False
                    )
                finally:
                    self._equipment_transaction_session = session
            action_memory_keys = self._equipment_action_memory_keys(action)
            if not route_blocked and not owner_retired and not (
                action_memory_keys.isdisjoint(
                    self._equipment_quarantine_second_chance_ids
                )
            ):
                # The item already had its one release/readmission this visit
                # and its transaction failed again: consume the second chance.
                # Burned ids are excluded from both the release valve and the
                # last-source readmission, so every quarantine escape strictly
                # shrinks the remaining candidate set (monotonic exit).
                self._equipment_quarantine_burned_ids.update(action_memory_keys)
            if not route_blocked and not owner_retired:
                self._equipment_transaction_failed_items.update(action_memory_keys)
                # The session ran this visit and failed on its own action:
                # that is the visit's Home route attempt for the failed target
                # (_equipment_failure_unexecutable_this_visit).
                self._equipment_transaction_abandoned_epoch = self._town_visit_epoch
        restore_refusals = self._equipment_restore_refusals(action, failed_before)
        self._discard_unposted_equipment_transaction_command()
        if self._equipment_transaction_posted_catalog_update is not None:
            # The posted update is fenced to this session's id and action index:
            # once the session is gone nothing applies or clears it, and
            # equipment_transfer_clear stayed false for the rest of the visit
            # (n1-b life-411 2026-11-21 01:09, a deposit refused by a full Home,
            # town:blocked:survival:equipment_transfer_clear).  A refused,
            # cancelled or failed operation moved nothing; any other unconfirmed
            # one leaves the Home catalog to be read again.
            self._equipment_transaction_posted_catalog_update = None
            if not (session is not None and any(
                    blocker.endswith(("-refused", "-cancelled", "-failed"))
                    for blocker in session.blockers)):
                self._equipment_catalog.invalidate_home()
        equipment_target.clear_loadout_target(self)
        self._town_blocked_reason = None
        self._retire_slots_filled_by_abandoned_session(snapshot, session)
        if self._equipment_transaction_owned_items:
            # Restoration is reconstructed from physical observations every
            # time it is interrupted.  An old blocked session is evidence only
            # about that attempt; it must never latch restoration off while a
            # wearable owned item is still in the pack or known at Home.
            observed_equipment = (
                () if snapshot is None else snapshot.equipment
            )
            observed_inventory = (
                () if snapshot is None else snapshot.inventory
            )
            count_to_move = {
                equipment_identity(item): equipment_move_identity(item)
                for item in (*observed_equipment, *observed_inventory)
            }
            count_to_move.update({
                equipment_identity(item): equipment_move_identity(item)
                for item in self._home_knowledge_items[
                    :self._home_knowledge_valid_before
                ]
            })
            self._equipment_transaction_owned_items = [
                (count_to_move.get(identity, identity), slot)
                for identity, slot in self._equipment_transaction_owned_items
            ]
            equipped = {
                (equipment_move_identity(item), item.slot)
                for item in observed_equipment
            }
            self._equipment_transaction_owned_items = [
                owned
                for owned in self._equipment_transaction_owned_items
                if owned not in equipped
            ]
            if snapshot is not None:
                spare = mining_loadout.spare_digger_debts(
                    snapshot, self._equipment_transaction_owned_items)
                self._equipment_transaction_owned_items = [
                    owned for owned in self._equipment_transaction_owned_items
                    if owned not in spare
                ]
            pack_identities = {
                equipment_move_identity(item)
                for item in observed_inventory
            }
            known_home_items = self._home_knowledge_items[
                :self._home_knowledge_valid_before
            ]
            home_identities = {
                equipment_move_identity(item) for item in known_home_items
            }
            pack_by_identity = {
                equipment_move_identity(item): item
                for item in observed_inventory
            }
            home_by_identity = {
                equipment_move_identity(item): item
                for item in known_home_items
            }
            owned_by_identity = {
                equipment_move_identity(owned.item): owned
                for owned in self._equipment_catalog.items
            }
            # A restore that already failed this visit is remembered under its
            # own action id; another stack of the same move identity (a second
            # torch stack, a Home torch) is the same refused restore, not a new
            # one (n1-b life-276 2026-10-31: re-equipping the torch needs a free
            # slot the pack budget refuses, rebuilt every other decision).
            self._equipment_transaction_owned_items = [
                (identity, slot)
                for identity, slot in self._equipment_transaction_owned_items
                if f"restore:{identity}" not in self._equipment_transaction_failed_items
                and (
                    identity not in owned_by_identity
                    or not self._equipment_memory_contains(
                        restore_refusals,
                        owned_by_identity[identity],
                    )
                )
                and not (
                    identity in owned_by_identity
                    and owned_by_identity[identity].identification_incomplete
                )
            ]
            restore_actions: list[EquipmentTransaction] = []
            missing: list[str] = []
            for identity, slot in self._equipment_transaction_owned_items:
                item_id = f"restore:{identity}"
                restore_item = pack_by_identity.get(identity)
                if restore_item is None and identity in owned_by_identity:
                    restore_item = owned_by_identity[identity].item
                restore_move_identity = (
                    equipment_move_identity(restore_item)
                    if restore_item is not None
                    else ""
                )
                if identity in pack_identities or snapshot is None:
                    restore_actions.append(
                        EquipmentTransaction(
                            PHASE_EQUIP, "equip", item_id, slot,
                            (
                                identity
                                if restore_item is None
                                else equipment_identity(restore_item)
                            ),
                            restore_move_identity,
                        )
                    )
                elif identity in home_identities:
                    restore_actions.extend((
                        EquipmentTransaction(
                            PHASE_HOME_PREPARE, "withdraw", item_id,
                            item_identity=equipment_identity(
                                home_by_identity[identity]
                            ),
                            move_identity=equipment_move_identity(
                                home_by_identity[identity]
                            ),
                        ),
                        EquipmentTransaction(
                            PHASE_EQUIP, "equip", item_id, slot,
                            equipment_identity(home_by_identity[identity]),
                            equipment_move_identity(home_by_identity[identity]),
                        ),
                    ))
                else:
                    missing.append(identity)
            self._equipment_transaction_restore_remainder = tuple(missing)
            self._equipment_transaction_restore_terminal = None
            if not restore_actions:
                self._equipment_transaction_session = None
                if not missing:
                    self._equipment_transaction_restoring = False
                if self._equipment_transaction_route_terminal_pending:
                    self._close_equipment_route_repeat(snapshot, session)
                if missing:
                    self._equipment_transaction_restore_terminal = (
                        "equipment-transaction:restore-blocked-terminal"
                    )
                return
            self._equipment_transaction_session = EquipmentTransactionSession(
                # The restoration moves what the abandoned plan moved, in the room that plan
                # recorded (town_pack_budget ``transaction_room``).
                EquipmentTransactionPlan(tuple(restore_actions), (), 0, reserve_use=getattr(
                    getattr(session, "plan", None), "reserve_use", 0)),
                max_unconfirmed_observations=EQUIPMENT_TRANSACTION_CONFIRMATION_LIMIT,
                physical_context=(
                    "home"
                    if any(action.kind == "withdraw" for action in restore_actions)
                    else "legacy"
                ),
            )
            self._equipment_transaction_restoring = True
            return
        self._equipment_transaction_session = None
        if self._equipment_transaction_route_terminal_pending:
            self._close_equipment_route_repeat(snapshot, session)

    def _close_equipment_route_repeat(
        self, snapshot: Snapshot | None, session: EquipmentTransactionSession | None,
    ) -> None:
        """The same Home route failure recurred on an unchanged board: close the visit's transaction.

        The repeat (``_equipment_transaction_route_terminal_pending``: the session's Home route was
        unavailable twice with the same floor, store, gold, pack and worn kit) proves the route
        does not come back this visit.  Nothing is half done here: the abandonment already rebuilt
        the restoration of every piece the session took off (a piece still owed and unreachable is
        the restore terminal's, ``equipment-transaction:restore-blocked-terminal``).  The swap is
        optional work (departure_leaf_classes OPTIONAL ``equipment_departure_ready``: the worn kit
        departs), so the visit closes it like the other unexecutable Home work
        (``_equipment_transaction_visit_closure``, read by ``_equipment_home_work_deferred`` and the
        optimizer's preparation, which then regenerates no plan this visit) and the town plan goes
        on; the next visit plans again.  Owner 2026-11-30 「町の終わりで必須でない仕事ができなければ
        止まらず出発」.  n1-a life-546 2026-12-01 17:37:31: the boot swap's deposit was refused by
        the 240/240 Home, the full-Home relief then freed a slot, the optimizer planned the same
        swap again, its Home route was unavailable twice, and the repeat was a named halt
        (equipment-transaction:home-route-repeat-terminal) with every slot worn.
        """
        self._equipment_transaction_route_terminal_pending = False
        self._equipment_transaction_visit_closure = {
            "epoch": self._town_visit_epoch,
            "reason": HOME_ROUTE_REPEAT_CLOSURE,
            "target_loadout_id": None if session is None else session.target_loadout_id,
            "turn": None if snapshot is None else snapshot.turn,
        }

    def _close_equipment_home_full_route(
        self, snapshot: Snapshot, session: EquipmentTransactionSession,
    ) -> str | None:
        """The visit's full-Home record refuses the swap's route to its deposit: close the swap.

        The record (``_equipment_home_deposit_tombstone``) is this visit's one answer to "may an
        equipment deposit go to the Home"; the full-Home relief's earned slot keeps it standing
        (the slot is the relief's own retry deposits', step 1.5a pin4).  A swap the optimizer
        planned while it stands (the planners read the Home's capacity fact, which the relief's
        end drops) is ended for the visit here, the way the repeated route failure is
        (``_close_equipment_route_repeat``): the abandonment rebuilds the restoration of anything
        taken off (exempt from the closure), the closure keeps the optimizer from planning the
        same swap again, and the worn kit departs (departure_leaf_classes OPTIONAL
        ``equipment_departure_ready``).  The record's release
        (``_clear_equipment_home_deposit_tombstone``: a Home page with room, a new visit) reopens
        it.  Before 2026-12-05 the route was refused as ``home-route-unavailable`` with a wait,
        the next decision abandoned the blocked session, the optimizer planned it again, and the
        repeat closure that ends such a cycle is off while the record stands: n1-a life-546
        2026-12-05 11:13, 16 alternating waits, town:blocked:stage-deadline:equipment.
        Returns the town key (a wait under ``equipment-transaction:home-full-route-closed``).
        """
        target = session.target_loadout_id
        # A route refusal, not a failure of the swap's pieces: no failure memory (the abandonment
        # reads the blocker), so the reopened Home may plan the same swap.
        self._block_equipment_transaction("home-route-unavailable")
        self._abandon_blocked_equipment_transaction(snapshot)
        self._equipment_transaction_visit_closure = {
            "epoch": self._town_visit_epoch,
            "reason": HOME_FULL_ROUTE_CLOSURE,
            "target_loadout_id": target,
            "turn": snapshot.turn,
        }
        self.last_reason = "equipment-transaction:home-full-route-closed"
        return self._equipment_town_outcome(WAIT_KEY, label="home-full-route-closed")

    def _equipment_transaction_deposit_owns_item(self, item: InventoryItem) -> bool:
        """Reserve every remaining deposit for its registered session owner."""
        session = self._equipment_transaction_session
        if session is None:
            return False
        return any(
            action.kind == "deposit" and (
                equipment_move_identity(item) == action.move_identity
                if action.move_identity else
                equipment_identity(item) == action.item_identity)
            for action in session.plan.actions[session.index:])

    def _equipment_transaction_wields_item(self, item: InventoryItem) -> bool:
        """A remaining equip of the live session names this carried item.

        Home's full-Home retry ledger parks a carried piece for a later
        deposit; a session that then plans to wear that piece supersedes the
        parked deposit (n1-c life-214 2026-11-16 00:46 and 01:14: the retry
        ledger still held 強撃のセスタス / ドラゴン・グローブ, so the wield after
        the takeoff was refused as reserved, the session was abandoned and the
        failed item kept equipment_departure_ready false for the visit).
        """
        session = self._equipment_transaction_session
        if session is None or not session.executable:
            return False
        return any(
            action.kind in {"equip", "reposition"} and (
                equipment_move_identity(item) == action.move_identity
                if action.move_identity else
                equipment_identity(item) == action.item_identity)
            for action in session.plan.actions[session.index:])

    def _equipment_transaction_reclaims_retry(self, item: InventoryItem) -> bool:
        """The live session takes this carried item back from the retry ledger."""
        return (self._equipment_transaction_deposit_owns_item(item)
                or self._equipment_transaction_wields_item(item))

    def _equipment_transaction_owns_item(
        self, item: InventoryItem | StoreItem
    ) -> bool:
        """Return whether live transaction provenance protects this item."""
        identities = {
            equipment_move_identity(item),
            equipment_identity(item),
        }
        return any(
            owned_identity in identities
            for owned_identity, _ in self._equipment_transaction_owned_items
        )

    @claims(ClaimOwner.EQUIPMENT_TXN)
    def _equipment_transaction_town_owner_key(
        self, snapshot: Snapshot
    ) -> str | None:
        """Give a stripped transaction exclusive ownership of town decisions."""
        if self._defer_town_errand("equipment-txn", "town-owner"):
            self._offer_execution_no_step(
                producer="equipment-txn", work_id="equipment:town-owner",
                cause="deferred-by-town-holder",
            )
            return None
        if not self._equipment_transaction_owned_items:
            self._offer_execution_no_step(
                producer="equipment-txn", work_id="equipment:town-owner",
                cause="no-transaction-debt",
            )
            return None
        self._declare_non_discardable("equipment-txn")
        if self._equipment_transaction_session is None:
            self._abandon_blocked_equipment_transaction(snapshot)
            if not self._equipment_transaction_owned_items:
                # The rebuild settled every debt and no piece is missing (a missing one stays
                # owed and sets the terminal below).  The stop's meaning, a slot that would
                # depart empty for a lost piece, does not hold: the departure's own checks read
                # the worn kit (n1-c life-257 2026-12-31, mining_loadout ``spare_digger_debts``).
                self._offer_execution_no_step(
                    producer="equipment-txn", work_id="equipment:town-owner",
                    cause="no-transaction-debt",
                )
                return None
        if self._equipment_transaction_restore_terminal is not None:
            self.last_reason = self._equipment_transaction_restore_terminal
            key = LEAVE_STORE_KEY if snapshot.store is not None else WAIT_KEY
            self._offer_execution(
                key, producer="equipment-txn",
                work_id="equipment:restore-terminal",
                next_step="equipment.restore-blocked-stop",
                expected_effect="transaction-terminal-recorded",
            )
            return key
        if snapshot.store is not None:
            if snapshot.store.store_type == STORE_HOME:
                key = self._equipment_transaction_home_key(snapshot)
                if key is not None:
                    return key
            self.last_reason = "equipment-transaction:owns-town-leave-store"
            self._offer_execution(
                LEAVE_STORE_KEY, producer="equipment-txn",
                work_id="equipment:town-leave-store",
                next_step="store.leave-for-equipment",
                expected_effect="store-exited",
                continuation="equipment.next-action",
            )
            return LEAVE_STORE_KEY
        before = approach_answer.answer_stamp(self)
        key = self._equipment_transaction_town_key(snapshot)
        if key is not None:
            return key
        # Owner 2026-11-18 Q2: an approach that yielded to the town's holder is no missing
        # route; wait for the holder, then stop under its name (c7e2f1a4c1's misreading).
        verdict = approach_answer.after_empty(
            self, "equipment-transaction:restore-blocked-terminal",
            approach_answer.since(self, before))
        if verdict == approach_answer.WAIT:
            self._offer_execution_no_step(
                producer="equipment-txn", work_id="equipment:town-owner",
                cause="approach-yielded-waiting-for-holder",
            )
            return None
        if verdict is not None:
            # The named stop holds like the restore terminal below.
            self._equipment_transaction_restore_terminal = verdict
            self.last_reason = verdict
            self._offer_execution(
                WAIT_KEY, producer="equipment-txn",
                work_id="equipment:restore-terminal",
                next_step="equipment.restore-blocked-stop",
                expected_effect="transaction-terminal-recorded",
            )
            return WAIT_KEY
        self._equipment_transaction_restore_terminal = (
            "equipment-transaction:restore-blocked-terminal"
        )
        self.last_reason = self._equipment_transaction_restore_terminal
        self._offer_execution(
            WAIT_KEY, producer="equipment-txn",
            work_id="equipment:restore-terminal",
            next_step="equipment.restore-blocked-stop",
            expected_effect="transaction-terminal-recorded",
        )
        return WAIT_KEY

    def _equipment_home_outcome(self, key: str | None, *, label: str,
                                effect: str = "store-exited") -> str | None:
        """Name a Home transaction exit that has no prepared action offer."""
        work_id = f"equipment:home:{label}"
        producer = 'equipment-txn'
        session = self._equipment_transaction_session
        action = session.current_action if session is not None else None
        if key is not None and session is not None and not session.executable:
            held = standing_claim(self)
            declaration = getattr(held, "execution", None)
            if held is not None and held.owner.value == producer and declaration is not None:
                # The item-specific failure belongs to this work's exit.
                # The blocked session and any restoration debt remain intact
                # for the existing abandonment/restoration path outside Home.
                self._offer_execution(
                    key, producer=producer, work_id=declaration.work_id,
                    next_step=declaration.next_step, arguments=declaration.arguments,
                    state="acting", cause=";".join(session.blockers),
                    expected_effect="store-exited", continuation="equipment.next-action",
                    budget_ref=declaration.budget_ref, post_on_emit=False)
                return key
        if (label == "seek-home-page" and key == " " and action is not None
                and action.kind == "withdraw" and session.required_context == "home"):
            self._offer_execution(
                key, producer=producer,
                work_id=f"equipment:{session.target_loadout_id}:{session.index}",
                next_step="equipment.next-action",
                arguments=(action.kind, action.target_slot, action.item_identity),
                expected_effect="home-page-changed", continuation="equipment.next-action")
            return key
        if key is None:
            self._offer_execution_no_step(
                producer=producer, work_id=work_id, cause=label,
            )
        else:
            self._offer_execution(
                "\r" if key == WAIT_KEY else key,
                producer=producer, work_id=work_id,
                next_step=f"equipment.home.{label}", expected_effect=effect,
                continuation="equipment.next-action",
            )
        return key

    def _equipment_home_full_refused_this_visit(self) -> bool:
        """Equipment deposit tombstone, independent of the shared Home latch."""
        return getattr(self, "_equipment_home_deposit_tombstone", None) is not None

    def _equipment_home_work_deferred(self) -> bool:
        """Whether this visit's equipment work has no Home left: it waits for the next visit.

        The one answer every equipment route to the Home reads (the catalogue acquisition, its
        holder, the catalogue-only scan, the terminal blocker): the visit closed the transaction
        (``_equipment_transaction_visit_closure``: deposit-missing, retain-reserved, a refused
        slot, a full Home) or the Home's pass bound refuses equipment work.  Neither is undone in
        this visit (the closure is cleared on the next one), so the work composes nothing at the
        Home: its routes yield, and the town end reads the optional equipment leaf
        (departure_leaf_classes OPTIONAL ``equipment_departure_ready``: the worn loadout departs).
        n1-a life-546 2026-11-30 11:31: the shovel's deposit-missing closed the transaction, the
        crowded-pack catalogue acquisition still walked into the Home twice (Home's passes 1 -> 2,
        then the third pass blocked it), and the town end waited under
        town:blocked:equipment-home-unavailable until loop-detected.
        """
        closure = getattr(self, "_equipment_transaction_visit_closure", None)
        return bool(
            (closure is not None and closure.get("epoch") == self._town_visit_epoch)
            or self._town_store_blocked_under_applicable_bound(STORE_HOME, need="equipment-work"))

    def _equipment_home_deposit_unavailable(
        self, snapshot, plan, *, block_home_route: bool = False,
    ) -> bool:
        """Re-fire from an observed full page when the next Home move is put.

        Asked before the session takes anything off (the planning gate and the first deposit's
        page): a deposit into a full Home is refused unless it joins a Home stack
        (home_cap.deposit_needs_entry, the one answer); a plan whose first Home move is a
        withdrawal frees an entry before its deposit and is not refused here.
        """
        if self._home_is_full(snapshot):
            actions = getattr(plan, "actions", ())
            next_home = next((a for a in actions if a.phase != PHASE_EQUIP), None)
            if next_home is not None and next_home.kind == "deposit":
                piece = next((
                    item for item in (*snapshot.equipment, *snapshot.inventory)
                    if item.is_equipment and equipment_identity(item) == next_home.item_identity
                ), None)
                if piece is None or home_cap.deposit_needs_entry(self, snapshot, piece):
                    self._mark_equipment_home_full_unavailable(
                        snapshot, block_home_route=block_home_route)
        return self._equipment_home_full_refused_this_visit()

    def _clear_equipment_home_deposit_tombstone(self) -> None:
        """An external capacity change or new visit reopens equipment search."""
        if self._equipment_home_full_refused_this_visit():
            self._equipment_home_deposit_tombstone = None
            closure = getattr(self, "_equipment_transaction_visit_closure", None)
            if closure is not None and closure.get("reason") == HOME_FULL_ROUTE_CLOSURE:
                # The closure stood on the record (_close_equipment_home_full_route).
                self._equipment_transaction_visit_closure = None
            self._equipment_retired_worn_item_ids = frozenset()
            self._equipment_optional_failure_pending = None
            equipment_target.clear_loadout_target(self)

    def _mark_equipment_home_full_unavailable(
        self, snapshot: Snapshot, *, block_home_route: bool = True,
    ) -> None:
        """Retire this visit's Home route after an observed full-store refusal."""
        if self._equipment_home_full_refused_this_visit():
            return
        if block_home_route:
            # Preserve the legacy refused-operation accounting. A fresh search
            # over a remembered full page closes only equipment's deposit work.
            if not self._town_store_blocked_under_applicable_bound(STORE_HOME, need="equipment-work"):
                self._home_store_block_owner = (self._town_visit_epoch, "equipment-work")
            self._town_visit_ledger.blocked_stores.add(STORE_HOME)
            self._set_town_store_attempted(
                STORE_HOME, snapshot.turn, "equipment-transaction-home-full"
            )
        session = self._equipment_transaction_session
        withdrawn = {
            action.item_identity
            for action in (() if session is None else session.plan.actions[:session.index])
            if action.kind == "withdraw"
        }
        # One record for the visit's work, irrespective of target loadout.
        self._equipment_home_deposit_tombstone = {
            "reason": "town:work-closed:impossible:equipment-transaction:home-full",
            "visit_epoch": self._town_visit_epoch,
            "turn": snapshot.turn,
            "pack_item_ids": [equipment_identity(i) for i in snapshot.inventory],
            "withdrawn_item_ids": [equipment_identity(i) for i in snapshot.inventory
                                   if equipment_identity(i) in withdrawn],
        }
        equipment_target.invalidate_loadout_search(self)

    def _close_full_home_equipment_deposit(self, snapshot, session) -> bool:
        """Close only unposted deposits; preserve observation and restoration."""
        if session is None or session.pending_action is not None:
            return False
        action = session.current_action
        if action is None or action.kind != "deposit":
            return False
        already_closed = self._equipment_home_full_refused_this_visit()
        held = standing_claim(self)
        continuation = getattr(held, "execution", None)
        admitted_continuation = bool(
                snapshot.store is not None
                and session.index > 0 and session.executable
                and held is not None and held.owner.value == "equipment-txn"
                and continuation is not None
                and continuation.next_step == "equipment.next-action"
                and continuation.work_id == f"equipment:{session.target_loadout_id}:{session.index}")
        if not self._equipment_home_deposit_unavailable(
                snapshot, EquipmentTransactionPlan((action,), (), 0),
                block_home_route=snapshot.store is not None and not admitted_continuation):
            return False
        if not already_closed and admitted_continuation:
            # Preserve the already admitted in-store effect continuation.
            # Record the full page now, but do not replace that claim's next
            # command. The tombstone closes every subsequent route/rebuild;
            # an actual refusal still blocks this posted operation directly.
            return False
        self._abandon_blocked_equipment_transaction(snapshot)
        self.last_reason = "equipment-transaction:deposit-home-full"
        return True

    @claims(ClaimOwner.EQUIPMENT_TXN)
    def _equipment_transaction_home_key(self, snapshot: Snapshot) -> str | None:
        if self._release_stalled_equipment_transaction(snapshot):
            self._offer_execution(
                LEAVE_STORE_KEY, producer="equipment-txn",
                work_id="equipment:home:release-stalled",
                next_step="store.leave.send", arguments=(STORE_HOME,),
                expected_effect="outside-store",
            )
            return LEAVE_STORE_KEY
        session = self._equipment_transaction_session
        if (
            session is not None
            and session.pending_action is None
            and session.required_context == "outside_home"
        ):
            # A legacy equip action belongs outside Home. Leave before
            # preparing a command so the session can keep its context.
            self.last_reason = "equipment-transaction:leave-home-for-equip"
            return self._equipment_home_outcome(
                LEAVE_STORE_KEY, label="leave-for-equip",
            )
        self._prepare_equipment_optimization(snapshot)
        session = self._equipment_transaction_session
        if session is None:
            return self._equipment_home_outcome(None, label="session-absent")
        if self._close_full_home_equipment_deposit(snapshot, session):
            return self._equipment_home_outcome(
                LEAVE_STORE_KEY, label="deposit-home-full",
            )
        if session.pending_action is None and session.required_context == "outside_home":
            self.last_reason = "equipment-transaction:leave-home-for-equip"
            return self._equipment_home_outcome(
                LEAVE_STORE_KEY, label="leave-for-equip",
            )
        if not session.executable:
            full_home_deposit_refusal = bool(
                session.current_action is not None
                and session.current_action.kind == "deposit"
                and "deposit-refused" in session.blockers
                and self._home_is_full(snapshot)
            )
            self._abandon_blocked_equipment_transaction(snapshot)
            if full_home_deposit_refusal:
                self._mark_equipment_home_full_unavailable(snapshot)
                self.last_reason = "equipment-transaction:deposit-home-full"
            else:
                self.last_reason = "equipment-transaction:abandon-blocked-home"
            return self._equipment_home_outcome(
                LEAVE_STORE_KEY, label="abandon-blocked",
            )
        if relief_of(self) is None and self._home_full_retry_deposits is not None:
            # The admitted transaction resumes after space relief. Explicitly
            # hand its remaining deposits back from the retry ledger; unrelated
            # retry items retain their Home owner until this session finishes.
            reserved = {self._item_signature(item) for item in snapshot.inventory
                        if self._equipment_transaction_reclaims_retry(item)}
            self._home_full_retry_deposits = tuple(
                entry for entry in self._home_full_retry_deposits
                if entry[0] not in reserved) or None
        if session.pending_action is not None:
            # A STORE board is the causal post-command barrier.  ``prime``
            # reconciles it before policy dispatch; never leave merely to make
            # the same inventory/equipment observation outside.
            self.last_reason = "equipment-transaction:await-home-barrier"
            self._offer_execution(None, producer='equipment-txn', work_id=f'equipment:home:pending:{session.target_loadout_id}', next_step='equipment.observe-home-barrier', arguments=(session.posted_command_id,), expected_effect='equipment-action-confirmed', continuation='equipment.next-action')
            return None
        if equipment_swap_weight.close_unfit_swap(self, snapshot, session):
            # The swap's load would not depart: dropped for this visit before its first action.
            return self._equipment_home_outcome(
                LEAVE_STORE_KEY, label=equipment_swap_weight.REFUSAL,
            )

        action = session.current_action
        store = snapshot.store
        if action is None or store is None or store.store_type != STORE_HOME:
            return self._equipment_home_outcome(
                None, label="home-action-context-unavailable",
            )
        self._observe_equipment_home_pages(snapshot, session)
        observation = observe_equipment_transactions(snapshot)
        while action.kind == "takeoff" and self._pass_takeoff_already_off(
                snapshot, action, observation.equipped_identity(action.target_slot)):
            action = session.current_action
            if action is None:
                return self._equipment_home_outcome(
                    None, label="session-action-complete",
                )
        if action.kind == "takeoff":
            slot_key = EQUIPMENT_SLOT_KEY.get(action.target_slot or "")
            if slot_key is None:
                self._block_equipment_transaction(
                    f"unknown-equipment-slot:{action.target_slot}"
                )
                return self._equipment_home_outcome(
                    None, label="takeoff-slot-unknown",
                )
            observed_identity = observation.equipped_identity(action.target_slot)
            if observed_identity != action.item_identity:
                self._invalidate_stale_equipment_transaction(
                    snapshot, action, observed_identity
                )
                return self._equipment_home_outcome(
                    WAIT_KEY, label="takeoff-stale",
                    effect="transaction-replanned",
                )
            # A refusal before the mutation request (a reservation) leaves no
            # report: never name an earlier mutation's.
            self._equipment_mutation_result = EquipmentMutationResult(None)
            key = self._equipment_takeoff(snapshot, "transaction-apply", slot_key)
            if key is None:
                # A takeoff the town composes no command for (the pack budget
                # left no room once a foreign Home take filled the slot the
                # plan counted on) names its refusal and blocks the session,
                # as an uncomposable equip does: the abandonment/restoration
                # path answers it.  Returning None left Home idle and the next
                # board re-entered for the same takeoff (n1-b life 337
                # 2026-11-07 09:55, takeoff of 'outer' at 19/23 slots, a
                # Home entry/exit loop until owner-retired-burst).
                refusal = getattr(self._equipment_mutation_result, "report", None)
                self._block_equipment_transaction(
                    f"takeoff-refused:{refusal or 'unavailable'}"
                )
                if session.executable:
                    return self._equipment_home_outcome(
                        None, label="takeoff-key-unavailable",
                    )
                # The blocked session leaves Home through its abandonment on
                # this board (the not-executable branch above).
                return self._equipment_transaction_home_key(snapshot)
            if not self._prepare_equipment_transaction_command(
                session, action, observation, key,
                ("home", snapshot.turn, action.target_slot, action.item_identity),
            ):
                self._block_equipment_transaction("takeoff-dispatch-rejected")
                return self._equipment_home_outcome(
                    None, label="takeoff-dispatch-rejected",
                )
            self.last_reason = "equipment-transaction:takeoff"
            return key

        if action.kind in {"equip", "reposition"}:
            target = planned_item(action, snapshot.inventory)
            if target is None:
                self._block_equipment_transaction(
                    f"equip-item-missing:{action.item_id}"
                )
                return self._equipment_home_outcome(
                    None, label="equip-item-missing",
                )
            key = self._equipment_wield(
                snapshot, "transaction-apply", target, action.target_slot
            )
            if key is None:
                refusal = getattr(self._equipment_mutation_result, "report", None)
                self._block_equipment_transaction(
                    refusal or f"unknown-equipment-slot:{action.target_slot}"
                )
                return self._equipment_home_outcome(
                    None, label="equip-key-unavailable",
                )
            if not self._prepare_equipment_transaction_command(
                session, action, observation, key,
                ("home", snapshot.turn, target.slot, action.target_slot,
                 action.item_identity),
            ):
                self._block_equipment_transaction("equip-dispatch-rejected")
                return self._equipment_home_outcome(
                    None, label="equip-dispatch-rejected",
                )
            self.last_reason = f"equipment-transaction:{action.kind}"
            return key

        if action.kind == "deposit":
            target = planned_item(action, snapshot.inventory)
            if target is None:
                worn = next((
                    item for item in snapshot.equipment
                    if item.is_equipment
                    and equipment_identity(item) == action.item_identity
                ), None)
                if worn is not None:
                    abandoned_epoch = self._equipment_transaction_abandoned_epoch
                    self._invalidate_stale_equipment_transaction(
                        snapshot, action, equipment_identity(worn)
                    )
                    # The re-worn item is not failed, so no Home attempt is spent.
                    self._equipment_transaction_failed_items.difference_update(
                        self._equipment_action_memory_keys(action)
                    )
                    self._equipment_transaction_abandoned_epoch = abandoned_epoch
                    return self._equipment_home_outcome(
                        WAIT_KEY, label="deposit-stale-worn",
                        effect="transaction-replanned",
                    )
                self._block_equipment_transaction(
                    f"deposit-item-missing:{action.item_id}"
                )
                # The live Home board disproves this planned deposit. Retire
                # the optional transaction once for this visit rather than
                # routing back to recreate the same impossible action.
                self._abandon_blocked_equipment_transaction(snapshot)
                self._equipment_transaction_visit_closure = {
                    "epoch": self._town_visit_epoch,
                    "reason": "deposit-missing",
                    "target_loadout_id": session.target_loadout_id,
                    "item_identity": action.item_identity,
                    "turn": snapshot.turn,
                }
                self.last_reason = "equipment-transaction:deposit-missing"
                return self._equipment_home_outcome(
                    LEAVE_STORE_KEY, label="deposit-item-missing",
                )
            if session is not None and session.index == 0 and self._home_is_full(snapshot):
                # A transaction's first deposit cannot create Home capacity.
                # End it before posting so Home-full recovery can run, and
                # expose the reason instead of repeating the attempt. Later
                # deposits may be the next step after an observed transaction
                # effect, so keep that existing continuation intact.
                self._abandon_blocked_equipment_transaction(snapshot)
                # This observed refusal exhausts Home for this town visit.
                # Without recording it, the failed optional transaction looks
                # executable again as soon as the page is exited, so routing
                # returns here before the normal confirmed-loadout departure
                # check can stage its named outcome.
                self._mark_equipment_home_full_unavailable(snapshot)
                self.last_reason = "equipment-transaction:deposit-home-full"
                return self._equipment_home_outcome(
                    LEAVE_STORE_KEY, label="deposit-home-full",
                )
            if self._retention_reservation(snapshot, target) > 0:
                # A transaction cached before a purchase or plan transition is
                # stale. Replan without ever dispatching its reserved deposit.
                self._abandon_blocked_equipment_transaction(snapshot)
                self._equipment_transaction_visit_closure = {
                    "epoch": self._town_visit_epoch,
                    "reason": "retain-reserved",
                    "target_loadout_id": session.target_loadout_id,
                    "item_identity": equipment_identity(target),
                    "turn": snapshot.turn,
                }
                self.last_reason = "equipment-transaction:retain-reserved"
                return self._equipment_home_outcome(
                    LEAVE_STORE_KEY, label="retain-reserved",
                )
            if self._identification_flow_owns(target):
                # Identification owns this item until its hidden equipment
                # properties are known.  Discard the stale plan and let the
                # remaining Home handlers withdraw/identify it instead of
                # issuing the deposit that would restart the carousel.
                self._abandon_blocked_equipment_transaction(snapshot)
                self.last_reason = "equipment-transaction:defer-identification"
                return self._equipment_home_outcome(
                    None, label="defer-identification",
                )
            if self._digging_tool_stays_carried(snapshot, target):
                # A plan computed before the fundraising withdrawal must not
                # put the newly acquired kit straight back on Home's shelf.
                self._abandon_blocked_equipment_transaction(snapshot)
                self.last_reason = "equipment-transaction:retain-digging-tool"
                return self._equipment_home_outcome(
                    None, label="retain-digging-tool",
                )
            # A combat weapon the target shelves while a digger holds the hand is no
            # longer what the hand returns to: the re-arm reads the target's weapon
            # (slot_lending, owner 2026-11-22 Q6), not a name remembered here.
            from hengbot.item_reservation import store_item_key
            key = store_item_key(self, snapshot, "deposit", target, "equipment-txn",
                                 quantity=target.count)
            if key is None:
                self._block_equipment_transaction("deposit-reservation-refused")
                self.last_reason = "equipment-transaction:deposit-reservation-refused"
                return self._equipment_home_outcome(
                    LEAVE_STORE_KEY, label="deposit-reservation-refused",
                )
            if not self._prepare_equipment_transaction_command(
                session,
                action,
                observation,
                key,
                (
                    "home", getattr(snapshot, "turn", 0), target.slot,
                    action.item_identity,
                ),
            ):
                self._block_equipment_transaction("deposit-dispatch-rejected")
                return self._equipment_home_outcome(
                    LEAVE_STORE_KEY, label="deposit-dispatch-rejected",
                )
            self.last_reason = "equipment-transaction:deposit"
            self._equipment_transaction_prepared_catalog_update = (
                "deposit",
                target,
                (
                    snapshot.turn,
                    target.slot,
                    self._item_signature(target),
                    target.count,
                    target.charges,
                    len(snapshot.inventory),
                ),
            )
            return key

        if action.kind == "withdraw":
            def matches_withdrawal(item: InventoryItem | StoreItem) -> bool:
                return bool(
                    item.is_equipment
                    and (
                        equipment_identity(item) == action.item_identity
                        or (
                            action.move_identity is not None
                            and equipment_move_identity(item) == action.move_identity
                        )
                    )
                )

            selected = next((
                (index, item) for index, item in enumerate(store.items)
                if matches_withdrawal(item)
            ), None)
            if selected is not None and session.physical_context == "home":
                index, target = selected
                letter = self._home_page_letter(index)
                quantity = "1\r" if target.count > 1 else ""
                page_size = max(1, getattr(store, "page_size", 0) or 52)
                page_top = max(0, getattr(store, "page_top", 0) or 0)
                self._home_atomic_withdraw_telemetry = {
                    "decision_sequence": self._decision_sequence,
                    "selecting_branch": "equipment-transaction",
                    "selected_signature": list(self._item_signature(target)),
                    "resolved_index": page_top + index,
                    "resolved_page": page_top // page_size,
                    "resolved_letter": letter,
                    "quantity": 1,
                    "transaction_target_identity": action.item_identity,
                    "transaction_target_move_identity": action.move_identity,
                }
                from hengbot.item_reservation import store_item_key
                key = store_item_key(self, snapshot, "withdraw", target, "equipment-txn",
                                     quantity=1, address=letter)
                if key is None:
                    self._block_equipment_transaction("withdraw-reservation-refused")
                    self.last_reason = "equipment-transaction:withdraw-reservation-refused"
                    return self._equipment_home_outcome(
                        LEAVE_STORE_KEY, label="withdraw-reservation-refused",
                    )
                if not self._prepare_equipment_transaction_command(
                    session, action, observation, key,
                    ("home", snapshot.turn, letter,
                     action.item_identity, target.count),
                ):
                    self._block_equipment_transaction(
                        "withdraw-dispatch-rejected"
                    )
                    return self._equipment_home_outcome(
                        None, label="withdraw-dispatch-rejected",
                    )
                self.last_reason = "equipment-transaction:withdraw"
                return key
            target_observed = any(
                matches_withdrawal(item)
                for index, item in enumerate(self._home_knowledge_items)
                if index < self._home_knowledge_valid_before
            ) or any(owned.origin == "home" and matches_withdrawal(owned.item)
                     for owned in self._equipment_catalog.items)
            if not target_observed:
                if not (self._open_home_page_is_complete(snapshot)
                        or self._equipment_catalog.home_scan_complete):
                    # Absence on one page does not establish missing stock.
                    self.last_reason = "equipment-transaction:seek-home-page"
                    return self._equipment_home_outcome(
                        " ", label="seek-home-page", effect="home-page-changed")
                if (
                    self._open_home_page_is_complete(snapshot)
                    and any(
                        matches_withdrawal(item)
                        for item in snapshot.store.items
                    )
                ):
                    self._invalidate_home_observation()
                    self.last_reason = "equipment-transaction:await-fresh-knowledge"
                    return self._equipment_home_outcome(
                        LEAVE_STORE_KEY, label="await-fresh-knowledge",
                    )
                self._block_equipment_transaction(
                    f"withdraw-item-missing:{action.item_id}"
                )
                self.last_reason = "equipment-transaction:withdraw-missing"
                return self._equipment_home_outcome(
                    LEAVE_STORE_KEY, label="withdraw-item-missing",
                )
            if self._home_atomic_withdraw_pending is not None:
                self._equipment_atomic_withdraw_leave_count = 0
            if session.physical_context != "home":
                if self._equipment_atomic_withdraw_leave_count >= 2:
                    self._block_equipment_transaction(
                        "atomic-withdraw-unreachable"
                    )
                    self.last_reason = (
                        "equipment-transaction:atomic-withdraw-unreachable"
                    )
                    return self._equipment_home_outcome(
                        LEAVE_STORE_KEY, label="atomic-withdraw-unreachable",
                    )
                self._equipment_atomic_withdraw_leave_count += 1
                self.last_reason = (
                    "equipment-transaction:leave-for-atomic-withdraw"
                )
                return self._equipment_home_outcome(
                    LEAVE_STORE_KEY, label="leave-for-atomic-withdraw",
                )
            # The complete Home catalogue proves the item exists, but Home
            # letters are page-relative.  Keep this session as the owner and
            # use the existing bounded Home paging protocol until the target
            # page is observed; blocking here used to discard the session and
            # lose the pending equipment target.
            self.last_reason = "equipment-transaction:seek-home-page"
            return self._equipment_home_outcome(
                " ", label="seek-home-page",
                effect="home-page-changed",
            )

        self._block_equipment_transaction(f"invalid-home-action:{action.kind}")
        return self._equipment_home_outcome(
            LEAVE_STORE_KEY, label="invalid-home-action",
        )

    def _observe_equipment_home_pages(self, snapshot, session) -> None:
        """Prove completeness by observed stock positions, not repeated content.

        The cache holds actual pages for this immutable plan and stock shape.
        Its bound comes from stock_num/page_size, not a new retry allowance.
        """
        # Existing complete knowledge and legacy atomic Home operations own
        # their mutation reconciliation. Do not replace that catalogue while
        # seeking an address, or resurrect contents they invalidate.
        if (session.current_action is None
                or session.current_action.kind != "withdraw"
                or self._equipment_catalog.home_scan_complete):
            return
        store = snapshot.store
        stock, size, top = store.stock_num, store.page_size, store.page_top
        if (stock is None or size is None or size <= 0 or top is None
                or top < 0 or top % size or top > stock
                or len(store.items) != min(size, stock - top)):
            return
        identity = (session.target_loadout_id, stock, size)
        cached = self._equipment_transaction_home_pages
        if cached is None or cached[0] != identity:
            cached = (identity, {})
            self._equipment_transaction_home_pages = cached
        pages = cached[1]
        pages[top] = tuple(store.items)
        positions = tuple(range(0, stock, size)) or (0,)
        if all(position in pages for position in positions):
            self._adopt_home_catalogue(tuple(
                self._inventory_item_from_store_item(item)
                for position in positions for item in pages[position]))

    def _equipment_town_outcome(self, key: str | None, *, label: str,
                                effect: str = "transaction-progress") -> str | None:
        work_id = f"equipment:town:{label}"
        producer = 'equipment-txn'
        if key is None:
            self._offer_execution_no_step(
                producer=producer, work_id=work_id, cause=label,
            )
        else:
            self._offer_execution(
                key, producer=producer, work_id=work_id,
                next_step=f"equipment.town.{label}", expected_effect=effect,
                continuation="equipment.next-action",
            )
        return key

    @claims(ClaimOwner.EQUIPMENT_TXN)
    def _equipment_transaction_town_key(self, snapshot: Snapshot) -> str | None:
        if not snapshot.in_town or snapshot.store is not None:
            return self._equipment_town_outcome(
                None, label="town-context-unavailable",
            )
        if self._defer_town_errand("equipment-txn", "town-key"):
            return self._equipment_town_outcome(
                None, label="deferred-by-town-holder",
            )
        # A takeoff the game refused as cursed changes nothing however long
        # it is awaited: settle it now and plan again with the item pinned.
        self._observe_equipment_curse_refusal(snapshot)
        if self._release_stalled_equipment_transaction(snapshot):
            # The abandoned operation has no next-action continuation. Any
            # restoration plan is separate work, derived from observed gear.
            self._offer_execution(
                WAIT_KEY, producer="equipment-txn",
                work_id="equipment:town:release-stalled",
                next_step="equipment.confirmation-stall-stop",
                expected_effect="transaction-abandoned",
                cause="confirmation-stall-bound", post_on_emit=False,
            )
            return WAIT_KEY
        self._prepare_equipment_optimization(snapshot)
        session = self._equipment_transaction_session
        if session is None:
            return self._equipment_town_outcome(
                None, label="session-absent",
            )
        if self._close_full_home_equipment_deposit(snapshot, session):
            self.last_reason = "equipment-transaction:home-route-unavailable"
            return self._equipment_town_outcome(WAIT_KEY, label="home-route-unavailable")
        if not session.executable:
            self._abandon_blocked_equipment_transaction(snapshot)
            self.last_reason = "equipment-transaction:abandon-blocked"
            return self._equipment_town_outcome(
                WAIT_KEY, label="abandon-blocked",
            )
        if session.pending_action is not None:
            self.last_reason = "equipment-transaction:await-confirmation"
            operation_ref = session.posted_command_id
            if operation_ref is not None:
                self._offer_execution(WAIT_KEY, producer='equipment-txn', work_id=f'equipment:town:pending:{session.target_loadout_id}', next_step='equipment.action.observe', arguments=(operation_ref,), expected_effect='equipment-action-confirmed', continuation='equipment.next-action', post_on_emit=False)
            return WAIT_KEY
        if equipment_swap_weight.close_unfit_swap(self, snapshot, session):
            # The swap's load would not depart: dropped for this visit before the walk to Home.
            return self._equipment_town_outcome(
                WAIT_KEY, label=equipment_swap_weight.REFUSAL,
            )
        if session.required_context == "home":
            if (
                self._store_visit is not None
                and self._store_visit.store_type != STORE_HOME
                and not self._store_visit.operation_posted
            ):
                # A foreign, non-progressing visit has no command to confirm and
                # cannot veto the equipment owner's required Home approach.
                self._close_store_visit("equipment-transaction-home-preempts-foreign")
            plan = self._town_errand_plan
            if (
                plan is None
                or plan.index >= len(plan.stops)
                or plan.stops[plan.index] != STORE_HOME
            ):
                replacement = TownErrandPlan([STORE_HOME])
                if plan is not None:
                    replacement.completed_this_visit.extend(
                        dict.fromkeys(plan.completed_this_visit)
                    )
                    replacement.blocked_this_visit.extend(
                        dict.fromkeys(plan.blocked_this_visit)
                    )
                self._town_errand_plan = replacement
            # Once this town visit refused a deposit into a full Home, no new
            # equipment session may route back there (whatever ended the last
            # one); only restoration of removed gear may still use Home.
            if (
                self._equipment_home_full_refused_this_visit()
                and not self._equipment_transaction_restoring
                and any(a.kind == "deposit" for a in session.plan.actions[session.index:])
            ):
                # The record refuses the route for the rest of the visit: the swap ends here
                # (one answer), never a blocked wait whose abandonment the optimizer re-plans.
                return self._close_equipment_home_full_route(snapshot, session)
            action = session.current_action
            if action is not None and action.kind == "deposit":
                retained_target = next((
                    item for item in snapshot.inventory
                    if item.is_equipment
                    and equipment_identity(item) == action.item_identity
                    and (not action.move_identity
                         or equipment_move_identity(item) == action.move_identity)
                ), None)
                if (retained_target is not None
                        and self._retention_reservation(snapshot, retained_target) > 0):
                    # The Home executor deliberately refuses a deposit that
                    # conflicts with the current keep set. Close this optional
                    # plan at the refusal seam instead of treating the missing
                    # visit request as a failed physical route and retrying it.
                    self._abandon_blocked_equipment_transaction(snapshot)
                    self._equipment_transaction_visit_closure = {
                        "epoch": self._town_visit_epoch,
                        "reason": "retain-reserved",
                        "target_loadout_id": session.target_loadout_id,
                        "item_identity": equipment_identity(retained_target),
                        "turn": snapshot.turn,
                    }
                    self.last_reason = "equipment-transaction:retain-reserved"
                    return self._equipment_town_outcome(
                        WAIT_KEY, label="retain-reserved",
                    )
            step = (
                self._shopping_approach_step(
                    snapshot, STORE_HOME, requester='equipment-txn'
                )
                if self._ensure_home_visit_request(snapshot)
                else None
            )
            if step is None or self._shopping_approach_store_type != STORE_HOME:
                self._block_equipment_transaction("home-route-unavailable")
                self.last_reason = "equipment-transaction:home-route-unavailable"
                return self._equipment_town_outcome(
                    WAIT_KEY, label="home-route-unavailable",
                )
            # Every issued approach is one attempt by this Home-owned work.
            # Charge it to the existing 300-pass ceiling before preserving the
            # route step. If movement never arrives, the 300th attempt blocks
            # Home and abandons the transaction, so the next public decision
            # reaches the named exhausted-route terminal. A normal arriving
            # route uses only its finite movement steps and remains unblocked.
            self._report_town_stop_pass(
                snapshot, STORE_HOME, goal_satisfied=False
            )
            self.last_reason = "equipment-transaction:approach-home"
            key = self._shopping_approach_key(
                snapshot, step, "equipment-transaction:travel-home"
            )
            return self._equipment_town_outcome(
                key, label="approach-home", effect="home-reached",
            )

        action = session.current_action
        if action is None:
            return self._equipment_town_outcome(
                None, label="session-action-complete",
            )
        observation = observe_equipment_transactions(snapshot)
        while action.kind == "takeoff" and self._pass_takeoff_already_off(
                snapshot, action, observation.equipped_identity(action.target_slot)):
            action = session.current_action
            if action is None:
                return self._equipment_town_outcome(
                    None, label="session-action-complete",
                )
        if action.kind == "takeoff":
            slot_key = EQUIPMENT_SLOT_KEY.get(action.target_slot or "")
            if slot_key is None:
                self._block_equipment_transaction(
                    f"unknown-equipment-slot:{action.target_slot}"
                )
                return self._equipment_town_outcome(
                    WAIT_KEY, label="takeoff-slot-unknown",
                )
            observed_identity = observation.equipped_identity(action.target_slot)
            if observed_identity != action.item_identity:
                self._invalidate_stale_equipment_transaction(
                    snapshot, action, observed_identity
                )
                return self._equipment_town_outcome(
                    WAIT_KEY, label="takeoff-stale",
                )
            # A refusal before the mutation request (a reservation) leaves no
            # report: never name an earlier mutation's.
            self._equipment_mutation_result = EquipmentMutationResult(None)
            key = self._equipment_takeoff(snapshot, "transaction-apply", slot_key)
            if key is None:
                refusal = getattr(self._equipment_mutation_result, "report", None)
                if refusal is not None and not refusal.startswith("posting-contract:"):
                    # The executor refused the step (the pack budget, a superseded goal):
                    # name it and block the session as the Home page's takeoff does, so the
                    # abandonment answers it (failed-item memory, restoration) and the same
                    # plan is not made again on an unchanged board.  Labelled
                    # equipment-mutation:busy, n1-a life-546 2026-12-02 10:45 dropped and
                    # re-planned the same unstarted swap 18 times until
                    # town:blocked:stage-deadline:equipment.
                    self._block_equipment_transaction(f"takeoff-refused:{refusal}")
                    self.last_reason = f"equipment-transaction:takeoff-refused:{refusal}"
                    return self._equipment_town_outcome(
                        WAIT_KEY, label="takeoff-refused",
                    )
                if not self.last_reason.startswith("posting-contract:"):
                    # Another owner holds the piece this board (a reservation or the town's
                    # terminal): the session waits for it.
                    self.last_reason = "equipment-mutation:busy"
                return self._equipment_town_outcome(
                    None, label="takeoff-mutation-busy",
                )
            if not self._prepare_equipment_transaction_command(
                session,
                action,
                observation,
                key,
                (
                    "town", getattr(snapshot, "turn", 0), action.target_slot,
                    action.item_identity,
                ),
            ):
                self._block_equipment_transaction("takeoff-dispatch-rejected")
                return self._equipment_town_outcome(
                    WAIT_KEY, label="takeoff-dispatch-rejected",
                )
            self.last_reason = "equipment-transaction:takeoff"
            return key

        if action.kind in {"equip", "reposition"}:
            target = planned_item(action, snapshot.inventory)
            if target is None:
                self._block_equipment_transaction(
                    f"equip-item-missing:{action.item_id}"
                )
                self.last_reason = "equipment-transaction:equip-item-missing"
                return self._equipment_town_outcome(
                    WAIT_KEY, label="equip-item-missing",
                )
            macro = self._equipment_wield(
                snapshot, "transaction-apply", target, action.target_slot
            )
            if macro is None:
                refusal = getattr(self._equipment_mutation_result, "report", None)
                self._block_equipment_transaction(
                    refusal or f"unknown-equipment-slot:{action.target_slot}"
                )
                return self._equipment_town_outcome(
                    WAIT_KEY, label="equip-key-unavailable",
                )
            if not self._prepare_equipment_transaction_command(
                session,
                action,
                observation,
                macro,
                (
                    "town", getattr(snapshot, "turn", 0), target.slot,
                    action.target_slot, action.item_identity,
                ),
            ):
                self._block_equipment_transaction("equip-dispatch-rejected")
                return self._equipment_town_outcome(
                    WAIT_KEY, label="equip-dispatch-rejected",
                )
            self.last_reason = f"equipment-transaction:{action.kind}"
            return macro

        self._block_equipment_transaction(f"invalid-equip-action:{action.kind}")
        return self._equipment_town_outcome(
            WAIT_KEY, label="invalid-equip-action",
        )

    def _optimizer_destruction_means(self, snapshot: Snapshot, catalog, calibration):
        """(has_destruction, staff_gate): the 50F+ means the optimizer's bands read.

        The depth condition's definition (owner 2026-11-16 「深さの条件の定義に揃える」,
        destruction_use.holds_means): the absorbed power needs no equipment; a scroll
        is no means (owner 2026-11-04).  An owned charged staff (carried, or in the
        Home in town) is a means only in a loadout whose device skill makes it
        reliable (owner 2026-11-15 「装備で魔法道具使用能力を向上させて杖の成功率を
        上げることで先に進むことができる」, device_skill.StaffGate), as the gate
        reads it.  A Berserker's staff always fails (use-execution.cpp) and has no
        gate.
        """
        from hengbot import destruction_means, device_skill

        means = destruction_means.Means(self, snapshot)
        if means.optimizer_without_gear():
            return True, None
        if not means.optimizer_staff_owned():
            return False, None
        stats = calibration.natural_stats or calibration.base_stats
        adjustments = calibration.intrinsic_adjustments or (0,) * 6
        return False, destruction_means.staff_gate(
            snapshot.player, current_loadout(catalog), stats[device_skill.INT],
            adjustments[device_skill.INT])

    def _shelf_candidate_worn(self, snapshot: Snapshot, row) -> bool:
        """Whether the gear search, with the shelf ``row`` added to the owned set, wears it.

        Owner 2026-11-22 on the E4 report's question 1 (verbatim): 「組全体の評価で比べる」 -- a shop
        item is an upgrade over the owned gear when the whole loadout's evaluation improves with
        it, any slot against any slot.  The same search (this decision's inputs, stashed by
        ``_prepare_equipment_optimization``) runs read-only over the owned catalogue plus the row
        as a carried piece: no report, no transaction, the visit's target and the search memo
        untouched (equipment review E3: evaluating a shelf piece decides nothing again; buying
        it is the ``candidate-gained`` event).  The row is an upgrade when the chosen loadout
        wears it (the search prefers a set holding it over every set without it).  False before
        the visit has decided its target (the evaluation never makes the visit's first search)
        and when the search cannot run this decision (no stash, a timeout, no result).  The verdict is
        kept per visit, owned set and row."""
        if equipment_target.visit_target(self, self._town_visit_epoch) is None:
            # The visit has not decided its target: the shelf evaluation never makes that
            # first search (the owned piece stands meanwhile).
            return False
        if getattr(self, "_equipment_shelf_search", None) is None or (
                self._equipment_shelf_search[0] != self._decision_sequence):
            # The visit's target is held (E3): this reads it again, it does not search.
            self._prepare_equipment_optimization(snapshot)
        stash = getattr(self, "_equipment_shelf_search", None)
        if stash is None or stash[0] != self._decision_sequence:
            return False
        # The board the inputs were read on (the decision's, its skill list adopted).
        _sequence, board, signature, catalog, inputs, finale, cap_lifted = stash
        identity = (row.name, row.tval, row.sval, row.to_h, row.to_d, row.to_a,
                    tuple(sorted(row.known_flags)), row.pval)
        key = (self._town_visit_epoch, signature, identity)
        verdicts = vars(self).setdefault("_ability_gear_shelf_verdicts", {})
        for stale in [held for held in verdicts if held[0] != self._town_visit_epoch]:
            del verdicts[stale]  # the visit's verdicts only
        if key in verdicts:
            return verdicts[key]
        candidate = OwnedEquipment(
            f"shelf:{row.letter}", row, "pack",
            random_teleport_suppressed=random_teleport_is_suppressed(row),
            average_feeling_trusted=self._equipment_catalog.average_feeling_trusted)
        search_started = time.perf_counter()
        preparation = prepare_warrior_optimization(
            board, (*catalog, candidate), self._monrace_knowledge, **inputs,
            finale=finale, cap_lifted=cap_lifted,
            # The same row against the same owned gear on a later visit answers from memory.
            **self._loadout_memory_inputs(loadout_memory.SHELF_MEMORY_FILE)())
        loadout_memory.note_town_search(time.perf_counter() - search_started)
        best = getattr(getattr(preparation, "result", None), "best", None)
        worn = bool(best is not None and candidate.id in best.loadout.item_ids)
        verdicts[key] = worn
        return worn

    def _equipment_departure_destination_depth(self, snapshot: Snapshot) -> int:
        """Use the planned departure's landing, not the optimizer's ceiling."""
        destination, dungeon_id = self._town_recall_destination(
            snapshot, safety_gate=False)
        return self._dungeon_entry_depth(
            snapshot, dungeon_id if destination is not None else self._active_dungeon_target(),
            via_recall=destination is not None)

    def _closed_visit_failure_preparation(self) -> WarriorOptimizationPreparation:
        """This visit's closed equipment work, as the failed optional change.

        USER DECISION 2026-10-03 「失敗した任意の装備の変更は今の確定した装備で
        出発」 covers a transaction the visit closed (deposit-missing,
        retain-reserved): no preparation at all left equipment_departure_ready
        false for the rest of the visit, so only the forced departure's minimum
        could leave (#47 D59, n1-c life-092 13:54).  The verdict is the one a
        refused Home deposit already records (transaction None, blocker
        ``equipment-transaction-failed``): the ordinary optional-failure
        departure reads it, and no plan is generated again."""
        prior = equipment_target.loadout_target(self)
        return WarriorOptimizationPreparation(
            current_loadout(self._equipment_catalog.items),
            getattr(prior, "result", None),
            None,
            ("equipment-transaction-failed",),
        )

    def _equipment_departure_ready(
        self, snapshot: Snapshot, *, destination_depth: int | None = None,
        commit: bool = True, codes: list[str] | None = None,
    ) -> bool:
        """Permit completion now or a recorded loadout with no visit-local work.

        ``commit=False`` is the terminal-admission material read (town_terminal):
        the same verdict without the confirmation writes or the cache write.
        ``codes`` receives the refusal codes of a False verdict.
        """
        if snapshot.player.class_id not in EQUIPMENT_CLASS_PROFILES:
            return True
        # A preparation with no target keeps the worn kit (blocker_leaves_no_target).
        # Depth abilities are checked separately from the current ability_sources.
        cacheable = snapshot is self._map_predicate_snapshot
        # While this policy's town recall read is armed, every reader of the
        # leaf (the read point's canceller, the fixed-quest readiness, the
        # departure gate) reads the board the read was authorised on.  On the
        # countdown's own board a shop page aged out of shelf evidence, the
        # optimizer re-searched, started a transaction for the same worn kit
        # and the canceller undid the authorised recall (n1-c life-214
        # 2026-11-16 06:26, recall-readiness-contradiction).
        snapshot = self._recall_departure_board(snapshot)
        depth = (self._equipment_departure_destination_depth(snapshot)
                 if destination_depth is None else destination_depth)
        cache_token = (self._decision_sequence, depth)
        if (
            cacheable
            and codes is None
            and self._equipment_departure_cache_token == cache_token
        ):
            return self._equipment_departure_cache_value
        # One preparation read per decision and board, shared by the terminal
        # material read (commit=False) and the need list's departure verdict
        # (design 5.2); a new decision reads again.
        memo = getattr(self, "_equipment_departure_preparation_memo", None)
        if (cacheable and memo is not None
                and memo[0] == self._decision_sequence and memo[1] is snapshot):
            preparation = memo[2]
        else:
            preparation = self._prepare_equipment_optimization(snapshot)
            if cacheable:
                self._equipment_departure_preparation_memo = (
                    self._decision_sequence, snapshot, preparation)
        if preparation is not None and any(
            blocker_leaves_no_target(blocker) for blocker in preparation.blockers
        ):
            if self._equipment_transaction_session is not None and codes is not None:
                codes.append("session-active")
            return self._equipment_transaction_session is None
        complete_now = bool(
            preparation is not None
            and getattr(preparation, "ready", False)
            and preparation.transaction is not None
            and not preparation.transaction.actions
            and self._equipment_transaction_session is None
        )
        if complete_now and commit:
            self._record_confirmed_loadout(snapshot)
        premise = bool(
            not complete_now
            and self._equipment_transaction_session is None
            and preparation is not None
            and getattr(preparation, "result", None) is not None
            and self._current_worn_loadout_confirmed(snapshot, preparation)
        )
        optional_ready = self._safe_optional_equipment_failure_departure(
            snapshot, preparation, destination_depth=depth)
        if optional_ready and commit:
            self._stage_optional_equipment_failure_departure(snapshot, depth)
        ready = complete_now or optional_ready
        closure = getattr(self, "_equipment_transaction_visit_closure", None)
        if (
            not ready
            and premise
            and preparation is not None
            and self._home_is_full(snapshot)
            and not deep_climb.departure_gaps(self, snapshot, depth)
            and self._current_worn_loadout_confirmed(snapshot, preparation)
            and preparation.blockers
            and all(
                blocker.startswith("pack-space-required:")
                for blocker in preparation.blockers
            )
            and self._equipment_transaction_session is None
        ):
            loadout_id = ",".join(sorted(preparation.current.item_ids))
            if commit:
                closure = {
                    "epoch": self._town_visit_epoch,
                    "reason": "pack-space-home-full",
                    "loadout_id": loadout_id,
                    "target_loadout_id": loadout_id,
                    "blockers": list(preparation.blockers),
                    "turn": snapshot.turn,
                }
                self._equipment_transaction_visit_closure = closure
                self._equipment_optional_failure_pending = {
                    "reason": "pack-space-home-full-current-loadout",
                    "posted": False,
                    "depth": depth,
                    "item_ids": sorted(preparation.current.item_ids),
                    "failed_item_ids": [],
                }
            ready = True
        elif (
            not ready
            and premise
            and closure is not None
            and closure.get("epoch") == self._town_visit_epoch
            and closure.get("reason") == "pack-space-home-full"
            and self._home_is_full(snapshot)
            and not deep_climb.departure_gaps(self, snapshot, depth)
            and ",".join(sorted(preparation.current.item_ids))
            == closure.get("loadout_id")
            and preparation.blockers
            and all(
                blocker.startswith("pack-space-required:")
                for blocker in preparation.blockers
            )
        ):
            ready = True
        if not ready and premise and preparation is not None:
            if (
                preparation.blockers
                and all(blocker.startswith("cursed-equipped:") for blocker in preparation.blockers)
                and (
                    any(item.is_cursed and self._curse_unremovable(item) for item in snapshot.equipment)
                    or not self._normal_remove_curse_actionable_this_visit(snapshot)
                )
            ):
                ready = True
            elif self._suppression_waits_on_current_loadout(snapshot, preparation, depth):
                ready = True
                self._stage_suppression_wait_departure(snapshot, depth, commit)
            elif (
                "incomplete-equipment-catalog" in preparation.blockers
                and self._identification_need_unsatisfiable(snapshot)
            ):
                catalog = {owned.id: owned for owned in self._equipment_catalog.items}
                incomplete = [
                    catalog.get(item_id)
                    for item_id in preparation.result.incomplete_item_ids
                ]
                ready = bool(incomplete) and all(
                    owned is not None
                    and (
                        owned.origin != "equipped"
                        or self._item_signature(owned.item) in self._deferred_home_items
                    )
                    for owned in incomplete
                )
        if (
            not ready
            and not complete_now
            and self._equipment_transaction_session is None
            and getattr(preparation, "result", None) is not None
            and tuple(preparation.blockers) == ("pending-random-teleport-suppression",)
            and self._selected_suppressions_all_at_home(preparation)
            and self._suppression_waits_on_current_loadout(snapshot, preparation, depth)
        ):
            # Owner 2026-11-03 (answer, n1-b life-298): 「鑑定待ちでも止めない」
            # / 「鑑定できない訪問では取り出さない」 -- the only blocker is a
            # selected Home item this visit cannot withdraw or identify, so the
            # visit departs on the worn loadout even though it is not confirmed
            # for the optimizer inputs that selected the Home item.
            ready = True
            self._stage_suppression_wait_departure(snapshot, depth, commit)
        if not ready and self._pack_space_unrelieved(snapshot, preparation, depth):
            ready = True
            if commit and self._equipment_optional_failure_pending is None:
                self._stage_optional_equipment_failure_departure(
                    snapshot, depth, reason="pack-space-unrelieved-current-loadout")
        if not ready and codes is not None:
            codes.extend(self._equipment_departure_refusal_codes(
                snapshot, preparation, depth))
        if cacheable and commit:
            self._equipment_departure_cache_token = cache_token
            self._equipment_departure_cache_value = ready
        return ready

    def _pack_space_unrelieved(self, snapshot, preparation, depth) -> bool:
        """A swap only the pack reserve refuses, with nothing left to free a slot.

        Owner 2026-10-03 「失敗した任意の装備の変更は今の確定した装備で出発」.  The
        town pipeline accepted these four free slots as final
        (``_town_pack_space_ready``), so no owner serves pack-space-required; a
        full Home was the only such case named here.  n1-a life-477 2026-11-04
        08:17: a one-slot body swap at 19 of 23 carried, Home with room, no
        surplus to shelve or sell.
        """
        return bool(
            self._pack_space_only_without_home_relief(preparation)
            and self._terminal_pack_space_signature == self._town_pack_space_signature(snapshot)
            and not deep_climb.departure_gaps(self, snapshot, depth)
        )

    def _pack_space_only_without_home_relief(self, preparation) -> bool:
        """Only the pack reserve refuses the swap, and Home is not where it is freed.

        No session runs and the transaction puts nothing on the Home shelf
        before the swap (no PHASE_HOME_PREPARE deposit: a full Home plans
        none), so a Home entry does not serve pack-space-required; the town
        pipeline's sales and deposits (free_pack_slots_ready) do, or nothing
        does (_pack_space_unrelieved).
        """
        blockers = getattr(preparation, "blockers", ())
        transaction = getattr(preparation, "transaction", None)
        return bool(
            blockers
            and all(blocker.startswith("pack-space-required:") for blocker in blockers)
            and self._equipment_transaction_session is None
            and not any(action.phase == PHASE_HOME_PREPARE and action.kind == "deposit"
                        for action in getattr(transaction, "actions", ()))
        )

    def _angband_exchange_gaps(self, snapshot, preparation) -> tuple:
        """The Angband landing's missing abilities (``_diverted_angband_worn_gaps``) the visit's
        target wears and the worn kit lacks, sorted; () when it wears none."""
        best = getattr(getattr(preparation, "result", None), "best", None)
        current = getattr(preparation, "current", None)
        if best is None or not isinstance(current, Loadout) or not isinstance(
                getattr(best, "loadout", None), Loadout):
            return ()
        added = best.loadout.flags - current.flags
        return tuple(sorted(
            name for name in self._diverted_angband_worn_gaps(snapshot)
            if ability_sources.ability_flag(name) in added))

    def _angband_exchange_waits(self, snapshot, preparation) -> bool:
        """The visit's target wears what the Angband gate refused and only the pack's room
        refuses its exchange with the full Home: the worn kit does not depart.

        Owner 2026-10-03 「失敗した任意の装備の変更は今の確定した装備で出発」 departs the worn kit
        when a swap is optional; this swap is the one the Angband gate waits for (the destination
        stays elsewhere until it is worn).  n1-a life-546 2026-12-11: after the staff purchase
        the band-91 target wore the Home's テレパシーのアミュレット, the pack held 23 of 23 and the
        Home 240 of 240, and the visit left for the Mountain on the worn kit.  The pack's room
        is made by the inventory pass (town_pack_headroom: shelve, sell, destroy what the
        retention rules release), begun when the departure is asked for; with nothing it may
        release the departure stops by name (``_angband_exchange_departure_key``)."""
        if (preparation is None or not getattr(snapshot, "in_town", False)
                or self._equipment_transaction_session is not None
                or not self._equipment_home_full(snapshot)):
            return False
        blockers = tuple(getattr(preparation, "blockers", ()) or ())
        if not blockers or not all(blocker.startswith("pack-space-required:")
                                   for blocker in blockers):
            return False
        return bool(self._angband_exchange_gaps(snapshot, preparation))

    def _pack_relief_frees_slot(self, snapshot) -> bool:
        """The inventory pass can release a carried stack: a preservable one (sold while the Home
        is full), the organization's surplus or worthless junk (town_pack_headroom
        ``room_can_be_made`` without the full Home's deposit)."""
        return (any(town_pack_headroom.preservable(self, snapshot, item)
                    for item in snapshot.inventory)
                or self._find_town_organization_surplus(snapshot) is not None
                or self._find_worthless_junk(snapshot) is not None)

    def _angband_exchange_departure_key(self, snapshot):
        """The departure's answer while the Angband-gate exchange waits (``_angband_exchange_waits``):
        None when it does not wait; the inventory pass's key while it can free a slot; else the
        named stop ``ANGBAND_EXCHANGE_PACK_RETAINED`` with the carried stacks the retention rules
        keep, recorded for the owner (coordinator 2026-12-11: never a silent departure to the
        alternate dungeon)."""
        if snapshot.store is not None or not getattr(snapshot, "in_town", False):
            return None
        preparation = self._prepare_equipment_optimization(snapshot)
        if not self._angband_exchange_waits(snapshot, preparation):
            return None
        if self._pack_relief_frees_slot(snapshot):
            town_pack_headroom.begin(self, snapshot)
            key = town_pack_headroom.key(self, snapshot)
            if key is not None:
                return key
        # The free-strategy slots sell a carried artifact no depth band selects (coordinator
        # 2026-12-12, surplus_artifact_sale) before the stop.
        from hengbot import surplus_artifact_sale
        sale = surplus_artifact_sale.relief_key(self, snapshot, "angband-exchange")
        if sale is not None:
            return sale
        record = {
            "abilities": list(self._angband_exchange_gaps(snapshot, preparation)),
            "blockers": list(preparation.blockers),
            "pack": len(snapshot.inventory),
            "retained": [
                {"slot": item.slot, "name": item.name, "count": item.count,
                 "fate": item_fate.fate(self, snapshot, item, item_fate.PACK),
                 "artifact": bool(item.is_artifact)}
                for item in snapshot.inventory],
        }
        self._shop_selector_diagnostics["angband_exchange_pack_retained"] = record
        print("<angband-exchange-pack-retained> " + json.dumps(record, ensure_ascii=False),
              flush=True)
        self._town_blocked_reason = ANGBAND_EXCHANGE_PACK_RETAINED
        return self._town_blocked_key(snapshot)

    def _suppression_waits_on_current_loadout(self, snapshot, preparation, depth) -> bool:
        """A pending random-teleport suppression no producer can act on this
        visit, with no required ability missing from the worn loadout."""
        return bool(
            "pending-random-teleport-suppression" in preparation.blockers
            and not deep_climb.departure_gaps(self, snapshot, depth)
            and not self._random_teleport_suppression_actionable(snapshot, preparation)
        )

    def _selected_suppressions_all_at_home(self, preparation) -> bool:
        """Every selected item still waiting for its suppression is at Home."""
        pending = self._selected_random_teleport_suppressions(preparation)
        return bool(pending) and all(owned.origin == "home" for owned in pending)

    def _stage_suppression_wait_departure(self, snapshot, depth, commit: bool) -> None:
        if commit and self._equipment_optional_failure_pending is None:
            self._stage_optional_equipment_failure_departure(
                snapshot,
                depth,
                reason="random-teleport-suppression-unactionable-current-loadout",
            )

    def _equipment_departure_refusal_codes(self, snapshot, preparation, depth):
        """Name each part of the preparation that refused a departure verdict."""
        if preparation is None:
            return ["preparation-unavailable"]
        codes: list[str] = []
        catalog = {owned.id: owned for owned in self._equipment_catalog.items}
        for blocker in preparation.blockers:
            if blocker != "incomplete-equipment-catalog":
                codes.append(blocker)
                continue
            for item_id in sorted(getattr(
                    getattr(preparation, "result", None), "incomplete_item_ids", ())):
                owned = catalog.get(item_id)
                codes.append(
                    "identification-flow"
                    if owned is not None and self._identification_flow_owns(owned.item)
                    else blocker)
        transaction = getattr(preparation, "transaction", None)
        if transaction is not None and transaction.actions:
            codes.append("transaction-actions-remaining")
        if self._equipment_transaction_session is not None:
            codes.append("session-active")
        codes.extend(
            f"missing-ability:{ability}"
            for ability in sorted(deep_climb.departure_gaps(self, snapshot, depth)))
        return list(dict.fromkeys(codes)) or ["loadout-unconfirmed"]

    def _safe_optional_equipment_failure_departure(
        self, snapshot, preparation, *, destination_depth=None,
    ) -> bool:
        """Check the confirmed current kit without writing a confirmation."""
        if (self._equipment_transaction_owned_items
                or self._equipment_transaction_restoring
                or self._equipment_transaction_restore_remainder
                or self._equipment_transaction_restore_terminal
                or self._equipment_transaction_posted_catalog_update is not None
                or self._home_atomic_withdraw_pending is not None
                or self._home_atomic_deposit_pending is not None
                or preparation is None
                or getattr(getattr(preparation, "transaction", None), "actions", ())
                or not self._equipment_failure_unexecutable_this_visit(
                    snapshot, preparation, require_confirmed=False)):
            return False
        depth = (self._equipment_departure_destination_depth(snapshot)
                 if destination_depth is None else destination_depth)
        if deep_climb.departure_gaps(self, snapshot, depth):
            return False
        return bool(self._optional_failure_current_loadout(snapshot, preparation))

    def _optional_failure_current_loadout(self, snapshot, preparation):
        """Validate the observed kit that departure will persist, without I/O."""
        best = getattr(getattr(preparation, "result", None), "best", None)
        if (self._equipment_optimizer_input_key is None
                or self._confirmed_loadout_path is None
                or (best is not None
                    and not isinstance(getattr(best, "loadout", None), Loadout))):
            return frozenset()
        carried = OwnedEquipmentCatalog()
        carried.refresh_carried(snapshot.inventory, snapshot.equipment)
        return current_loadout(carried.items).item_ids

    def _stage_optional_equipment_failure_departure(
        self, snapshot, depth, *,
        reason="optional-optimization-failure-confirmed-loadout",
    ):
        """Keep abnormal failure evidence through latch retirement until posting."""
        record = {
            "reason": reason,
            "posted": False,
            "depth": depth,
            "item_ids": sorted(self._optional_failure_current_loadout(
                snapshot, equipment_target.loadout_target(self))),
            "failed_item_ids": sorted(self._equipment_transaction_failed_items),
        }
        self._equipment_optional_failure_pending = record

    def _confirm_optional_equipment_failure_departure(self, snapshot, key):
        """Persist the named outcome only for a posted entry or recall command."""
        pending = self._equipment_optional_failure_pending
        if pending is None or snapshot is None or not snapshot.in_town:
            return
        if (key.startswith(READ_KEY) and self._read_binding is not None
                and self._read_binding[:2] == (TVAL_SCROLL, SV_SCROLL_WORD_OF_RECALL)):
            dungeon_id = self._pending_recall_dungeon_id
            if dungeon_id is None:
                # Repetition departure uses the same selector without opening
                # the ordinary recall watch.
                destination, dungeon_id = self._town_recall_destination(snapshot)
                if destination is None:
                    return
            depth = self._dungeon_entry_depth(snapshot, dungeon_id, via_recall=True)
        elif self.last_reason in {"quest:enter", "fixedquest:enter", "quest:enter:approach"}:
            target = (snapshot.player.position if key == DOWN_STAIRS_KEY
                      else self._walk_step_target(snapshot, key))
            if target is None:
                return
            grid = snapshot.grid_at(target)
            if (self.last_reason == "quest:enter:approach"
                    and (grid is None or not grid.has_quest_enter)):
                return
            depth = pending["depth"]
            if grid is not None and grid.has_quest_enter:
                info = self._quest_knowledge.get(grid.quest_id)
                quest = snapshot.quests.get(grid.quest_id)
                depth = max(1, info.level if info is not None
                            else quest.level if quest is not None else depth)
        elif key in {DOWN_STAIRS_KEY, ENTER_DUNGEON_MACRO}:
            depth = self._dungeon_entry_depth(
                snapshot, self._active_dungeon_target(), via_recall=False)
        else:
            return
        if (deep_climb.departure_gaps(self, snapshot, depth)
                or self._equipment_transaction_owned_items
                or self._equipment_transaction_restoring
                or self._equipment_transaction_restore_remainder
                or self._equipment_transaction_restore_terminal
                or self._equipment_transaction_posted_catalog_update is not None
                or self._home_atomic_withdraw_pending is not None
                or self._home_atomic_deposit_pending is not None
                or self._equipment_transaction_session is not None):
            return
        current_ids = self._optional_failure_current_loadout(
            snapshot, equipment_target.loadout_target(self))
        if not current_ids or sorted(current_ids) != pending["item_ids"]:
            return
        self._record_confirmed_loadout(snapshot)
        self._equipment_optional_failure_departure = {**pending, "depth": depth, "posted": True}
        self._equipment_optional_failure_pending = None

    def _retained_ammo_slots(self, snapshot: Snapshot, ammo_tval: int) -> frozenset[str]:
        launcher = next(
            (item for item in snapshot.equipment if item.ammo_tval == ammo_tval),
            None,
        )
        if launcher is None:
            return frozenset()
        kept = self._ammo_plan(snapshot, AMMO_CARRY_TARGET, launcher).kept_slots
        if snapshot.in_town and (sole := realm_attack_spells.sole_stack(self, snapshot, launcher)) is not None:
            # The plain rounds beside it go Home (``_ammo_procurement_target`` buys none).
            kept &= {sole.slot}
        return kept

    def _is_wanted_jewelry(self, snapshot: Snapshot, item: InventoryItem) -> bool:
        # Keep a ring / amulet in the pack (do NOT stash it at Home) while it could
        # still be identified and worn: an unidentified one heading for the identify
        # routine, or a known beneficial one for a slot with room. Otherwise found
        # jewelry is deposited unidentified and never equipped — the reason the
        # character reached deep floors with an empty neck slot.
        if item.tval == TVAL_AMULET:
            worn = any(it.tval == TVAL_AMULET for it in snapshot.equipment)
            return not worn and (not item.known or self._amulet_candidate(item))
        if item.tval == TVAL_RING:
            worn = sum(1 for it in snapshot.equipment if it.tval == TVAL_RING)
            return worn < 2 and (not item.known or self._ring_candidate(item))
        return False

    @claims(ClaimOwner.IDENTIFICATION)
    def _town_equipped_identification_key(self, snapshot: Snapshot, *, macro: bool = False) -> str | None:
        """Identify worn gear that the equipment optimizer counts incomplete.

        Two cases, mirroring OwnedEquipment.identification_incomplete in
        equipment_optimizer.py exactly so nothing it blocks departure for can be
        untouchable here: a worn item that is still entirely unidentified
        (``awaits_identification``: not merely pseudo-sensed "average") needs a plain
        Identify; a worn item already known but ego/artifact/dragon-armour
        (item_requires_full_identification) needs a *Identify* to reveal its
        combat traits. Without the first case, an equipped `known=false`
        weapon can sit blocking departure forever even while Identify scrolls
        are held unused in the pack (see the 2026-07-15 town deadlock, whose
        dominant blocker was exactly this: a worn, unidentified Bastard Sword).

        ``macro`` preserves the public decision's historical route and result
        dismissal notation. Its staged target is interpreted by the executor:
        switch collections only on an inventory chooser, and dismiss result
        pages only when they are observed. Direct prompt-step callers use the
        compact source/target notation.
        """
        if (snapshot.in_town and self._defer_town_errand(
                "identification", "equipped-identification")):
            return None
        if not snapshot.in_town or snapshot.store is not None:
            self._offer_execution_no_step(
                producer="identification", work_id="identify:equipped",
                cause="town-equipment-context-unavailable",
            )
            return None
        from hengbot.town_terminal import equipped_identification_target
        target = equipped_identification_target(self, snapshot)
        if target is None:
            self._offer_execution_no_step(
                producer="identification", work_id="identify:equipped",
                cause="no-equipped-target",
            )
            return None
        full = target.known
        source = self._carried_identification_source(
            snapshot, full=full
        )
        if source is None:
            signature = self._item_signature(target)
            self._worn_identification_source_missing(target, signature)
            self._offer_execution(
                None, producer="identification",
                work_id=f"identify:equipped:{signature}",
                next_step="identification.acquire-source",
                arguments=("full" if full else "normal", signature),
                expected_effect="reliable-identification-source-ready",
            )
            return None
        command, source_item = source
        if command in (USE_STAFF_KEY, ZAP_ROD_KEY):
            # A staff or rod can fail before the target chooser opens: the same
            # unknown count on the same worn target IDENTIFY_FAIL_LIMIT times in a
            # row sets it aside for this visit (the carried command's watch,
            # ``_carried_identify_command``), and the next worn target is asked.
            signature = self._item_signature(target)
            unknown = sum(1 for it in (*snapshot.inventory, *snapshot.equipment)
                          if not it.known and not it.is_food)
            watch = (signature, unknown)
            if watch == self._identify_watch:
                self._identify_fail_streak += 1
                if self._identify_fail_streak >= IDENTIFY_FAIL_LIMIT:
                    self._identify_watch = None
                    self._identify_fail_streak = 0
                    self._defer_identification_candidate(signature, "worn-device-identify-stalled")
                    self._offer_execution_no_step(
                        producer="identification", work_id="identify:equipped",
                        cause="worn-device-identification-stalled",
                    )
                    return None
            else:
                self._identify_watch = watch
                self._identify_fail_streak = 0
        self._identification_need = None
        self._identification_candidate = None
        self.last_reason = (
            "identify:full-equipped" if full else "identify:normal-equipped"
        )
        if realm_spells.is_spell_means(source_item):
            # A caster's 鑑定 / 真・鑑定 (realm_spells): '/' to the equipment, then the slot, each at
            # its own prompt (realm_spells_input).
            key = self._read_key(snapshot, source_item, "/" + EQUIPMENT_SLOT_KEY[target.slot])
        else:
            key = (
                command
                + source_item.slot
                + ("" if full and not macro else "/")
                + EQUIPMENT_SLOT_KEY[target.slot]
                + (FULL_IDENTIFY_DISMISS_SUFFIX if full and macro else "")
            )
        if full and not realm_spells.is_spell_means(source_item):
            # Each answer is bound at its own observed prompt. The macro's
            # slash and ESC tail describe a route, not an atomic key posting.
            self._staged_prompt_chain = {
                "owner": self.last_reason, "key": key,
                "sequence": self._decision_sequence, "turn": snapshot.turn,
                "gates": ((1, SOURCE_PROMPT[command]), (2, IDENTIFY_ITEM_PROMPT)),
            }
            self._declare_non_discardable()
        self._offer_execution(
            key, producer="identification",
            work_id=f"identify:equipped:{self._item_signature(target)}",
            next_step="identification.use-source",
            arguments=(self._item_signature(target), full),
            expected_effect="equipped-item-identified",
        )
        return key

    def _find_weapon_sale(self, snapshot: Snapshot) -> InventoryItem | None:
        """A weapon the Weapon Smith buys: a no-teleport weapon, or an inferior spare.

        Neither is ever a piece something needs (item_need, equipment review E6: the only
        source of a depth ability, the target loadout's, the transaction's, ...).
        """
        no_teleport = self._first_item(
            snapshot,
            lambda it: it.is_melee_weapon
            and self._blocks_teleport(it)
            and not item_need.needed(self, snapshot, it)
            and self._store_accepts_sale(STORE_WEAPON, it)
            and item_available(self, snapshot, it, "shop-sell", "sell")
            and display_signature(it) not in self._unsellable_items,
        )
        if no_teleport is not None:
            return no_teleport
        # Owner Q1 2026-10-20: unneeded plain gear is destroyed, not walked to
        # a store, so the junk predicate's items are no sale candidates (#95).
        return self._first_item(
            snapshot,
            lambda it: self._inferior_weapon_spare(snapshot, it)
            and not item_need.needed(self, snapshot, it)
            and self._junk_class(snapshot, it) is None
            and self._store_accepts_sale(STORE_WEAPON, it)
            and item_available(self, snapshot, it, "shop-sell", "sell")
            and display_signature(it) not in self._unsellable_items,
        )

    def _inferior_weapon_spare(self, snapshot: Snapshot, item: InventoryItem) -> bool:
        """item_need's ``inferior-weapon`` ground: a good-or-average weapon no better than the
        wielded excellent-or-better one (the spares are redundant, sold at the Weapon Smith
        instead of hoarded).  Without a calibration the comparison is unknowable: kept."""
        if not self._weapon_is_inferior(item) or not self._equipped_weapon_high_grade(snapshot):
            return False
        wielded = next(
            (worn for worn in snapshot.equipment
             if worn.slot == "main_hand" and worn.is_melee_weapon),
            None,
        )
        calibration = self._validated_character_calibration(snapshot)
        wielded_dps = (
            weapon_expected_dps(snapshot, wielded, 100, calibration)
            if wielded is not None
            else 0.0
        )
        candidate_dps = weapon_expected_dps(snapshot, item, 100, calibration)
        return (
            candidate_dps is not None
            and wielded_dps is not None
            and candidate_dps <= wielded_dps
        )

    @staticmethod
    def _equipment_slot_group(item: InventoryItem | StoreItem) -> str | None:
        groups = {
            20: "weapon",
            21: "weapon",
            22: "weapon",
            23: "weapon",
            30: "feet",
            31: "arms",
            32: "head",
            33: "head",
            34: "shield",
            35: "outer",
            36: "body",
            37: "body",
            38: "body",
        }
        return groups.get(item.tval)

    @staticmethod
    def _main_hand_dps(snapshot: Snapshot, weapon: InventoryItem, *, ac: int = AC_REFERENCE) -> float:
        """Expected main-hand damage per player action against armour ``ac``."""
        if snapshot.player.melee_displayed_totals:
            from hengbot.warrior_equipment_evaluator import displayed_melee_hit_chance
            player = snapshot.player
            if player.main_hand_to_h is None or player.main_hand_to_d is None:
                return 0.0
            dice_average = weapon.damage_dice_num * (weapon.damage_dice_sides + 1) / 2
            damage = max(1.0, dice_average + player.main_hand_to_d)
            hit_rate = displayed_melee_hit_chance(player.melee_skill, player.main_hand_to_h, ac)
            return player.main_hand_blows * damage * hit_rate
        dice_average = (
            weapon.damage_dice_num * (weapon.damage_dice_sides + 1) / 2
        )
        damage = max(1.0, dice_average + snapshot.player.main_hand_to_d)
        hit_rate = melee_hit_chance(
            snapshot.player.melee_skill,
            snapshot.player.main_hand_to_h,
            weapon.to_h,
            ac,
        )
        return snapshot.player.main_hand_blows * damage * hit_rate

    @staticmethod
    def _sub_hand_dps(snapshot: Snapshot, weapon: InventoryItem, *, ac: int = AC_REFERENCE) -> float:
        """Expected sub-hand damage per player action against armour ``ac``."""
        if snapshot.player.melee_displayed_totals:
            from hengbot.warrior_equipment_evaluator import displayed_melee_hit_chance
            player = snapshot.player
            if player.sub_hand_to_h is None or player.sub_hand_to_d is None:
                return 0.0
            dice_average = weapon.damage_dice_num * (weapon.damage_dice_sides + 1) / 2
            damage = max(1.0, dice_average + player.sub_hand_to_d)
            hit_rate = displayed_melee_hit_chance(player.melee_skill, player.sub_hand_to_h, ac)
            return player.sub_hand_blows * damage * hit_rate
        dice_average = (
            weapon.damage_dice_num * (weapon.damage_dice_sides + 1) / 2
        )
        damage = max(1.0, dice_average + snapshot.player.sub_hand_to_d)
        hit_rate = melee_hit_chance(
            snapshot.player.melee_skill,
            snapshot.player.sub_hand_to_h,
            weapon.to_h,
            ac,
        )
        return snapshot.player.sub_hand_blows * damage * hit_rate

    @staticmethod
    def _equipment_dominates(
        candidate: InventoryItem | StoreItem,
        current: InventoryItem | StoreItem,
    ) -> bool:
        # Armor comparison (this is only ever called for armour slots — the weapon
        # path uses a DPS trial). Rank by DEFENSE (base AC + magic AC) plus pval and
        # known flags, and DELIBERATELY ignore to_hit / to_dam: heavier armour carries
        # a to-hit PENALTY that must never veto a real AC gain. A Heavy Chain Mail
        # [16,+7] (23 AC, to-hit -2) is a clear upgrade over a Leather Scale Mail
        # [11,-5] (6 AC, to-hit -1) — to-hit/to-dam belong to the weapon, not here.
        candidate_defense = candidate.ac + candidate.to_a
        current_defense = current.ac + current.to_a
        no_worse = (
            candidate_defense >= current_defense
            and candidate.pval >= current.pval
            and candidate.known_flags.issuperset(current.known_flags)
        )
        strictly_better = (
            candidate_defense > current_defense
            or candidate.pval > current.pval
            or candidate.known_flags > current.known_flags
        )
        return no_worse and strictly_better

    def _is_disposable_dominated_launcher(
        self, snapshot: Snapshot, candidate: InventoryItem | StoreItem
    ) -> bool:
        """item_need's ``dominated-launcher`` ground: the equipped launcher strictly dominates
        this spare, which nothing needs (equipment review E6)."""
        equipped = self._equipped_launcher(snapshot)
        if (
            not plays_as_warrior(snapshot.player.class_id)
            or equipped is None
            or candidate is equipped
            or any(candidate is item for item in snapshot.equipment)
            or candidate.tval != TVAL_BOW
            or not candidate.known
            or candidate.is_cursed
            or candidate.is_broken
            or (
                item_requires_full_identification(candidate)
                and not candidate.fully_known
            )
            or self._equipment_disposal_reserved(snapshot, candidate)
            or item_need.needed(self, snapshot, candidate)
        ):
            return False
        # The user launcher rule ranks a Light Crossbow above an ordinary
        # Sling/Short Bow regardless of damage, so it is never their spare.
        if ordinary_launcher_yields_to_light_crossbow(equipped, candidate):
            return False

        # The shared shot figure with the plain store round (owner 2026-11-22).
        equipped_damage = snapshot_plain_ammo_turn_damage(snapshot, equipped)
        candidate_damage = snapshot_plain_ammo_turn_damage(snapshot, candidate)
        equipped_grade = (int(equipped.is_artifact), int(equipped.is_ego))
        candidate_grade = (int(candidate.is_artifact), int(candidate.is_ego))
        no_worse = (
            equipped_damage >= candidate_damage
            and equipped.to_h >= candidate.to_h
            and equipped.pval >= candidate.pval
            and equipped.known_flags.issuperset(candidate.known_flags)
            and equipped_grade >= candidate_grade
        )
        strictly_better = (
            equipped_damage > candidate_damage
            or equipped.to_h > candidate.to_h
            or equipped.pval > candidate.pval
            or equipped.known_flags > candidate.known_flags
            or equipped_grade > candidate_grade
        )
        return no_worse and strictly_better

    def _selected_unidentified_wearable(
        self, item: InventoryItem | StoreItem
    ) -> bool:
        """Whether the optimizer's selected loadout wears this unidentified item.

        Owner 2026-10-31 allows some unidentified items to be worn
        (``OwnedEquipment.unidentified_wear_allowed``); while one is selected
        the identify-first gate does not refuse it and it is not junk.
        """
        if item.known:
            return False
        best = getattr(equipment_target.loadout_target_result(self), "best", None)
        loadout = getattr(best, "loadout", None)
        if not isinstance(loadout, Loadout):
            return False
        identity = equipment_identity(item)
        return any(
            owned.unidentified_wear_allowed
            and equipment_identity(owned.item) == identity
            for _, owned in loadout.slots
        )

    def _equipment_disposal_reserved(
        self, snapshot: Snapshot, item: InventoryItem | StoreItem
    ) -> bool:
        """Apply retention ownership without pretending Home wares are pack items."""
        if self._equipment_transaction_owns_item(item):
            return True
        if any(item is carried for carried in (*snapshot.inventory, *snapshot.equipment)):
            return self._retention_reservation(snapshot, item) > 0
        if self._item_signature(item) in self._town_visit_purchases:
            return True
        if item.is_torch:
            return True
        return bool(
            item.is_digging_tool
            and self._fundraising_mode in {"prepare", "mine", "scavenge"}
        )

    def _equipment_failure_unexecutable_this_visit(
        self,
        snapshot: Snapshot,
        preparation: object | None,
        *,
        require_confirmed: bool = True,
        include_launcher_enchant: bool = True,
    ) -> bool:
        """Prove a failed target has no owner or composable action this visit."""
        if tuple(getattr(preparation, "blockers", ())) != (
            "equipment-transaction-failed",
        ):
            return False
        if self._equipment_transaction_session is not None:
            return False
        if (
            require_confirmed
            and not self._current_worn_loadout_confirmed(snapshot, preparation)
        ):
            return False
        if self._equipment_home_full_refused_this_visit():
            # The tombstone proves this equipment work impossible. Other Home
            # owners retain their goals and their independent departure gates.
            return True
        previous_include_launcher_enchant = getattr(
            self, "_town_need_evaluation_include_launcher_enchant", True
        )
        self._town_need_evaluation_include_launcher_enchant = (
            include_launcher_enchant and previous_include_launcher_enchant
        )
        try:
            if (
                not self._town_store_blocked_under_applicable_bound(STORE_HOME, need="equipment-work")
                and self._home_owner_goal_pending(snapshot)
            ):
                return False
        finally:
            self._town_need_evaluation_include_launcher_enchant = (
                previous_include_launcher_enchant
            )
        closure = getattr(self, "_equipment_transaction_visit_closure", None)
        if (
            STORE_HOME not in self._town_store_attempted
            # A transaction this visit closed is its own Home route attempt: no
            # plan is generated again, so reachability promises nothing (n1-c
            # life-129 2026-11-04 13:18, retain-reserved, Home left for a shop).
            and (closure is None or closure.get("epoch") != self._town_visit_epoch)
            # So is a session this visit abandoned on its own failed action:
            # the failed target is out of every plan for the rest of the visit
            # and no producer routes to Home for it (n1-c life-214 2026-11-16
            # 00:46 and 01:14, the wield refused after the takeoff).
            and (self._town_visit_epoch is None
                 or getattr(self, "_equipment_transaction_abandoned_epoch", None)
                 != self._town_visit_epoch)
            and not self._town_store_blocked_under_applicable_bound(STORE_HOME, need="equipment-work")
            and self._town_visit_ledger.unsatisfied_passes[STORE_HOME] == 0
            and self._town_visit_ledger.approach_fails[STORE_HOME] == 0
            and self._town_need_supplier_reachable(
                snapshot, TownNeed(STORE_HOME, "equipment-work", "home-first")
            )
        ):
            # ``_town_store_attempted`` records exhaustion, not first contact.
            # Once either ledger producer has observed a Home route attempt,
            # mere reachability is no longer evidence of executable work.
            return False
        # A last-source readmission is real required work, not a retireable
        # phantom.  Its visible terminal must remain closed to departure.
        if getattr(self, "_equipment_quarantine_readmitted_ids", ()):
            return False
        if self._equipment_quarantine_second_chance_ids:
            return False
        return True

    def _equipment_work_home_route_available(self) -> bool:
        """Return whether outstanding equipment work can still route to Home.

        Work suppresses a departure terminal only while Home remains a live
        route under the equipment-work bound.  A block installed by another
        bound has no authority over this work; already consumed passes still
        count, and exhaustion at this bound remains terminal.
        """
        limit = self._town_store_visit_limit(STORE_HOME)
        if self._equipment_transaction_session is not None:
            if not self._equipment_transaction_home_work():
                return False
        return (
            self._outstanding_equipment_work()
            and not self._town_store_blocked_under_applicable_bound(STORE_HOME)
            and self._home_unsatisfied_passes() < limit
            and self._town_visit_ledger.approach_fails[STORE_HOME]
            < limit
        )

    @staticmethod
    def _home_rearm_weapon_score(item: StoreItem) -> tuple[int, int, float, int, int]:
        """Rank visible Home weapons for emergency post-mining re-arming."""
        average_dice = item.damage_dice_num * (item.damage_dice_sides + 1) / 2
        return (
            int(item.is_artifact),
            int(item.is_ego),
            average_dice + item.to_d,
            item.to_h,
            item.pval,
        )

    def _home_rearm_key(self, snapshot: Snapshot) -> str | None:
        """Search Home pages for a combat weapon before normal Home processing.

        A Home snapshot exposes only the current page. While a mining tool is
        equipped and no pack weapon exists, inspect that page, withdraw its best
        melee weapon, or advance with Space. A repeated page signature proves
        that the search wrapped, so give the normal weaponless backstop control
        instead of churning unrelated jewellery forever.
        """
        store = snapshot.store
        equipped_weapon = next(
            (item for item in snapshot.equipment if item.slot == "main_hand"), None
        )
        blocked_weapon_in_pack = any(
            item.is_melee_weapon and self._blocks_teleport(item)
            for item in snapshot.inventory
        )
        safe_weapon_equipped = (
            equipped_weapon is not None
            and equipped_weapon.is_melee_weapon
            and not self._blocks_teleport(equipped_weapon)
        )
        needs_replacement = (
            equipped_weapon is None and self._opening_q34_active(snapshot)
        ) or self._equipped_digging_tool(snapshot) is not None or (
            equipped_weapon is not None and self._blocks_teleport(equipped_weapon)
        ) or self._no_teleport_rearm_pending or (
            blocked_weapon_in_pack and not safe_weapon_equipped
        )
        needs_weapon = (
            store is not None
            and store.store_type == STORE_HOME
            and needs_replacement
            and not self._pack_has_safe_melee_weapon(snapshot)
            # The off hand's weapon beside the digger is the re-arm's (_town_restore_weapon_key).
            and mining_loadout.off_hand_weapon_beside_digger(self, snapshot) is None
            and (
                (
                    equipped_weapon is None
                    and self._opening_q34_active(snapshot)
                )
                or not self._combat_weapon_ready(snapshot)
            )
        )
        if not needs_weapon:
            self._home_rearm_seen_pages.clear()
            return None

        weapons = [
            item
            for item in store.items
            if item.is_melee_weapon
            and item.known
            and not item.is_cursed
            and not item.is_broken
            and not self._blocks_teleport(item)
        ]
        if weapons:
            # The hand's lending returns to the target's weapon (slot_lending, owner
            # 2026-11-22 Q6); without it on this page, the best-scored weapon.
            target_weapon = slot_lending.return_home_item(self, weapons, "main_hand")
            weapon = target_weapon or max(weapons, key=self._home_rearm_weapon_score)
            signature = self._item_signature(weapon)
            filing_identity = (
                "filed", signature, 1, "home-page", "combat-weapon"
            )
            town_open_execution_delegation(
                self, "equipment-txn", "home-errand", filing_identity,
                ("combat-weapon", signature), "filed-home-request",
                "equipment/home-errand-existing-budget",
            )
            self._file_home_errand(
                snapshot,
                HomeErrandRequest(signature, 1, "home-page", "combat-weapon"),
                knowledge_current=self._home_knowledge_current,
            )
            self._home_rearm_seen_pages.clear()
            self._identification_candidate = None
            self._home_candidate_waiting = False
            self.last_reason = self._home_errand.reason("filed")
            self._offer_execution(
                LEAVE_STORE_KEY, producer="home-errand",
                work_id=f"home-request:{filing_identity}",
                next_step="store.leave.send",
                arguments=(STORE_HOME, "combat-weapon", signature),
                expected_effect="outside-store",
                continuation="home.request.resume",
                budget_ref="home-errand-existing-budget",
            )
            return LEAVE_STORE_KEY

        page = tuple(
            (item.letter, item.name, item.tval, item.sval) for item in store.items
        )
        if page in self._home_rearm_seen_pages:
            self._home_rearm_seen_pages.clear()
            self._weapon_block_streak = WEAPON_BLOCK_LIMIT
            self.last_reason = "home:no-combat-weapon"
            return LEAVE_STORE_KEY

        self._home_rearm_seen_pages.add(page)
        self.last_reason = "home:seek-combat-weapon-page"
        self._offer_execution(
            " ", producer="home-scan", work_id="home:seek-combat-weapon-page",
            next_step="home.page.advance", expected_effect="next-home-page",
        )
        return " "

    @claims(ClaimOwner.EQUIPMENT_TXN)
    def _town_restore_weapon_key(self, snapshot: Snapshot) -> str | None:
        if not snapshot.in_town or False:
            self._offer_execution_no_step(
                producer="equipment-txn", work_id="restore-combat-weapon",
                cause="restore-context-unavailable",
            )
            return None
        if self._defer_town_errand("equipment-txn", "restore-weapon"):
            self._offer_execution_no_step(
                producer="equipment-txn", work_id="restore-combat-weapon",
                cause="deferred-by-town-holder",
            )
            return None
        # One owner for the combat hands in town (owner 2026-11-22 Q6 and 「往復が起きたら停止して
        # 直す」): the mining set holds them between its floors (mining_loadout.hands_lent), and a
        # running swap of the visit's target owns them -- it wears the target's weapon.  n1-c
        # life-220 (2026-11-22 06:03:54-06:04:04): this re-arm took the off-hand シャベル off
        # ('tb') under the swap's own pending take-off of it, the swap's take-off went stale,
        # its abandonment restored the シャベル ('wky', restore:6014bec50c328225) and the re-arm
        # took it off again, nine times, until town:blocked:stage-deadline:equipment.
        if mining_loadout.hands_lent(self, snapshot):
            self._offer_execution_no_step(
                producer="equipment-txn", work_id="restore-combat-weapon",
                cause=mining_loadout.LENT_CAUSE,
            )
            return None
        if self._equipment_transaction_session is not None:
            self._offer_execution_no_step(
                producer="equipment-txn", work_id="restore-combat-weapon",
                cause=mining_loadout.SESSION_CAUSE,
            )
            return None
        current = next(
            (item for item in snapshot.equipment if item.slot == "main_hand"), None
        )
        if current is None or not current.is_digging_tool:
            restore = self._restore_mining_combat_hand_key(
                snapshot, "town:restore-combat-weapon"
            )
            if restore is not None:
                return restore
        beside = mining_loadout.off_hand_weapon_beside_digger(self, snapshot)
        if beside is not None and not self._blocks_teleport(current):
            # The digger comes off and the game moves the off hand's weapon into the main hand
            # (mining_loadout ``off_hand_weapon_beside_digger``).
            self.last_reason = "town:restore-combat-weapon"
            key = slot_lending.take_back(self, snapshot, "combat-loadout", "main_hand")
            if key is not None:
                self._offer_execution(
                    key, producer="equipment-txn", work_id="restore-combat-weapon",
                    next_step="equipment.restore-takeoff",
                    arguments=("main_hand", equipment_identity(current)),
                    expected_effect="combat-weapon-equipped",
                    continuation="equipment.restore-observe")
            else:
                self._offer_execution_no_step(
                    producer="equipment-txn", work_id="restore-combat-weapon",
                    cause="takeoff-unavailable")
            return key
        replacing_no_teleport = current is not None and self._blocks_teleport(current)
        if replacing_no_teleport:
            if current.is_cursed:
                self._offer_execution_no_step(
                    producer="equipment-txn", work_id="restore-combat-weapon",
                    cause="no-teleport-weapon-cursed",
                )
                return None
            self._no_teleport_rearm_pending = True
            self.last_reason = "town:remove-no-teleport-weapon"
            key = self._equipment_takeoff(
                snapshot, "replace-no-teleport", "a"
            )
            if key is not None:
                self._offer_execution(
                    key, producer="equipment-txn",
                    work_id="restore-combat-weapon",
                    next_step="equipment.remove-no-teleport-weapon",
                    expected_effect="main-hand-empty",
                )
            else:
                self._offer_execution_no_step(
                    producer="equipment-txn", work_id="restore-combat-weapon",
                    cause="takeoff-unavailable",
                )
            return key
        blocked_weapon_in_pack = any(
            item.is_melee_weapon and self._blocks_teleport(item)
            for item in snapshot.inventory
        )
        safe_weapon_equipped = (
            current is not None
            and current.is_melee_weapon
            and not self._blocks_teleport(current)
        )
        replacing_no_teleport = self._no_teleport_rearm_pending or (
            blocked_weapon_in_pack and not safe_weapon_equipped
        )
        if (mining_loadout.stray_off_hand_digger(snapshot) is not None
                and not replacing_no_teleport):
            # The main hand already holds the combat weapon, so taking the
            # off-hand digger off (_restore_mining_combat_hand_key above) is
            # the whole restoration; wielding a pack weapon would only swap
            # the worn one into the pack, board after board.  A takeoff the
            # pack cannot take leaves the loadout as it is.
            self._offer_execution_no_step(
                producer="equipment-txn", work_id="restore-combat-weapon",
                cause="off-hand-digger-takeoff-unavailable",
            )
            return None
        # Owner 2026-10-31 「町でも持たせる」: an empty main hand is re-armed.
        empty_hand_weapon = mining_loadout.empty_main_hand_weapon(self, snapshot)
        if (
            self._equipped_digging_tool(snapshot) is None
            and not replacing_no_teleport
            and empty_hand_weapon is None
        ):
            self._offer_execution_no_step(
                producer="equipment-txn", work_id="restore-combat-weapon",
                cause="no-restoration-required",
            )
            return None
        # Swap the mining pickaxe back out for a real weapon BEFORE diving/recalling —
        # a digger is a feeble weapon and the next floor's monsters are not.  The hand's
        # lending returns to the target's weapon, else ANY melee weapon in the pack
        # (slot_lending, owner 2026-11-22 Q6: nothing displaced is remembered). Anything
        # beats recalling on a pickaxe.
        weapon = empty_hand_weapon
        if weapon is None:
            weapon = slot_lending.return_item(self, snapshot, "main_hand")
        if weapon is None:
            # No combat weapon to restore — the pickaxe is our only weapon. Don't hang
            # the town routine WAITing for one that will never appear; carry on.
            self._offer_execution_no_step(
                producer="equipment-txn", work_id="restore-combat-weapon",
                cause="combat-weapon-unavailable",
            )
            return None
        reason = (
            "town:replace-no-teleport-weapon"
            if replacing_no_teleport
            else "town:restore-combat-weapon"
        )
        self.last_reason = reason
        key = self._wield_weapon_key(snapshot, weapon)
        if key is not None:
            self._equipment_mutation_post_commit = (key, "no-teleport-rearm")
            self._offer_execution(
                key, producer="equipment-txn",
                work_id="restore-combat-weapon",
                next_step="equipment.wield-combat-weapon",
                arguments=("main_hand", equipment_identity(weapon)),
                expected_effect="combat-weapon-equipped",
                continuation="equipment.restore-observe",
            )
        else:
            self._offer_execution_no_step(
                producer="equipment-txn", work_id="restore-combat-weapon",
                cause="wield-unavailable",
            )
        return key

    def _launcher_enchant_needed_svals(self, snapshot: Snapshot) -> tuple[int, ...]:
        launcher = self._equipped_launcher(snapshot)
        if launcher is None or not launcher.known or launcher.is_artifact:
            return ()
        needs: list[int] = []
        if (
            launcher.to_h <= 9
            and SV_SCROLL_ENCHANT_WEAPON_TO_HIT not in self._launcher_enchant_attempted
        ):
            needs.append(SV_SCROLL_ENCHANT_WEAPON_TO_HIT)
        if (
            launcher.to_d <= 9
            and SV_SCROLL_ENCHANT_WEAPON_TO_DAM not in self._launcher_enchant_attempted
        ):
            needs.append(SV_SCROLL_ENCHANT_WEAPON_TO_DAM)
        return tuple(needs)

    def _launcher_enchant_purchase(self, snapshot: Snapshot) -> StoreItem | None:
        store = snapshot.store
        if (
            store is None
            or store.store_type not in {STORE_ALCHEMIST, STORE_MAGIC}
        ):
            return None
        carried_svals = {
            item.sval
            for item in snapshot.inventory
            if item.is_scroll and item.aware
        }
        for sval in self._launcher_enchant_needed_svals(snapshot):
            # An optional buy: the owner's table rules it (consumable_policy).
            if (sval in carried_svals
                    or not consumable_policy.discretionary_buy((TVAL_SCROLL, sval))):
                continue
            scroll = next(
                (
                    item for item in store.items
                    if item.tval == TVAL_SCROLL
                    and item.sval == sval
                    and item.count > 0
                    and snapshot.player.gold - item.price >= FUNDRAISING_START_GOLD
                ),
                None,
            )
            if scroll is not None:
                return scroll
        return None

    @claims(ClaimOwner.CURSE_ENCHANT)
    def _town_enchant_launcher_key(self, snapshot: Snapshot) -> str | None:
        if (snapshot.in_town and self._defer_town_errand(
                "curse-enchant", "enchant-launcher")):
            return None
        if (
            not snapshot.in_town
            or snapshot.store is not None
            or snapshot.player.blind
            or snapshot.player.confused
        ):
            self._offer_execution_no_step(
                producer="curse-enchant", work_id="enchant-launcher",
                cause="enchant-context-unavailable",
            )
            return None
        launcher = self._equipped_launcher(snapshot)
        if launcher is None:
            self._offer_execution_no_step(
                producer="curse-enchant", work_id="enchant-launcher",
                cause="launcher-unavailable",
            )
            return None
        slot_key = EQUIPMENT_SLOT_KEY.get(launcher.slot)
        if slot_key is None:
            self._offer_execution_no_step(
                producer="curse-enchant", work_id="enchant-launcher",
                cause="launcher-slot-unavailable",
            )
            return None
        for sval in self._launcher_enchant_needed_svals(snapshot):
            scroll = self._first_item(
                snapshot,
                lambda item: item.is_scroll and item.aware and item.sval == sval,
            )
            if scroll is None:
                continue
            previous_bonus = (
                launcher.to_h
                if sval == SV_SCROLL_ENCHANT_WEAPON_TO_HIT
                else launcher.to_d
            )
            self._launcher_enchant_attempted.add(sval)
            self._launcher_enchant_watch = (
                sval,
                self._item_signature(launcher),
                previous_bonus,
            )
            self.last_reason = (
                "town:enchant-launcher-tohit"
                if sval == SV_SCROLL_ENCHANT_WEAPON_TO_HIT
                else "town:enchant-launcher-todam"
            )
            key = self._read_key(snapshot, scroll, slot_key)
            self._staged_prompt_chain = {
                "owner": self.last_reason,
                "key": key,
                "sequence": self._decision_sequence,
                "turn": snapshot.turn,
                "gates": (
                    (1, (
                        "\u3069\u306e\u5dfb\u7269\u3092\u8aad\u307f\u307e\u3059\u304b? ",
                        "Read which scroll? ",
                    )),
                    (2, (
                        "\u3069\u306e\u30a2\u30a4\u30c6\u30e0\u3092\u5f37\u5316\u3057\u307e\u3059\u304b? ",
                        "Enchant which item? ",
                    )),
                ),
            }
            self._declare_non_discardable()
            self._offer_execution(
                key, producer="curse-enchant",
                work_id=f"enchant-launcher:{sval}",
                next_step="launcher.enchant.send",
                arguments=(self._item_signature(launcher), sval),
                expected_effect="launcher-enchantment-changed",
            )
            return key
        self._offer_execution_no_step(
            producer="curse-enchant", work_id="enchant-launcher",
            cause="enchant-scroll-unavailable",
        )
        return None

    @staticmethod
    def _equipment_preparation_selected_ids(preparation) -> frozenset[str]:
        result = getattr(preparation, "result", None)
        best = getattr(result, "best", None)
        loadout = getattr(best, "loadout", None)
        selected_ids = getattr(loadout, "item_ids", frozenset())
        if not isinstance(selected_ids, (set, frozenset)):
            return frozenset()
        return frozenset(selected_ids)

    def _town_equipment_item_available(self, snapshot, kind, item, *, address=None):
        """Admit a gear operation without reselecting its caller's town owner."""
        if not getattr(snapshot, "in_town", False):
            return item_available(self, snapshot, item, "equipment-txn", kind)
        from hengbot.town_terminal import commit_refusal, may_take_board, rung_terminal
        previous = getattr(self, "_terminal_item_command", None)
        self._terminal_item_command = (kind, item, "equipment-txn", address)
        try:
            terminal = rung_terminal(self, "_town_restore_weapon_key", snapshot)
            if not may_take_board(self, "_town_restore_weapon_key", "equipment-txn", snapshot, terminal):
                commit_refusal(self, snapshot, terminal, rung_name="_town_restore_weapon_key")
                return False
            return item_available(self, snapshot, item, "equipment-txn", kind)
        finally:
            self._terminal_item_command = previous

    def _equipment_wield(
        self, snapshot: Snapshot, goal: str, item: InventoryItem,
        target_slot: str | None, *, quest_contract_exempt: bool = False,
    ) -> str | None:
        if target_slot is None:
            return None
        if not self._town_equipment_item_available(snapshot, "wield", item, address=target_slot):
            return None
        if (
            not quest_contract_exempt
            and self._equip_blocked_by_identification(item)
            and not self._selected_unidentified_wearable(item)
            and not (
                target_slot == "light"
                and goal == "light-loadout"
                and self._unknown_light_last_resort(snapshot)
            )
        ):
            result = EquipmentMutationResult(
                None, "equipment-mutation:identify-first"
            )
            self._equipment_mutation_result = result
            self.last_reason = result.report
            self._pending_mutation_report = result.report
            return None
        result = self._equipment_mutation.request_wield(
            snapshot, goal, item, target_slot, EQUIPMENT_SLOT_KEY,
            verdict=reservation_verdict(self, snapshot, item, "equipment-txn", "wield"), policy=self,
        )
        if (
            self._equipment_mutation.observed_changes
            != self._equipment_mutation_observed_changes
        ):
            # A changed worn signature proves the preceding operation worked.
            # Only unchanged release cycles count toward the unwieldable exit.
            self._digger_wield_attempts = 0
            self._equipment_mutation_observed_changes = (
                self._equipment_mutation.observed_changes
            )
        self._equipment_mutation_result = result
        if result.key is not None:
            self._equipment_mutation.bind_post_snapshot(snapshot)
            equipment_visit_journal.note_prepared(
                self, snapshot, "wield", target_slot, item, goal, result.key)
        elif result.report is not None:
            self.last_reason = result.report
            self._pending_mutation_report = result.report
        return result.key

    def _equipment_takeoff(
        self, snapshot: Snapshot, goal: str, slot_key: str
    ) -> str | None:
        item = next((candidate for candidate in snapshot.equipment
                     if EQUIPMENT_SLOT_KEY.get(candidate.slot) == slot_key), slot_key)
        verdict = reservation_verdict(self, snapshot, item, "equipment-txn", "takeoff")
        if getattr(snapshot, "in_town", False) and not isinstance(item, str):
            if not self._town_equipment_item_available(snapshot, "takeoff", item, address=slot_key):
                return None
        elif verdict.owner is not None:
            return None
        result = self._equipment_mutation.request_takeoff(
            snapshot, goal, slot_key, verdict=verdict, policy=self)
        if (
            self._equipment_mutation.observed_changes
            != self._equipment_mutation_observed_changes
        ):
            self._digger_wield_attempts = 0
            self._equipment_mutation_observed_changes = (
                self._equipment_mutation.observed_changes
            )
        self._equipment_mutation_result = result
        if result.key is not None:
            self._equipment_mutation.bind_post_snapshot(snapshot)
            equipment_visit_journal.note_prepared(
                self, snapshot, "takeoff",
                next((slot for slot, key in EQUIPMENT_SLOT_KEY.items() if key == slot_key), None),
                item, goal, result.key)
        elif result.report is not None:
            self.last_reason = result.report
            self._pending_mutation_report = result.report
        return result.key

    def _wield_weapon_key(self, snapshot: Snapshot, weapon: InventoryItem) -> str | None:
        """Wield a weapon in the main hand, preserving an occupied off hand."""
        macro = self._equipment_wield(snapshot, "combat-loadout", weapon, "main_hand")
        return macro

    def _mining_loadout_rollback_key(self, snapshot: Snapshot) -> str | None:
        """D45: re-arm a combat hand the digger swap left empty (mining_loadout)."""
        return mining_loadout.rollback_key(self, snapshot)

    def _wield_digging_tool_key(
        self, snapshot: Snapshot, reason: str
    ) -> str | None:
        """Build the mining-only loadout without ever mixing combat gear and diggers.

        ``do_cmd_wield`` changes its prompt chain with the occupied hands.  Strip
        observed combat hands first, then compose the complete source-derived
        prompt tail from the last observed hand state.
        """
        self._equipment_mutation_result = EquipmentMutationResult(None)
        # The combat hands are lent to the digger (slot_lending ``mining-digger``): their
        # return reads the target loadout, so nothing displaced is remembered here.
        main_hand = mining_loadout.worn_in_slot(snapshot, "main_hand")
        sub_hand = mining_loadout.worn_in_slot(snapshot, "sub_hand")
        combat_hands = [
            item
            for item in (main_hand, sub_hand)
            if item is not None and not item.is_digging_tool
        ]
        if combat_hands:
            # D45: an emptied combat hand while a hostile is in view would be
            # re-armed at once (mining_loadout.rollback_key); never start it.
            if not mining_loadout.strip_allowed(self, snapshot):
                self._equipment_mutation_result = mining_loadout.deferred_strip()
                return None
            # A full pack drops what the strip takes off (mining_loadout
            # STRIP_NO_PACK_ROOM_REPORT): no strip, the dig goes on with the worn weapon.
            if not mining_loadout.strip_fits(snapshot, combat_hands):
                self._equipment_mutation_result = mining_loadout.refused_strip()
                return None
            blocked = next(
                (
                    item
                    for item in combat_hands
                    if item.is_cursed and self._curse_unremovable(item)
                ),
                None,
            )
            if blocked is not None:
                return None
            key = self._equipment_takeoff(
                snapshot, "mining-loadout", EQUIPMENT_SLOT_KEY[combat_hands[0].slot]
            )
            if key is not None:
                self._digger_wield_attempts += 1
                self.last_reason = reason
                # The swap is now one owned transaction (mining_loadout.swap_in_progress): it
                # ends only when the digger is worn or the swap itself aborts.
                mining_loadout.begin_swap(self, snapshot, reason)
            elif self._equipment_mutation_result.report is not None:
                self._digger_wield_attempts += 1
            return key

        target_slot = "sub_hand" if main_hand is not None else "main_hand"
        tool = self._first_item(
            snapshot,
            lambda it: it.is_digging_tool
            and not self._equip_blocked_by_identification(it),
        )
        if tool is None:
            return None
        key = self._equipment_wield(snapshot, "mining-loadout", tool, target_slot)
        if key is not None:
            self._digger_wield_attempts += 1
            self.last_reason = reason
        elif self._equipment_mutation_result.report is not None:
            self._digger_wield_attempts += 1
        return key
