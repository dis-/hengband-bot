from __future__ import annotations
from hengbot import angband_finale_battle
from hengbot import reasons as reasons_registry
from hengbot import finale_prep, game_messages, return_start, search_ban
from hengbot import angband_cap, attack_expectation, combat_answer, quest_optional_carry, quest_supply_gate
from hengbot import angband_hold, best_case_gear, conquest_budget, destruction_means, quest_board, spare_gear
from hengbot import town_pack_budget
from hengbot.stair_destination import down_destination
from hengbot.quest_entry_requirements import allows_overweight, allows_overweight_travel, carried_torch_entry_ready, entry_damage_ratio, entry_melee_check, force_reference_ac
from hengbot.policy_opening import OpeningRouteMixin
from hengbot.quest_opening_readiness import q34_readiness_rejection_key, released as q34_opening_released

from hengbot.item_reservation import reserved_item_command, decision_memo, decision_view
from hengbot.magic_eater import absorb_key, planned_throw_key
from hengbot import quest_give_up, quest_hold_owner, quest_opening_light, quest_sweep_end
from hengbot import breeder_area_attack, breeder_quest, guardian_viable_memo, locked_doors, me_q1_torch, me_ranged_first, once_quest_recall, quest25_battle, quest_absorbed_attack, quest_early_sweep, quest_find_exit, quest_firing_cells, quest_force_rows, quest_light_areas, quest_one_turn_kill, quest_opening_away, quest_value, quest_ranged_force, quest_room_sweep, quest_summon_answer, quest_summoner_light, quest_sweep_repeat, quest_sweep_target, quest_target_search, random_quest_reserve, speed_dose, threat_tiers, town_travel, tunnel_feasibility
from hengbot.me_absorbed_substitutes import CAST_SUFFIX as ABSORBED_CAST_SUFFIX, carry_cast_key
from hengbot.me_capability import Carry, replaced_by_absorbed, replacing_charges
from hengbot.magic_eater_devices import PLAYER_CLASS_MAGIC_EATER

from collections import Counter, deque
from dataclasses import dataclass, field, replace
from heapq import heappop, heappush
from itertools import count
from math import ceil
import json
import re
from enum import Enum
from typing import Callable, Iterable, Literal
from pathlib import Path
from hengbot.town_arbiter import ClaimOwner, claims
from hengbot.ammo_carry import (
    ammo_carry_plan, carried_average_damage, damage_ammo_purchase,
    is_plain_store_ammo, power_ammo, with_bought,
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
from hengbot.wilderness_map import WildernessMap
from hengbot.town_terminal import gather_quest_work, verdict_quest_work
from hengbot.dungeon_knowledge import DungeonInfo
from hengbot.equipment_class_profile import EQUIPMENT_CLASS_PROFILES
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
    OwnedEquipmentCatalog,
    current_loadout,
    divable_depth,
    equipment_identity,
    operational_equipment_candidate,
    optimizer_item_projection,
    random_teleport_is_suppressed,
    slot_for,
)
from hengbot.equipment_transaction_session import (
    EquipmentTransactionObservation,
    EquipmentTransactionSession,
    observe_equipment_transactions,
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
from hengbot.equipment_mutation import EquipmentMutationExecutor, EquipmentMutationResult
from hengbot.policy_types import (
    DecisionCandidate,
    DecisionContext,
    QuestTravelDeclaration,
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
    BUILDING_IDENTIFY_DISMISS_SUFFIX,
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
    EQUIPMENT_TRANSACTION_CONFIRMATION_LIMIT,
    EQUIPMENT_TRANSACTION_FINAL_STOP_REASONS,
    EAT_KEY,
    ExplorationPathOutcome,
    FOOD_MIN_SVAL,
    FOOD_TYPE_MANA,
    HEAVY_CURSE_TAG,
    LOW_VALUE_POTION_SVALS,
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
    RESTOCK_WAIT_MACRO,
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
    Q34_FINAL_DOOR_ATTEMPT_LIMIT,
    Q34_SEQUENCE_DOOR_ATTEMPT_LIMIT,
    Q34_OPENING_DOOR_ATTEMPT_LIMIT,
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
    DEEP_FLOOR_DEPTH,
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
    Q2_BLUE_RECOVERY_CELLS,
    Q2_BREACH_ATTEMPT_LIMIT,
    Q2_BREACH_CORRIDOR,
    Q2_BREACH_MIN_DIGGING,
    Q2_BREACH_WALL_COUNT,
    Q2_BREACH_POSITION,
    Q2_BREACH_STANDING,
    Q2_BREEDER_RACES,
    Q2_POST_BLUE_SEQUENCE,
    Q2_RESIDUAL_SWEEP_RACES,
    Q2_WERERAT_RACE,
    Q2_WHITE_CROCODILE_RACE,
    QUEST_AMMO_TVALS,
    QUEST_ID_THIEF,
    QUEST_POTION_SVALS,
    QUEST_SCROLL_SVALS,
    QUEST_STATUS_COMPLETED,
    QUEST_STATUS_FAILED,
    QUEST_STATUS_FINISHED,
    QUEST_STATUS_REWARDED,
    QUEST_STATUS_TAKEN,
    REPORT_FAILED_REASON,
    REST_MACRO,
    RETURN_STATIONARY_REASONS,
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
    QUEST_TYPE_FIND_EXIT,
    QUEST_TYPE_KILL_NUMBER,
    QUEST_TYPE_RANDOM,
    QuestInfo,
)
from hengbot.permanent_max_hp import permanent_max_hp
from hengbot.quest_strategies import StrategyProfile, heal_potion_sval
from hengbot.quest_navigator import PICKUP_KEY, QuestFloorNavigator
from hengbot.quest_final_room import (
    door_gates,
    door_open,
    final_door_open,
    final_door_sequence,
    final_escape_area,
    final_search_area,
    in_main_room,
    next_sequence_door,
)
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
from hengbot.launcher_damage import LAUNCHER_PROPERTIES, launcher_average_damage
from hengbot.warrior_loadout_search import disposable_dominated_item_ids
from hengbot.warrior_equipment_evaluator import AC_REFERENCE, melee_hit_chance
from hengbot.model import (
    DUNGEON_ANGBAND,
    DUNGEON_CHAMELEON_CAVE,
    DUNGEON_YEEK_CAVE,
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


# The birth route's first quest (Q34, owner 2026-10-26 「Q34攻略→可能な限り採掘キットを買う→Q1攻略」),
# first among the quests of its level in the fixed-quest order (_fixed_quest_order).
BIRTH_ROUTE_FIRST_QUEST_ID = 34

# The up-stair leaves that name the quest loss they accept (``_quest_exit_would_fail``), read from
# the reason registry (reasons.quest_leave_stair_reasons): each is posted only once the quest exit
# lock released, so the stair owns the leave question.
QUEST_FAIL_STAIR_REASONS = reasons_registry.quest_leave_stair_reasons()
# The quest plan's withdrawal by the stairs (abort_conditions.hp_ratio).
QUEST_ABORT_STAIRS_REASON = "quest-strategy:abort" + reasons_registry.QUEST_LEAVE_STAIR_SUFFIX


# The throwing stand's own torches taken back when none is carried
# (QuestMixin._quest_stand_torch_pickup_key).
QUEST_STAND_TORCH_PICKUP_REASON = "quest-strategy:recover-stand-torches"

# Quest carries that are launcher ammunition (bought by the ammo suppliers).
QUEST_LAUNCHER_AMMO_CARRIES = frozenset({
    "throwing_items.shot",
    "throwing_items.arrow",
    "throwing_items.bolt",
    "throwing_items.launcher_ammo",
})



# The Q34 door bounds count only picks the game did not answer as a failed pick.
_unanswered_pick = locked_doors.unanswered_pick

# A taken quest whose strategy asks its Speed doses to depart (quest_force_rows) short of them.
SPEED_DEPARTURE_REFUSED_REASON = "quest:readiness:speed"


class QuestMixin(OpeningRouteMixin):
    def _derived_home_visit_request(
        self, snapshot: Snapshot
    ) -> PhysicalHomeVisitRequest | None:
        """Translate every legacy Home producer into one immutable request."""
        # Survival owns this request without overwriting the suspended errand's
        # pending item, quantities, or equipment transaction.
        if (snapshot.player.food_type == FOOD_TYPE_MANA
                and snapshot.player.hungry and self._find_edible(snapshot) is None):
            device = self._home_mana_food_candidate()
            if device is not None:
                identity = self._item_signature(device)
                return PhysicalHomeVisitRequest(
                    HomeVisitKind.WITHDRAW, "survival", identity,
                    address=identity, quantity=1,
                )
            if not self._home_knowledge_current:
                return PhysicalHomeVisitRequest(HomeVisitKind.SCAN, "survival")
        keep_set = self._home_visit_keep_set(snapshot)
        session = self._equipment_transaction_session
        action = session.current_action if session is not None else None
        if action is not None and action.kind == "deposit":
            current = next((
                item for item in snapshot.inventory
                if item.is_equipment
                and equipment_identity(item) == action.item_identity
            ), None)
            if current is not None:
                identity = self._item_signature(current)
                if identity in keep_set:
                    return None
                return PhysicalHomeVisitRequest(
                    HomeVisitKind.EQUIPMENT_MUTATION,
                    "equipment-transaction",
                    identity,
                    keep_set=keep_set,
                    shelving_plan=(identity,),
                )
        if action is not None and action.kind == "withdraw":
            identity = next((
                self._item_signature(item)
                for item in self._home_knowledge_items
                if item.is_equipment
                and equipment_identity(item) == action.item_identity
            ), ("equipment-id", action.item_id, 0))
            return PhysicalHomeVisitRequest(
                HomeVisitKind.EQUIPMENT_MUTATION,
                "equipment-transaction",
                action.item_identity,
                address=identity,
                keep_set=keep_set,
                shelving_plan=tuple(
                    getattr(candidate, "item_identity", None)
                    for candidate in session.plan.actions
                ),
            )
        identity = self._home_pending_item or (
            self._home_pending_batch[0] if self._home_pending_batch else None
        )
        if identity is not None:
            return PhysicalHomeVisitRequest(
                HomeVisitKind.WITHDRAW,
                "legacy-withdrawal",
                identity,
                address=identity,
                quantity=self._home_pending_quantity or 1,
                keep_set=keep_set,
                batch=tuple(self._home_pending_batch),
            )
        if self._home_errand.active and self._home_errand.request is not None:
            errand = self._home_errand.request
            return PhysicalHomeVisitRequest(
                HomeVisitKind.WITHDRAW,
                f"home-errand:{errand.purpose}",
                errand.signature,
                address=errand.signature,
                quantity=errand.quantity,
                keep_set=keep_set,
            )
        deposit = self._find_home_deposit(snapshot)
        if deposit is not None:
            identity = self._item_signature(deposit)
            if identity not in keep_set:
                return PhysicalHomeVisitRequest(
                    HomeVisitKind.DEPOSIT,
                    "home-deposit",
                    identity,
                    quantity=max(1, self._retention_surplus(snapshot, deposit)),
                    keep_set=keep_set,
                    shelving_plan=(identity,),
                )
        if not self._home_knowledge_current:
            return PhysicalHomeVisitRequest(HomeVisitKind.SCAN, "home-scan")
        return PhysicalHomeVisitRequest(HomeVisitKind.RECOVERY, "home-recovery")

    def _opening_q34_active(self, snapshot: Snapshot) -> bool:
        """Whether the fresh-character Q34-first contract still owns town.

        A character the contract released (``quest_opening_readiness.RELEASED``: an
        acceptance requirement the opening cannot buy) is in the ordinary town."""
        if (
            q34_opening_released(self)
            or not snapshot.in_town
            or snapshot.town_id not in {-1, 0}
            or snapshot.player.class_id < 0
        ):
            return False
        quest = self._known_fixed_quests(snapshot).get(34)
        if (
            quest is None
            or quest.status not in {QUEST_STATUS_UNTAKEN, QUEST_STATUS_TAKEN}
            or (
                quest.status == QUEST_STATUS_UNTAKEN
                and (
                    snapshot.player.level != 1
                    or not self._fixed_quest_is_offered(snapshot, 34)
                )
            )
            or any(
                candidate.fixed
                and candidate.status == QUEST_STATUS_TAKEN
                and candidate.id != 34
                and candidate.id not in WIN_QUEST_IDS
                and not self.fixed_quest_skipped(candidate.id)
                for candidate in snapshot.quests.values()
            )
        ):
            return False
        return self.approved_quest_strategy(34) is not None

    def _opening_q34_town_key(
        self, snapshot: Snapshot, hostiles: list[MonsterState]
    ) -> str | None:
        """Give the accepted Q34 opening sole non-emergency town ownership."""
        if snapshot.store is not None and self._opening_q1_active(snapshot):
            return self._opening_q1_store_key(snapshot)
        opening = self._opening_q1_town_key(snapshot, hostiles)
        if opening is not None:
            return opening
        # The reward of a quest just handed over lies on this town level only
        # (wild.cpp wilderness_gen): pick it up before the class sequences
        # below can leave the town (#47 D62).
        from hengbot import town_quest_reward
        reward = town_quest_reward.town_key(self, snapshot, hostiles)
        if reward is not None:
            return reward
        # The class sequences that travel wait while the report or the
        # pickup holds the town; the room-making owners take the board.  So
        # they do while the Black Market's *Destruction* staff waits for its
        # fund and purchase (owner 2026-11-15 「その訪問中に購入まで遂行する」).
        # So they do while the Home relief walks a ware of this town to its store or takes it
        # (home_cap ``ware_goes_on``; n1-c life-259 2027-01-01 18:57:34).
        from hengbot import bm_destruction_fund, home_cap
        # The staff's fund holds the town only while it can pay now, or while no town errand's
        # trip stands away from its origin: an errand that can finish there comes before raising
        # the fund (supervisor 2026-12-20, town-errand-trips-1220; n1-a life-550 at Morivant).
        fund_holds = (bm_destruction_fund.holds_town_for_staff(self, snapshot)
                      and (bm_destruction_fund.pays_now(self, snapshot)
                           or not self._cross_town_trip_holds_town(snapshot)))
        if (not town_quest_reward.holds_town(self, snapshot)
                and not fund_holds
                and not home_cap.ware_goes_on(self, snapshot)):
            # Owner 2026-11-07 「次に町へ戻った時」: the Zul trip comes before the
            # other town errands, and holds the board while it is under way.
            from hengbot import zul_trip
            zul = zul_trip.town_key(self, snapshot, hostiles)
            if zul is not None:
                return zul
            # Started at the recall read, when the sequences below had nothing to
            # do; away from the Outpost they would take it straight back.
            from hengbot import armor_smith
            smith_trip = armor_smith.trip_key(self, snapshot)
            if smith_trip is not None:
                return smith_trip
            # Owner 2026-11-10 「資金に余裕があるとき魔法棒を塔でチャージする」.
            from hengbot import wand_tower_recharge
            wand_trip = wand_tower_recharge.trip_key(self, snapshot)
            if wand_trip is not None:
                return wand_trip
            from hengbot import arena
            arena_trip = arena.trip_key(self, snapshot)
            if arena_trip is not None:
                return arena_trip
            from hengbot import me_staff_sequence
            staff_sequence = me_staff_sequence.town_key(self, snapshot, hostiles)
            if staff_sequence is not None:
                return staff_sequence
            from hengbot import q2_tower_recharge
            tower_recharge = q2_tower_recharge.town_key(self, snapshot, hostiles)
            if tower_recharge is not None:
                return tower_recharge
        from hengbot import me_powerful_activation
        powerful = me_powerful_activation.town_key(self, snapshot, hostiles)
        if powerful is not None:
            return powerful
        if not self._opening_q34_active(snapshot):
            return None

        absorb = absorb_key(self, snapshot, hostiles)
        if absorb is not None:
            return absorb

        if (self._town_blocked_reason or "").startswith(
            "equipment-transaction:withdraw-item-unobserved:"
        ):
            self._abandon_blocked_equipment_transaction(snapshot)
        if self._equipment_transaction_owned_items:
            return self._equipment_transaction_town_owner_key(snapshot) or WAIT_KEY
        if self._equipment_transaction_session is not None:
            return self._equipment_transaction_town_key(snapshot) or WAIT_KEY

        if not any(item.slot == "main_hand" for item in snapshot.equipment):
            weapon = self._first_item(
                snapshot,
                lambda item: item.is_equipment
                and item.is_melee_weapon
                and item.known
                and not item.is_cursed
                and not item.is_broken
                and not self._blocks_teleport(item),
            )
            if weapon is not None:
                self.last_reason = "opening-q34:rearm"
                return self._wield_weapon_key(snapshot, weapon)

        restore_weapon = self._town_restore_weapon_key(snapshot)
        if restore_weapon is not None:
            return restore_weapon

        claims_active = self._town_claims_active(snapshot)
        if not claims_active:
            self._town_terminal_transitions(snapshot)
        if claims_active:
            step = self._shopping_approach_step(
                snapshot, router_plan_stop=True
            )
            if step is not None:
                self.last_reason = "shop:approach"
                return self._shopping_approach_key(snapshot, step, "shop:travel")

        readiness_before = self._fixed_quest_readiness
        # This direct call has no entry: the fixed-quest terminals' shared
        # verdict (the cross-town shopping hold) is asked here instead.
        fixed_quest = (
            self._fixed_quest_key(snapshot, hostiles)
            if verdict_quest_work(gather_quest_work(self, snapshot)).admitted
            else None)
        if fixed_quest is not None:
            return fixed_quest
        if (
            self._town_restock_wait_until is not None
            and snapshot.turn < self._town_restock_wait_until
        ):
            # The shared restock wait's key (policy_town._town_restock_wait_key):
            # one stay per decision posted ~90 identical decisions per wait
            # (n1-c life-101, 2026-11-02 03:38: the viewer's stall stop).
            self.last_reason = self._restock_wait_reason(snapshot)
            return RESTOCK_WAIT_MACRO
        # A false readiness verdict evaluated by this decision is work, not an
        # idle state.  The opening remains the sole owner: try its bounded shop
        # route regardless of whether the fundraising latch can start, then
        # expose the CLI-visible terminal only when neither route can advance.
        readiness = (
            self._fixed_quest_readiness
            if self._fixed_quest_readiness is not readiness_before
            else {}
        )
        return q34_readiness_rejection_key(self, snapshot, hostiles, readiness)

    def _opening_q34_torch_shortage(self, snapshot: Snapshot) -> int:
        """Return the mandatory torch shortage for a fresh Outpost warrior."""
        if not self._opening_q34_active(snapshot):
            return 0
        profile = self.approved_quest_strategy(34)
        if profile is None:
            return 0
        required = int(
            profile.required_force.get("throwing_items", {}).get("lit_torch", 0)
        )
        return max(0, required - self._count_throwing_torches(snapshot))

    def _quest_launcher_ammo(
        self, snapshot: Snapshot, force: dict
    ) -> int | None:
        launcher = force.get("launcher")
        if not isinstance(launcher, dict):
            return None
        ammo = str(launcher.get("ammo", ""))
        if ammo == "equipped":
            equipped = self._equipped_launcher(snapshot)
            return equipped.ammo_tval if equipped is not None else None
        return QUEST_AMMO_TVALS.get(ammo)

    @staticmethod
    def _quest_uses_selected_launcher(force: dict) -> bool:
        launcher = force.get("launcher")
        return isinstance(launcher, dict) and launcher.get("ammo") == "equipped"

    def _quest_launcher_meets_force(
        self,
        item: InventoryItem | StoreItem | None,
        force: dict,
        snapshot: Snapshot | None = None,
        *,
        require_carried_ammo: bool = False,
    ) -> bool:
        if item is None or item.tval != TVAL_BOW or item.ammo_tval is None:
            return False
        launcher = force.get("launcher")
        if not isinstance(launcher, dict):
            return False
        required_ammo = self._quest_launcher_ammo_from_item_or_force(item, force)
        ammo_matches = (
            self._quest_uses_selected_launcher(force)
            or item.ammo_tval == required_ammo
        )
        measured_damage = (
            self._quest_launcher_average_damage(
                snapshot,
                item,
                require_carried_ammo=require_carried_ammo,
                rounds=self._quest_launcher_rounds(force),
            )
            if snapshot is not None
            else self._launcher_average_damage(item)
        )
        return ammo_matches and measured_damage >= float(
            launcher.get("min_average_damage", 0) or 0
        )

    @staticmethod
    def _quest_launcher_average_damage(
        snapshot: Snapshot,
        launcher: InventoryItem | StoreItem | None,
        *,
        require_carried_ammo: bool,
        rounds: int = AMMO_CARRY_TARGET,
    ) -> float:
        """The shot average over the carried quest rounds (power stack first).

        Owner 2026-11-03 「持つ99発の平均で25」: ``carried_average_damage``
        over the ``rounds`` the force carries; one strong bolt is not enough.
        """
        if launcher is None or launcher.sval not in LAUNCHER_PROPERTIES:
            return 0.0
        average = carried_average_damage(snapshot, launcher, rounds)
        if average is not None:
            return average
        return 0.0 if require_carried_ammo else launcher_average_damage(launcher)

    @staticmethod
    def _quest_launcher_rounds(force: dict) -> int:
        """The launcher rounds the force carries (its launcher_ammo count)."""
        throwing = force.get("throwing_items", {})
        rounds = throwing.get("launcher_ammo") if isinstance(throwing, dict) else None
        return int(rounds) if rounds else AMMO_CARRY_TARGET

    def _quest_launcher_ammo_from_item_or_force(
        self, item: InventoryItem | StoreItem | None, force: dict
    ) -> int | None:
        if self._quest_uses_selected_launcher(force):
            return item.ammo_tval if item is not None else None
        launcher = force.get("launcher")
        if not isinstance(launcher, dict):
            return None
        return QUEST_AMMO_TVALS.get(str(launcher.get("ammo", "")))

    @staticmethod
    def _is_lit_torch(item: InventoryItem | StoreItem) -> bool:
        """A torch the quest's ``lit_torch`` carry counts: one with light left.

        specific-object/torch.cpp is_active_torch: only a torch with fuel
        burns when thrown (torch_flags: TR_BRAND_FIRE, TR_KILL_UNDEAD,
        TR_THROW; throw-execution.cpp's 1d6).  The carry's item match and its
        count read this one predicate: n1-b life-396 2026-11-14 11:05 matched
        a burnt-out torch to the carry without counting it, so the retention
        allotted it one of the twenty in pack order and kept nineteen of the
        twenty bought (one Home deposit), while the count asked one more (one
        General Store buy), 41 buys and 47 deposits until the stage deadline.
        """
        return item.is_torch and item.fuel > 0

    def _quest_named_item_count(
        self, snapshot: Snapshot, category: str, name: str
    ) -> int:
        if category == "throwing_items":
            if name == "lit_torch":
                return sum(
                    it.count for it in snapshot.inventory if self._is_lit_torch(it)
                )
            tval = (
                self._equipped_launcher(snapshot).ammo_tval
                if name == "launcher_ammo"
                and self._equipped_launcher(snapshot) is not None
                else QUEST_AMMO_TVALS.get(name)
            )
            return sum(it.count for it in snapshot.inventory if it.tval == tval)
        if category == "required_scrolls":
            sval = QUEST_SCROLL_SVALS.get(name)
            return sum(
                it.count
                for it in snapshot.inventory
                if it.tval == TVAL_SCROLL and it.sval == sval and it.aware
            )
        if category == "required_potions":
            sval = QUEST_POTION_SVALS.get(name)
            return sum(
                it.count
                for it in snapshot.inventory
                if it.tval == TVAL_POTION and it.sval == sval and it.aware
            )
        if category == "utility_tools" and name == "wall_breach":
            # Owner 2026-10-31 「Q2の岩石溶解 - 回数を数える」: a qualifying
            # digger breaches the whole corridor; Stone to Mud charges count
            # one wall each (D33 n1-a life-422 entered with one charge and
            # waited at [7,47]).  The carry's unit is one breach: its required
            # 1 is one digger or Q2_BREACH_WALL_COUNT charges.
            items = (*snapshot.inventory, *snapshot.equipment)
            diggers = sum(
                it.count for it in items
                if it.is_digging_tool and self._is_quest_wall_breach_item(it)
            )
            charges = sum(
                it.charges for it in items
                if it.tval == TVAL_WAND and it.sval == SV_WAND_STONE_TO_MUD
                and self._is_quest_wall_breach_item(it)
            )
            # Owner 2026-10-31 「岩石溶解を取り込んでいるとき、クエストの魔法棒
            # 要求の代替にできる」: class 16's absorbed charges count alike.
            charges += replacing_charges(self, snapshot, Carry("utility_tools", "wall_breach"))
            return diggers + charges // Q2_BREACH_WALL_COUNT
        return 0

    def _quest_carry_count(
        self, snapshot: Snapshot, category: str, name: str, required: int
    ) -> int:
        """The carried count, or ``required`` when an absorbed power waives
        the carry (class 16, me_capability.REPLACES: owner 2026-10-31)."""
        if replaced_by_absorbed(self, snapshot, Carry(category, name)):
            return required
        return self._quest_named_item_count(snapshot, category, name)

    def _quest_light_key(self, snapshot: Snapshot, reason: str) -> str | None:
        """Cast class 16's absorbed Light, else read a carried Scroll of Light.

        Owner 2026-10-31 「クエスト内部で巻物要求のとき、代わりに杖で照らす」:
        where the quest reads a scroll, a charged absorbed Light lights the
        area instead (me_absorbed_substitutes).  Sets ``last_reason``.

        Owner 2026-11-22 「50F以降は使わない」 (the room light, me_powers ``_dark_room``):
        nothing on a DEEP_FLOOR_DEPTH floor.
        """
        if snapshot.dungeon_level >= DEEP_FLOOR_DEPTH:
            return None
        key = carry_cast_key(self, snapshot, "required_scrolls", "light")
        if key is not None:
            self.last_reason = reason + ABSORBED_CAST_SUFFIX
            return key
        light = self._first_item(
            snapshot,
            lambda item: item.tval == TVAL_SCROLL
            and item.sval == SV_SCROLL_LIGHT
            and item.aware,
        )
        if light is None:
            return None
        self.last_reason = reason
        return self._read_key(snapshot, light)

    def _quest_carry_status(
        self, snapshot: Snapshot, force: dict
    ) -> dict[str, dict[str, int | bool]]:
        # Owner 2026-11-18: the launcher and rounds the device charges leave (quest_ranged_force).
        force = quest_ranged_force.settled_force(self, snapshot, force)
        status: dict[str, dict[str, int | bool]] = {}
        launcher_ammo = self._quest_launcher_ammo(snapshot, force)
        launcher_required = isinstance(force.get("launcher"), dict)
        if launcher_required:
            launcher = self._equipped_launcher(snapshot)
            ready = self._quest_launcher_meets_force(
                launcher,
                force,
                snapshot,
                require_carried_ammo=True,
            )
            status["launcher"] = {
                "measured": int(ready), "required": 1, "ready": ready,
            }
            minimum_damage = float(
                force["launcher"].get("min_average_damage", 0) or 0
            )
            if minimum_damage > 0:
                measured_damage = self._quest_launcher_average_damage(
                    snapshot,
                    launcher,
                    require_carried_ammo=True,
                    rounds=self._quest_launcher_rounds(force),
                )
                status["launcher.average_damage"] = {
                    "measured": measured_damage,
                    "required": minimum_damage,
                    "ready": measured_damage >= minimum_damage,
                }
        for category in ("throwing_items", "required_scrolls", "required_potions", "utility_tools"):
            requirements = force.get(category, {})
            if not isinstance(requirements, dict):
                continue
            for name, value in requirements.items():
                required = int(value)
                if category == "throwing_items" and name == "launcher_ammo":
                    current = ammo_carry_plan(
                        snapshot, self._equipped_launcher(snapshot), required
                    ).carried_count
                else:
                    current = self._quest_carry_count(
                        snapshot, category, str(name), required
                    )
                status[f"{category}.{name}"] = {
                    "measured": current,
                    "required": required,
                    "ready": current >= required,
                }
        return status

    def _quest_carry_supplier_stores(
        self, snapshot: Snapshot, name: str
    ) -> tuple[int, ...]:
        """Declared suppliers, with the ammo errand's General Store fallback.

        Identical to ``_quest_carry_suppliers`` except for launcher ammunition
        when the current-town Weapon Smith page shows none affordable and the
        ammo errand (``_launcher_ammo_errand_store``) picks the General Store.
        """
        if name in QUEST_LAUNCHER_AMMO_CARRIES:
            launcher = self._equipped_launcher(snapshot)
            ammo_tval = (
                QUEST_AMMO_TVALS.get(name.partition(".")[2])
                if name != "throwing_items.launcher_ammo"
                else launcher.ammo_tval if launcher is not None else None
            )
            if (
                ammo_tval is not None
                and self._launcher_ammo_errand_store(snapshot, ammo_tval)
                == STORE_GENERAL
            ):
                return (STORE_GENERAL,)
        return self._quest_carry_suppliers(name)

    @staticmethod
    def _quest_carry_suppliers(name: str) -> tuple[int, ...]:
        if name == "throwing_items.lit_torch":
            return (STORE_GENERAL,)
        if name.startswith("launcher") or name.startswith("throwing_items."):
            return (STORE_WEAPON,)
        if name.startswith("required_scrolls."):
            return (STORE_ALCHEMIST,)
        if name == "required_potions.restore_exp":
            return (STORE_TEMPLE,)  # store/articles-on-sale.cpp
        if name == "required_potions.restore_str":
            return (STORE_ALCHEMIST,)
        if name == "utility_tools.wall_breach":
            return (STORE_BLACK, STORE_GENERAL)
        return ()

    def _quest_carry_obtainability(
        self,
        snapshot: Snapshot,
        strategy: StrategyProfile,
        name: str,
        status: dict[str, int | bool],
    ) -> SupplyStatus:
        """Mirror SupplyLedger's per-visit evidence for one quest carry entry."""
        stores = self._quest_carry_supplier_stores(snapshot, name)
        launcher_ammo = name in QUEST_LAUNCHER_AMMO_CARRIES
        obtainable = False
        if launcher_ammo and (
            not self._home_knowledge_current
            or not self._equipment_catalog.home_scan_complete
            or self._home_ammo_top_up(snapshot, include_deferred=True) is not None
        ):
            obtainable = True
        for current_supplier in stores:
            if obtainable:
                break
            if self._quest_carry_remembered_affordable(
                snapshot, strategy, name, current_supplier
            ):
                obtainable = True
            if obtainable:
                break
            if launcher_ammo:
                observation = self._town_supplier_stock_observations.get(
                    current_supplier
                )
                observed_this_visit = bool(
                    observation is not None
                    and observation[0] == self._effective_town_id(snapshot)
                    and observation[1] <= snapshot.turn
                    and snapshot.turn - observation[1]
                    < STORE_RESTOCK_WAIT_TURNS
                )
                if not observed_this_visit:
                    obtainable = True
                    break
                continue
            if current_supplier not in self._town_store_attempted:
                obtainable = True
                break
        if (
            name == "throwing_items.lit_torch"
            and self._home_procurement_candidate(
                (TVAL_LITE, SV_LITE_TORCH)
            ) is not None
        ):
            obtainable = True
        if name == "utility_tools.wall_breach" and spare_gear.home_breach_digger(self) is not None:
            obtainable = True
        return SupplyStatus(
            name,
            int(status["measured"]),
            int(status["required"]),
            int(status["required"]),
            obtainable,
            stores,
        )

    def _quest_carry_remembered_affordable(
        self,
        snapshot: Snapshot,
        strategy: StrategyProfile,
        name: str,
        store_type: int,
    ) -> bool:
        """Return whether a remembered supplier page can satisfy one carry."""
        page = self._town_supplier_stock.get(store_type)
        if snapshot.store is not None and snapshot.store.store_type == store_type:
            page = snapshot.store
        if page is None:
            return False
        if (
            name == "launcher.average_damage"
            and self._quest_damage_ammo_ware(
                snapshot, strategy.required_force, page
            ) is not None
        ):
            return True
        expected_target = (
            "launcher" if name.startswith("launcher") else name.partition(".")[2]
        )
        return any(
            item.price <= snapshot.player.gold
            and (target := self._quest_carry_target_for_item(
                snapshot, item, strategy.required_force
            )) is not None
            and target[0] == expected_target
            and (
                expected_target != "launcher_ammo"
                or (
                    is_plain_store_ammo(item)
                    and self._ammo_purchase_preserves_plan(snapshot, item)
                )
            )
            for item in page.items
        )

    def quest_potion_carried_for_strategy(self, snapshot: Snapshot, item) -> bool:
        """``item`` is a potion the strategy being prepared asks to carry."""
        strategy = self._carry_procurement_strategy(snapshot)
        return strategy is not None and item.tval == TVAL_POTION and any(
            item.sval == QUEST_POTION_SVALS.get(str(name)) and int(count) > 0
            for name, count in strategy.required_force.get("required_potions", {}).items())

    def _quest_carry_target_for_item(
        self, snapshot: Snapshot, item: InventoryItem | StoreItem, force: dict
    ) -> tuple[str, int, int] | None:
        force = quest_ranged_force.settled_force(self, snapshot, force)
        launcher_ammo = self._quest_launcher_ammo(snapshot, force)
        selected_launcher = self._quest_uses_selected_launcher(force)
        if item.tval == TVAL_BOW and (
            selected_launcher or item.ammo_tval == launcher_ammo
        ) and self._quest_launcher_meets_force(item, force, snapshot):
            equipped = self._equipped_launcher(snapshot)
            current = int(
                self._quest_launcher_meets_force(equipped, force, snapshot)
            )
            current += sum(
                it.count
                for it in snapshot.inventory
                if it.tval == TVAL_BOW
                and self._quest_launcher_meets_force(it, force, snapshot)
            )
            return "launcher", current, 1
        throwing = force.get("throwing_items", {})
        if isinstance(throwing, dict):
            for name, value in throwing.items():
                matches = (
                    self._is_lit_torch(item)
                    if name == "lit_torch"
                    else item.tval == (
                        launcher_ammo
                        if name == "launcher_ammo"
                        else QUEST_AMMO_TVALS.get(str(name))
                    )
                )
                if matches:
                    current = (
                        ammo_carry_plan(
                            snapshot,
                            self._equipped_launcher(snapshot),
                            int(value),
                        ).carried_count
                        if name == "launcher_ammo"
                        else self._quest_named_item_count(
                            snapshot, "throwing_items", str(name)
                        )
                    )
                    return str(name), current, int(value)
        scrolls = force.get("required_scrolls", {})
        if isinstance(scrolls, dict):
            for name, value in scrolls.items():
                if item.tval == TVAL_SCROLL and item.sval == QUEST_SCROLL_SVALS.get(
                    str(name)
                ):
                    if replaced_by_absorbed(self, snapshot, Carry("required_scrolls", str(name))):
                        # 「光の巻物→購入を抑制」: a waived carry claims no
                        # scroll (no purchase, Home withdrawal or reservation).
                        return None
                    return str(name), self._quest_named_item_count(
                        snapshot, "required_scrolls", str(name)
                    ), int(value)
        potions = force.get("required_potions", {})
        for name, value in potions.items():
            if item.tval == TVAL_POTION and item.sval == QUEST_POTION_SVALS.get(str(name)):
                return str(name), self._quest_named_item_count(
                    snapshot, "required_potions", str(name)
                ), int(value)
        tools = force.get("utility_tools", {})
        if (
            isinstance(tools, dict)
            and "wall_breach" in tools
            and self._is_quest_wall_breach_item(item)
        ):
            return "wall_breach", self._quest_named_item_count(
                snapshot, "utility_tools", "wall_breach"
            ), int(tools["wall_breach"])
        return None

    @claims(ClaimOwner.QUEST_REQUEST)
    def _quest_sweep_pack_space_key(
        self, snapshot: Snapshot, floor_grid: GridState
    ) -> str | None:
        """Resolve a full pack before fixed-quest floor pickup.

        A loose light is not worth destroying an already-carried item for.  Mark
        that cell deferred so the sweep can continue.  For other loot, reuse the
        verified disposal path; if no carried item is safely disposable, defer
        the cell rather than retrying an impossible ``g`` forever.
        """
        if len(snapshot.inventory) < PACK_CAPACITY:
            return None
        if floor_grid.object_tvals and all(
            tval == TVAL_LITE for tval in floor_grid.object_tvals
        ):
            self._deferred_loot.add(floor_grid.position)
            self.last_reason = "quest:sweep:defer-full-pack-light"
            return WAIT_KEY
        destroy = self._full_pack_destroy_key(snapshot)
        if destroy is not None:
            self.last_reason = "quest:sweep:free-pack-slot"
            return destroy
        # Nothing carried is disposable yet — an all-unidentified pack hides its
        # junk. The standalone pack-pressure identify never runs mid-quest (the
        # quest sweep returns here before choose_key reaches it), so identify an
        # unknown in place: the disposal path can then judge it and free a slot
        # on a later pass instead of abandoning collectible quest loot.
        identify = self._pack_pressure_identify_key(snapshot)
        if identify is not None:
            self.last_reason = "quest:sweep:identify"
            return identify
        self._deferred_loot.add(floor_grid.position)
        self.last_reason = "quest:sweep:defer-full-pack-loot"
        return WAIT_KEY

    @claims(ClaimOwner.TOWN_PLAN)
    def _quest_equipment_entry_allowed(
        self, snapshot: Snapshot, quest_id: int
    ) -> bool:
        """Apply only the equipment boundary to a fixed quest entered on foot."""
        if (
            self._morivant_full_identify is not None
            and self._morivant_full_identify.temporary_deposits
        ):
            return False
        if ((quest_id == 34 and self._opening_q34_active(snapshot))
                or (quest_id == 1 and self._opening_q1_active(snapshot))):
            ready = self._evaluate_fixed_quest_readiness(
                snapshot, quest_id, require_target_town=True
            )
            if not ready:
                reason = self._fixed_quest_readiness.get("reason", "unready")
                self.last_reason = f"quest:readiness:{reason}"
            return ready
        if quest_force_rows.departure_speed_short(self, snapshot, quest_id):
            self.last_reason = SPEED_DEPARTURE_REFUSED_REASON
            return False
        info = self._quest_knowledge.get(quest_id)
        quest = snapshot.quests.get(quest_id)
        depth = max(1, info.level if info is not None else quest.level if quest is not None else 1)
        if self._equipment_departure_ready(snapshot, destination_depth=depth):
            return True
        self._departure_block = self._departure_block_state(snapshot)
        self._departure_block_sequence = self._decision_sequence
        if not self._departure_block.get("failed"):
            self._departure_block["failed"] = ["equipment_departure_ready"]
        if self._town_blocked_reason is None:
            self._town_blocked_reason = "equipment-departure-incomplete"
        return False

    def _quest_entry_step_admitted(
        self, snapshot: Snapshot, quest_id: int, onto_entrance: bool
    ) -> bool:
        """A step of the walk to a fixed quest's entrance: the entry's own admission
        (``_quest_equipment_entry_allowed``) on every step, not only the step onto the entrance.

        n1-b life-415 2026-11-22 14:36 (loop-detected in the Outpost): Q18 taken, its entry
        refused for the absorbed Speed's charges (quest:readiness:speed), which no walk changes.
        Asked only on the step onto the entrance, the refusal handed that one board to the shops
        and their walk away, the walk to the entrance won every other board, and the two
        alternated across the town.  The opening Q1 and Q34 keep their readiness to the step onto
        the entrance: it is not rebuilt while the taken quest is walked to
        (test_opening_route_r3_recorded)."""
        opening = ((quest_id == 34 and self._opening_q34_active(snapshot))
                   or (quest_id == 1 and self._opening_q1_active(snapshot)))
        if opening and not onto_entrance:
            return True
        return self._quest_equipment_entry_allowed(snapshot, quest_id)

    def _request_priority_body_rearm(self, snapshot: Snapshot) -> None:
        """Ask the shared selector to resolve body armour with the whole kit."""
        if (
            not snapshot.in_town or snapshot.player.class_id not in EQUIPMENT_CLASS_PROFILES or self._equipment_transaction_session is not None or (self._validated_character_calibration(snapshot) is None) or (not self._equipment_catalog.home_scan_complete) or (not self._home_knowledge_current)
        ):
            return
        if current_loadout(self._equipment_catalog.items).item_at(SLOT_BODY) is not None:
            return
        if not any(
            owned.origin in {"pack", "home"}
            and slot_for(owned.item) == SLOT_BODY
            and owned.exploration_legal
            for owned in self._equipment_catalog.items
        ):
            return
        self._prepare_equipment_optimization(snapshot)

    def _conquest_departure_ready(self, snapshot: Snapshot) -> bool:
        """Apply the ordinary recall departure gate, independent of fundraising."""
        with self._outside_fundraising():
            return self._town_departure_ready(snapshot) and self._combat_weapon_ready(
                snapshot
            )

    @claims(ClaimOwner.HOME_VISIT)
    def _morivant_home_item_key(self, snapshot: Snapshot) -> str | None:
        """Run the expedition's Home withdrawals and bounded restore ledger."""
        expedition = self._morivant_full_identify
        store = snapshot.store
        if (
            expedition is None
            or store is None
            or store.store_type != STORE_HOME
            or expedition.phase not in {"prepare-home", "return-home", "restore-home"}
        ):
            return None

        inflight = expedition.home_inflight
        if inflight is not None:
            action, signature, count, before_count = inflight
            after_count = self._inventory_signature_count(snapshot, signature)
            succeeded = after_count < before_count if action == "deposit" else after_count > before_count
            if succeeded:
                if action == "deposit":
                    expedition.temporary_deposits.append((signature, count))
                elif expedition.phase == "prepare-home":
                    if signature in self._home_pending_batch:
                        self._home_pending_batch.remove(signature)
                else:
                    restored_index = next(
                        (
                            index for index, entry
                            in enumerate(expedition.temporary_deposits)
                            if entry[0] == signature
                        ),
                        None,
                    )
                    if restored_index is not None:
                        expedition.temporary_deposits.pop(restored_index)
                expedition.home_inflight = None
                expedition.home_failures.pop((action, signature), None)
                expedition.seen_home_pages.clear()
            else:
                failure = (action, signature)
                expedition.home_failures[failure] += 1
                if expedition.home_failures[failure] < STORE_STUCK_LIMIT:
                    if action == "deposit":
                        carried = self._first_item(
                            snapshot,
                            lambda item: self._item_signature(item) == signature,
                        )
                        if carried is not None:
                            self.last_reason = "home:morivant-retry-temporary-deposit"
                            return self._home_deposit_key(
                                snapshot, carried, forced_count=count
                            )
                    else:
                        ware = next(
                            (
                                item for item in store.items
                                if self._item_signature(item) == signature
                            ),
                            None,
                        )
                        if ware is not None:
                            self._home_pending_item = signature
                            self._home_pending_quantity = count
                            expedition.home_inflight = None
                            self.last_reason = "home:morivant-withdraw-failed"
                            return LEAVE_STORE_KEY
                expedition.home_inflight = None
                if action == "withdraw" and expedition.phase == "prepare-home":
                    if signature in self._home_pending_batch:
                        self._home_pending_batch.remove(signature)
                    self.last_reason = "home:morivant-target-unavailable"
                elif action == "withdraw":
                    dropped_index = next(
                        (
                            index for index, entry
                            in enumerate(expedition.temporary_deposits)
                            if entry[0] == signature
                        ),
                        None,
                    )
                    if dropped_index is not None:
                        expedition.temporary_deposits.pop(dropped_index)
                    self.last_reason = "home:morivant-ledger-drop-unavailable"
                else:
                    self.last_reason = "home:morivant-space-deposit-rejected"
                    self._finish_morivant_full_identify()
                    return LEAVE_STORE_KEY

        if expedition.phase == "return-home":
            deposit = self._find_home_deposit(snapshot)
            if deposit is not None:
                return self._home_deposit_key(snapshot, deposit)
            expedition.phase = "restore-home"
            expedition.seen_home_pages.clear()

        if expedition.phase == "restore-home":
            if not expedition.temporary_deposits:
                self.last_reason = "home:morivant-ledger-restored"
                self._finish_morivant_full_identify()
                return LEAVE_STORE_KEY
            signature, count = expedition.temporary_deposits[0]
            ware = next(
                (item for item in store.items if self._item_signature(item) == signature),
                None,
            )
            if ware is not None and len(snapshot.inventory) < PACK_CAPACITY:
                expedition.home_inflight = (
                    "withdraw", signature, min(count, ware.count),
                    self._inventory_signature_count(snapshot, signature),
                )
                self.last_reason = "home:morivant-restore-temporary-deposit"
                quantity = min(count, ware.count)
                self._home_pending_item = signature
                self._home_pending_quantity = quantity
                return LEAVE_STORE_KEY

        if expedition.phase == "prepare-home":
            remaining = list(self._home_pending_batch)
            free_slots = PACK_CAPACITY - len(snapshot.inventory)
            if free_slots < len(remaining):
                protected = set(expedition.target_signatures)
                deposit = self._first_item(
                    snapshot,
                    lambda item: self._item_signature(item) not in protected
                    and self._retention_surplus(snapshot, item) == item.count,
                )
                if deposit is None:
                    deposit = self._first_item(
                        snapshot,
                        lambda item: self._item_signature(item) not in protected,
                    )
                if deposit is None:
                    self.last_reason = "home:morivant-no-space-source"
                    self._finish_morivant_full_identify()
                    return LEAVE_STORE_KEY
                signature = self._item_signature(deposit)
                expedition.home_inflight = (
                    "deposit", signature, deposit.count,
                    self._inventory_signature_count(snapshot, signature),
                )
                self.last_reason = "home:morivant-temporary-deposit"
                return self._home_deposit_key(
                    snapshot, deposit, forced_count=deposit.count
                )
            if not remaining:
                expedition.phase = "travel"
                expedition.seen_home_pages.clear()
                self._home_candidate_waiting = False
                self.last_reason = "home:morivant-targets-withdrawn"
                return LEAVE_STORE_KEY
            signature = remaining[0]
            ware = next(
                (item for item in store.items if self._item_signature(item) == signature),
                None,
            )
            if ware is not None:
                expedition.home_inflight = (
                    "withdraw", signature, 1,
                    self._inventory_signature_count(snapshot, signature),
                )
                self._home_pending_item = signature
                self.last_reason = "home:queue-batch-withdraw"
                return LEAVE_STORE_KEY

        page = tuple(self._item_signature(item) for item in store.items)
        if page not in expedition.seen_home_pages:
            expedition.seen_home_pages.add(page)
            self.last_reason = "home:morivant-seek-page"
            return " "
        if expedition.phase == "restore-home":
            signature, _ = expedition.temporary_deposits.pop(0)
            reason = "no-space" if ware is not None else "missing"
            self.last_reason = (
                f"home:morivant-ledger-drop-{reason}:{signature[0]}"
            )
            expedition.seen_home_pages.clear()
            return WAIT_KEY
        self.last_reason = "home:morivant-target-page-missing"
        self._finish_morivant_full_identify()
        return LEAVE_STORE_KEY

    def _morivant_home_batch(self, snapshot: Snapshot, carried: list) -> list:
        """The Home pieces one Library trip takes: what the pack has room for and the spare gold pays,
        those worth their *Identify* first (best_case_gear ``worth_reading_first``), those an earlier trip did
        not read last.

        The whole backlog as one trip asks room for every piece (``prepare-home``) and ends without it:
        n1-a life-550 made no Library trip after 2026-12-21 08:27 while 95 owing pieces stood in its
        Home on 2026-12-25 (coordinator 2026-12-25 D2).  At least ``MORIVANT_FULL_IDENTIFY_THRESHOLD`` pieces: a full
        pack makes that room by its temporary deposits."""
        targets = self._home_full_identify_targets()
        if not targets:
            return []
        # The departure's survival purchases still to make come first; one of unknown price
        # refuses optional spending (``_required_departure_supply_reserve``).
        reserve = self._required_departure_supply_reserve(snapshot)
        if reserve is None:
            return []
        spare = snapshot.player.gold - 2 * TOWN_TELEPORT_COST - reserve
        paid = spare // MORIVANT_FULL_IDENTIFY_COST - len(carried)
        room = max(town_pack_budget.free_slots(snapshot)
                   - town_pack_budget.MIN_TERMINAL_FREE_PACK_SLOTS,
                   MORIVANT_FULL_IDENTIFY_THRESHOLD)
        tried = {signature for batch in self._morivant_full_identify_attempted
                 for signature in batch}
        ordered = sorted(best_case_gear.worth_reading_first(self, targets),
                         key=lambda item: self._item_signature(item) in tried)
        return ordered[:max(0, min(paid, room))]

    @claims(ClaimOwner.CROSS_TOWN)
    def _morivant_full_identify_key(self, snapshot: Snapshot) -> str | None:
        """Batch carried *Identify* work through Morivant's Library."""
        if (snapshot.in_town and self._defer_town_errand(
                "cross-town", "morivant-identify")):
            return None
        if not snapshot.in_town or snapshot.store is not None:
            self._offer_execution_no_step(
                producer="cross-town", work_id="morivant-full-identify",
                cause="town-route-context-unavailable",
            )
            return None
        targets = self._carried_full_identify_targets(snapshot)
        home_targets = self._morivant_home_batch(snapshot, targets)
        all_targets = [*targets, *home_targets]
        signatures = tuple(sorted(self._item_signature(item) for item in all_targets))
        expedition = self._morivant_full_identify
        if expedition is None:
            if (
                len(all_targets) < MORIVANT_FULL_IDENTIFY_THRESHOLD
                or (self._identification_need != "full" and not home_targets)
                or signatures in self._morivant_full_identify_attempted
                or self._carried_identification_source(snapshot, full=True) is not None
                or snapshot.visited_town_ids is None
                or MORIVANT_TOWN_ID not in snapshot.visited_town_ids
                or snapshot.player.gold
                < MORIVANT_FULL_IDENTIFY_COST + 2 * TOWN_TELEPORT_COST
            ):
                self._offer_execution_no_step(
                    producer="cross-town", work_id="morivant-full-identify",
                    cause="expedition-not-actionable",
                )
                return None
            home_signatures = tuple(
                sorted(self._item_signature(item) for item in home_targets)
            )
            expedition = MorivantFullIdentifyExpedition(
                self._effective_town_id(snapshot),
                signatures,
                home_target_signatures=home_signatures,
                phase="prepare-home" if home_signatures else "travel",
            )
            self._morivant_full_identify = expedition
            if home_signatures:
                self._home_pending_batch.extend(
                    signature for signature in home_signatures
                    if signature not in self._home_pending_batch
                )
                self._home_candidate_waiting = True
                self._identification_need = None

        if expedition.phase in {"prepare-home", "return-home", "restore-home"}:
            self._offer_execution(
                None, producer="cross-town", work_id="morivant-full-identify",
                next_step="home.resume-identification-handoff",
                arguments=(expedition.phase,),
                expected_effect="home-work-completed",
                continuation="morivant-full-identify.resume",
            )
            return None

        current = self._effective_town_id(snapshot)
        if current != MORIVANT_TOWN_ID:
            if expedition.returning and current == expedition.origin_town_id:
                if expedition.temporary_deposits or expedition.home_target_signatures:
                    expedition.phase = "return-home"
                    self._home_candidate_waiting = True
                    self._rearm_town_store_for_new_work(STORE_HOME)
                    self._offer_execution(
                        None, producer="cross-town",
                        work_id="morivant-full-identify",
                        next_step="home.resume-identification-handoff",
                        arguments=("return-home",),
                        expected_effect="home-work-completed",
                        continuation="morivant-full-identify.resume",
                    )
                    return None
                self._finish_morivant_full_identify()
                self._offer_execution_done(
                    producer="cross-town", work_id="morivant-full-identify",
                    evidence="expedition-complete",
                )
                return None
            destination = (
                expedition.origin_town_id
                if expedition.returning
                else MORIVANT_TOWN_ID
            )
            key = self._town_teleport_key(snapshot, destination, producer="cross-town", reason="town:morivant-full-identify")
            if key is not None:
                self.last_reason = f"town:morivant-full-identify:travel-{destination}"
                self._adopt_decision_goal()
                self._offer_execution(
                    key, producer="cross-town",
                    work_id=f"morivant-full-identify:travel:{destination}",
                    next_step="cross-town.travel",
                    arguments=(destination,),
                    expected_effect=f"arrive-town:{destination}",
                )
                return key
            # A missing Inn route is terminal for this attempt, not a departure
            # claim.  Preserve today's deferral behavior and never spin here.
            self._finish_morivant_full_identify()
            self._offer_execution_no_step(
                producer="cross-town", work_id="morivant-full-identify",
                cause="inn-route-unavailable",
            )
            return None

        affordable = max(
            0,
            (snapshot.player.gold - TOWN_TELEPORT_COST)
            // MORIVANT_FULL_IDENTIFY_COST,
        )
        chosen = targets[:affordable]
        if chosen:
            library_pos = (
                self._town_map.building_position(MORIVANT_LIBRARY_BUILDING_TYPE)
                if self._town_map_active(snapshot)
                else None
            )
            self._claim_target_capture = []
            try:
                step = self._nearest_goal_step(
                    snapshot,
                    lambda grid: grid.building_type
                    == MORIVANT_LIBRARY_BUILDING_TYPE,
                )
            finally:
                step_target = self._take_claim_target()
            if step is None and library_pos is not None:
                step = self._town_map_goal_step(snapshot, library_pos)
            if step is not None:
                enters = step == library_pos or (
                    snapshot.grid_at(step) is not None
                    and snapshot.grid_at(step).building_type
                    == MORIVANT_LIBRARY_BUILDING_TYPE
                )
                self.last_reason = "town:morivant-full-identify:library"
                self._declare_reach(library_pos if library_pos is not None else step_target)
                if enters:
                    selectors = "".join(
                        "a"
                        + (
                            item.slot
                            if item in snapshot.inventory
                            else "/" + EQUIPMENT_SLOT_KEY[item.slot]
                        )
                        + BUILDING_IDENTIFY_DISMISS_SUFFIX
                        for item in chosen
                    )
                    key = self._step_toward(
                        snapshot, step, tail=selectors + LEAVE_STORE_KEY
                    )
                    if key is not None:
                        self._offer_execution(
                            key, producer="cross-town",
                            work_id="morivant-full-identify:library",
                            next_step="library.identify-batch",
                            arguments=(len(chosen),),
                            expected_effect="items-fully-identified",
                        )
                    else:
                        self._offer_execution_no_step(
                            producer="cross-town",
                            work_id="morivant-full-identify:library",
                            cause="library-entry-step-unavailable",
                        )
                    return key
                # The game's travel to the Library's side (town_travel), else
                # the single step; either is the expedition's library route.
                key = town_travel.building_key(
                    self, snapshot, library_pos if library_pos is not None else step_target,
                    "town:morivant-full-identify:library",
                ) or self._step_toward(snapshot, step)
                if key is not None:
                    self._offer_execution(
                        key, producer="cross-town",
                        work_id="morivant-full-identify:library-route",
                        next_step="library.approach",
                        expected_effect="library-reached",
                    )
                else:
                    self._offer_execution_no_step(
                        producer="cross-town",
                        work_id="morivant-full-identify:library-route",
                        cause="library-approach-step-unavailable",
                    )
                return key

        # No affordable/remaining target or no Library route: return home if
        # possible; otherwise resolve this optional attempt immediately.
        if current != expedition.origin_town_id:
            expedition.returning = True
            key = self._town_teleport_key(snapshot, expedition.origin_town_id, producer="cross-town", reason="town:morivant-full-identify")
            if key is not None:
                self.last_reason = "town:morivant-full-identify:return"
                self._adopt_decision_goal()
                self._offer_execution(
                    key, producer="cross-town",
                    work_id=f"morivant-full-identify:return:{expedition.origin_town_id}",
                    next_step="cross-town.travel",
                    arguments=(expedition.origin_town_id,),
                    expected_effect=f"arrive-town:{expedition.origin_town_id}",
                )
                return key
        self._finish_morivant_full_identify()
        self._offer_execution_no_step(
            producer="cross-town", work_id="morivant-full-identify",
            cause="expedition-ended-without-route",
        )
        return None

    @staticmethod
    def _quest_launcher_quality(
        item: InventoryItem | StoreItem,
    ) -> tuple[int, int, int, int, int, int]:
        return (
            int(item.is_artifact),
            int(item.is_ego),
            item.to_h + item.to_d,
            item.to_d,
            item.to_h,
            item.pval,
        )

    def _quest_carry_purchase(
        self, snapshot: Snapshot, profile: StrategyProfile
    ) -> StoreItem | None:
        store = snapshot.store
        if store is None:
            return None
        force = profile.required_force
        tools = force.get("utility_tools", {})
        if (
            isinstance(tools, dict)
            and int(tools.get("wall_breach", 0)) > 0
            and self._quest_named_item_count(
                snapshot, "utility_tools", "wall_breach"
            ) < int(tools["wall_breach"])
        ):
            breach = [
                item for item in store.items
                if item.price <= snapshot.player.gold
                and self._is_quest_wall_breach_item(item)
            ]
            if breach:
                return min(
                    breach,
                    key=lambda item: (
                        item.tval != TVAL_WAND,
                        -item.pval if item.is_digging_tool else 0,
                        item.price,
                        item.letter,
                    ),
                )
        damage_ammo = self._quest_damage_ammo_ware(snapshot, force, store)
        if damage_ammo is not None:
            return damage_ammo
        for item in store.items:
            if item.price > snapshot.player.gold:
                continue
            target = self._quest_carry_target_for_item(snapshot, item, force)
            if target is None:
                continue
            name, current, required = target
            if name == "launcher_ammo" and not (
                is_plain_store_ammo(item)
                and self._ammo_purchase_preserves_plan(snapshot, item)
            ):
                continue
            if (
                name == "launcher"
                and self._preferred_home_quest_launcher(snapshot, profile)
                is not None
            ):
                continue
            if current < required:
                return item
        return None

    def _quest_damage_ammo_ware(
        self, snapshot: Snapshot, force: dict, page: StoreState | None
    ) -> StoreItem | None:
        """The affordable ``page`` ammo that closes ``launcher.average_damage``.

        It must fit the pack: a free slot or a carried stack it merges into.
        """
        force = quest_ranged_force.settled_force(self, snapshot, force)
        launcher = self._equipped_launcher(snapshot)
        spec = force.get("launcher")
        if (
            page is None
            or not isinstance(spec, dict)
            or launcher is None
            or launcher.ammo_tval != self._quest_launcher_ammo(snapshot, force)
        ):
            return None
        pack_full = len(snapshot.inventory) >= PACK_CAPACITY

        def merge_slot(ware) -> str | None:
            return next((pack.slot for pack in snapshot.inventory
                         if self._store_item_stacks_with_inventory(pack, ware)), None)

        def bought(ware):
            # The quantity _purchase_quantity buys of a damage-ammo ware.
            count = min(ware.count, snapshot.player.gold // max(1, ware.price),
                        self._ammo_procurement_target(snapshot, ware))
            return with_bought(snapshot, ware, max(0, count), merge_slot(ware))

        wares = [
            ware for ware in page.items
            if ware.price <= snapshot.player.gold
            and (not pack_full or merge_slot(ware) is not None)
        ]
        return damage_ammo_purchase(
            snapshot, launcher, wares, float(spec.get("min_average_damage", 0) or 0),
            self._quest_launcher_rounds(force), bought,
        )

    def _unique_sale_tag(
        self, snapshot: Snapshot, intended: InventoryItem
    ) -> str | None:
        """Reuse an unambiguous numeric tag, or allocate a fresh one."""
        existing = next(
            (digit for digit in "0123456789"
             if self._item_has_sale_tag(intended, digit)),
            None,
        )
        if existing is not None and self._sale_tag_is_unique(
            snapshot, intended, existing
        ):
            return existing
        # The tag must pass _sale_tag_is_unique, which counts every pack
        # tag (a refused rival can still pass the game's tester), so a tag
        # on an item this store refuses is not free either.
        used = {
            digit
            for item in snapshot.inventory
            for digit in "0123456789"
            if self._item_has_sale_tag(item, digit)
        }
        return next((digit for digit in "0123456789" if digit not in used), None)

    @claims(ClaimOwner.FLOOR_LOOT)
    def _conquest_loot_key(self, snapshot: Snapshot) -> str | None:
        # After killing a dungeon's final guardian, sweep its floor for the drop
        # BEFORE any return trigger (even the emergency latch) recalls us out — the
        # user flagged that conquest rewards were being left behind. Reached only
        # after the survival / combat steps above, so the floor is already safe.
        if self._victory_loot_dungeon is None or snapshot.in_town:
            return None
        if snapshot.floor_key[0] != self._victory_loot_dungeon:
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
            pickup_reason="conquest:pickup",
            trigger_reason="conquest:trigger-autodestroy",
        )
        if current_loot is not None:
            return current_loot
        step = self._loot_step(snapshot)
        if step is not None:
            self.last_reason = "conquest:seek-loot"
            self._declare_reach(self._loot_target)
            return self._step_toward(snapshot, step)
        # Floor swept — release the latch so the normal return can proceed.
        # A conquered guardian floor has no progression goal left. Start the
        # return now instead of falling through to ordinary exploration.
        self._victory_loot_dungeon = None
        return_start.start(self, "conquest-complete")
        key = self._return_to_town_key(
            snapshot, self._strategic_hostiles(snapshot)
        )
        return_start.set_trigger(self, "conquest-complete")
        return key

    def _quest_never_move_races(self, profile: StrategyProfile) -> set[int]:
        # ``engage_never_move_races`` (QUEST_32): never-moving races the plan fights like any
        # other -- walked to, struck beside, shot when seen -- because its required resists
        # leave their touch and gaze nothing (owner 2026-11-19, quest_one_turn_kill).
        engaged = set(profile.engagement_plan.get("engage_never_move_races", ()))
        return {
            race_id for race_id in profile.priority_targets
            if (
                race_id not in engaged
                and (knowledge := self._monrace_knowledge.get(race_id)) is not None
                and "NEVER_MOVE" in knowledge.flags
            )
        }

    def _quest_strategy_emergency_hostiles(
        self,
        snapshot: Snapshot,
        profile: StrategyProfile,
        hostiles: list[MonsterState],
    ) -> list[MonsterState]:
        """Exclude only distant stationary enemies owned by the quest plan."""
        controlled = {
            race_id
            for race_id in self._quest_never_move_races(profile)
            if (
                (knowledge := self._monrace_knowledge.get(race_id)) is not None
                and knowledge.max_ranged_damage <= 0
                and not knowledge.can_summon
                and not knowledge.can_multiply
                and "TELE_TO" not in knowledge.abilities
            )
        }
        return [
            monster
            for monster in hostiles
            if monster.race_id not in controlled
            or snapshot.player.position.distance_to(monster.position) <= 1
        ]

    def _quest_strategy_may_leave_hold(
        self,
        snapshot: Snapshot,
        profile: StrategyProfile,
        hostiles: list[MonsterState],
        *,
        initial_hold_complete: bool,
        kept: bool = True,
    ) -> bool:
        """The verdict between the opening hold and the post-wave light (quest_hold_owner
        ``may_leave``, its table of owners by plan and phase).  ``kept``: the plan has a hold."""
        hold = (Position(*profile.engagement_plan["hold_position"])
                if kept and profile.engagement_plan.get("hold_position") is not None else None)
        return quest_hold_owner.may_leave(
            self, snapshot, profile, hostiles, hold=hold if kept else None,
            initial_hold_complete=initial_hold_complete, post_wave_phase_started=False)

    def _quest_final_target_position(
        self, profile: StrategyProfile, never_move_races: set[int]
    ) -> Position | None:
        info = self._quest_knowledge.get(profile.quest_id)
        battlefield = info.battlefield if info is not None else None
        if battlefield is None:
            return None
        mobile_priorities = [
            race_id for race_id in profile.priority_targets
            if race_id not in never_move_races
        ]
        for race_id in mobile_priorities:
            placement = next(
                (position for position, placed_race in battlefield.monster_placements
                 if placed_race == race_id),
                None,
            )
            if placement is not None:
                return Position(*placement)
        return None

    def _quest_profile_ammo(
        self, snapshot: Snapshot, profile: StrategyProfile
    ) -> InventoryItem | None:
        ammo_tval = self._quest_launcher_ammo(snapshot, profile.required_force)
        launcher = self._equipped_launcher(snapshot)
        if launcher is None or launcher.ammo_tval != ammo_tval:
            return None
        # The stack _quest_launcher_average_damage measured fires first.
        return power_ammo(snapshot, launcher)

    @claims(ClaimOwner.QUEST_SWEEP)
    def _q2_ranged_core_key(
        self,
        snapshot: Snapshot,
        profile: StrategyProfile,
        hostiles: list[MonsterState],
    ) -> str | None:
        if snapshot.player.blind or snapshot.player.confused:
            return None
        ammo = self._quest_profile_ammo(snapshot, profile)
        # Owner 2026-11-18 「魔道具術師は魔法道具の力で読む」: a Magic-Eater whose devices covered the
        # quest's rounds (quest_ranged_force) shoots its devices without a launcher.
        if ammo is None and snapshot.player.class_id != PLAYER_CLASS_MAGIC_EATER:
            return None
        ordered_races = (
            *profile.priority_targets,
            *sorted(
                {monster.race_id for monster in hostiles}
                - set(profile.priority_targets)
            ),
        )
        ordered_targets = [
            candidate
            for race_id in ordered_races
            for candidate in hostiles
            if candidate.race_id == race_id
        ]
        target = next(
            (
                candidate
                for race_id in ordered_races
                if (candidate := self._ranged_target(
                    snapshot,
                    [monster for monster in hostiles if monster.race_id == race_id],
                )) is not None
            ),
            None,
        )
        cursor_target = False
        if target is None:
            target = next(
                (
                    candidate
                    for candidate in ordered_targets
                    if 2
                    <= snapshot.player.position.distance_to(candidate.position)
                    <= RANGED_MAX_DISTANCE
                ),
                None,
            )
            cursor_target = target is not None
        if target is None:
            return None
        target_grid = snapshot.grid_at(target.position)
        light_key = (snapshot.floor_key, target.position)
        if (
            target_grid is not None
            and not target_grid.lit
            and light_key not in self._quest_light_attempted
        ):
            light = quest_light_areas.key(
                self,
                snapshot,
                profile,
                "quest-strategy:q2-light-area"
                if profile.quest_id == 2
                else "quest-strategy:ranged-light-area",
            )
            if light is not None:
                self._quest_light_attempted.add(light_key)
                return light
        # The Magic-Eater's absorbed power or carried attack wand when it out-damages the shot
        # (me_ranged_first, owner 2026-11-12), or in place of the launcher it does not carry.
        device = me_ranged_first.quest_device_key(self, snapshot, target, ammo)
        if device is not None:
            return device
        if ammo is None:
            return None
        self.last_reason = (
            "quest-strategy:q2-fire"
            if profile.quest_id == 2
            else "quest-strategy:ranged-fire"
        )
        if cursor_target:
            if self._ranged_target_guard_position != snapshot.player.position:
                self._ranged_target_guard_position = snapshot.player.position
                self._ranged_target_attempts.clear()
                self._ranged_target_signatures.clear()
            previous_hp = self._ranged_target_signatures.get(target.index)
            if previous_hp is not None:
                if target.hp < previous_hp:
                    self._ranged_target_attempts[target.index] = 0
                else:
                    self._ranged_target_attempts[target.index] = (
                        self._ranged_target_attempts.get(target.index, 0) + 1
                    )
            if (
                self._ranged_target_attempts.get(target.index, 0)
                >= RANGED_TARGET_FAILURE_LIMIT
            ):
                return None
            aim = self._offset_fire_aim(
                snapshot, target, allow_direct_cursor=True
            )
            if aim is None:
                # Detection can expose a monster which has no clear projectile
                # path. Do not enter target mode in that state: `*t` leaves the
                # fire command waiting for a direction and repeats forever.
                # Returning None lets the Q2 placement route move to a reviewed
                # ranged-vantage cell instead.
                return None
            self._ranged_target_signatures[target.index] = target.hp
            return (
                reserved_item_command(self, snapshot, "fire", ammo, suffix='*p' + self._cursor_delta_keys(snapshot.player.position, aim) + 't5\x1b')
            )
        return (
            reserved_item_command(self, snapshot, "fire", ammo, suffix=self._direction_key(snapshot.player.position, target.position))
        )

    @staticmethod
    def _q2_breach_corridor_open(snapshot: Snapshot) -> bool:
        return all(
            (grid := snapshot.grid_at(position)) is not None and grid.enterable
            for position in Q2_BREACH_CORRIDOR
        )

    @claims(ClaimOwner.QUEST_SWEEP)
    def _q2_encounter_key(
        self,
        snapshot: Snapshot,
        profile: StrategyProfile,
        hostiles: list[MonsterState],
        adjacent: list[MonsterState],
    ) -> str | None:
        # Leaving an engaged breeder cluster fails Q2.  Once launcher
        # ammunition is exhausted, suppress the generic swarm reset and let
        # the caller's normal adjacent-melee path finish the breeders.
        melee_commit = (
            adjacent
            and all(monster.can_multiply for monster in adjacent)
            and self._quest_profile_ammo(snapshot, profile) is None
        )
        dangerous_swarm = (
            len(adjacent) >= SWARM_COUNT
            and self._should_flee(snapshot, hostiles, adjacent)
        )
        if not melee_commit and dangerous_swarm and not (
            snapshot.player.blind or snapshot.player.confused
        ):
            teleport = self._find_teleport_scroll(snapshot)
            if teleport is not None:
                self.last_reason = "quest-strategy:q2-teleport-reset"
                return self._read_key(snapshot, teleport)
        present = {monster.race_id for monster in hostiles}
        for race_id in (Q2_WERERAT_RACE, Q2_WHITE_CROCODILE_RACE):
            if race_id in present and race_id not in self._q2_speed_attempted:
                self._q2_speed_attempted.add(race_id)
                # A failed cast re-arms nothing here: each race asks once.
                speed = speed_dose.key(self, snapshot, "quest-strategy:q2-quaff-speed")
                if speed is not None:
                    self._fixed_quest_speed_attempted = True
                    return speed
        return None

    def _q2_breach_key(
        self, snapshot: Snapshot, navigator: QuestFloorNavigator
    ) -> str | None:
        # The live floor can contain already-dissolved cells which are walls in
        # the quest definition. Feed those confirmations back into static Q2
        # routing before approaching the dedicated firing point.
        navigator.opened.update(
            position
            for position, grid in snapshot.grids.items()
            if grid.enterable
            and navigator.battlefield.terrain.get((position.y, position.x)) == "wall"
        )
        corridor = [
            (position, snapshot.grid_at(position))
            for position in Q2_BREACH_CORRIDOR
        ]
        if self._q2_breach_corridor_open(snapshot):
            navigator.opened.update(Q2_BREACH_CORRIDOR)
            self._q2_breach_complete = True
            return None

        # Tunnelling and stone-to-mud act on the first wall in the chosen
        # direction, not on the fixed far end of the corridor.  After each wall
        # opens, advance onto that cell before issuing the next command.  Staying
        # at the original firing point would target the newly opened floor and
        # repeat a zero-energy ``T2`` forever.
        breach_target = next(
            position
            for position, grid in corridor
            if grid is None or not grid.enterable
        )
        standing = Position(breach_target.y - 1, breach_target.x)
        if snapshot.player.position != standing:
            step = navigator.route_to_static_goals(
                snapshot.player.position, {standing}
            )
            if step is None:
                self.last_reason = "quest:blocked:q2-breach-route"
                return WAIT_KEY
            self.last_reason = "quest-strategy:q2-breach-approach"
            self._declare_reach(standing)
            return self._step_toward(snapshot, step)

        if self._q2_breach_attempts >= Q2_BREACH_ATTEMPT_LIMIT:
            self.last_reason = "quest:blocked:q2-breach-attempts"
            return WAIT_KEY
        direction = "2"
        # Stone to Mud only where it opens the breach (sealed_pocket ``opens``); a breach the
        # board does not show yet is aimed at as before.
        from hengbot import sealed_pocket  # import cycle
        breach = snapshot.grid_at(breach_target)
        melt_opens = (breach is None or not breach.known
                      or sealed_pocket.opens(self, snapshot, standing, breach_target))
        wand = self._stone_to_mud_wand(snapshot) if melt_opens else None
        if wand is not None:
            self._q2_breach_attempts += 1
            self.last_reason = "quest-strategy:q2-breach-wand"
            return reserved_item_command(self, snapshot, "wand", wand, suffix=direction)
        cast = (carry_cast_key(self, snapshot, "utility_tools", "wall_breach", direction)
                if melt_opens else None)
        if cast is not None:
            # The absorbed Stone to Mud aims where the wand would.
            self._q2_breach_attempts += 1
            self.last_reason = "quest-strategy:q2-breach-wand" + ABSORBED_CAST_SUFFIX
            return cast

        equipped = self._equipped_digging_tool(snapshot)
        wall = snapshot.grid_at(breach_target)
        if equipped is None or equipped.pval < Q2_BREACH_MIN_DIGGING:
            strong = self._first_item(
                snapshot,
                lambda item: item.is_digging_tool
                and item.pval >= Q2_BREACH_MIN_DIGGING
                and not self._equip_blocked_by_identification(item),
            )
            # Owner 2026-11-06 「見込み100回を超えたら掘らない」 (tunnel_feasibility).
            if strong is None or (
                wall is not None and tunnel_feasibility.not_dug(self, snapshot, wall, strong)
            ):
                self.last_reason = "quest:blocked:q2-breach-tool"
                return WAIT_KEY
            # The main hand is lent to the breach's digger (slot_lending ``q2-breach-digger``):
            # the re-arms return it to the target's weapon, nothing displaced is remembered.
            self.last_reason = "quest-strategy:q2-breach-wield"
            return self._equipment_wield(
                snapshot, "q2-breach-loadout", strong, "main_hand"
            )

        if wall is not None and tunnel_feasibility.not_dug(self, snapshot, wall):
            self.last_reason = "quest:blocked:q2-breach-tool"
            return WAIT_KEY
        self._q2_breach_attempts += 1
        self.last_reason = "quest-strategy:q2-breach-dig"
        return TUNNEL_KEY + direction

    def _quest_cell_confirmed_empty(
        self,
        snapshot: Snapshot,
        position: Position,
        *,
        race_id: int | None = None,
    ) -> bool:
        """Answer "is fixed-quest cell P confirmed empty?" for every quest site.

        The player's own grid holds no monster (one creature per grid), light
        or not.  Every other cell needs the shared live-sight certificate; an
        adjacent cell in the dark is not seen (player_can_see_bold needs torch
        light, perma-light or noctovision, not adjacency).
        """
        if position == snapshot.player.position:
            return True
        return self._player_can_see_empty_cell(
            snapshot, position, race_id=race_id
        )

    def _q2_cell_perceived(
        self, snapshot: Snapshot, position: Position
    ) -> bool:
        if snapshot.player.blind:
            return False
        grid = snapshot.grid_at(position)
        if grid is None or not grid.currently_observed:
            return False
        # Conservative approximation of the game's note_spot guard: noctovision
        # is not exposed on the wire, and allows_los is an extra terrain check.
        return grid.lit or grid.mnlt or (
            grid.in_view and grid.glow and not grid.mndk and grid.allows_los
        )

    def _q2_phase_key(
        self,
        snapshot: Snapshot,
        profile: StrategyProfile,
        navigator: QuestFloorNavigator,
    ) -> str | None:
        info = self._quest_knowledge.get(2)
        battlefield = info.battlefield if info is not None else None
        if battlefield is None:
            return None

        navigator.opened.update(
            position
            for position, grid in snapshot.grids.items()
            if grid.enterable
            and battlefield.terrain.get((position.y, position.x)) == "wall"
        )
        for position in Q2_BLUE_RECOVERY_CELLS:
            if self._q2_cell_perceived(snapshot, position):
                self._q2_blue_recovery_perceived.add(position)
        current_kind = battlefield.terrain.get(
            (snapshot.player.position.y, snapshot.player.position.x)
        )
        navigator.allow_diagonal = True
        navigator.allow_deep_water = (
            252 not in self._q2_cleared_races
            or current_kind == "deep_water"
        )

        placements_by_race: dict[int, list[Position]] = {}
        for raw_position, race_id in battlefield.monster_placements:
            placements_by_race.setdefault(race_id, []).append(Position(*raw_position))

        strategic_hostiles = quest_early_sweep.engaged(
            self, snapshot, profile, self._strategic_hostiles(snapshot)
        )
        visible_hostiles = [
            monster
            for monster in strategic_hostiles
            if monster.perception != "detected"
        ]
        uninterrupted_engagement = (
            self._visible_engagement_is_immobile_ranged_less(visible_hostiles)
        )
        if uninterrupted_engagement:
            ranged = self._q2_ranged_core_key(
                snapshot, profile, visible_hostiles
            )
            if ranged is not None:
                # Keep attacking from a usable firing cell.  Dry-ammo recovery
                # and a different target's static vantage set must not take this
                # decision away from the live engagement.
                return ranged
            adjacent_hostiles = [
                monster
                for monster in visible_hostiles
                if snapshot.player.position.distance_to(monster.position) <= 1
            ]
            if adjacent_hostiles and not snapshot.player.afraid and self._can_fight_in_dungeon(snapshot.floor_key[0]):
                return combat_answer.armed_blow_key(
                    self, snapshot, self._weakest(adjacent_hostiles), "quest-strategy:melee")

        def recover_dry_ammo() -> str | None:
            if self._q2_ammo_recovery_floor != snapshot.floor_key:
                return None
            ammo_tval = self._quest_launcher_ammo(
                snapshot, profile.required_force
            )
            if ammo_tval is None:
                self.last_reason = "quest:blocked:q2-launcher-missing"
                return WAIT_KEY
            visible_corpses = [
                monster.position
                for monster in self._strategic_hostiles(snapshot)
                if monster.race_id == 202
            ]
            corpse_sources = {
                *placements_by_race.get(202, []),
                *visible_corpses,
            }
            corpse_buffer = {
                position
                for position in (
                    Position(y, x) for y, x in battlefield.terrain
                )
                if any(
                    position.distance_to(source) <= 1
                    for source in corpse_sources
                )
            }
            recovery_goals = {
                grid.position
                for grid in snapshot.grids.values()
                if grid.object_count > 0
                and ammo_tval in grid.object_tvals
                and grid.enterable
                and grid.position not in corpse_buffer
            }
            here = snapshot.grid_at(snapshot.player.position)
            if snapshot.player.position in recovery_goals and here is not None:
                self.last_reason = (
                    "quest-strategy:q2-recover-dry-ammo-candidate"
                )
                if here.object_count > 1:
                    return PICKUP_KEY + ("a" * here.object_count)
                return PICKUP_KEY
            # The corpse buffer can make the static route alternate across the
            # edge of a live corpse-mass cluster without ever getting closer to
            # the spent ammunition.  Recovery outranks residual-hostile combat,
            # so repeating that route would prevent us from engaging the very
            # cluster blocking it.  Drop the floor latch and let the caller's
            # ranged-then-melee residual handling take ownership.
            if recovery_goals and self._is_oscillating():
                self._q2_ammo_recovery_floor = None
                return None
            step = navigator.route_to_static_goals(
                snapshot.player.position,
                recovery_goals,
                blocked=corpse_buffer,
            )
            if step is not None:
                self.last_reason = (
                    "quest-strategy:q2-recover-dry-ammo-candidate"
                )
                return self._step_toward(snapshot, step)
            if self._quest_profile_ammo(snapshot, profile) is not None:
                self._q2_ammo_recovery_floor = None
                return None
            self.last_reason = "quest:blocked:q2-ammo-exhausted"
            return WAIT_KEY

        ammo_recovery = recover_dry_ammo()
        if ammo_recovery is not None:
            return ammo_recovery

        # Multipliers can survive away from their initial cells.  Once one is
        # visible, the live monster position outranks stale placement progress;
        # walking back to the entrance hold lets the group multiply unchecked.
        residual_hostiles = [
            monster
            for monster in strategic_hostiles
            if monster.race_id in Q2_BREEDER_RACES
        ]
        if residual_hostiles:
            target = min(
                residual_hostiles,
                key=lambda monster: snapshot.player.position.distance_to(
                    monster.position
                ),
            )
            self._q2_breeder_last_seen = target.position
            self._q2_breeder_last_seen_floor = snapshot.floor_key
            # A firing vantage is useful only while compatible ammunition is
            # actually available.  On the live Sewer cleanup, the launcher
            # spent its last bolt before the corpse masses finished
            # multiplying.  The phase router then treated its current cell as
            # a valid vantage and waited forever while seven stationary
            # breeders remained visible.  With no ammunition, close to a free
            # edge cell, then bump the breeder directly to commit the melee.
            if self._quest_profile_ammo(snapshot, profile) is None:
                adjacent_breeders = [
                    monster
                    for monster in residual_hostiles
                    if snapshot.player.position.distance_to(monster.position) == 1
                ]
                if adjacent_breeders and self._can_fight_in_dungeon(snapshot.floor_key[0]):
                    melee_target = min(
                        adjacent_breeders,
                        key=lambda monster: snapshot.player.position.distance_to(
                            monster.position
                        ),
                    )
                    return combat_answer.armed_blow_key(
                        self, snapshot, melee_target, "quest-strategy:q2-melee-corpse-attack")
                occupied = {monster.position for monster in residual_hostiles}
                melee_goals = {
                    position
                    for position in (
                        Position(y, x) for y, x in battlefield.terrain
                    )
                    if position.distance_to(target.position) == 1
                    and navigator._static_walkable(position)
                    and position not in occupied
                }
                step = navigator.route_to_static_goals(
                    snapshot.player.position,
                    melee_goals,
                    blocked=occupied,
                )
                if step is not None:
                    self.last_reason = (
                        "quest-strategy:q2-close-residual-multiplier-no-ammo"
                    )
                    return self._step_toward(snapshot, step)
                if not self._can_fight_in_dungeon(snapshot.floor_key[0]):
                    return None
                return combat_answer.armed_blow_key(
                    self, snapshot, target, "quest-strategy:q2-close-residual-multiplier-no-ammo")
            # A live multiplier must be pursued from a firing lane, never by
            # routing onto its occupied cell.  The old exact-cell route walked
            # into adjacency whenever a transient LOS failure prevented the
            # ranged block above from firing.  On the live Sewer final patrol,
            # one gremlin then multiplied around the player, consumed fourteen
            # teleport resets, and forced a quest-failing recall.
            ranged_vantages = {
                position
                for position in navigator.ranged_vantage_goals(
                    target.position, RANGED_MAX_DISTANCE
                )
                if position.distance_to(target.position) >= 2
            }
            breeder_buffer = {
                position
                for position in (
                    Position(y, x) for y, x in battlefield.terrain
                )
                if any(
                    position.distance_to(monster.position) <= 1
                    for monster in residual_hostiles
                )
            }
            breeder_buffer.discard(snapshot.player.position)
            ranged_vantages.difference_update(breeder_buffer)
            # Of those, the cells whose shot reaches the most of them (n1-c life-181: the
            # nearest firing cell of each next corpse mass, three steps per two shots).
            firing_cells = quest_firing_cells.widest(
                self,
                snapshot,
                quest_firing_cells.usable(
                    self, snapshot, target.position, ranged_vantages
                ),
                residual_hostiles,
            )
            if snapshot.player.position in firing_cells:
                self.last_reason = "quest-strategy:q2-hold-residual-multiplier-vantage"
                return WAIT_KEY
            # Past what never moves if a way round exists, else as it stands.
            step = navigator.route_to_static_goals(
                snapshot.player.position,
                firing_cells,
                blocked=breeder_buffer | quest_firing_cells.touching_cells(
                    self, snapshot, (Position(y, x) for y, x in battlefield.terrain)
                ),
            ) or navigator.route_to_static_goals(
                snapshot.player.position,
                ranged_vantages - {snapshot.player.position},
                blocked=breeder_buffer,
            )
            if step is not None:
                self.last_reason = "quest-strategy:q2-approach-residual-multiplier"
                return self._step_toward(snapshot, step)
            self.last_reason = "quest:blocked:q2-residual-multiplier-vantage"
            return WAIT_KEY

        # Q2 progress lives in this process; the floor keeps one proof of it
        # through a restart.  The breach is dug only after the rats and the
        # gremlin, so a dug corridor proves those phases.  A known cell proves
        # nothing: a teleport shows the far side of the map before any phase
        # (n1-b life-316 at [13,60], with the worm's cell in view).  Everything
        # else runs again in the plan's order.
        if (
            self._q2_reconnect_recovery_floor == snapshot.floor_key
            and self._q2_breach_corridor_open(snapshot)
        ):
            self._q2_breach_complete = True
            self._q2_cleared_races.update({86, 153})

        # Illuminate the eastbound route immediately after the opening rats are
        # cleared. Waiting until the gremlin is visible is too late on this dark
        # floor, and one attempt per floor prevents consuming the whole reserve
        # if the read command is rejected.
        def light_after_opening() -> str | None:
            light_phase = (snapshot.floor_key, 153)
            in_cleared_opening_room = (
                snapshot.player.position.y <= 3
                and snapshot.player.position.x <= 7
            )
            if (
                86 not in self._q2_cleared_races
                and not in_cleared_opening_room
            ) or (
                153 in self._q2_cleared_races
                or light_phase in self._q2_phase_light_attempted
            ):
                return None
            light = quest_light_areas.key(
                self, snapshot, profile, "quest-strategy:q2-light-after-opening"
            )
            if light is not None:
                self._q2_phase_light_attempted.add(light_phase)
            return light

        opening_light = light_after_opening()
        if opening_light is not None:
            return opening_light

        if (
            Q2_BREEDER_RACES <= self._q2_cleared_races
            and snapshot.player.hp < snapshot.player.max_hp
            and not self._physical_hostiles(snapshot)
        ):
            self.last_reason = "quest-strategy:q2-rest-between-engagements"
            return REST_MACRO

        def route_phase_placements(
            race_id: int,
            placements: list[Position] | tuple[Position, ...],
            reason: str,
        ) -> str | None:
            phase_key = (snapshot.floor_key, race_id)
            prior_move = self._q2_phase_last_move
            if prior_move is not None and prior_move[:2] == phase_key:
                _, _, origin, destination = prior_move
                failure_key = (*phase_key, origin, destination)
                if snapshot.player.position == origin:
                    self._q2_phase_step_failures[failure_key] += 1
                    if self._q2_phase_step_failures[failure_key] >= 3:
                        self._q2_phase_blocked_steps.setdefault(
                            phase_key, set()
                        ).add(destination)
                else:
                    self._q2_phase_step_failures.pop(failure_key, None)
                self._q2_phase_last_move = None

            blocked_steps = self._q2_phase_blocked_steps.get(phase_key, set())

            def phase_step(step: Position) -> str:
                self._q2_phase_last_move = (
                    snapshot.floor_key,
                    race_id,
                    snapshot.player.position,
                    step,
                )
                return self._step_toward(snapshot, step)

            for placement in placements:
                grid = snapshot.grid_at(placement)
                ranged_vantages = navigator.ranged_vantage_goals(
                    placement, RANGED_MAX_DISTANCE
                )
                observation_goals = ranged_vantages or navigator.observation_goals(
                    placement, RANGED_MAX_DISTANCE
                )
                if (
                    grid is not None
                    and grid.known
                    and not grid.has_monster
                    and self._quest_cell_confirmed_empty(
                        snapshot, placement, race_id=race_id
                    )
                ):
                    self._q2_surveyed_placements.add(placement)
            unsurveyed = [
                placement for placement in placements
                if placement not in self._q2_surveyed_placements
            ]
            if not unsurveyed:
                return None

            for placement in unsurveyed:
                ranged_vantages = navigator.ranged_vantage_goals(
                    placement, RANGED_MAX_DISTANCE
                )
                placement_grid = snapshot.grid_at(placement)
                if (
                    snapshot.player.position in ranged_vantages
                    and (placement_grid is None or not placement_grid.in_view)
                ):
                    light_phase = (snapshot.floor_key, race_id, placement)
                    light = (
                        quest_light_areas.key(
                            self, snapshot, profile, f"quest-strategy:q2-light-phase-{race_id}"
                        )
                        if light_phase not in self._q2_phase_light_attempted
                        else None
                    )
                    if light is not None:
                        self._q2_phase_light_attempted.add(light_phase)
                        return light

            goals: set[Position] = set()
            for placement in unsurveyed:
                phase_prefix = (snapshot.floor_key, race_id, placement)
                if navigator._static_walkable(placement):
                    goals.add(placement)
                ranged_vantages = navigator.ranged_vantage_goals(
                    placement, RANGED_MAX_DISTANCE
                )
                observation_goals = navigator.observation_goals(
                    placement, RANGED_MAX_DISTANCE
                )
                candidate_goals = ranged_vantages | observation_goals
                if navigator._static_walkable(placement):
                    candidate_goals.add(placement)
                if snapshot.player.position in candidate_goals:
                    self._q2_phase_visited_goals.add(
                        (*phase_prefix, snapshot.player.position)
                    )
                goals.update(
                    goal
                    for goal in candidate_goals
                    if (*phase_prefix, goal) not in self._q2_phase_visited_goals
                )
            goals.discard(snapshot.player.position)

            for placement in unsurveyed:
                route_key = (snapshot.floor_key, race_id, placement)
                route_target = self._q2_phase_route_targets.get(route_key)
                if route_target is None:
                    continue
                if snapshot.player.position == route_target:
                    self._q2_phase_route_targets.pop(route_key, None)
                    continue
                step = navigator.route_to_static_goals(
                    snapshot.player.position,
                    {route_target},
                    blocked=blocked_steps,
                )
                if step is not None:
                    self.last_reason = reason
                    return phase_step(step)
                self._q2_phase_route_targets.pop(route_key, None)

            goal_distances = {
                goal: min(goal.distance_to(placement) for placement in unsurveyed)
                for goal in goals
            }
            for distance in sorted(set(goal_distances.values())):
                path = navigator.walk_path(
                    snapshot.player.position,
                    {goal for goal, rank in goal_distances.items() if rank == distance},
                    blocked=blocked_steps,
                )
                if len(path) > 1:
                    route_target = path[-1]
                    owner = min(
                        unsurveyed,
                        key=lambda placement: placement.distance_to(route_target),
                    )
                    self._q2_phase_route_targets[
                        (snapshot.floor_key, race_id, owner)
                    ] = route_target
                    self.last_reason = reason
                    return phase_step(path[1])
            # Every vantage is spent and a placement is still unseen (n1-b
            # life-338: the white crocodile's deep-water cell [19,11] beyond
            # light radius 1).  Light the room once from here, as the vantage
            # rung above does, before the phase waits.
            for placement in unsurveyed:
                light_phase = (snapshot.floor_key, race_id, placement)
                if light_phase in self._q2_phase_light_attempted:
                    continue
                light = quest_light_areas.key(
                    self, snapshot, profile, f"quest-strategy:q2-light-phase-{race_id}"
                )
                if light is not None:
                    self._q2_phase_light_attempted.add(light_phase)
                    return light
            self.last_reason = f"quest:blocked:{reason.removeprefix('quest-strategy:')}"
            return WAIT_KEY

        if (
            252 in self._q2_cleared_races
            and not self._q2_blue_recovery_complete
        ):
            recovery_region = {
                position: grid
                for position, grid in snapshot.grids.items()
                if position in Q2_BLUE_RECOVERY_CELLS
            }
            recovery_cells = {
                position
                for position, grid in recovery_region.items()
                if grid.object_count > 0
                and TVAL_BOLT in grid.object_tvals
            }
            if snapshot.player.position in recovery_cells:
                self.last_reason = "quest-strategy:q2-blue-recover-bolts"
                return PICKUP_KEY
            if recovery_cells:
                step = navigator.route_to_static_goals(
                    snapshot.player.position, recovery_cells
                )
                if step is None:
                    self.last_reason = "quest:blocked:q2-blue-recover-bolts"
                    return WAIT_KEY
                self.last_reason = "quest-strategy:q2-blue-recover-bolts"
                return self._step_toward(snapshot, step)
            if any(
                grid.object_count > 0 and not grid.object_tvals
                for grid in recovery_region.values()
            ):
                self.last_reason = "quest:blocked:q2-blue-recovery-unidentified-pile"
                return WAIT_KEY
            unperceived = {
                position
                for position, grid in recovery_region.items()
                if grid.enterable
                and position not in self._q2_blue_recovery_perceived
            }
            if unperceived:
                if snapshot.player.blind:
                    # Blindness is timed, and WAIT advances the game clock.
                    self.last_reason = "quest:blocked:q2-blue-recovery-blind"
                    return WAIT_KEY
                step = navigator.route_to_static_goals(
                    snapshot.player.position, unperceived
                )
                if step is not None:
                    self.last_reason = "quest-strategy:q2-blue-recovery-survey"
                    return self._step_toward(snapshot, step)
                self._q2_blue_recovery_complete = True
                self.last_reason = (
                    "quest-strategy:q2-blue-recovery-complete-unroutable"
                )
                return WAIT_KEY
            self._q2_blue_recovery_complete = True
            self.last_reason = "quest-strategy:q2-blue-recovery-complete"
            return WAIT_KEY

        if 252 in self._q2_cleared_races:
            for label, race_id, placements in Q2_POST_BLUE_SEQUENCE:
                action = route_phase_placements(
                    race_id,
                    placements,
                    f"quest-strategy:q2-post-blue-{label}",
                )
                if action is not None:
                    return action
                if all(
                    placement in self._q2_surveyed_placements
                    for _, phase_race, phase_placements in Q2_POST_BLUE_SEQUENCE
                    if phase_race == race_id
                    for placement in phase_placements
                ):
                    self._q2_cleared_races.add(race_id)

        breeder_target = self._q2_breeder_last_seen
        if (
            breeder_target is not None
            and self._q2_breeder_last_seen_floor == snapshot.floor_key
        ):
            target_grid = snapshot.grid_at(breeder_target)
            target_confirmed_clear = (
                target_grid is not None
                and target_grid.known
                and not target_grid.has_monster
                and self._quest_cell_confirmed_empty(snapshot, breeder_target)
            )
            if target_confirmed_clear:
                self._q2_breeder_last_seen = None
                self._q2_breeder_last_seen_floor = None
            else:
                step = navigator.route_to_static_goals(
                    snapshot.player.position, {breeder_target}
                )
                if step is not None:
                    self.last_reason = "quest-strategy:q2-breeder-recommit"
                    return self._step_toward(snapshot, step)
                # No walk leads there (a breeder last seen over deep water):
                # waiting cannot open one, so the plan's walk goes on.
                self._q2_breeder_last_seen = None
                self._q2_breeder_last_seen_floor = None

        for race_id in profile.priority_targets:
            if race_id == 252 and not self._q2_breach_complete:
                breach_action = self._q2_breach_key(snapshot, navigator)
                if breach_action is not None:
                    return breach_action
            if race_id in self._q2_cleared_races:
                continue
            if race_id == 252:
                if snapshot.player.position != Q2_BLUE_CONFIRM_POSITION:
                    step = navigator.route_to_static_goals(
                        snapshot.player.position, {Q2_BLUE_CONFIRM_POSITION}
                    )
                    if step is None:
                        self.last_reason = "quest:blocked:q2-blue-confirm-route"
                        return WAIT_KEY
                    self.last_reason = "quest-strategy:q2-blue-confirm-approach"
                    self._declare_reach(Q2_BLUE_CONFIRM_POSITION)
                    return self._step_toward(snapshot, step)
                self._q2_cleared_races.add(252)
                navigator.allow_deep_water = False
                self.last_reason = "quest-strategy:q2-blue-clear-confirmed"
                return WAIT_KEY
            placements = placements_by_race.get(race_id, [])
            phase_action = route_phase_placements(
                race_id, placements, f"quest-strategy:q2-phase-{race_id}"
            )
            if phase_action is None:
                self._q2_cleared_races.add(race_id)
                if race_id == 86:
                    opening_light = light_after_opening()
                    if opening_light is not None:
                        return opening_light
                continue
            return phase_action

        # A placement sweep is not proof that a multiplying race is gone: its
        # descendants may now be outside the original cell's view. Revisit the
        # confirmed breeding areas after the ordered Q2 route completes.
        for race_id in Q2_RESIDUAL_SWEEP_RACES:
            if race_id in self._q2_residual_surveyed_races:
                continue
            placements = placements_by_race.get(race_id, [])
            unconfirmed: list[Position] = []
            for placement in placements:
                grid = snapshot.grid_at(placement)
                if not (
                    grid is not None
                    and grid.known
                    and not grid.has_monster
                    and self._quest_cell_confirmed_empty(
                        snapshot, placement, race_id=race_id
                    )
                ):
                    unconfirmed.append(placement)
            if not unconfirmed:
                self._q2_residual_surveyed_races.add(race_id)
                self.last_reason = f"quest-strategy:q2-residual-{race_id}-clear"
                return WAIT_KEY

            # Record the visit for every placement of the race, not only the
            # unconfirmed ones: standing on a placement always confirms it
            # (the player's own grid holds no monster), so marking only the
            # unconfirmed placements never records the visit to a dark
            # placement cell. Once the player walks away the cell is
            # unconfirmed again and its own goal is routed to forever.
            for placement in placements:
                if snapshot.player.position in navigator.observation_goals(
                    placement, RANGED_MAX_DISTANCE
                ):
                    self._q2_phase_visited_goals.add(
                        (snapshot.floor_key, -race_id, placement,
                         snapshot.player.position)
                    )
            goals: set[Position] = set()
            for placement in unconfirmed:
                phase_prefix = (snapshot.floor_key, -race_id, placement)
                observation_goals = navigator.observation_goals(
                    placement, RANGED_MAX_DISTANCE
                )
                goals.update(
                    goal
                    for goal in observation_goals
                    if (*phase_prefix, goal) not in self._q2_phase_visited_goals
                )
            goals.discard(snapshot.player.position)
            residual_reason = f"quest-strategy:q2-residual-{race_id}-sweep"
            # Visibility can temporarily confirm an owner before its route
            # target is reached. Keep that commitment eligible on every board.
            for placement in placements:
                route_key = (snapshot.floor_key, -race_id, placement)
                route_target = self._q2_phase_route_targets.get(route_key)
                if route_target is None:
                    continue
                if snapshot.player.position == route_target:
                    self._q2_phase_route_targets.pop(route_key, None)
                    continue
                step = navigator.route_to_static_goals(
                    snapshot.player.position, {route_target}
                )
                if step is not None:
                    self.last_reason = residual_reason
                    return self._step_toward(snapshot, step)
                self._q2_phase_route_targets.pop(route_key, None)

            goal_distances = {
                goal: min(goal.distance_to(placement) for placement in unconfirmed)
                for goal in goals
            }
            for distance in sorted(set(goal_distances.values())):
                path = navigator.walk_path(
                    snapshot.player.position,
                    {goal for goal, rank in goal_distances.items() if rank == distance},
                )
                if len(path) <= 1:
                    continue
                route_target = path[-1]
                owner = min(
                    unconfirmed,
                    key=lambda placement: placement.distance_to(route_target),
                )
                self._q2_phase_route_targets[
                    (snapshot.floor_key, -race_id, owner)
                ] = route_target
                self.last_reason = residual_reason
                return self._step_toward(snapshot, path[1])
            # Every routable observation goal for this race has been visited.
            # Waiting cannot change the visited set or the static routes, so
            # the finite sweep of this race is complete; continue with the
            # next residual race and then the full-map patrol.
            self._q2_residual_surveyed_races.add(race_id)

        # Initial placement checks cannot find monsters that teleported or
        # wandered into another room. Record the cells actually visible during
        # a full-map patrol and route toward the nearest unseen walkable cell.
        # When every reachable cell has been viewed, begin another patrol until
        # the game reports quest completion.
        self._q2_final_patrol_visited.update(
            position
            for position, grid in snapshot.grids.items()
            if self._quest_cell_confirmed_empty(snapshot, position)
            and navigator._static_walkable(position)
        )
        self._q2_final_patrol_visited.add(snapshot.player.position)
        target = self._q2_final_patrol_target
        if target is not None:
            if target in self._q2_final_patrol_visited:
                self._q2_final_patrol_target = None
            else:
                step = navigator.route_to_static_goals(
                    snapshot.player.position, {target}
                )
                if step is not None:
                    self.last_reason = "quest-strategy:q2-final-patrol"
                    self._declare_reach(target)
                    return self._step_toward(snapshot, step)
                self._q2_final_patrol_target = None

        unseen = {
            Position(y, x)
            for (y, x) in battlefield.terrain
            if navigator._static_walkable(Position(y, x))
            and Position(y, x) not in self._q2_final_patrol_visited
        }
        path = navigator._static_path(snapshot.player.position, unseen)
        if len(path) > 1:
            self._q2_final_patrol_target = path[-1]
            self.last_reason = "quest-strategy:q2-final-patrol"
            self._declare_reach(path[-1])
            return self._step_toward(snapshot, path[1])

        self._q2_final_patrol_visited.clear()
        self._q2_final_patrol_target = None
        self.last_reason = "quest-strategy:q2-final-patrol-round-complete"
        return WAIT_KEY

    def _quest_final_target_last_seen_cell(
        self,
        snapshot: Snapshot,
        profile: StrategyProfile,
        hostiles: list[MonsterState],
        never_move_races: set[int],
    ) -> Position | None:
        """Remember where the mobile final target was last seen.

        A plan with a final door may show the target through transparent
        jammed glass from outside its room.  Walking the approved route
        around to the final door loses sight of it; without this memory the
        placement sweep immediately turns back and the two owners alternate.
        The memory ends when its cell is seen empty.
        """
        if profile.engagement_plan.get("final_door") is None:
            return None
        memory = self._quest_final_target_last_seen
        mobile = [
            monster for monster in hostiles
            if monster.race_id not in never_move_races
        ]
        if mobile:
            memory[profile.quest_id] = mobile[0].position
            return mobile[0].position
        remembered = memory.get(profile.quest_id)
        if remembered is not None and self._quest_cell_confirmed_empty(
            snapshot, remembered
        ):
            memory.pop(profile.quest_id, None)
            return None
        return remembered

    def _quest_sequence_door_key(
        self,
        snapshot: Snapshot,
        profile: StrategyProfile,
        hostiles: list[MonsterState],
        never_move_races: set[int],
    ) -> str | None:
        """Open the plan's ``final_door_sequence`` in order after the final door.

        The work runs from the main room, where the final door was opened.
        Called after the adjacent-melee rung, so contact with the mobile
        target always fights first; a mobile target seen in the main room
        has left its room and is engaged by the existing approach.  Door
        work resumes once it is gone.  Lock picks are exempt from the
        driver's cell-loop guard and bounded here per door, ending in a
        named final stop.
        """
        plan = profile.engagement_plan
        if not in_main_room(snapshot.player.position, plan) or any(
            monster.race_id not in never_move_races
            and in_main_room(monster.position, plan)
            for monster in hostiles
        ):
            return None
        attempts = self._q34_sequence_door_attempts
        for door, _ in final_door_sequence(plan):
            if door_open(snapshot, door):
                attempts.pop(door, None)
        pending = next_sequence_door(snapshot, plan)
        if pending is None:
            return None
        door, approach = pending
        if snapshot.player.position == approach:
            count = attempts.get(door, 0)
            if count >= Q34_SEQUENCE_DOOR_ATTEMPT_LIMIT:
                self.last_reason = "quest:blocked:q34-sequence-door-locked"
                return WAIT_KEY
            attempts[door] = count + _unanswered_pick(snapshot)
            self.last_reason = "quest-strategy:open-sequence-door"
            return OPEN_KEY + self._direction_key(approach, door)
        step = self._quest_strategy_route_step(snapshot, profile, approach)
        if step is None:
            return None
        self.last_reason = "quest-strategy:approach-sequence-door"
        self._declare_reach(approach)
        return self._step_toward(snapshot, step)

    def _quest_strategy_route_step(
        self,
        snapshot: Snapshot,
        profile: StrategyProfile,
        goal: Position,
    ) -> Position | None:
        info = self._quest_knowledge.get(profile.quest_id)
        battlefield = info.battlefield if info is not None else None
        blocked = door_gates(snapshot, profile.engagement_plan)
        cleared_targets = self._quest_strategy_cleared_targets.get(
            profile.quest_id, set()
        )
        for plan in profile.engagement_plan.get("throwing_points", ()):
            target = Position(*plan["target"])
            target_key = (
                int(plan.get("race_id", 0)), target.y, target.x
            )
            if target_key not in cleared_targets:
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        blocked.add(Position(target.y + dy, target.x + dx))
            recovery_cells = {
                Position(*raw) for raw in plan.get("recovery_cells", ())
            }
            if (
                target_key in cleared_targets
                and snapshot.player.position in recovery_cells
            ):
                blocked.difference_update(recovery_cells)
            if target_key not in cleared_targets and snapshot.player.position == target:
                # A restart can lose the durable cleared-target set while the
                # player is already standing on that target.  Its reviewed
                # recovery lane is then the only safe escape from its own halo.
                blocked.difference_update(recovery_cells)
        blocked.discard(snapshot.player.position)
        blocked.discard(goal)
        if battlefield is not None:
            navigator = self._quest_navigators.setdefault(
                profile.quest_id,
                QuestFloorNavigator(profile.quest_id, battlefield),
            ).bind_left_cells(self, snapshot)
            step = navigator.route_to_static_goals(
                snapshot.player.position,
                {goal},
                blocked=blocked,
            )
            if step is not None:
                return step
        return self._town_map_goal_step(snapshot, goal, blocked=blocked)

    def _quest_execute_key(
        self,
        snapshot: Snapshot,
        hostiles: list[MonsterState],
        adjacent: list[MonsterState],
    ) -> str | None:
        """Execute an approved profile only on its own quest floor."""
        profile = self.approved_quest_strategy(snapshot.floor_key[2])
        if profile is None:
            return None

        hostiles = quest_early_sweep.engaged(self, snapshot, profile, hostiles)
        adjacent = quest_early_sweep.engaged(self, snapshot, profile, adjacent)

        absorb = absorb_key(self, snapshot, hostiles)
        if absorb is not None:
            return absorb

        walked = (quest_find_exit.walk_key(self, snapshot) or quest25_battle.walk_key(self, snapshot)
                  or quest_room_sweep.walk_key(self, snapshot))
        if walked is not None:
            return walked

        opening_away = quest_opening_away.key(self, snapshot, profile)
        if opening_away is not None:
            return opening_away

        reposition = profile.engagement_plan.get("opening_reposition")
        if isinstance(reposition, dict):
            phase = self._quest_strategy_opening_phase.get(profile.quest_id, 0)
            goals = {
                Position(*raw) for raw in reposition.get("goal_points", ())
            }
            quest_info = self._quest_knowledge.get(profile.quest_id)
            opening_battlefield = (
                quest_info.battlefield if quest_info is not None else None
            )
            opening_start = (
                Position(*opening_battlefield.player_start)
                if opening_battlefield is not None
                and opening_battlefield.player_start is not None
                else (
                    Position(*opening_battlefield.entrance)
                    if opening_battlefield is not None
                    and opening_battlefield.entrance is not None
                    else None
                )
            )
            # Opening state is in-memory, but the game can remain on a quest
            # floor while the external bot is restarted.  An approved hold cell
            # is durable evidence that speed+teleport+reposition already ran;
            # reconstruct phase 3 instead of consuming both supplies again.
            if phase == 0 and snapshot.player.position in goals:
                self._quest_strategy_hold_positions[profile.quest_id] = (
                    snapshot.player.position
                )
                self._quest_strategy_opening_phase[profile.quest_id] = 3
                if profile.quest_id != 22:
                    self._fixed_quest_speed_attempted = True
                phase = 3
            elif phase == 0 and opening_start is not None and (
                snapshot.player.position != opening_start
            ):
                # A restart can occur one command after the logged position, so
                # exact hold matching is too narrow.  Anywhere off the fixed
                # player start proves that the opening consumables were already
                # sent.  Compare with the fixed P: player start rather than the
                # quest-exit stair: Q22 starts at (1,33), while its stair is at
                # (1,29).  Reconstruct phase 2 and finish routing to a reviewed
                # hold instead of spending Speed and Teleport again.
                self._quest_strategy_opening_phase[profile.quest_id] = 2
                if profile.quest_id != 22:
                    self._fixed_quest_speed_attempted = True
                if opening_battlefield is not None:
                    self._quest_navigators.setdefault(
                        profile.quest_id,
                        QuestFloorNavigator(profile.quest_id, opening_battlefield),
                    )
                phase = 2
            if phase == 0:
                self._quest_strategy_opening_phase[profile.quest_id] = 1
                speed = speed_dose.key(
                    self, snapshot,
                    "quest-strategy:q22-opening-speed"
                    if profile.quest_id == 22
                    else "quest-strategy:opening-speed",
                    rearm=("_quest_strategy_opening_phase", profile.quest_id, 0))
                if speed is not None:
                    if profile.quest_id != 22:
                        self._fixed_quest_speed_attempted = True
                    return speed
                phase = 1
            if phase == 1:
                self._quest_strategy_opening_phase[profile.quest_id] = 2
                teleport = self._find_teleport_scroll(snapshot)
                if teleport is not None:
                    self.last_reason = (
                        "quest-strategy:q22-opening-teleport"
                        if profile.quest_id == 22
                        else "quest-strategy:opening-teleport"
                    )
                    return self._read_key(snapshot, teleport)
                phase = 2
            if phase == 2:
                navigator = self._quest_navigators.get(profile.quest_id)
                if navigator is not None:
                    navigator.bind_left_cells(self, snapshot)
                if navigator is not None and goals:
                    # The reviewed plan routes to the hold nearest the landing
                    # (QUEST_22 「着地点から…最短経路の地点へ移動」).  Until a hold is
                    # reached, every board is measured again: an emergency
                    # teleport lands somewhere else, and the hold picked from the
                    # first landing can then lie across the camp (n1-b life-398
                    # 2026-11-15: picked [15,2] from (19,23), then walked west
                    # from (9,53), six steps from [9,58], through fifteen
                    # teleports to its death).  Along a shortest route the
                    # picked hold stays the nearest, so the choice is stable.
                    # Without a static route from here the earlier pick stays.
                    hold = self._quest_strategy_hold_positions.get(profile.quest_id)
                    routes = [
                        navigator._static_path(snapshot.player.position, {goal})
                        for goal in goals
                    ]
                    routes = [route for route in routes if route]
                    if routes:
                        route = min(
                            routes,
                            key=lambda candidate: (
                                len(candidate), candidate[-1].y, candidate[-1].x
                            ),
                        )
                        hold = route[-1]
                        self._quest_strategy_hold_positions[profile.quest_id] = hold
                    if hold is not None and snapshot.player.position == hold:
                        self._quest_strategy_opening_phase[profile.quest_id] = 3
                    elif hold is not None and not adjacent:
                        blocked = {
                            monster.position for monster in hostiles
                        }
                        step = navigator.route_to_static_goals(
                            snapshot.player.position, {hold}, blocked=blocked
                        )
                        if step is not None:
                            self.last_reason = (
                                "quest-strategy:q22-opening-reposition"
                                if profile.quest_id == 22
                                else "quest-strategy:opening-reposition"
                            )
                            return self._step_toward(snapshot, step)

        # Fixed quest profiles may identify doors that are intentionally much
        # harder than ordinary doors. Keep every tactical route from treating
        # them as cheap enterable cells.
        for raw_position in profile.engagement_plan.get(
            "avoid_door_positions", ()
        ):
            self._door_t.discard(tuple(raw_position))

        abort_ratio = self._quest_abort_hp_ratio(profile)
        if (
            abort_ratio is not None
            and snapshot.player.hp_ratio <= abort_ratio
            and not once_quest_recall.held(self, snapshot)
        ):
            here = snapshot.grid_at(snapshot.player.position)
            if here is not None and here.has_up_stairs:
                self.last_reason = QUEST_ABORT_STAIRS_REASON
                return UP_STAIRS_KEY
            escape = self._escape_by_stairs(snapshot)
            if escape is not None:
                self.last_reason = QUEST_ABORT_STAIRS_REASON
                return escape
            if snapshot.floor_key[2] in FIXED_QUEST_ALLOWLIST:
                exit_key = self._fixed_quest_exit_key(snapshot, snapshot.floor_key[2])
                if exit_key is not None:
                    # The stair on the exit names the quest loss; a step toward it does not.
                    self.last_reason = (QUEST_ABORT_STAIRS_REASON if exit_key == UP_STAIRS_KEY
                                        else "quest-strategy:abort")
                    return exit_key

        if profile.quest_id == 2:
            encounter = self._q2_encounter_key(
                snapshot, profile, hostiles, adjacent
            )
            if encounter is not None:
                return encounter

        # Q34 provides an oil flask immediately before a brass lantern on the
        # safe outer-right corridor. Its radius-2 light is part of the approved
        # fixed-target contract: from a distance-2 throwing point, a torch
        # cannot prove that the target cell is empty. Recover the flask while
        # passing it, then pick up and equip the lantern before any door,
        # combat, or fixed-target phase.
        opening_light = profile.engagement_plan.get("opening_light")
        # The contract is the light's radius (quest_opening_light.met): a character whose own
        # light already sheds it has no lantern errand (n1-b life-421, 2026-11-28).
        if isinstance(opening_light, dict) and not quest_opening_light.met(snapshot, opening_light):
            fuel_position = opening_light.get("fuel_position")
            if fuel_position is not None and not any(
                item.is_oil and item.fuel > 0 for item in snapshot.inventory
            ):
                flask_position = Position(*fuel_position)
                if snapshot.player.position == flask_position:
                    flask_grid = snapshot.grid_at(flask_position)
                    if (
                        flask_grid is not None
                        and flask_grid.object_count > 0
                        and (
                            not flask_grid.object_tvals
                            or TVAL_FLASK in flask_grid.object_tvals
                        )
                    ):
                        self.last_reason = "quest-strategy:pickup-opening-oil"
                        return PICKUP_KEY

            equipped_lantern = next(
                (item for item in snapshot.equipment if item.is_lantern), None
            )
            if equipped_lantern is None:
                carried_lantern = self._first_item(
                    snapshot, lambda item: item.is_lantern
                )
                if carried_lantern is not None:
                    worn_light = next(
                        (item for item in snapshot.equipment if item.is_light), None
                    )
                    lantern_position = Position(*opening_light["position"])
                    if (
                        snapshot.player.position != lantern_position
                        and carried_lantern.fuel <= LANTERN_REFILL_FUEL
                        and worn_light is not None
                        and self._is_usable_light(worn_light)
                        and not any(
                            item.is_oil and item.fuel > 0
                            for item in snapshot.inventory
                        )
                    ):
                        # A dry lantern with no oil cannot meet the contract: the floor is
                        # given up instead of held (quest_opening_light.give_up_key).
                        return quest_opening_light.give_up_key(self, snapshot)
                    self.last_reason = "quest-strategy:equip-opening-lantern"
                    return self._equipment_wield(
                        snapshot, "quest-launcher", carried_lantern, "light",
                        quest_contract_exempt=True,
                    )

                light_position = Position(*opening_light["position"])
                if snapshot.player.position == light_position:
                    here = snapshot.grid_at(light_position)
                    if here is not None and here.object_count > 0:
                        self.last_reason = "quest-strategy:pickup-opening-lantern"
                        return PICKUP_KEY
                    # The lantern is gone from its cell (the auto-pick file destroyed it, n1-b
                    # life-421): the floor is given up instead of held.
                    return quest_opening_light.give_up_key(self, snapshot)

                step = self._quest_strategy_route_step(
                    snapshot, profile, light_position
                )
                if step is not None:
                    self.last_reason = "quest-strategy:approach-opening-lantern"
                    self._declare_reach(light_position)
                    return self._step_toward(snapshot, step)
                self.last_reason = "quest:blocked:opening-lantern-unreachable"
                return WAIT_KEY

        opening_door = profile.engagement_plan.get("opening_door")
        opening_corner = profile.engagement_plan.get("opening_corner")
        opening_approach = profile.engagement_plan.get("opening_approach")
        if opening_door is not None and opening_approach is not None:
            door = Position(*opening_door)
            approach = Position(*opening_approach)
            door_grid = snapshot.grid_at(door)
            recovery_bounds = profile.engagement_plan.get("supply_recovery_bounds")
            inside_opened_area = False
            if recovery_bounds is not None:
                min_y, min_x, max_y, max_x = recovery_bounds
                inside_opened_area = (
                    min_y <= snapshot.player.position.y <= max_y
                    and min_x <= snapshot.player.position.x <= max_x
                )
            opening_complete = (
                inside_opened_area
                or (
                    door_grid is not None
                    and door_grid.known
                    and not door_grid.is_closed_door
                )
            )
            if opening_complete:
                self._q34_opening_door_attempts = 0
            if not opening_complete:
                if snapshot.player.position != approach:
                    route_goal = approach
                    if opening_corner is not None:
                        corner = Position(*opening_corner)
                        if snapshot.player.position.x != corner.x:
                            route_goal = corner
                    step = self._quest_strategy_route_step(
                        snapshot, profile, route_goal
                    )
                    if step is None:
                        self.last_reason = "quest-strategy:opening-door-unreachable"
                        return WAIT_KEY
                    self.last_reason = "quest-strategy:approach-opening-door"
                    self._declare_reach(route_goal)
                    return self._step_toward(snapshot, step)
                if door_grid is None or not door_grid.known:
                    self.last_reason = "quest-strategy:search-opening-door"
                    return search_ban.wait_key(snapshot)
                # Lock-pick attempts are exempt from the cell-loop guard (each
                # one spends game time), so bound them here instead.
                attempts = getattr(self, "_q34_opening_door_attempts", 0)
                if attempts >= Q34_OPENING_DOOR_ATTEMPT_LIMIT:
                    self.last_reason = "quest:blocked:q34-opening-door-locked"
                    return WAIT_KEY
                self._q34_opening_door_attempts = attempts + _unanswered_pick(
                    snapshot
                )
                self.last_reason = "quest-strategy:open-opening-door"
                return self._step_toward(snapshot, door)

        if (
            hostiles
            and not isinstance(reposition, dict)
            and not self._fixed_quest_speed_attempted
        ):
            threshold = float(
                profile.consumable_plan.get("speed_potion_use_when", {}).get(
                    "expected_damage_hp_ratio_min", 1.0
                )
            )
            projected = self.threat_prediction(snapshot, hostiles, turns=3)[
                "operational_total"
            ]
            if projected >= threshold * snapshot.player.hp:
                self._fixed_quest_speed_attempted = True
                speed = speed_dose.key(self, snapshot, "quest-strategy:quaff-speed",
                                       rearm=("_fixed_quest_speed_attempted", False),
                                       renew=True)
                if speed is not None:
                    return speed

        hold_value = profile.engagement_plan.get("hold_position")
        hold = self._quest_strategy_hold_positions.get(profile.quest_id)
        if hold is None and hold_value is not None:
            hold = Position(*hold_value)
        never_move_races = self._quest_never_move_races(profile)
        mobile_visible = any(
            monster.race_id not in never_move_races for monster in hostiles
        )
        initial_hold_budget = max(
            0, int(profile.engagement_plan.get("initial_hold_turns", 0))
        )
        post_wave_phase_started = (
            profile.quest_id in self._quest_strategy_post_wave_light_attempted
        )
        opening_hold_complete = (
            self._quest_strategy_initial_hold_turns.get(profile.quest_id, 0)
            >= initial_hold_budget
        )
        if mobile_visible and not (
            post_wave_phase_started or opening_hold_complete
        ):
            self._quest_strategy_initial_hold_turns[profile.quest_id] = 0
        initial_hold_complete = (
            post_wave_phase_started
            or opening_hold_complete
        )

        # Some fixed maps begin with a mobile wave that should be absorbed at a
        # chokepoint before illuminating the next area.  Once that quiet hold is
        # complete, let the placement-sweep route advance the configured number
        # of steps, then read Light before any newly revealed target is required.
        post_wave_light_configured = "post_wave_light_steps" in profile.engagement_plan
        post_wave_light_steps = max(
            0, int(profile.engagement_plan.get("post_wave_light_steps", 0))
        )
        if (
            initial_hold_complete
            and post_wave_light_configured
            and profile.quest_id
            not in self._quest_strategy_post_wave_light_attempted
            and hold is not None
            and snapshot.player.position.distance_to(hold)
            >= post_wave_light_steps
        ):
            # Reaching the reviewed reading point is durable phase evidence.
            # After an external-bot restart the scroll may already be gone
            # because it was read before the restart; latch the phase even when
            # there is no remaining scroll instead of restarting wave one.
            self._quest_strategy_post_wave_light_attempted.add(profile.quest_id)
            light = self._quest_light_key(snapshot, "quest-strategy:post-wave-light")
            if light is not None:
                return light
        current_never_move = {
            monster.index for monster in hostiles
            if monster.race_id in never_move_races
        }
        previous_never_move = self._quest_strategy_visible_never_move.get(
            profile.quest_id, set()
        )
        defeated_never_move = self._quest_strategy_defeated_never_move.setdefault(
            profile.quest_id, set()
        )
        defeated_never_move.update(previous_never_move - current_never_move)
        self._quest_strategy_visible_never_move[profile.quest_id] = current_never_move
        current_targets = {
            (monster.race_id, monster.position.y, monster.position.x)
            for monster in hostiles
            if monster.race_id in never_move_races
        }
        previous_targets = self._quest_strategy_visible_targets.get(
            profile.quest_id, set()
        )
        # The game's own defeat message is player-visible proof of death where
        # the new protocol-3 map symbols cannot certify the empty target cell
        # (2026-10-11 live Lv1 opening: "クローカーを倒した。" at the stand).
        target_names = self._quest_strategy_visible_target_names.setdefault(
            profile.quest_id, {}
        )
        # The victims the board's kill lines name (game_messages.killed, the one parser).
        defeated_names = {
            killed[0] for message in snapshot.messages
            if (killed := game_messages.killed(message)) is not None
        }

        throw_exp = self._quest_strategy_throw_exp.pop(profile.quest_id, None)

        def defeated_by_message(target) -> bool:
            name = target_names.get(target)
            if bool(name) and name in defeated_names:
                return True
            # The defeat message can scroll past between boards (2026-10-12
            # Linux smoke: only the level-up messages arrived). Experience
            # gained right after a throw at this target, which then vanished,
            # is the same visible evidence.
            # Every damaging hit also awards experience in proportion to the
            # damage (MonsterDamageProcessor::get_exp_from_mon), so require
            # the kill share: level * exp / (max player level + 2). A
            # non-lethal hit earns under half of it, a kill at least all of it.
            if throw_exp is None or throw_exp[0] != target:
                return False
            race = self._monrace_knowledge.get(target[0])
            experience = getattr(race, "experience", 0)  # old pickled checkpoints
            if race is None or experience <= 0 or race.level <= 0:
                return False
            max_level = max(
                snapshot.player.level, snapshot.player.max_level or 0
            )
            kill_share = race.level * experience / (max_level + 2)
            return snapshot.player.exp - throw_exp[1] >= 0.75 * kill_share
        throwing_points = profile.engagement_plan.get("throwing_points", ())

        def fixed_target_cell_visible(
            target: Position,
            cell: GridState | None,
            race_id: int | None = None,
        ) -> bool:
            if cell is None or not cell.known or not cell.currently_observed:
                return False
            return self._player_can_see_empty_cell(
                snapshot, target, race_id=race_id
            )
        # A stationary target disappearing from the visible-monster list is not
        # itself proof of death: changing light/FOV can hide a living target.
        # Confirm its known fixed cell is currently visible and empty before
        # unlocking torch recovery through the target's adjacent lane.
        newly_defeated_targets = {
            target
            for target in previous_targets - current_targets
            if (
                (target_grid := snapshot.grid_at(Position(target[1], target[2])))
                is not None
                and not target_grid.has_monster
                and (
                    fixed_target_cell_visible(
                        Position(target[1], target[2]), target_grid, target[0]
                    )
                    or defeated_by_message(target)
                )
                and (
                    profile.quest_id != 34
                    or any(
                        (
                            int(plan.get("race_id", 0)),
                            int(plan["target"][0]),
                            int(plan["target"][1]),
                        ) == target
                        and snapshot.player.position == Position(*plan["stand"])
                        for plan in throwing_points
                    )
                )
            )
        }
        self._quest_strategy_visible_targets[profile.quest_id] = current_targets
        for monster in hostiles:
            if monster.race_id in never_move_races and monster.name:
                target_names[
                    (monster.race_id, monster.position.y, monster.position.x)
                ] = monster.name
        cleared_targets = self._quest_strategy_cleared_targets.setdefault(
            profile.quest_id, set()
        )
        cleared_targets.update(newly_defeated_targets)
        # A confirmed-dead fixed target no longer threatens its ring. The
        # generic paralyzer memory clears only on an in_view empty cell, which
        # the new protocol-3 boards never report (2026-10-12 Linux smoke: the
        # dead cloaker's ring blocked torch recovery until loop-detected).
        for _race, target_y, target_x in newly_defeated_targets:
            self._remembered_paralyzers.pop(Position(target_y, target_x), None)
        recoverable_tvals = (
            {TVAL_LITE}
            if profile.quest_id == 34
            else {
                ammo_tval
                for ammo_tval in (
                    self._quest_launcher_ammo(snapshot, profile.required_force),
                )
                if ammo_tval is not None
            }
        )
        if (
            profile.quest_id == 31
            and profile.quest_id in self._quest_strategy_pending_recovery
            and not recoverable_tvals
            and snapshot.player.class_id == PLAYER_CLASS_MAGIC_EATER
        ):
            # Owner 2026-11-18: a Magic-Eater that shot its devices (no launcher) has no rounds
            # to recover.
            self._quest_strategy_pending_recovery.pop(profile.quest_id, None)
        if (
            profile.quest_id == 31
            and profile.quest_id in self._quest_strategy_pending_recovery
            and not recoverable_tvals
            and initial_hold_complete
        ):
            self.last_reason = "quest:blocked:q31-recovery-no-launcher-ammo"
            return WAIT_KEY

        def recovery_substrate(cell_grid: GridState | None) -> bool:
            return bool(
                cell_grid is not None
                and cell_grid.object_count > 0
                and recoverable_tvals.intersection(cell_grid.object_tvals)
            )

        posted_pickup = self._quest_strategy_recovery_pickup_posted
        if posted_pickup is not None and posted_pickup[0] == profile.quest_id:
            _, posted_position, before = posted_pickup
            observed = snapshot.grid_at(posted_position)
            after = (
                (observed.object_count, observed.object_tvals)
                if observed is not None
                else (0, ())
            )
            claims = self._quest_strategy_recovery_claims.setdefault(
                profile.quest_id, set()
            )
            claim = (posted_position.y, posted_position.x, before)
            if after == before:
                claims.add(claim)
            else:
                claims.discard(claim)
            self._quest_strategy_recovery_pickup_posted = None
        claims = self._quest_strategy_recovery_claims.setdefault(
            profile.quest_id, set()
        )
        for claim in tuple(claims):
            y, x, claimed_state = claim
            observed = snapshot.grid_at(Position(y, x))
            if observed is not None and (
                observed.object_count, observed.object_tvals
            ) != claimed_state:
                claims.discard(claim)
        if profile.quest_id == 34:
            # Q34 progress must survive an external bot restart. Reaching one
            # of an ordered target's recovery cells with its entire recovery
            # lane visible and empty is durable evidence that the target and
            # every earlier target were killed and their torches collected.
            for index, plan in enumerate(throwing_points):
                recovery_cells = [
                    Position(*raw) for raw in plan.get("recovery_cells", ())
                ]
                if (
                    snapshot.player.position not in recovery_cells
                    or not recovery_cells
                    or not all(
                        (cell_grid := snapshot.grid_at(cell)) is not None
                        and cell_grid.known
                        and not cell_grid.has_monster
                        and self._player_can_see_empty_cell(
                            snapshot,
                            cell,
                            race_id=int(plan.get("race_id", 0)),
                        )
                        and not recovery_substrate(cell_grid)
                        for cell in recovery_cells
                    )
                ):
                    continue
                for completed in throwing_points[: index + 1]:
                    target = Position(*completed["target"])
                    cleared_targets.add(
                        (int(completed.get("race_id", 0)), target.y, target.x)
                    )
                break
        if (
            newly_defeated_targets
            and profile.quest_id not in self._quest_strategy_pending_recovery
        ):
            recovery_plan = next(
                (
                    plan
                    for plan in profile.engagement_plan.get("throwing_points", ())
                    if (
                        int(plan.get("race_id", 0)),
                        int(plan["target"][0]),
                        int(plan["target"][1]),
                    ) in newly_defeated_targets
                ),
                None,
            )
            if recovery_plan is not None:
                self._quest_strategy_pending_recovery[profile.quest_id] = recovery_plan
        info = self._quest_knowledge.get(profile.quest_id)
        battlefield = info.battlefield if info is not None else None
        expected_never_move = sum(
            placed_race in never_move_races
            for _, placed_race in (
                battlefield.monster_placements if battlefield is not None else ()
            )
        )
        final_target_phase = (
            (
                len(cleared_targets) >= len(throwing_points)
                if throwing_points
                else (
                    expected_never_move > 0
                    and len(defeated_never_move) >= expected_never_move
                )
            )
            and not current_never_move
        )
        if final_target_phase and profile.quest_id != 2:
            survival = self._survival_gate_key(snapshot, hostiles)
            if survival is not None:
                return survival

        pending_recovery = self._quest_strategy_pending_recovery.get(
            profile.quest_id
        )
        recovery_is_safe = (
            profile.quest_id != 31
            or (initial_hold_complete and not mobile_visible)
        )
        if pending_recovery is not None and recovery_is_safe:
            recovery_target_key = (
                int(pending_recovery.get("race_id", 0)),
                int(pending_recovery["target"][0]),
                int(pending_recovery["target"][1]),
            )
            if recovery_target_key not in cleared_targets:
                # Recovery lanes intentionally enter the target's adjacent
                # cells.  Never unlock one from stale or inferred state.
                self._quest_strategy_pending_recovery.pop(profile.quest_id, None)
                self.last_reason = "quest:blocked:unconfirmed-target-recovery"
                return WAIT_KEY
            recovery_cells = {
                Position(*raw)
                for raw in pending_recovery.get("recovery_cells", ())
            }
            here = snapshot.grid_at(snapshot.player.position)
            if (
                snapshot.player.position in recovery_cells
                and here is not None
                and recovery_substrate(here)
                and (
                    snapshot.player.position.y,
                    snapshot.player.position.x,
                    (here.object_count, here.object_tvals),
                ) not in self._quest_strategy_recovery_claims.setdefault(
                    profile.quest_id, set()
                )
            ):
                self.last_reason = "quest-strategy:recover-defeated-target-torches"
                self._quest_strategy_recovery_pickup_prepared = (
                    profile.quest_id,
                    snapshot.player.position,
                    (here.object_count, here.object_tvals),
                )
                if here.object_count > 1:
                    key = PICKUP_KEY + ("a" * here.object_count)
                else:
                    key = PICKUP_KEY
                self._quest_strategy_recovery_pickup_prepared_key = key
                return key
            recovery_goals = sorted(
                (
                    candidate.position
                    for candidate in snapshot.grids.values()
                    if candidate.position in recovery_cells
                    and recovery_substrate(candidate)
                    and (
                        candidate.position.y,
                        candidate.position.x,
                        (candidate.object_count, candidate.object_tvals),
                    ) not in self._quest_strategy_recovery_claims.setdefault(
                        profile.quest_id, set()
                    )
                ),
                key=lambda position: (
                    snapshot.player.position.distance_to(position),
                    position.y,
                    position.x,
                ),
            )
            for recovery_goal in recovery_goals:
                pickup_step = self._quest_strategy_route_step(
                    snapshot, profile, recovery_goal
                )
                if pickup_step is not None:
                    self.last_reason = (
                        "quest-strategy:recover-defeated-target-torches"
                    )
                    return self._step_toward(snapshot, pickup_step)
            remaining_piles = any(
                candidate.position in recovery_cells
                and recovery_substrate(candidate)
                for candidate in snapshot.grids.values()
            )
            self._quest_strategy_pending_recovery.pop(profile.quest_id, None)
            self.last_reason = (
                "quest:blocked:q34-recovery-no-progress"
                if profile.quest_id == 34 and remaining_piles
                else "quest-strategy:recovery-complete"
            )
            return WAIT_KEY

        # Owner 2026-11-01: against breeders, the group's damage decides.
        group = breeder_area_attack.key(self, snapshot, hostiles)
        if group is not None:
            return group

        # The plan's absorbed attack row is met at the fight too: short of its uses before the
        # final target, the Magic-Eater rests them back (quest_absorbed_attack, n1-b life-434).
        if final_target_phase:
            recharge = quest_absorbed_attack.final_target_recharge_key(self, snapshot, profile, adjacent)
            if recharge is not None:
                return recharge

        immediate_targets = self._immediate_quest_targets(profile, hostiles)
        combat_hostiles = immediate_targets or hostiles
        combat_indices = {monster.index for monster in combat_hostiles}
        mobile_adjacent = [
            monster for monster in adjacent
            if monster.index in combat_indices
            and monster.race_id not in never_move_races
        ]
        forced_adjacent = [
            monster for monster in adjacent
            if monster.index in combat_indices
            and profile.quest_id == 31
            and monster.race_id in never_move_races
        ]
        engage_adjacent = mobile_adjacent + forced_adjacent
        # QUEST_32: the one-turn race beside a character whose devices out-damage its blows
        # takes the device (quest_one_turn_kill.means), not the weaker melee turn.
        one_turn_race = quest_one_turn_kill.race(profile.required_force)
        # The hasted tier (owner 2026-11-19 「加速手段が十分なら135以上で良いとする」) fights the
        # race hasted: the dose comes before any blow or shot at it.
        if (any(monster.race_id == one_turn_race for monster in combat_hostiles)
                and quest_one_turn_kill.haste_first(self, snapshot, profile.required_force)):
            haste = speed_dose.key(self, snapshot, "quest-strategy:one-turn-haste")
            if haste is not None:
                return haste
        one_turn_beside = [monster for monster in engage_adjacent if monster.race_id == one_turn_race]
        if one_turn_beside and quest_one_turn_kill.means(
                self, snapshot, profile.required_force) == "device":
            device = self._q2_ranged_core_key(snapshot, profile, one_turn_beside)
            if device is not None:
                return device
        if engage_adjacent and not snapshot.player.afraid and self._can_fight_in_dungeon(snapshot.floor_key[0]):
            ranked = sorted(
                engage_adjacent,
                key=lambda monster: (
                    profile.priority_targets.index(monster.race_id)
                    if monster.race_id in profile.priority_targets else len(profile.priority_targets),
                    monster.hp,
                ),
            )
            aided = me_q1_torch.attack_key(self, snapshot, profile, ranked[0])
            if aided is not None:
                return aided
            # The stronger answer at the monster beside the player: the adjacent chooser weighs the
            # absorbed attack powers (and the carried devices off the reviewed quest rules) against
            # the blows per action (me_ranged_first.attack_key, D21; owner 2026-11-01 「見込みの
            # 大きい方を使う」), None is the blow.  n1-b life-421 (2026-11-28 18:13, Q31, a Klackon
            # Magic-Eater dual-wielding at to-hit -54) swung at the Sasquatch for about 9 per action,
            # missing five blows a turn, until its six Healing potions were gone.
            answer = me_ranged_first.attack_key(self, snapshot, ranked[0])
            if answer is not None:
                return answer
            return combat_answer.armed_blow_key(self, snapshot, ranked[0], "quest-strategy:melee")

        # QUEST_32 names no launcher: its Magic-Eater shoots its devices (the ranged core without
        # ammunition), at every target but the one-turn race when its blows are the stronger turn
        # (quest_one_turn_kill.means): that one is walked to and struck.
        # Owner 2026-11-26 「期待値の高い方（殴る）」: with the plan's summoner_light, the walk and the
        # blows against the shot per 10 game turns, the walk's time in it (quest_summoner_light).
        one_turn_means = quest_one_turn_kill.means(self, snapshot, profile.required_force)
        summoner_lit = quest_summoner_light.FIELD in profile.engagement_plan
        ranged_hostiles = [
            monster for monster in combat_hostiles
            if not (monster.race_id == one_turn_race and (
                quest_summoner_light.walks_to(self, snapshot, monster) if summoner_lit
                else one_turn_means == "melee"))
        ]
        if (profile.required_force.get("launcher") or one_turn_means is not None) and ranged_hostiles:
            ranged = self._q2_ranged_core_key(snapshot, profile, ranged_hostiles)
            if ranged is not None:
                return ranged

        # Owner 2026-11-26 「戦士も光の巻物で部屋を照らす」「期待値の高い方（殴る）」: the plan's
        # summoner in view is walked to and struck, or shot, by the higher figure per 10 game turns,
        # before the sweep and the hold, and the walk is kept to its cell (quest_summoner_light).
        summoner_walk = quest_summoner_light.engage_key(self, snapshot, profile, combat_hostiles)
        if summoner_walk is not None:
            return summoner_walk

        # A priority summoner outside launcher range must be hunted now rather
        # than letting the ordered placement sweep advance to another race.
        # Once it enters range, the ranged block above takes over; once
        # adjacent, the melee block does. Lethal danger and an actual summoned
        # swarm still preempt this commitment in the emergency layer.
        if immediate_targets:
            target = min(
                immediate_targets,
                key=lambda monster: (
                    snapshot.player.position.distance_to(monster.position),
                    monster.hp,
                ),
            )
            step = self._quest_strategy_route_step(
                snapshot, profile, target.position
            )
            if step is not None:
                self.last_reason = (
                    f"quest-strategy:q2-hunt-priority-{target.race_id}"
                )
                return self._step_toward(snapshot, step)
            self.last_reason = (
                f"quest:blocked:q2-hunt-priority-{target.race_id}"
            )
            return WAIT_KEY

        # The floor given up at a throwing stand (magic_eater ``planned_throw_key``): the leave, not
        # the plan's walk back to the stand (n1-b life-473, 2026-12-28: a three-step loop).
        if profile.quest_id == 34 and quest_give_up.given_up(self, snapshot):
            left = quest_sweep_end.give_up_key(self, snapshot)
            if left is not None:
                return left

        if combat_hostiles:
            next_throw_plan = next(
                (
                    plan
                    for plan in throwing_points
                    if (
                        int(plan.get("race_id", 0)),
                        int(plan["target"][0]),
                        int(plan["target"][1]),
                    ) not in cleared_targets
                ),
                None,
            )
            if next_throw_plan is not None:
                planned_target = Position(*next_throw_plan["target"])
                targets = [
                    monster for monster in combat_hostiles
                    if monster.race_id == int(next_throw_plan["race_id"])
                    and monster.position == planned_target
                ]
                configured_targets_visible = any(
                    monster.race_id == int(plan.get("race_id", 0))
                    and monster.position == Position(*plan["target"])
                    for plan in throwing_points
                    for monster in combat_hostiles
                )
                if not targets and not configured_targets_visible:
                    present = {monster.race_id for monster in combat_hostiles}
                    active_race = next(
                        (
                            race_id
                            for race_id in profile.priority_targets
                            if race_id in present
                        ),
                        None,
                    )
                    targets = [
                        monster for monster in combat_hostiles
                        if monster.race_id == active_race
                    ]
            else:
                present = {monster.race_id for monster in combat_hostiles}
                active_race = next(
                    (
                        race_id
                        for race_id in profile.priority_targets
                        if race_id in present
                    ),
                    None,
                )
                targets = [
                    monster for monster in combat_hostiles
                    if monster.race_id == active_race
                ]
            torch = self._first_item(snapshot, lambda item: item.is_torch)
            throwing_points = profile.engagement_plan.get("throwing_points", ())
            planned_throw = next(
                (
                    (plan, monster)
                    for plan in throwing_points
                    for monster in targets
                    if int(plan.get("race_id", 0)) == monster.race_id
                    and Position(*plan["target"]) == monster.position
                ),
                None,
            )
            if planned_throw is not None and torch is None:
                # n1-a life-510 (2026-11-11 11:04): the last volley at the
                # second death sword left two torches rolled onto the stand
                # itself (「何かが足下に転がってきた」) and none carried; the
                # throw had nothing to throw and the stand stopped as
                # fixed-target-not-visible beside them.  The plan's own rule
                # (consumable_plan.other 「生き残った松明を回収して次の斉射に使う」)
                # takes them back: the stand is the approved cell, so the
                # pickup moves the player nowhere near the target.
                stand_pickup = self._quest_stand_torch_pickup_key(
                    snapshot, profile, planned_throw[0], recovery_substrate)
                if stand_pickup is not None:
                    return stand_pickup
            if planned_throw is not None:
                planned = planned_throw_key(self, snapshot, profile, planned_throw, torch, suffix=self._direction_key(snapshot.player.position, planned_throw[1].position))
                if planned is not None:
                    return planned
            if (
                profile.quest_id == 34
                and planned_throw is None
                and any(
                    monster.race_id in never_move_races for monster in targets
                )
            ):
                self.last_reason = "quest:blocked:throw-outside-approved-point"
                return WAIT_KEY
            if profile.quest_id != 34 and targets and (
                    torch is not None or me_q1_torch.applies(profile, snapshot)):
                target = self._ranged_target(snapshot, targets)
                aided = (me_q1_torch.attack_key(self, snapshot, profile, target)
                         if target is not None else None)
                if aided is not None:
                    return aided
                if target is not None and torch is not None:
                    self.last_reason = "quest-strategy:throw-torch"
                    return (
                        reserved_item_command(self, snapshot, "throw", torch, suffix=self._direction_key(snapshot.player.position, target.position))
                    )

        # The one owner of movement, the hold or the sweep, by plan and phase (quest_hold_owner).
        may_leave_hold = quest_hold_owner.may_leave(
            self, snapshot, profile, hostiles, hold=hold,
            initial_hold_complete=initial_hold_complete,
            post_wave_phase_started=post_wave_phase_started,
        )

        if final_target_phase:
            sequence_key = self._quest_sequence_door_key(
                snapshot, profile, hostiles, never_move_races
            )
            if sequence_key is not None:
                return sequence_key

        # Once the opening hold/light phase is complete, the placement sweep
        # owns movement.  A mobile enemy can flicker into view at the edge of
        # that route without a usable firing line; retreating all the way to the
        # original hold then makes the enemy disappear and creates a two-cell
        # sweep/retake cycle.  Close on that one observed mobile target locally.
        if may_leave_hold:
            mobile_targets = [
                monster for monster in combat_hostiles
                if monster.race_id not in never_move_races
            ]
            step = quest_sweep_target.engage_step(
                self, snapshot, profile, mobile_targets
            )
            if step is not None:
                self.last_reason = "quest-strategy:sweep-engage-mobile"
                return self._step_toward(snapshot, step)

        # A restarted bot has no in-memory record of fixed targets killed
        # earlier in the same quest. Revisit the approved firing points in
        # order; from each point the target cell is directly observable, so an
        # empty cell safely reconstructs both defeat and recovery state.
        if throwing_points and not final_target_phase and initial_hold_complete:
            survey_plan = next(
                (
                    plan
                    for plan in throwing_points
                    if (
                        int(plan.get("race_id", 0)),
                        int(plan["target"][0]),
                        int(plan["target"][1]),
                    ) not in cleared_targets
                    and (
                        profile.quest_id == 34
                        or (
                            (target_grid := snapshot.grid_at(
                                Position(*plan["target"])
                            )) is not None
                            and (
                                target_grid.has_monster
                                or fixed_target_cell_visible(
                                    Position(*plan["target"]),
                                    target_grid,
                                    int(plan.get("race_id", 0)),
                                )
                                or defeated_by_message(
                                    (
                                        int(plan.get("race_id", 0)),
                                        int(plan["target"][0]),
                                        int(plan["target"][1]),
                                    )
                                )
                            )
                        )
                    )
                ),
                None,
            )
            if survey_plan is not None:
                stand = Position(*survey_plan["stand"])
                # The stand only exists to observe the target. On a dark floor
                # the reviewed stand can lie beyond the light radius while the
                # cell is certified empty on the way (2026-10-18 Q31: target
                # (6,4) seen empty from (8,4), stand (10,4) four cells away),
                # and walking on loses the certificate that selected the plan.
                # Outside Q34, where the survey would otherwise walk on toward
                # its stand, accept the stand's own clearing evidence wherever
                # it is observed. Q34 still clears only at its reviewed stand,
                # and an unreachable stand keeps its existing reason.
                survey_target_grid = snapshot.grid_at(
                    Position(*survey_plan["target"])
                )
                if snapshot.player.position != stand and (
                    profile.quest_id == 34
                    or survey_target_grid is None
                    or survey_target_grid.has_monster
                    or not (
                        fixed_target_cell_visible(
                            Position(*survey_plan["target"]),
                            survey_target_grid,
                            int(survey_plan.get("race_id", 0)),
                        )
                        or defeated_by_message(
                            (
                                int(survey_plan.get("race_id", 0)),
                                int(survey_plan["target"][0]),
                                int(survey_plan["target"][1]),
                            )
                        )
                    )
                    or self._quest_strategy_route_step(
                        snapshot, profile, stand
                    ) is None
                ):
                    step = self._quest_strategy_route_step(
                        snapshot, profile, stand
                    )
                    if step is not None:
                        self.last_reason = "quest-strategy:survey-throw-point"
                        return self._step_toward(snapshot, step)
                    self.last_reason = (
                        "quest:blocked:q34-throw-point-unreachable"
                        if profile.quest_id == 34
                        else "quest-strategy:throw-point-unreachable"
                    )
                    return WAIT_KEY
                else:
                    target_key = (
                        int(survey_plan.get("race_id", 0)),
                        int(survey_plan["target"][0]),
                        int(survey_plan["target"][1]),
                    )
                    target_position = Position(*survey_plan["target"])
                    target_grid = snapshot.grid_at(target_position)
                    if (
                        (
                            fixed_target_cell_visible(
                                target_position,
                                target_grid,
                                int(survey_plan.get("race_id", 0)),
                            )
                            or defeated_by_message(target_key)
                        )
                        and target_grid is not None
                        and not target_grid.has_monster
                    ):
                        # The approved Q34 route recovers this volley before
                        # moving to the next fixed target.  An empty, visible
                        # target cell at its reviewed stand also proves the
                        # kill after a checkpoint restore; a monster merely
                        # disappearing from the list does not.
                        cleared_targets.add(target_key)
                        self._remembered_paralyzers.pop(target_position, None)
                        self._quest_strategy_pending_recovery[
                            profile.quest_id
                        ] = survey_plan
                        self.last_reason = "quest-strategy:survey-target-cleared"
                        return WAIT_KEY
                    if profile.quest_id == 34:
                        # Do not throw blindly or enter an uncleared target's
                        # adjacent cells.  The driver treats this as a final
                        # investigation stop instead of repeating a wait.
                        self.last_reason = "quest:blocked:fixed-target-not-visible"
                        return WAIT_KEY
                    if (
                        target_grid is not None
                        and target_grid.known
                        and target_grid.currently_observed
                    ):
                        self.last_reason = "quest-strategy:survey-target-unconfirmed"
                        return search_ban.wait_key(snapshot)

        if profile.quest_id == 2:
            navigator = self._quest_navigators.setdefault(
                2, QuestFloorNavigator(2, battlefield)
            ) if battlefield is not None else None
            if navigator is not None:
                navigator.bind_left_cells(self, snapshot)
                phase_action = self._q2_phase_key(snapshot, profile, navigator)
                if phase_action is not None:
                    return phase_action

        last_seen_final = (
            self._quest_final_target_last_seen_cell(
                snapshot, profile, hostiles, never_move_races
            )
            if final_target_phase
            else None
        )
        if (
            may_leave_hold
            and battlefield is not None
            and not mobile_visible
            and last_seen_final is None
            and (
                profile.quest_id != 34
                or self._quest_final_target_position(
                    profile, never_move_races
                ) in self._quest_strategy_surveyed_placements.get(34, set())
            )
        ):
            navigator = self._quest_navigators.setdefault(
                profile.quest_id,
                QuestFloorNavigator(profile.quest_id, battlefield),
            ).bind_left_cells(self, snapshot)
            surveyed = self._quest_strategy_surveyed_placements.setdefault(
                profile.quest_id, set()
            )
            placements = {
                Position(*raw_position)
                for raw_position, _ in battlefield.monster_placements
            }
            sweep_scope = profile.engagement_plan.get(
                "placement_sweep_scope", "placements"
            )
            sweep_targets = (
                {
                    Position(y, x)
                    for (y, x) in battlefield.terrain
                    if navigator._static_walkable(Position(y, x))
                }
                if sweep_scope == "battlefield"
                else placements
            )
            search_area = final_search_area(
                battlefield.terrain, profile.engagement_plan
            )
            escape_targets: set[Position] = set()
            if sweep_scope == "battlefield" and search_area is not None:
                # The mobile final target cannot open doors: search the rooms
                # it can occupy first, and then only the cells outside them it
                # reaches through a door open on this board (the opening door
                # the approved route opened, final_escape_area).
                sweep_targets &= search_area
                escape_targets = {
                    position
                    for position in final_escape_area(
                        battlefield.terrain, profile.engagement_plan, snapshot
                    )
                    if navigator._static_walkable(position)
                }
            for position in sweep_targets | escape_targets:
                candidate = snapshot.grid_at(position)
                if (
                    candidate is not None
                    and candidate.known
                    and not candidate.has_monster
                    and self._quest_cell_confirmed_empty(snapshot, position)
                ):
                    surveyed.add(position)
            # A repeat round that finds nothing new is over within its bound (quest_sweep_repeat):
            # rest when hurt, then the KILL_ALL patrol's detection, hunt and give-up own the floor.
            if quest_sweep_repeat.spent(
                self, snapshot, hostiles,
                repeating=self._quest_strategy_sweep_rounds.get(profile.quest_id, 0) > 0,
            ):
                return quest_sweep_repeat.rest_key(self, snapshot)
            # Stationary enemies can now remain visible during the sweep.
            # Apply the same melee exclusion to static routes and to the
            # ordinary exploration fallback after the survey rounds finish.
            blocked = {
                Position(monster.position.y + dy, monster.position.x + dx)
                for monster in hostiles
                if monster.race_id in never_move_races
                for dy in (-1, 0, 1)
                for dx in (-1, 0, 1)
            }
            blocked.update(navigator.placement_sweep_blocked(
                self, snapshot, profile.engagement_plan
            ))
            sweep_targets.difference_update(blocked)
            escape_targets.difference_update(blocked)
            unsurveyed = (sweep_targets - surveyed) or (escape_targets - surveyed)
            if not unsurveyed:
                rounds = self._quest_strategy_sweep_rounds.get(profile.quest_id, 0) + 1
                self._quest_strategy_sweep_rounds[profile.quest_id] = rounds
                if rounds >= int(profile.engagement_plan.get("max_sweep_rounds", 3)):
                    # Every placement is confirmed empty but the quest is not
                    # complete: the targets are mobile (e.g. Q22's orcs) and have
                    # wandered off their placements. Waiting here just deadlocks
                    # until the loop guard stops the bot, so fall back to ordinary
                    # floor exploration to bring the strays into view. Combat
                    # and the shared hold decision still handle new threats.
                    step = self._explore_step(snapshot)
                    if step is not None and step not in blocked:
                        self.last_reason = "quest-strategy:placement-sweep-explore"
                        self._declare_explore_goal()
                        return self._step_toward(snapshot, step)
                    # Nothing left to explore either: the plan has ended with the
                    # quest open.  Every placement-sweep plan is a KILL_ALL one
                    # (QUEST_22/31/32/34), so the navigator hands the floor to the
                    # KILL_ALL patrol (kill_all_patrol, owner 2026-11-13
                    # 「作戦を完了しても終了しない場合、周回して敵を探す」), whose spent
                    # rounds give the quest up (quest_sweep_end).  n1-b life-432
                    # (Q34, 2026-12-07): a WAIT here held '5' until loop-detected.
                    return None
                surveyed.clear()
                self.last_reason = "quest-strategy:placement-sweep-repeat"
                return WAIT_KEY
            routes = [
                navigator._static_path(
                    snapshot.player.position, {placement}, blocked=blocked
                )
                for placement in unsurveyed
            ]
            routes = [route for route in routes if len(route) > 1]
            if routes:
                route = min(
                    routes,
                    key=lambda candidate: (
                        len(candidate), candidate[-1].y, candidate[-1].x
                    ),
                )
                self.last_reason = "quest-strategy:placement-sweep"
                self._declare_reach(route[-1])
                return self._step_toward(snapshot, route[1])
            self.last_reason = "quest:blocked:placement-sweep-route"
            return WAIT_KEY

        if final_target_phase:
            mobile_targets = [
                monster for monster in hostiles
                if monster.race_id not in never_move_races
            ]
            # Mobile monsters do not remain at their source placement.  Once the
            # fixed targets are cleared, walking to an empty original placement
            # can cycle forever at the goal.  Chase only a currently observed
            # mobile target; otherwise fall through to the reviewed placement
            # sweep below and search the whole battlefield.
            target_position = (
                mobile_targets[0].position
                if mobile_targets
                else last_seen_final
                if last_seen_final is not None
                else None
                if profile.quest_id == 31
                else self._quest_final_target_position(profile, never_move_races)
            )
            if target_position is not None:
                target_grid = snapshot.grid_at(target_position)
                if (
                    profile.quest_id == 34
                    and not mobile_targets
                    and target_grid is not None
                    and target_grid.known
                    and not target_grid.has_monster
                    and self._quest_cell_confirmed_empty(snapshot, target_position)
                    and target_position not in self._quest_strategy_surveyed_placements.get(34, set())
                ):
                    # One wait per source cell newly seen empty: the next board's placement sweep
                    # owns the floor (the cell is surveyed now).  Never repeated on one cell
                    # (n1-b life-425, 2026-12-01: 29 waits on [5,14] until loop-detected).
                    self._quest_strategy_surveyed_placements.setdefault(
                        34, set()
                    ).add(target_position)
                    self.last_reason = "quest-strategy:final-source-cleared"
                    return WAIT_KEY
                final_door_value = profile.engagement_plan.get("final_door")
                final_approach_value = profile.engagement_plan.get(
                    "final_door_approach"
                )
                if final_door_value is not None and final_approach_value is not None:
                    final_door = Position(*final_door_value)
                    final_approach = Position(*final_approach_value)
                    if final_door_open(snapshot, profile.engagement_plan):
                        self._q34_final_door_attempts = 0
                    else:
                        if snapshot.player.position == final_approach:
                            # Lock-pick attempts are exempt from the driver's
                            # cell-loop guard; bound them here instead.
                            attempts = self._q34_final_door_attempts
                            if attempts >= Q34_FINAL_DOOR_ATTEMPT_LIMIT:
                                self.last_reason = (
                                    "quest:blocked:q34-final-door-locked"
                                )
                                return WAIT_KEY
                            self._q34_final_door_attempts = (
                                attempts + _unanswered_pick(snapshot)
                            )
                            self.last_reason = "quest-strategy:open-final-door"
                            return OPEN_KEY + self._direction_key(
                                final_approach, final_door
                            )
                        step = self._quest_strategy_route_step(
                            snapshot, profile, final_approach
                        )
                        if step is not None:
                            self.last_reason = "quest-strategy:approach-final-door"
                            self._declare_reach(final_approach)
                            return self._step_toward(snapshot, step)
                step = self._quest_strategy_route_step(
                    snapshot, profile, target_position
                )
                final_target_goal = target_position
                if step is None:
                    self._claim_target_capture = []
                    try:
                        step = self._nearest_goal_step(
                            snapshot,
                            lambda candidate: (
                                candidate.position.distance_to(target_position) <= 1
                            ),
                        )
                    finally:
                        final_target_goal = self._take_claim_target()
                if step is not None:
                    self.last_reason = "quest-strategy:approach-final-target"
                    self._declare_reach(final_target_goal)
                    return self._step_toward(snapshot, step)

        # Thrown quest supplies can land between the player and the fixed hold.
        # Recover them before retaking the hold; otherwise normal loot routing
        # advances toward the object on one turn and this strategy immediately
        # walks back toward the hold on the next.
        required_torches = int(
            self._strategy_force_for_snapshot(snapshot, profile)
            .get("throwing_items", {}).get("lit_torch", 0)
        )
        needs_supply_recovery = (
            required_torches > 0
            and self._count_throwing_torches(snapshot) < required_torches
        )
        recovery_bounds = profile.engagement_plan.get("supply_recovery_bounds")

        def recoverable_supply(candidate: GridState) -> bool:
            if (
                candidate.object_count <= 0
                or not needs_supply_recovery
                or TVAL_LITE not in candidate.object_tvals
            ):
                return False
            if recovery_bounds is None:
                return True
            min_y, min_x, max_y, max_x = recovery_bounds
            return (
                min_y <= candidate.position.y <= max_y
                and min_x <= candidate.position.x <= max_x
            )

        here = snapshot.grid_at(snapshot.player.position)
        if here is not None and recoverable_supply(here):
            self.last_reason = "quest-strategy:recover-torch"
            return PICKUP_KEY
        pickup_step = self._nearest_goal_step(
            snapshot, recoverable_supply
        )
        if pickup_step is not None and not any(
            monster.race_id in never_move_races
            and pickup_step.distance_to(monster.position) <= 1
            for monster in hostiles
        ):
            self.last_reason = "quest-strategy:recover-torch"
            return self._step_toward(snapshot, pickup_step)

        # A room sweep's floor is its own (quest_hold_owner ``hold_owns_after_walk``): reaching the
        # hold here means its stops gave no step; their end answers, not the retake and the wait.
        if hold is not None and not quest_hold_owner.hold_owns_after_walk(self, snapshot):
            return quest_room_sweep.no_walk_key(self, snapshot)
        if not may_leave_hold and hold is not None and snapshot.player.position != hold:
            step = self._quest_strategy_route_step(snapshot, profile, hold)
            if step is not None:
                blocker = next((
                    monster for monster in hostiles
                    if monster.race_id in never_move_races
                    and step.distance_to(monster.position) <= 1
                ), None)
                if blocker is not None:
                    if profile.quest_id == 34:
                        self.last_reason = (
                            "quest:blocked:throw-outside-approved-point"
                        )
                        return WAIT_KEY
                    torch = self._first_item(snapshot, lambda item: item.is_torch)
                    if torch is not None:
                        self.last_reason = "quest-strategy:throw-never-move-blocker"
                        return (
                            reserved_item_command(self, snapshot, "throw", torch, suffix=self._direction_key(snapshot.player.position, blocker.position))
                        )
                    self.last_reason = "quest-strategy:avoid-never-move"
                    return WAIT_KEY
                self.last_reason = "quest-strategy:retake-hold"
                return self._step_toward(snapshot, step)
            self.last_reason = "quest-strategy:hold-unreachable"
            return WAIT_KEY

        # Fixed-position profiles keep their post even between visible waves.
        # Falling through to generic exploration makes the bot step away, then
        # immediately retake the hold on the following turn.  This also keeps
        # Q34 away from its NEVER_MOVE targets and the bee alcove until its turn.
        if hold is not None:
            if not mobile_visible and initial_hold_budget > 0:
                self._quest_strategy_initial_hold_turns[profile.quest_id] = min(
                    initial_hold_budget,
                    self._quest_strategy_initial_hold_turns.get(profile.quest_id, 0)
                    + 1,
                )
            self.last_reason = "quest-strategy:hold"
            return WAIT_KEY
        return None

    def _quest_strategy_for_errand_or_floor(
        self, snapshot: Snapshot
    ) -> StrategyProfile | None:
        snapshot = quest_board.shared(self, snapshot)   # a spare-gear probe asks the same quest
        floor_profile = self.approved_quest_strategy(snapshot.floor_key[2])
        if floor_profile is not None:
            return floor_profile
        if not snapshot.in_town:
            return None
        # Errand retention is itself part of town-departure readiness.  Do not
        # ask _fixed_quest_target here: for a force-ready untaken quest that
        # evaluates readiness -> departure -> Home deposits -> retention and
        # recursively returns here.  Supplies belong to the earliest approved
        # pending/taken quest regardless of whether departure is ready yet.
        # A taken quest is the work in flight, as for the fixed-quest head:
        # Q1 and Q34 tie on (level, id), and choosing Q1's five torches for
        # a taken Q34 shelved its twenty (n1-b life-283, 2026-10-31).
        known = self._known_fixed_quests(snapshot)
        candidates = [
            quest for quest in (self._in_flight_fixed_quests(known)
                                or known.values())
            if self.fixed_quest_supported(quest.id)
            and quest.status in {QUEST_STATUS_UNTAKEN, QUEST_STATUS_TAKEN}
            and self.approved_quest_strategy(quest.id) is not None
            and not self._untaken_quest_held_back(snapshot, quest)
        ]
        if not candidates:
            return None
        quest = min(candidates, key=self._fixed_quest_order)
        profile = self.approved_quest_strategy(quest.id)
        if quest.status == QUEST_STATUS_UNTAKEN and not self._opening_q34_active(snapshot):
            # Owner 2026-11-19 「条件がそろってから買い自宅に置く」 (quest_supply_gate): an untaken
            # quest short of its other conditions has no carry here either (n1-a life-531 kept
            # ten of Q33's scrolls in Telmora by this row); admitted, it carries the resolved
            # force its head row asks (40 Teleportation scrolls, not the profile's 10).
            if not quest_supply_gate.admitted(self, snapshot, profile):
                return None
            return replace(profile, required_force=self._strategy_force_for_snapshot(snapshot, profile))
        return profile

    @staticmethod
    def _in_flight_fixed_quests(known_quests) -> list[QuestState]:
        """Taken fixed quests other than the birth-time win quests."""
        return [
            quest for quest in known_quests.values()
            if quest.fixed
            and quest.status == QUEST_STATUS_TAKEN
            and quest.id not in WIN_QUEST_IDS
        ]

    @claims(ClaimOwner.QUEST_REQUEST)
    def _fixed_quest_key(
        self, snapshot: Snapshot, hostiles: list[MonsterState]
    ) -> str | None:
        if self._physical_adjacent_hostiles(snapshot):
            return None
        if snapshot.in_town:
            # A claimed floor reward is part of the quest transaction and must
            # finish before selecting or travelling to another fixed quest
            # (town_quest_reward; a full pack releases this rung so the town
            # owners can make room for it).
            from hengbot import town_quest_reward
            reward_key = town_quest_reward.reward_key(self, snapshot)
            if reward_key is not None or self._fixed_quest_reward_pending is not None:
                return reward_key

            # Fixed-quest travel used to bypass ordinary town readiness entirely.
            # Let the town router shed weight at Home before accepting, claiming,
            # or travelling to another fixed quest.
            if self._inventory_overweight(snapshot) and not allows_overweight_travel(self, snapshot):
                return None

            # The *Identify* expedition owns the town it travelled to.  The
            # return below sent it back from Morivant on arrival and it left
            # again, 500 gold a leg (n1-a life-486 11:41: 5,061 gold to 61,
            # owner 10-26 「辺境以外で金欠になるのを阻止する」).
            if (self._morivant_full_identify is not None
                    and self._morivant_full_identify.phase == "travel"):
                return None
            # So do the Word of Recall circuit and the Black Market tour
            # (_cross_town_trip_holds_town; n1-c life-216 2026-11-17 17:28).
            if self._cross_town_trip_holds_town(snapshot):
                return None

            fixed_quest_candidates = [
                quest for quest in self._known_fixed_quests(snapshot).values()
                if self.fixed_quest_supported(quest.id)
                and quest.status in {
                    QUEST_STATUS_UNTAKEN,
                    QUEST_STATUS_TAKEN,
                    QUEST_STATUS_COMPLETED,
                }
                and self.approved_quest_strategy(quest.id) is not None
                and not self._untaken_quest_held_back(snapshot, quest)
            ]
            fixed_quest_head = self._fixed_quest_head(snapshot)
            travel_quest = fixed_quest_head
            if (
                travel_quest is not None
                and (
                    self.approved_quest_strategy(travel_quest.id) is None
                    or (
                        travel_quest.status == QUEST_STATUS_UNTAKEN
                        and not self._fixed_quest_ready_for_travel(
                            snapshot, travel_quest.id
                        )
                    )
                )
            ):
                travel_quest = None
            current_town_id = self._effective_town_id(snapshot)
            if travel_quest is None and current_town_id == 1:
                if (
                    fixed_quest_head is not None
                    and fixed_quest_head.status == QUEST_STATUS_UNTAKEN
                ):
                    return self._prepare_return_1_candidate(
                        snapshot, fixed_quest_head
                    )
                key = self._town_teleport_key(snapshot, 0, producer="quest-request", reason="fixedquest:prepare-return")
                if key is not None:
                    self.last_reason = "fixedquest:q2-teleport"
                return key
            if (
                travel_quest is None
                and current_town_id != 0
                and any(
                    quest.status == QUEST_STATUS_UNTAKEN
                    for quest in fixed_quest_candidates
                )
            ):
                # A previous process may already have travelled before the
                # reviewed preparation contract was complete.  Once no fixed
                # quest is ready here, return by inn to the base town instead
                # of dropping through to generic town wandering.
                untaken = tuple(sorted(
                    (quest for quest in fixed_quest_candidates
                     if quest.status == QUEST_STATUS_UNTAKEN),
                    key=self._fixed_quest_order,
                ))
                return self._prepare_return_3_candidate(snapshot, untaken)
            target_town = (
                FIXED_QUEST_TOWNS.get(travel_quest.id, 0)
                if travel_quest is not None else None
            )
            if target_town is not None and current_town_id != target_town:
                if (
                    snapshot.visited_town_ids is None
                    or target_town not in snapshot.visited_town_ids
                ):
                    self._town_travel_rumor_pending = target_town
                    # Process rumors now, before shopping or another town route
                    # can starve the unlock.  Never send the inn travel command
                    # until the destination appears in exported progress.
                    return self._town_special_key(snapshot)
                if self._town_travel_rumor_pending == target_town:
                    self._town_travel_rumor_pending = None
                if travel_quest is not None and travel_quest.id == 2:
                    self._telmora_q2_errand = True
                if travel_quest.id != 22:
                    key = self._town_teleport_key(snapshot, target_town, producer="quest-request", reason="fixedquest:prepare-return")
                    if key is not None:
                        self.last_reason = f"fixedquest:q{travel_quest.id}-travel"
                    return key
                required_gold = (
                    TOWN_TELEPORT_COST if target_town == 0
                    else 2 * TOWN_TELEPORT_COST
                )
                if snapshot.player.gold < required_gold:
                    return self._town_teleport_key(snapshot, target_town, producer="quest-request", reason="fixedquest:prepare-return")
                reason = "fixedquest:q22-travel"
                context = self._decision_context
                if context is None:
                    key = self._town_teleport_key(snapshot, target_town, producer="quest-request", reason="fixedquest:prepare-return")
                    if key is not None:
                        self.last_reason = reason
                    return key
                route_result = self._town_teleport_route(snapshot, target_town)
                candidate_identity = object()
                if route_result.failure is not None:
                    reason = "fixedquest:q22-travel:route-unavailable"
                    declaration = QuestTravelDeclaration(
                        quest_id=22,
                        quest_status=travel_quest.status,
                        stage="travel-route-unavailable",
                        source_town_id=current_town_id,
                        destination_town_id=target_town,
                        floor=snapshot.floor_key,
                        goal=None,
                        first_step=None,
                        bfs_rank=None,
                        composed_key=WAIT_KEY,
                        decision_identity=context.identity,
                        candidate_identity=candidate_identity,
                    )
                    self.last_reason = reason
                    return DecisionCandidate(
                        WAIT_KEY, reason=reason,
                        decision_identity=context.identity,
                        route_declaration=declaration,
                        identity=candidate_identity,
                    )
                key = self._town_teleport_route_key(snapshot, route_result, target_town, reason)
                if key is None:
                    return None
                self.last_reason = reason
                if route_result.route is None:
                    return key
                route = route_result.route
                declaration = QuestTravelDeclaration(
                    quest_id=22,
                    quest_status=travel_quest.status,
                    stage="travel",
                    source_town_id=current_town_id,
                    destination_town_id=target_town,
                    floor=snapshot.floor_key,
                    goal=route.target,
                    first_step=route.first_step,
                    bfs_rank=route.remaining_edges,
                    composed_key=key,
                    decision_identity=context.identity,
                    candidate_identity=candidate_identity,
                )
                return DecisionCandidate(
                    key, reason=reason,
                    decision_identity=context.identity,
                    route_declaration=declaration,
                    identity=candidate_identity,
                )
        quest_id = self._fixed_quest_target(snapshot)
        if quest_id is None:
            return None
        quest = self._known_fixed_quests(snapshot).get(quest_id)
        if quest is None:
            return None
        if quest.status == QUEST_STATUS_FAILED:
            return (self._fixed_quest_report_failed_key(snapshot, quest_id)
                    if snapshot.in_town else None)
        if quest_id == 2:
            travel = self._telmora_q2_travel_key(snapshot, quest)
            if travel is not None:
                return travel
        info = self._quest_knowledge.get(quest_id)
        if info is not None and info.type in {QUEST_TYPE_KILL_LEVEL, QUEST_TYPE_KILL_NUMBER}:
            if snapshot.in_town and self._fixed_quest_reward_pending == quest_id:
                return self._fixed_quest_reward_key(snapshot, quest_id)
            if quest.status == QUEST_STATUS_COMPLETED:
                if not snapshot.in_town:
                    return_start.start(self)
                    key = self._return_to_town_key(snapshot, hostiles)
                    # The return's bounded stationary holds keep their own
                    # labels, which the cell guard exempts (n1-b life-293).
                    if key is not None and self.last_reason not in RETURN_STATIONARY_REASONS:
                        self.last_reason = "fixedquest:claim:return"
                    return key
                from hengbot import town_quest_reward
                return town_quest_reward.claim_key(self, snapshot, quest_id)
            if quest.status == QUEST_STATUS_UNTAKEN:
                if (
                    not snapshot.in_town
                    or (quest_id == 2 and self.approved_quest_strategy(2) is None)
                    or quest_id not in EXECUTABLE_QUEST_STRATEGY_IDS
                    or not self._fixed_quest_ready(snapshot, quest_id)
                ):
                    return None
                return self._fixed_quest_request_key(snapshot, quest_id)
            # A taken kill quest uses ordinary entrance routing and stair
            # descent; its dungeon is the observed target
            # (_taken_kill_quest_dungeon).
            return None
        if snapshot.floor_key[2] == quest_id:
            if quest.status == QUEST_STATUS_COMPLETED:
                return self._fixed_quest_exit_key(snapshot, quest_id)
            return None
        if not snapshot.in_town:
            return None
        if self._fixed_quest_reward_pending == quest_id:
            return self._fixed_quest_reward_key(snapshot, quest_id)
        if quest.status == QUEST_STATUS_COMPLETED:
            from hengbot import town_quest_reward
            return town_quest_reward.claim_key(self, snapshot, quest_id)
        if quest.status == QUEST_STATUS_TAKEN:
            # The entry asks the acceptance's own force question of the loadout worn now
            # (``_approved_strategy_force_ready``; supervisor 2026-11-28: n1-b life-421 accepted
            # quest 31 at 173.88 melee, the visit's equipment transaction then wore a stat-stick
            # sub-hand weapon, and it entered at 5.85 against the 55 asked).  Not ready: the
            # ordinary flow goes on (the next visit's search) and the next board asks again.
            entry_profile = self.approved_quest_strategy(quest_id)
            if (entry_profile is not None
                    and not self._approved_strategy_force_ready(snapshot, entry_profile)):
                return None
            info = self._quest_knowledge.get(quest_id)
            if self.approved_quest_strategy(quest_id) is not None and info is not None and info.battlefield is not None:
                navigator = self._quest_navigators.setdefault(
                    quest_id, QuestFloorNavigator(quest_id, info.battlefield)
                )
                return navigator.enter_from_town(self, snapshot, quest_id)
            return self._fixed_quest_enter_key(snapshot, quest_id)
        if (
            quest.status == QUEST_STATUS_UNTAKEN
            and (quest_id != 2 or self.approved_quest_strategy(2) is not None)
            and quest_id in EXECUTABLE_QUEST_STRATEGY_IDS
            and self._fixed_quest_ready(snapshot, quest_id)
        ):
            return self._fixed_quest_request_key(snapshot, quest_id)
        return None

    def _fixed_quest_request_key(self, snapshot: Snapshot, quest_id: int) -> str | None:
        """A ready quest is requested, after what it would like carried in (quest_optional_carry)."""
        scan = quest_optional_carry.scan_key(self, snapshot, quest_id)
        if scan is not None:
            return scan
        if quest_optional_carry.before_acceptance(self, snapshot, quest_id):
            return None
        return self._fixed_quest_building_key(
            snapshot, quest_id, "fixedquest:request", set_reward_pending=False
        )

    def _fixed_quest_report_failed_key(self, snapshot: Snapshot, quest_id: int) -> str | None:
        """Report a FAILED quest at its building: enter it and select the quest.

        market/building-quest.cpp castle_quest shows the quest's text and turns
        FAILED into FAILED_DONE, with no prompt (print_questinfo only writes
        the screen), and asks for the town to be rebuilt, which leaving the
        building does (cmd-building.cpp do_cmd_building: ``leaving``).  The
        building's 'q' is BACT_QUEST (lib/edit/towns buildingRules, action 6),
        the same keys as a request or a claim; no reward follows.
        """
        return self._fixed_quest_building_key(
            snapshot, quest_id, REPORT_FAILED_REASON, set_reward_pending=False
        )

    def _fixed_quest_prepare_return_required(self, snapshot: Snapshot) -> bool:
        """Whether stage-2 quest travel, rather than new town work, owns now."""
        if not snapshot.in_town or self._inventory_overweight(snapshot):
            return False
        candidates = [
            quest for quest in self._known_fixed_quests(snapshot).values()
            if self.fixed_quest_supported(quest.id)
            and quest.status in {
                QUEST_STATUS_UNTAKEN,
                QUEST_STATUS_TAKEN,
                QUEST_STATUS_COMPLETED,
            }
            and self.approved_quest_strategy(quest.id) is not None
            and not self._untaken_quest_held_back(snapshot, quest)
        ]
        head = self._fixed_quest_head(snapshot)
        travel = head
        if (
            travel is not None
            and (
                self.approved_quest_strategy(travel.id) is None
                or (
                    travel.status == QUEST_STATUS_UNTAKEN
                    and not self._fixed_quest_ready_for_travel(snapshot, travel.id)
                )
            )
        ):
            travel = None
        town_id = self._effective_town_id(snapshot)
        return bool(
            travel is None
            and (
                town_id == 1
                or (
                    town_id != 0
                    and any(
                        quest.status == QUEST_STATUS_UNTAKEN
                        for quest in candidates
                    )
                )
            )
        )

    def _prepare_return_1_candidate(
        self, snapshot: Snapshot, quest: object
    ) -> str | None:
        """Publish the town-1 prepare-return branch independently."""
        return self._prepare_return_candidate(
            snapshot, quest, "return-1", (quest.id,),
            retain_unavailable=self._retain_return_1_unavailable(snapshot),
        )

    def _prepare_return_3_candidate(
        self, snapshot: Snapshot, quests: tuple[object, ...]
    ) -> str | None:
        """Publish the non-base-town prepare-return branch independently."""
        return self._prepare_return_candidate(
            snapshot, quests[0], "return-3", tuple(quest.id for quest in quests),
            retain_unavailable=self._retain_return_3_unavailable(snapshot),
        )

    def _retain_return_1_unavailable(self, snapshot: Snapshot) -> bool:
        """Return-1's independently revertable route-failure retention."""
        return True

    def _retain_return_3_unavailable(self, snapshot: Snapshot) -> bool:
        """Return-3's independently revertable route-failure retention."""
        return True

    @claims(ClaimOwner.QUEST_REQUEST)
    def _prepare_return_candidate(
        self, snapshot: Snapshot, quest: object, producer_branch: str,
        qualifying_quest_ids: tuple[int, ...], *, retain_unavailable: bool,
    ) -> str | None:
        """Publish one exact prepare-return proposal after its caller gates."""
        if snapshot.player.gold < TOWN_TELEPORT_COST:
            return self._town_teleport_key(snapshot, 0, producer="quest-request", reason="fixedquest:prepare-return")
        context = self._decision_context
        if context is None:
            key = self._town_teleport_key(snapshot, 0, producer="quest-request", reason="fixedquest:prepare-return")
            if key is not None:
                self.last_reason = "fixedquest:prepare-return"
                self._adopt_decision_goal()
            return key
        result = self._town_teleport_route(snapshot, 0)
        reason = "fixedquest:prepare-return"
        candidate_identity = object()
        if result.failure is not None:
            if not retain_unavailable or self._can_compose_shop_observation(snapshot):
                return None
            reason = "fixedquest:prepare-return:route-unavailable"
            declaration = QuestTravelDeclaration(
                quest_id=quest.id, quest_status=quest.status,
                stage="prepare-return-route-unavailable",
                source_town_id=self._effective_town_id(snapshot),
                destination_town_id=0, floor=snapshot.floor_key,
                goal=None, first_step=None, bfs_rank=None,
                composed_key=WAIT_KEY, decision_identity=context.identity,
                candidate_identity=candidate_identity,
                producer_branch=producer_branch,
                qualifying_quest_ids=qualifying_quest_ids,
            )
            self.last_reason = reason
            return DecisionCandidate(
                WAIT_KEY, reason=reason, decision_identity=context.identity,
                route_declaration=declaration, identity=candidate_identity,
            )
        key = self._town_teleport_route_key(snapshot, result, 0, reason)
        if key is None:
            return None
        self.last_reason = reason
        if result.route is None:
            return key
        route = result.route
        declaration = QuestTravelDeclaration(
            quest_id=quest.id, quest_status=quest.status,
            stage="prepare-return", source_town_id=self._effective_town_id(snapshot),
            destination_town_id=0, floor=snapshot.floor_key,
            goal=route.target, first_step=route.first_step,
            bfs_rank=route.remaining_edges, composed_key=key,
            decision_identity=context.identity,
            candidate_identity=candidate_identity,
            producer_branch=producer_branch,
            qualifying_quest_ids=qualifying_quest_ids,
        )
        return DecisionCandidate(
            key, reason=reason, decision_identity=context.identity,
            route_declaration=declaration, identity=candidate_identity,
        )

    def _quest_target_race_id(self, quest: QuestState) -> int | None:
        """Join a fixed target from knowledge, otherwise use disclosed runtime data."""
        info = self._quest_knowledge.get(quest.id)
        if info is not None and info.monrace_id > 0:
            return info.monrace_id
        return quest.r_idx

    @staticmethod
    def _kill_quest_completion_target(
        quest: QuestState, info: QuestInfo | None
    ) -> int | None:
        """Return the counter that completes each supported kill-quest type."""
        quest_type = info.type if info is not None else quest.type
        if quest_type == QUEST_TYPE_KILL_LEVEL:
            # KILL_LEVEL advances cur_num until max_num; num_mon describes the
            # generated pack and is not necessarily the completion threshold.
            return (
                quest.max_num
                if quest.max_num is not None
                else (info.max_num if info is not None else None)
            )
        if quest_type == QUEST_TYPE_KILL_NUMBER:
            return (
                quest.num_mon
                if quest.num_mon is not None
                else (info.num_mon if info is not None else None)
            )
        if quest_type == QUEST_TYPE_RANDOM:
            return (
                quest.max_num
                if quest.max_num is not None
                else (info.max_num if info is not None else None)
            )
        return None

    def _kill_quest_exit_would_fail(self, snapshot: Snapshot) -> bool:
        quest_id = self._active_kill_quest_id(snapshot)
        if quest_id is None:
            return False
        if self._unviable_quest_floor == snapshot.floor_key:
            return False
        info = self._quest_knowledge.get(quest_id)
        return info is not None and (
            bool(info.flags & QUEST_FLAG_ONCE) or info.type == QUEST_TYPE_RANDOM
        )

    def _quest_floor_exit_locked(self, snapshot: Snapshot) -> bool:
        """Protect an incomplete kill attempt, with bounded survival releases."""
        # Owner 2026-11-20 「帰還による離脱は成功時と魔力復活の薬を予定の倍以上使ったときのみ」: on the
        # 99F/100F floors of the finale's expedition the battle's two recall cases are the only
        # way off; no other release (the unviable-quest latch, the escape kit, the panic HP)
        # opens the exit, and the stairs of an ordinary return stay shut with it (n1-c
        # life-217 2026-11-21 12:29:06: the unviable-quest latch opened it, the return took the
        # up stairs under the arrival to 98F and read Word of Recall there).
        if angband_finale_battle.applies(self, snapshot):
            return not angband_finale_battle.recall_permitted(self, snapshot)
        if self._unviable_quest_floor == snapshot.floor_key:
            return False
        # Owner 2026-11-19 「99F 100Fの戦い方をまだ作っていない」: no kill attempt past the
        # Angband cap (Oberon's 99F); the up stairs are the way on (angband_cap).
        if angband_cap.climbing(snapshot, self):
            return False
        quest_id = self._active_kill_quest_id(snapshot)
        if quest_id is None:
            return False
        # A deepest-floor quest is not worth continuing after both usable
        # escape-scroll rungs are gone.  Release the lock so the ordinary
        # escape-kit return can read recall (or walk out).
        if self._deepest_floor_escape_kit_empty(snapshot):
            return False
        # Once relocation is exhausted, dying on the floor is worse than the
        # visible loss of even an ONCE/RANDOM quest.
        # Owner 2026-11-19 「階段へ逃げず戦い続ける」: not on Quest 33 (quest_summon_answer.fights_on).
        if (snapshot.player.hp_ratio <= PANIC_HP_RATIO and self._escape_scroll(snapshot) is None
                and not quest_summon_answer.fights_on(self, snapshot)):
            return False
        # Starvation kills through paralysis with HP untouched, so the panic
        # release above never sees it coming. Weak-or-worse with nothing edible
        # is the same "worse than losing the quest" call.
        if self._starving_with_nothing_edible(snapshot):
            return False
        # Owner 2026-11-01: a runtime RANDOM quest floor is left once the
        # teleport reserve is drawn down (random_quest_reserve).
        if random_quest_reserve.teleport_reserve_spent(self, snapshot):
            return False
        # Owner 2026-11-10 (G2) 「0本になったら帰還」: no blindness cure left.
        if random_quest_reserve.blind_cures_spent(self, snapshot):
            return False
        # Depth quests that Hengband does not fail on leave may regenerate a bad
        # floor after the ordinary stuck budget is exhausted. Runtime RANDOM
        # quests deliberately accept the loss at that same genuine-stall
        # boundary, independent of static quest knowledge.
        if (
            (
                self._runtime_random_quest(snapshot, quest_id)
                or not self._kill_quest_exit_would_fail(snapshot)
            )
            and self._stuck_escape_streak >= STUCK_ESCAPE_LIMIT
        ):
            return False
        # Owner 2026-11-08 「全域を2回覆ったら諦める」: a RANDOM quest's floor whose grids the
        # search covered twice without the target seen (quest_target_search).
        if quest_target_search.coverage_given_up(self, snapshot):
            return False
        return True

    def _starving_with_nothing_edible(self, snapshot: Snapshot) -> bool:
        """Weak or worse from hunger with no food: the floor can no longer keep us."""
        return (
            snapshot.player.food_state in {"weak", "fainting"}
            and self._find_edible(snapshot) is None
        )

    def _runtime_random_quest(self, snapshot: Snapshot, quest_id: int) -> bool:
        """The quest is RANDOM by static knowledge, else by its runtime type."""
        info = self._quest_knowledge.get(quest_id)
        quest = snapshot.quests[quest_id]
        return (info.type if info is not None else quest.type) == QUEST_TYPE_RANDOM

    def _on_random_quest_floor(self, snapshot: Snapshot) -> bool:
        """This floor's quest id is a runtime RANDOM quest (a fixed quest's is not)."""
        quest_id = snapshot.floor_key[2]
        return quest_id != 0 and quest_id in snapshot.quests and self._runtime_random_quest(snapshot, quest_id)

    def quest_leave_confirmation_owned(self, snapshot: Snapshot, key) -> bool:
        """Whether a stair key posted now owns 「本当にこの階を去りますか？」.

        cmd-move.cpp confirm_leave_level asks it on an incomplete RANDOM (or
        ONCE) quest floor, and 'y' forfeits the quest.  The stair operation
        answers it when the shared light judgment releases the return exit
        lock (fixed ONCE or runtime kill quest), or when the runtime kill
        quest's own exit lock has released, or when a breeder stalemate
        abandons a kill-all quest floor (breeder_quest), or when the Quest 25
        plan steps on its start stair (quest25_battle), or when an escape
        that names the quest loss (QUEST_FAIL_STAIR_REASONS) takes the stair
        with the lock released.  n1-c life-201 (2026-11-12 13:21, Quest 31
        『柳じじい』 22F): emergency:stairs-quest-fail's '<' after the last
        Teleport scroll met the unowned question on the fixed ONCE quest floor
        and stopped.  A stair posted while the lock holds leaves the question
        unowned so the executor stops visibly.
        """
        return (
            key in {UP_STAIRS_KEY, DOWN_STAIRS_KEY}
            and not snapshot.in_town
            and (
                self._light_releases_quest_exit(snapshot)
                or breeder_quest.abandons_floor(self, snapshot)
                or quest25_battle.owns_leave_confirmation(self, snapshot)
                or (
                    self.last_reason in QUEST_FAIL_STAIR_REASONS
                    and not self._quest_floor_exit_locked(snapshot)
                )
                or (
                    self._active_fixed_quest_id(snapshot) is None
                    and self._active_kill_quest_id(snapshot) is not None
                    and not self._quest_floor_exit_locked(snapshot)
                )
            )
        )

    def _quest_exit_would_fail(self, snapshot: Snapshot) -> bool:
        """Match Hengband's leave_quest_check for visible escape reasons."""
        active_fixed = self._active_fixed_quest_id(snapshot)
        info = self._quest_knowledge.get(active_fixed) if active_fixed is not None else None
        if info is not None and info.type == QUEST_TYPE_FIND_EXIT:
            return False  # player-move.cpp:256 completes it on the exit, before the check
        return self._kill_quest_exit_would_fail(snapshot) or (
            active_fixed is not None and self._fixed_quest_is_once(active_fixed)
        )

    def _taken_kill_quest_dungeon(self, snapshot: Snapshot) -> int | None:
        """The dungeon of the taken fixed kill quest, the board's target.

        Selected with the other dungeon targets on every board.  It used to
        be assigned inside _fixed_quest_key, after observation had put the
        conquest target back, so boards that never reach that rung (a store
        page, the board after a recall read) disagreed with the read and the
        recall was cancelled as wrong-destination (n1-a life-466 2026-11-02
        23:18, Yeek cave read / Labyrinth on the next board, read/cancel x2).
        """
        quest_id = self._fixed_quest_target(snapshot)
        if quest_id is None or quest_id == self._fixed_quest_reward_pending:
            return None
        quest = self._known_fixed_quests(snapshot).get(quest_id)
        info = self._quest_knowledge.get(quest_id)
        if (
            quest is None
            or quest.status != QUEST_STATUS_TAKEN
            or info is None
            or info.type not in {QUEST_TYPE_KILL_LEVEL, QUEST_TYPE_KILL_NUMBER}
        ):
            return None
        return info.dungeon

    def _fixed_quest_target(self, snapshot: Snapshot) -> int | None:
        def supported(quest_id: int) -> bool:
            # TODO(tower): add quests 5/6/7 to the allowlist only with
            # direction-aware QUEST_UP/QUEST_DOWN progression across all three
            # linked floors.  The final floor is not shaped like 5 and 6.
            return self.fixed_quest_supported(quest_id) and not (
                quest_id == 2
                and (
                    snapshot.visited_town_ids is None
                    or 1 not in snapshot.visited_town_ids
                )
            )

        floor_quest = snapshot.floor_key[2]
        if supported(floor_quest):
            return floor_quest
        pending = self._fixed_quest_reward_pending
        if pending is not None and supported(pending):
            return pending

        quest = self._fixed_quest_head(snapshot)
        if quest is None or not supported(quest.id):
            return None
        if quest.status in {
            QUEST_STATUS_TAKEN, QUEST_STATUS_COMPLETED, QUEST_STATUS_FAILED,
        }:
            return quest.id
        if (
            quest.status == QUEST_STATUS_UNTAKEN
            and self._fixed_quest_is_offered(snapshot, quest.id)
            and self._fixed_quest_ready(snapshot, quest.id)
        ):
            return quest.id
        return None

    def _fixed_quest_head(self, snapshot: Snapshot) -> QuestState | None:
        """Select one transaction head before readiness or routing is tested."""
        cache = getattr(self, "_fixed_quest_head_cache", None)
        if cache is None:
            cache = {}
            self._fixed_quest_head_cache = cache
        identity = id(snapshot)
        cached = cache.get(identity)
        if cached is not None and cached[0] is snapshot:
            return cached[1]
        head = self._uncached_fixed_quest_head(snapshot)
        cache[identity] = (snapshot, head)
        return head

    def _uncached_fixed_quest_head(
        self, snapshot: Snapshot
    ) -> QuestState | None:
        key = (
            tuple(sorted(snapshot.quests.items())),
            snapshot.in_town,
            snapshot.town_id,
            snapshot.player.class_id,
            snapshot.player.level,
            self._fixed_quest_offers,
            id(self._quest_knowledge),
            id(self._quest_strategies),
            self._instance_profile,
            quest_value.memo_key(snapshot),
        )
        return decision_memo(
            self,
            "uncached-fixed-quest-head",
            snapshot,
            key,
            lambda: self._build_fixed_quest_head(snapshot),
        )

    def _build_fixed_quest_head(
        self, snapshot: Snapshot
    ) -> QuestState | None:
        """Compute a head from the exact snapshot and immutable quest tables."""
        def supported(quest: QuestState) -> bool:
            return self.fixed_quest_supported(quest.id)

        # Never accept or prepare another fixed quest while real work is in
        # flight. The birth-time win quests are the only intentional exception.
        known_quests = self._known_fixed_quests(snapshot)
        taken = self._in_flight_fixed_quests(known_quests)
        supported_taken = [quest for quest in taken if supported(quest)]
        if supported_taken:
            return min(supported_taken, key=self._fixed_quest_order)
        if taken:
            return None

        completed = [
            quest for quest in known_quests.values()
            if supported(quest) and quest.status == QUEST_STATUS_COMPLETED
        ]
        if completed:
            return min(completed, key=self._fixed_quest_order)

        # A FAILED quest whose building in this town still holds it is
        # reported there (``_fixed_quest_report_failed_key``): until then the
        # town map keeps the building on the failed quest and the chain's next
        # quest is never offered (lib/edit/towns 01_Outpost_Full.jsonc: Q25
        # only at $QUEST18 4 or 6; n1-b life-397 and n1-c life-207 recalled out
        # of Q18 and never saw Q25).  The report only; a failed quest is never
        # entered again.
        failed = [
            quest for quest in known_quests.values()
            if supported(quest) and quest.status == QUEST_STATUS_FAILED
            and self._fixed_quest_is_offered(snapshot, quest.id)
        ]
        if failed:
            return min(failed, key=self._fixed_quest_order)

        # The reviewed birth route is explicitly Q34-first; retain that transaction
        # head from procurement through acceptance (the order below puts Q34 first
        # among the level-five quests too, _fixed_quest_order).
        if self._opening_q34_active(snapshot):
            opening_q34 = known_quests.get(34)
            if opening_q34 is not None and supported(opening_q34):
                return opening_q34

        # A non_urgent quest short of its condition is passed over (QUEST_32, owner 2026-11-19
        # 「条件を満たした時だけ割り込む」): the next quest is taken; once met it is in its place.
        untaken = [
            quest for quest in known_quests.values()
            if supported(quest)
            and quest.status == QUEST_STATUS_UNTAKEN
            and (
                quest.id in FIXED_QUEST_ALWAYS_OFFERED
                or self._fixed_quest_is_offered(snapshot, quest.id)
            )
            and not self._untaken_quest_held_back(snapshot, quest)
        ]
        return min(untaken, key=self._fixed_quest_order) if untaken else None

    def _untaken_quest_held_back(self, snapshot: Snapshot, quest: QuestState) -> bool:
        """An untaken quest the fixed-quest order, its travel and its supplies pass over now.

        A ``non_urgent`` quest short of its power condition (quest_one_turn_kill, owner 2026-11-19
        「条件を満たした時だけ割り込む」), and, 2026-11-27 (owner 「Q25を放棄して確定入手テレパシーを
        諦めた代償」), a quest whose reward the character does not need while its measured risk is
        not small, or a needed risky one below its level (quest_value).  The next quest is taken
        in its place; nothing waits for it."""
        return quest.status == QUEST_STATUS_UNTAKEN and (
            quest_one_turn_kill.holds_back(self, snapshot, quest.id)
            or quest_value.holds_back(self, snapshot, quest.id))

    def _fixed_quest_order(self, quest: QuestState) -> tuple[int, int, int]:
        """The fixed-quest order: by level, the first quest of the birth route (Q34) before the
        others of its level, then by id.

        Owner 2026-11-28 「Q34は開始直後に固定で受けるようにしていたものである。基本的には受ける方が
        圧倒的に得である。」: a character the CL1 opening released (an unbuyable row,
        quest_opening_readiness) or one past CL1 keeps Q34 ahead of Q1 and Q14 (the same level 5)
        and takes it as soon as its rows are met.  n1-b life-421, a Klackon Magic-Eater whose
        melee 2.88 missed the 3.5 row at CL1, was released, took Q1 (CL9) and Q14 (CL16) by the
        (level, id) order, and Q34 only at CL31."""
        quest_id = quest.id
        info = self._quest_knowledge.get(quest_id)
        level = info.level if info is not None else quest.level
        return level, int(quest_id != BIRTH_ROUTE_FIRST_QUEST_ID), quest_id

    @staticmethod
    def _quest_abort_hp_ratio(profile) -> float | None:
        """The approved strategy's withdrawal HP line, None when it allows none."""
        abort = profile.abort_conditions
        return float(abort.get("hp_ratio", 0)) if abort.get("allowed", False) else None

    def _fixed_quest_is_once(self, quest_id: int) -> bool:
        info = self._quest_knowledge.get(quest_id)
        return info is None or bool(info.flags & QUEST_FLAG_ONCE)

    def _q1_visit_light_fuel(self, snapshot: Snapshot) -> float:
        from hengbot.quest_navigator import DEFAULT_HOLD_BUDGET, SWEEP_BUDGET
        profile = self.approved_quest_strategy(1)
        info = self._quest_knowledge[1]
        # The approved wait, one kill window per opponent, static navigation,
        # and loot sweep. At native speed 110 one action burns one fuel unit
        # (src/object/lite-processor.cpp:18). Slow players need proportionally more.
        actions = (
            int(profile.engagement_plan.get("hold_budget", DEFAULT_HOLD_BUDGET))
            + info.threat_roster_count * FIXED_QUEST_TOUGHEST_KILL_TURNS
            + len(info.battlefield.terrain) + SWEEP_BUDGET
        )
        return actions * self._speed_energy(110) / self._speed_energy(snapshot.player.speed)

    def _fixed_quest_ready(self, snapshot: Snapshot, quest_id: int) -> bool:
        return self._evaluate_fixed_quest_readiness(
            snapshot, quest_id, require_target_town=True
        )

    def _fixed_quest_ready_for_travel(
        self, snapshot: Snapshot, quest_id: int
    ) -> bool:
        """Check the quest contract before travelling to its acceptance town."""
        return self._evaluate_fixed_quest_readiness(
            snapshot, quest_id, require_target_town=False
        )

    def _evaluate_fixed_quest_readiness(
        self,
        snapshot: Snapshot,
        quest_id: int,
        *,
        require_target_town: bool,
        commit: bool = True,
        telemetry_sink: list | None = None,
    ) -> bool:
        """``commit=False`` reads the verdict without recording the telemetry."""
        telemetry = {
            "quest_id": quest_id,
            "roster_size": 0,
            "toughest_r_idx": None,
            "worst_adjacent": None,
            "hp_healing_budget": permanent_max_hp(snapshot.player),
            "hasted": False,
            "verdict": False,
        }
        if commit:
            self._fixed_quest_readiness = telemetry
        if telemetry_sink is not None:
            telemetry_sink.append(telemetry)

        def reject(reason: str) -> bool:
            telemetry["reason"] = reason
            return False

        allowed_towns = {-1, FIXED_QUEST_TOWNS.get(quest_id, 0)}
        if (
            require_target_town
            and self._effective_town_id(snapshot) not in allowed_towns
        ):
            return reject("not-in-town")
        info = self._quest_knowledge.get(quest_id)
        if info is None:
            return reject("unknown-quest")
        telemetry["roster_size"] = info.threat_roster_count
        profile = self.approved_quest_strategy(quest_id)
        if profile is not None and not self._approved_strategy_force_ready(snapshot, profile):
            return reject("strategy-force")
        if snapshot.player.hp < snapshot.player.max_hp:
            return reject("not-full-hp")
        if not self._temporary_status_clear(snapshot):
            return reject("temporary-status")
        if not self._combat_weapon_ready(snapshot):
            return reject("combat-weapon")
        if PACK_CAPACITY - len(snapshot.inventory) < MIN_FREE_PACK_SLOTS:
            return reject("pack-space")
        # Approved fixed quests own an explicit, reviewed preparation contract.
        # The ordinary dungeon departure gate additionally requires a complete
        # Home equipment scan and no pending Home deposit; those are town
        # administration, not quest-entry safety, and previously stranded a
        # fully prepared Q2 character in town. Keep the two universal inventory
        # hazards explicit while allowing the reviewed strategy to own supplies.
        if profile is not None and not allows_overweight(profile) and self._inventory_overweight(snapshot):
            return reject("overweight")
        if profile is not None and self._teleport_blocked_by_equipment(snapshot):
            return reject("random-teleport")
        # USER DECISION 2026-10-25 round 2: oil cannot refill a torch.
        if self._fixed_quest_is_once(quest_id):
            light = self._light_judgment(snapshot)
            q1_fuel_ready = False
            if quest_id == 1 and profile is not None and info.battlefield is not None:
                fuel_required = self._q1_visit_light_fuel(snapshot)
                telemetry["quest_light"] = {
                    "fuel": light.worn.fuel if light.worn is not None else 0,
                    "required": fuel_required,
                }
                q1_fuel_ready = bool(
                    light.worn is not None and light.worn.known
                    and light.worn.fuel >= fuel_required
                )
            if not (q1_fuel_ready or carried_torch_entry_ready(snapshot, profile) or light.one_shot_quest_entry_ready):
                return reject(light.one_shot_quest_entry_reject_reason)
        if (
            profile is None
            and not self._opening_q34_active(snapshot)
            and not self._town_departure_ready(snapshot)
        ):
            return reject("departure")
        if not info.threat_roster:
            return reject("empty-roster")
        if profile is not None and profile.required_force.get("floors_replace_projection"):
            # The owner's rows are the acceptance; the projection below knows no choke.
            # The entrance asks for the quest level's depth abilities
            # (_quest_equipment_entry_allowed): a quest that could not be entered is not taken.
            if self._missing_required_abilities(snapshot, info.level):
                return reject("depth-abilities")
            # No relocation scroll is read on such a plan: Recall is its only way out.
            if self._find_recall_scroll(snapshot) is None:
                return reject("no-recall")
            telemetry["verdict"] = True
            telemetry["reason"] = "ready"
            return True

        # One potion consumes one player action.  Across the three-turn threat
        # window, no more than THREAT_TURNS doses are realizable; value the best
        # available doses first instead of crediting the entire carried stock.
        # Cure Critical Wounds is no HP recovery (owner 2026-11-03 「致命傷の治癒は
        # HP の回復の手段に数えない」) except for the strategy that names it as its
        # heal potion (QUEST_14, owner 2026-10-31 「致命傷の治癒でよい」).
        strategy_cure_critical = (
            profile is not None
            and heal_potion_sval(profile.required_force) == SV_POTION_CURE_CRITICAL
        )
        healing_doses = (
            [HEALING_POTION_HP]
            * self._exact_potion_count(snapshot, SV_POTION_HEALING)
            + [FIXED_QUEST_CURE_CRITICAL_HP]
            * (self._exact_potion_count(snapshot, SV_POTION_CURE_CRITICAL)
               if strategy_cure_critical else 0)
        )
        hasted = speed_dose.available(self, snapshot)
        modeled_speed = snapshot.player.speed + (SPEED_POTION_BONUS if hasted else 0)
        telemetry["hasted"] = hasted

        candidates: list[tuple[int, int, MonsterState]] = []
        strategy_controlled_stationary: set[int] = set()
        if profile is not None:
            strategy_controlled_stationary = {
                r_idx
                for r_idx in self._quest_never_move_races(profile)
                if (
                    (knowledge := self._monrace_knowledge.get(r_idx)) is not None
                    and knowledge.max_ranged_damage <= 0
                    and not knowledge.can_summon
                    and not knowledge.can_multiply
                )
            }
        telemetry["strategy_controlled_stationary"] = sorted(
            strategy_controlled_stationary
        )
        # An approved profile may model a random-moving (RAND_25) enemy as
        # dealing only a fraction of its melee output: its 25% random step keeps
        # it out of contact part of the time, so full-contact damage overstates
        # the threat. Q14's Tier2 force gate was derived on exactly this basis
        # (Warg melee counted at half). Only a reviewed profile opts in.
        random_move_damage_factor = 1.0
        if profile is not None:
            random_move_damage_factor = float(
                profile.engagement_plan.get("random_move_damage_factor", 1.0)
            )
        telemetry["random_move_damage_factor"] = random_move_damage_factor
        player_pos = snapshot.player.position
        positions = [
            Position(player_pos.y + dy, player_pos.x + dx)
            for dy, dx in (
                (-1, -1), (-1, 0), (-1, 1), (0, -1),
                (0, 1), (1, -1), (1, 0), (1, 1),
            )
        ]
        combat_grids = dict(snapshot.grids)
        combat_grids[player_pos] = GridState(
            player_pos, True, True, False, False, False, False, False
        )
        for position in positions:
            combat_grids[position] = GridState(
                position, True, True, False, True, False, False, False
            )
        combat_snapshot = replace(
            snapshot,
            player=replace(snapshot.player, speed=modeled_speed),
            grids=combat_grids,
            store=None,
        )
        for r_idx, count_placed in info.threat_roster:
            knowledge = self._monrace_knowledge.get(r_idx)
            if knowledge is None:
                telemetry["toughest_r_idx"] = r_idx
                return reject("unknown-monster")
            hp = knowledge.average_hp or knowledge.max_hp
            modeled_melee_damage = knowledge.max_melee_damage
            if random_move_damage_factor != 1.0 and "RAND_25" in knowledge.flags:
                modeled_melee_damage = int(
                    round(knowledge.max_melee_damage * random_move_damage_factor)
                )
            monster = MonsterState(
                index=-r_idx,
                position=positions[0],
                hp=hp,
                max_hp=hp,
                distance=1,
                friendly=knowledge.friendly,
                pet=False,
                speed=knowledge.speed,
                name=f"fixedquest:{r_idx}",
                race_id=r_idx,
                can_summon=knowledge.can_summon,
                level=knowledge.level,
                max_melee_damage=modeled_melee_damage,
                max_ranged_damage=knowledge.max_ranged_damage,
                can_multiply=knowledge.can_multiply,
            )
            individual = self.threat_prediction(
                combat_snapshot, [monster], FIXED_QUEST_THREAT_TURNS
            )["operational_total"]
            candidates.extend((individual, r_idx, monster) for _ in range(count_placed))

        candidates.sort(key=lambda entry: (entry[0], entry[2].max_hp), reverse=True)
        _, toughest_r_idx, toughest = candidates[0]
        telemetry["toughest_r_idx"] = toughest_r_idx
        adjacent_candidates = [
            entry for entry in candidates
            if entry[1] not in strategy_controlled_stationary
        ]
        simultaneous_limit = FIXED_QUEST_SIMULTANEOUS_MONSTERS
        if profile is not None:
            simultaneous_limit = max(
                1,
                min(
                    FIXED_QUEST_SIMULTANEOUS_MONSTERS,
                    int(
                        profile.engagement_plan.get(
                            "max_simultaneous_melee", simultaneous_limit
                        )
                    ),
                ),
            )
        telemetry["simultaneous_melee"] = simultaneous_limit
        simultaneous = [
            replace(entry[2], index=-(index + 1), position=positions[index], distance=1)
            for index, entry in enumerate(
                adjacent_candidates[:simultaneous_limit]
            )
        ]
        worst_adjacent = self.threat_prediction(
            combat_snapshot, simultaneous, FIXED_QUEST_THREAT_TURNS
        )["operational_total"]
        telemetry["worst_adjacent"] = worst_adjacent
        per_turn_damage = self._predicted_damage(
            combat_snapshot, simultaneous, turns=1
        )
        healing_budget = sum(
            sorted(
                (
                    heal_amount
                    for heal_amount in healing_doses
                    if heal_amount >= per_turn_damage
                ),
                reverse=True,
            )[:FIXED_QUEST_THREAT_TURNS]
        )
        # Without the timed additions (permanent_max_hp): a buff that runs out is no budget.
        telemetry["hp_healing_budget"] = permanent_max_hp(snapshot.player) + healing_budget
        max_damage_ratio = entry_damage_ratio(
            profile, snapshot.player.class_id, FIXED_QUEST_MAX_DAMAGE_RATIO)
        telemetry["max_damage_ratio"] = max_damage_ratio
        if worst_adjacent >= telemetry["hp_healing_budget"] * max_damage_ratio:
            return reject("three-turn-threat")
        weapon = next(
            (item for item in snapshot.equipment if item.slot == "main_hand"), None
        )
        sub_weapon = next(
            (
                item
                for item in snapshot.equipment
                if item.slot == "sub_hand" and item.is_melee_weapon
            ),
            None,
        )
        # The kill-time output is measured at the same armour class as the
        # force gate's DPS: a reviewed profile's reference_ac (its bound
        # target's real AC, Q14's Warg 20).  The generic AC 100 made n1-c
        # life-102's War Hammer read 3.0 against the force gate's 24.0
        # (2026-11-02 04:22, decisions 3140-3182).
        target_ac = (
            force_reference_ac(self._strategy_force_for_snapshot(snapshot, profile))
            if profile is not None else AC_REFERENCE
        )
        main_hand_output = (
            self._main_hand_dps(snapshot, weapon, ac=target_ac)
            if weapon is not None else 0.0
        )
        sub_hand_output = (
            self._sub_hand_dps(snapshot, sub_weapon, ac=target_ac)
            if sub_weapon is not None and snapshot.player.sub_hand_blows > 0
            else 0.0
        )
        # Both hand-DPS values are damage per player action.  Owner 2026-11-19
        # 「攻撃力の判定を1行動あたりではなく、10ゲームターンあたりのダメージで評価して」: the
        # kill time reads them per 10 game turns at the modeled speed (a carried
        # Speed dose counted, as the projection above), so FIXED_QUEST_TOUGHEST_KILL_TURNS
        # is normal-speed turns.  Before, the output was per player turn at the
        # board's speed (the dose's ratio only): a +0 character reads the same.
        main_hand_output = attack_expectation.per_10_game_turns(
            self, snapshot, main_hand_output, speed=modeled_speed)
        sub_hand_output = attack_expectation.per_10_game_turns(
            self, snapshot, sub_hand_output, speed=modeled_speed)
        melee_output = main_hand_output + sub_hand_output
        telemetry["toughest_hp"] = toughest.max_hp
        telemetry["main_hand_melee_output"] = main_hand_output
        telemetry["sub_hand_melee_output"] = sub_hand_output
        telemetry["melee_output"] = melee_output
        entry_output, entry_hp = entry_melee_check(profile, snapshot.player.class_id, telemetry, candidates, strategy_controlled_stationary)
        telemetry["entry_melee_output"], telemetry["entry_melee_hp"] = entry_output, entry_hp
        if entry_output * FIXED_QUEST_TOUGHEST_KILL_TURNS < entry_hp:
            return reject("toughest-kill-time")
        telemetry["verdict"] = True
        telemetry["reason"] = "ready"
        return True

    def _quest_stand_torch_pickup_key(
        self, snapshot: Snapshot, profile, plan, recovery_substrate
    ) -> str | None:
        """Pick up the torches lying on the approved stand when none is carried.

        Only on the stand itself (no step toward the target), only while the
        pile there holds a recoverable kind, and once per unchanged pile: the
        recovery claims (``_quest_strategy_recovery_claims``) record a posted
        pickup that left the pile as it was, as the lane recovery does.
        """
        stand = Position(*plan["stand"])
        if snapshot.player.position != stand:
            return None
        here = snapshot.grid_at(stand)
        if here is None or not recovery_substrate(here):
            return None
        pile = (here.object_count, here.object_tvals)
        if (stand.y, stand.x, pile) in self._quest_strategy_recovery_claims.setdefault(
                profile.quest_id, set()):
            return None
        key = PICKUP_KEY + ("a" * here.object_count if here.object_count > 1 else "")
        self.last_reason = QUEST_STAND_TORCH_PICKUP_REASON
        self._quest_strategy_recovery_pickup_prepared = (profile.quest_id, stand, pile)
        self._quest_strategy_recovery_pickup_prepared_key = key
        return key

    def _fixed_quest_building_positions(
        self, snapshot: Snapshot, quest_id: int
    ) -> frozenset[Position]:
        visible = frozenset(
            grid.position
            for grid in snapshot.grids.values()
            if grid.building_special == quest_id
        )
        if visible:
            return visible
        if self._town_map_active(snapshot):
            return self._town_map.quest_building_positions(quest_id)
        return frozenset()

    def _fixed_quest_is_offered(self, snapshot: Snapshot, quest_id: int) -> bool:
        """Whether an in-town building currently offers this untaken quest."""
        if not snapshot.in_town:
            return False
        # In-town emitter snapshots include the full memorized town map.  Once
        # it contains building specials, that live data is authoritative for
        # conditional offer chains (1 -> 14 -> 18, etc.).
        # Store snapshots deliberately omit the map.  That omission is not a
        # new observation that the visible offer disappeared: consult only the
        # terrain retained from the preceding player-turn snapshot.  Do not use
        # static quest data here; remembered building specials were emitted to
        # the player and preserve conditional offer chains fairly.
        cache = getattr(self, "_fixed_quest_offer_cache", None)
        if cache is None:
            cache = {}
            self._fixed_quest_offer_cache = cache
        identity = id(snapshot)
        cached = cache.get(identity)
        if cached is not None and cached[0] is snapshot:
            specials = cached[1]
        else:
            if (
                snapshot is self._map_predicate_snapshot
                or snapshot is self._decision_input_snapshot
            ):
                specials = self._fixed_quest_offers
            else:
                grids = snapshot.grids
                if snapshot.store is not None and not grids:
                    grids = self._remembered_grids
                specials = self._grids_building_specials(grids)
            cache[identity] = (snapshot, specials)
        if specials:
            return quest_id in specials
        if self._town_map_active(snapshot):
            return bool(self._town_map.quest_building_positions(quest_id))
        return False

    def _grids_building_specials(self, grids) -> frozenset[int]:
        """The building specials on ``grids``, read once a decision for one map: every probe board of
        a Home piece is a new snapshot over the same map."""
        kept = decision_view(self, "building-specials")
        found = None if kept is None else kept.get(id(grids))
        if found is None:
            found = (grids, frozenset(
                grid.building_special for grid in grids.values() if grid.building_special))
            # The policy's own map memory grows in place; a board's map does not.
            if kept is not None and grids is not self._remembered_grids:
                kept[id(grids)] = found
        return found[1]

    def _fixed_quest_entrance_positions(
        self, snapshot: Snapshot, quest_id: int
    ) -> frozenset[Position]:
        visible = frozenset(
            grid.position
            for grid in snapshot.grids.values()
            if grid.has_quest_enter and grid.quest_id == quest_id
        )
        if visible:
            return visible
        if self._town_map_active(snapshot):
            return self._town_map.quest_entrance_positions(quest_id)
        return frozenset()

    def _fixed_quest_building_key(
        self,
        snapshot: Snapshot,
        quest_id: int,
        reason: str,
        *,
        set_reward_pending: bool,
    ) -> str | None:
        positions = self._fixed_quest_building_positions(snapshot, quest_id)
        if not positions:
            return None
        quest = self._known_fixed_quests(snapshot).get(quest_id)
        context = self._decision_context
        source = self._effective_town_id(snapshot)
        if snapshot.player.position in positions:
            neighbors = self._walkable_neighbors(snapshot, snapshot.player.position)
            if neighbors:
                step_reason = f"{reason}:step-off"
                key = self._step_toward(snapshot, neighbors[0])
                return self._fixed_quest_building_candidate(
                    snapshot, quest_id, quest, step_reason, key,
                    neighbors[0], neighbors[0], 1, context, source,
                )
            return self._fixed_quest_building_unavailable_candidate(
                snapshot, quest_id, quest, reason, context, source,
            )
        route = self._nearest_goal_route(
            snapshot,
            lambda grid: grid.building_special == quest_id,
        )
        if route is None:
            route = min(
                (
                    candidate
                    for candidate in (
                        self._town_map_goal_route(snapshot, pos) for pos in positions
                    )
                    if candidate is not None
                ),
                key=lambda candidate: snapshot.player.position.distance_to(
                    candidate.first_step
                ),
                default=None,
            )
        if route is None:
            return self._fixed_quest_building_unavailable_candidate(
                snapshot, quest_id, quest, reason, context, source,
            )
        step = route.first_step
        step_grid = snapshot.grid_at(step)
        if step in positions or (
            step_grid is not None and step_grid.building_special == quest_id
        ):
            if set_reward_pending:
                self._fixed_quest_reward_pending = quest_id
            self.last_reason = reason
            return self._step_toward(snapshot, step, tail="q" + LEAVE_STORE_KEY)
        owner = f"{reason}:approach"
        if not self._owner_may_select(snapshot, owner):
            return None
        self._post_owner_expectation(snapshot, owner, "position", "floor")
        key = self._step_toward(snapshot, step)
        return self._fixed_quest_building_candidate(
            snapshot, quest_id, quest, owner, key, route.target,
            route.first_step, route.remaining_edges, context, source,
        )

    def _fixed_quest_building_candidate(
        self, snapshot, quest_id, quest, reason, key, goal, first_step,
        bfs_rank, context, source,
    ):
        self.last_reason = reason
        if context is None or quest is None:
            return key
        identity = object()
        declaration = QuestTravelDeclaration(
            quest_id=quest_id, quest_status=quest.status,
            stage="building-step-off" if reason.endswith(":step-off")
            else "building-approach",
            source_town_id=source, destination_town_id=source,
            floor=snapshot.floor_key, goal=goal, first_step=first_step,
            bfs_rank=bfs_rank, composed_key=key,
            decision_identity=context.identity, candidate_identity=identity,
            producer_branch="quest-building-approach",
        )
        return DecisionCandidate(
            key, reason=reason, decision_identity=context.identity,
            route_declaration=declaration, identity=identity,
        )

    def _fixed_quest_building_unavailable_candidate(
        self, snapshot, quest_id, quest, reason, context, source,
    ):
        if context is None or quest is None:
            return None
        unavailable_reason = f"{reason}:approach:route-unavailable"
        identity = object()
        declaration = QuestTravelDeclaration(
            quest_id=quest_id, quest_status=quest.status,
            stage="building-approach-route-unavailable",
            source_town_id=source, destination_town_id=source,
            floor=snapshot.floor_key, goal=None, first_step=None, bfs_rank=None,
            composed_key=WAIT_KEY, decision_identity=context.identity,
            candidate_identity=identity,
            producer_branch="quest-building-approach",
        )
        self.last_reason = unavailable_reason
        return DecisionCandidate(
            WAIT_KEY, reason=unavailable_reason,
            decision_identity=context.identity,
            route_declaration=declaration, identity=identity,
        )

    @claims(ClaimOwner.QUEST_REQUEST)
    def _fixed_quest_enter_key(self, snapshot: Snapshot, quest_id: int) -> str | None:
        positions = self._fixed_quest_entrance_positions(snapshot, quest_id)
        if not positions:
            return None
        if snapshot.player.position in positions:
            if not self._kill_quest_descent_allowed(snapshot):
                return None
            if not self._quest_equipment_entry_allowed(snapshot, quest_id):
                return None
            self.last_reason = "fixedquest:enter"
            return DOWN_STAIRS_KEY
        step = self._nearest_goal_step(
            snapshot,
            lambda grid: grid.has_quest_enter and grid.quest_id == quest_id,
        )
        if step is not None:
            # A shortest path through the fixed town map may begin with a
            # distance-increasing detour around a building.  Immediately after
            # accepting a quest that can route through a town monster which is
            # still outside view: combat then walks back to the starting cell
            # and the two priorities oscillate forever.  Prefer an available
            # step that makes monotonic progress toward the known entrance when
            # the BFS first step moves away from it.
            goal = min(positions, key=snapshot.player.position.distance_to)
            origin = snapshot.player.position
            moving_away = (
                (goal.y - origin.y) * (step.y - origin.y) < 0
                or (goal.x - origin.x) * (step.x - origin.x) < 0
            )
            if moving_away:
                def has_onward_route(start: Position) -> bool:
                    seen = {origin, start}
                    queue = deque([start])
                    while queue:
                        pos = queue.popleft()
                        if pos == goal:
                            return True
                        for neighbor in self._walkable_neighbors(snapshot, pos):
                            if neighbor not in seen:
                                seen.add(neighbor)
                                queue.append(neighbor)
                    return False

                monotonic = [
                    neighbor
                    for neighbor in self._walkable_neighbors(snapshot, origin)
                    if neighbor.distance_to(goal) < origin.distance_to(goal)
                    and self._visit_counts[neighbor] == 0
                    and (goal.y - origin.y) * (neighbor.y - origin.y) >= 0
                    and (goal.x - origin.x) * (neighbor.x - origin.x) >= 0
                    and has_onward_route(neighbor)
                ]
                if monotonic:
                    step = min(
                        monotonic,
                        key=lambda neighbor: (
                            neighbor.distance_to(goal),
                            -sum(
                                before != after
                                for before, after in (
                                    (origin.y, neighbor.y),
                                    (origin.x, neighbor.x),
                                )
                            ),
                            self._visit_counts[neighbor],
                        ),
                    )
        if step is None:
            step = min(
                (
                    candidate
                    for candidate in (
                        self._town_map_goal_step(snapshot, pos) for pos in positions
                    )
                    if candidate is not None
                ),
                key=lambda pos: snapshot.player.position.distance_to(pos),
                default=None,
            )
        if step is None:
            return None
        if (step in positions and not self._kill_quest_descent_allowed(snapshot)) or (
            not self._quest_entry_step_admitted(snapshot, quest_id, step in positions)
        ):
            return None
        self.last_reason = "fixedquest:enter" if step in positions else "fixedquest:approach"
        return self._step_toward(snapshot, step)

    @claims(ClaimOwner.QUEST_REQUEST)
    def _fixed_quest_exit_key(self, snapshot: Snapshot, quest_id: int) -> str | None:
        here = snapshot.grid_at(snapshot.player.position)
        if here is not None and here.has_quest_exit:
            self.last_reason = "fixedquest:exit"
            return UP_STAIRS_KEY
        self._claim_target_capture = []
        try:
            step = self._nearest_goal_step(snapshot, lambda grid: grid.has_quest_exit)
        finally:
            step_target = self._take_claim_target()
        if step is not None:
            self.last_reason = "fixedquest:seek-exit"
            self._declare_reach(step_target)
            return self._step_toward(snapshot, step)
        return None

    def _fixed_quest_reward_positions(
        self, snapshot: Snapshot, quest_id: int
    ) -> frozenset[Position]:
        town_reward = FIXED_QUEST_REWARD_POSITIONS.get(quest_id)
        if town_reward is None:
            return frozenset()
        town_id, expected = town_reward
        if snapshot.town_id not in {-1, town_id}:
            return frozenset()
        if not self._town_map_active(snapshot):
            return expected
        # Static map metadata is the source of truth, restricted to the
        # allowlisted quest's reviewed coordinates so another reward glyph
        # cannot become an accidental quest-1 target.
        return self._town_map.reward_positions & expected

    @claims(ClaimOwner.QUEST_REQUEST)
    def _fixed_quest_reward_key(self, snapshot: Snapshot, quest_id: int) -> str | None:
        town_reward = FIXED_QUEST_REWARD_POSITIONS.get(quest_id)
        if town_reward is None:
            self._fixed_quest_reward_pending = None
            return None
        reward_town_id, _ = town_reward
        if snapshot.town_id not in {-1, reward_town_id}:
            # A fixed reward is owned by its allowlisted quest-town
            # coordinates.  Once travel has reached another town, this latch
            # cannot safely claim either a pack-space WAIT or locomotion.
            self._fixed_quest_reward_pending = None
            return None
        positions = self._fixed_quest_reward_positions(snapshot, quest_id)
        from hengbot.town_quest_reward import reward_pile
        # The bot's own drop and an object of another kind are not the reward (reward_pile).
        visible_reward = [
            pos
            for pos in positions
            if reward_pile(self, snapshot, quest_id, snapshot.grid_at(pos))
        ]
        # Standing on the emptied reward cell completes the pickup, also
        # when the reward took the last free slot (the pack is full now).
        if snapshot.player.position in positions and not visible_reward:
            self._fixed_quest_reward_pending = None
            self.last_reason = "fixedquest:reward-complete"
            return None
        if len(snapshot.inventory) >= PACK_CAPACITY:
            destroy = self._full_pack_destroy_key(snapshot)
            if destroy is not None:
                return destroy
            self.last_reason = "fixedquest:reward-pack-full"
            return None
        here = snapshot.grid_at(snapshot.player.position)
        if (
            snapshot.player.position in positions
            and reward_pile(self, snapshot, quest_id, here)
        ):
            # Fixed-quest rewards are mandatory and their coordinates are
            # allowlisted. Do not defer them or route them through the generic
            # auto-destroy trigger; retry an explicit pickup until they vanish.
            self._deferred_loot.discard(snapshot.player.position)
            self.last_reason = "fixedquest:reward-pickup"
            self._pending_loot_pickup = (
                snapshot.floor_key,
                here.position,
                here.object_count,
            )
            if here.object_count > 1:
                return PICKUP_KEY + ("a" * here.object_count)
            return PICKUP_KEY
        current = self._current_floor_item_key(
            snapshot,
            pickup_reason="fixedquest:reward-pickup",
            trigger_reason="fixedquest:reward-trigger-autodestroy",
        )
        if current is not None:
            return current
        target_positions = visible_reward or list(positions)
        context = getattr(self, "_decision_context", None)
        if context is None:
            # The same steps in the same order, each kept with the position it
            # routes to (for the town hold, rev 9.3 R2), so the claim names that
            # position; ``min`` picks the same first minimal step.
            paired = min(
                (
                    (candidate, pos)
                    for candidate, pos in (
                        (self._town_map_goal_step(snapshot, pos), pos)
                        for pos in target_positions
                    )
                    if candidate is not None
                ),
                key=lambda pair: snapshot.player.position.distance_to(pair[0]),
                default=None,
            )
            step = paired[0] if paired is not None else None
            if step is None:
                if not positions:
                    self._fixed_quest_reward_pending = None
                return None
            self.last_reason = "fixedquest:reward-approach"
            self._declare_reach(paired[1])
            return self._step_toward(snapshot, step)
        route = min(
            (
                candidate
                for candidate in (
                    self._town_map_goal_route(snapshot, pos)
                    for pos in target_positions
                )
                if candidate is not None
            ),
            key=lambda candidate: snapshot.player.position.distance_to(
                candidate.first_step
            ),
            default=None,
        )
        quest = self._known_fixed_quests(snapshot).get(quest_id)
        if route is None:
            if not positions:
                self._fixed_quest_reward_pending = None
                return None
            if context is None or quest is None:
                return None
            reason = "fixedquest:reward-approach:route-unavailable"
            identity = object()
            declaration = QuestTravelDeclaration(
                quest_id=quest_id, quest_status=quest.status,
                stage="reward-approach-route-unavailable",
                source_town_id=reward_town_id,
                destination_town_id=reward_town_id,
                floor=snapshot.floor_key, goal=None, first_step=None,
                bfs_rank=None, composed_key=WAIT_KEY,
                decision_identity=context.identity,
                candidate_identity=identity,
                producer_branch="quest-reward-approach",
            )
            self.last_reason = reason
            return DecisionCandidate(
                WAIT_KEY, reason=reason,
                decision_identity=context.identity,
                route_declaration=declaration, identity=identity,
            )
        reason = "fixedquest:reward-approach"
        key = self._step_toward(snapshot, route.first_step)
        if context is None or quest is None:
            self.last_reason = reason
            return key
        identity = object()
        declaration = QuestTravelDeclaration(
            quest_id=quest_id, quest_status=quest.status,
            stage="reward-approach", source_town_id=reward_town_id,
            destination_town_id=reward_town_id, floor=snapshot.floor_key,
            goal=route.target, first_step=route.first_step,
            bfs_rank=route.remaining_edges, composed_key=key,
            decision_identity=context.identity,
            candidate_identity=identity,
            producer_branch="quest-reward-approach",
        )
        self.last_reason = reason
        return DecisionCandidate(
            key, reason=reason, decision_identity=context.identity,
            route_declaration=declaration, identity=identity,
        )

    def _guardian_fight_viable(
        self, snapshot: Snapshot, info: DungeonInfo
    ) -> bool:
        """Whether current gear and consumables can clear this final guardian.

        Each action of the duel is the stronger of the main hand and the adjacent chooser's
        answer (``_duel_fight_viable``'s ``ranged_order``: me_ranged_first, the Magic-Eater's
        absorbed powers and devices, and the blows at the guardian's own AC), as the town duel
        reads it and as the 2026-11-28 decision reads the kill count
        (speed_valuation.offense_per_action).  The main hand alone at the reference AC judged Boldor
        (lib/edit/MonraceDefinitions.jsonc 237, 180 HP) unbeatable for n1-b life-454 (Mind Flayer
        Magic-Eater Lv33: main hand 2.0 an action, 90 attacks over UNIQUE_COMBAT_MAX_ATTACKS;
        its absorbed power 124.2), so the Yeek cave's 12F stairs were refused
        (``_guardian_floor_blocked``) and the dive went up and down 10-12F for 21 hours.

        Judged once per guardian and kit (guardian_viable_memo: the duel reads the kit, not the
        floor), not again by every asker of every decision and of its facts.
        """
        if info.guardian_id <= 0:
            return True
        return guardian_viable_memo.viable(
            self, snapshot, info.guardian_id,
            lambda: self._guardian_duel_viable(snapshot, info))

    def _guardian_duel_viable(self, snapshot: Snapshot, info: DungeonInfo) -> bool:
        """``_guardian_fight_viable``'s duel, judged afresh."""
        knowledge = self._monrace_knowledge.get(info.guardian_id)
        if knowledge is None:
            return False
        # Summoners are still viable conquest targets when the ordinary fight
        # projection fits the current kit. Runtime combat commits only in a
        # choke point and escapes an open summoning fight. Multipliers remain
        # unsuitable for a pre-planned guardian engagement.
        if knowledge.can_multiply:
            return False

        guardian_hp = knowledge.average_hp or knowledge.max_hp
        guardian = MonsterState(
            index=-info.guardian_id,
            position=Position(10, 11),
            hp=guardian_hp,
            max_hp=guardian_hp,
            distance=1,
            friendly=knowledge.friendly,
            pet=False,
            speed=knowledge.speed,
            name=f"guardian:{info.guardian_id}",
            race_id=info.guardian_id,
            can_summon=knowledge.can_summon,
            level=knowledge.level,
            max_melee_damage=knowledge.max_melee_damage,
            max_ranged_damage=knowledge.max_ranged_damage,
            can_multiply=knowledge.can_multiply,
        )
        return self._duel_fight_viable(snapshot, guardian, snapshot.player.max_hp,
                                       ranged_order=True)

    def _duel_fight_viable(
        self, snapshot: Snapshot, opponent: MonsterState, player_hp: int,
        *, ranged_order: bool = False,
    ) -> bool:
        """Whether ``_unique_fight_projection`` clears ``opponent`` in a duel.

        The duel is a two-cell board: the player at ``player_hp`` and the
        opponent adjacent, so its melee counts from the first turn.  A held
        Speed potion is credited as in the unique fight rung.  With
        ``ranged_order`` each action deals the larger of the main hand and the
        answer the adjacent chooser would use (me_ranged_first.best_expected:
        the Magic-Eater's absorbed powers, Magic Missile, wands and torches).
        """
        player_position = Position(10, 10)
        target_position = Position(10, 11)
        grids = {
            player_position: GridState(
                player_position, True, True, False, False, False, False, False
            ),
            target_position: GridState(
                target_position, True, True, False, True, False, False, False
            ),
        }
        opponent = replace(opponent, position=target_position, distance=1)
        fight_snapshot = replace(
            snapshot,
            player=replace(
                snapshot.player,
                position=player_position,
                hp=player_hp,
            ),
            grids=grids,
            visible_monsters=[opponent],
            store=None,
        )
        damage_per_attack = None
        if ranged_order:
            from hengbot import me_ranged_first
            damage_per_attack = me_ranged_first.best_expected(self, fight_snapshot, opponent)
        if (
            self._unique_fight_projection(
                fight_snapshot,
                [opponent],
                opponent,
                player_speed=fight_snapshot.player.speed,
                damage_per_attack=damage_per_attack,
            )
            is not None
        ):
            return True
        if not speed_dose.available(self, fight_snapshot):
            return False
        return (
            self._unique_fight_projection(
                fight_snapshot,
                [opponent],
                opponent,
                player_speed=fight_snapshot.player.speed + SPEED_POTION_BONUS,
                extra_turns=1,
                damage_per_attack=damage_per_attack,
            )
            is not None
        )

    def _conquest_target(self, snapshot: Snapshot) -> int | None:
        # The DEEPEST unconquered dungeon whose bottom floor is within the resistance
        # limit — one we can safely clear to kill the final guardian (its drop is the
        # best gear available to us). Fundraising may use Yeek Cave 1F, but once
        # its guardian is beatable the conquest target takes priority over that
        # utility role. This is the priority goal.
        #
        # Once chosen, the target is LATCHED (_conquest_committed): _guardian_fight_
        # viable depends on consumables (e.g. a Speed potion that only makes a fight
        # projection succeed while held), so re-deriving from scratch every observe
        # made the recall destination churn as potions were bought/used/stashed.
        # The latch only breaks on a STRUCTURAL change -- conquered, a resistance
        # regression past its max_depth, no final guardian, or it dropping out of the
        # known/entered set -- never on consumable possession.
        #
        # Owner 2026-11-26 「守護者は追わないが、薬は今まで通り使う」: no conquest while the
        # finale is prepared (finale_prep ``forbids_hunting``); the latch goes with it (n1-c
        # life-222 took the Castle over Angband at 01:13:26 and chased its guardian).
        # Nor on the expedition (finale_prep ``lifted``, the 95F cap lifted from the phase's recall
        # step on): its destination is Angband's 99F/100F, whose guardians are the battle's.
        # ``forbids_hunting`` stays False there for its other askers (the descent onto 99F/100F
        # and the target's final floor are Angband's own); this target is the one that changes the
        # recall's dungeon.  n1-d life-012 (2026-12-17 10:53:49-10:58:34): lifted, every finale
        # supply carried, it read Word of Recall to the Mountain (14, 50F) and the Castle (12, 65F)
        # by turns (conquest-budget trips {"14": 3, "12": 2}) instead of Angband.
        if finale_prep.forbids_hunting(self, snapshot) or finale_prep.lifted(self):
            self._conquest_committed = None
            return None
        # Supervisor 2026-11-26 (narrowing the owner's 2026-11-19 「行き先を変えるのはダンジョンの
        # 主討伐のみ」, under the owner's leave of 2026-11-26): no conquest while the character is
        # held at Angband 50F+ and Angband's next floor asks a depth gate it does not own
        # (angband_hold ``depth_gated``): the hunt does not open the gate, Angband's landing is
        # the deepest the character may level at.  n1-c life-222 hunted the Mountain's guardian
        # for 7.4 hours (119 Recalls) while the 81F speed +25 gate held it at Angband 80F.
        if angband_hold.depth_gated(self, snapshot):
            self._conquest_committed = None
            return None
        # Coordinator 2026-12-13 (n1-a life-546): a target whose guardian floor asks more
        # *Destruction* uses than the character owns (destruction_means ``covers_depth``, the
        # 2026-09-23 depth table: 70F 15) is none, latched or new.  The depth gates ask one charge
        # whatever the depth, so the Graveyard (guardian floor 70F) took the place of Angband 51F
        # with the Tower's 5-use recharge of one staff: 34 Recalls to 68F, each spent the five
        # uses on sensed T1s and recalled without reaching 69F (12:36-14:22).  The latch breaks on
        # it too: the Tower refilled the one staff to 5 on every visit (procurement 5/10 at 68F),
        # so a latch kept short of the uses repeats that dive.
        limit = self._resistance_depth_limit(snapshot)
        conquered = set(snapshot.conquered_dungeon_ids)
        committed = self._conquest_committed
        if committed is not None:
            info = self._dungeon_knowledge.get(committed)
            if (
                not self._destination_allowed(snapshot, committed)
                or committed == DUNGEON_CHAMELEON_CAVE
                or committed in conquered
                # Its budget spent (conquest_budget, 2026-11-26).
                or conquest_budget.given_up(self, committed)
                or info is None
                or info.guardian_id <= 0
                or committed not in snapshot.entered_dungeon_ids
                or info.max_depth <= 0
                or info.max_depth > limit
                or not destruction_means.covers_depth(self, snapshot, info.max_depth)
            ):
                self._conquest_committed = None
            else:
                return committed

        if conquest_budget.refuses_new(self):
            # conquest_budget ``GIVE_UP_LIMIT``: no new hunt in this life.
            return None
        best: DungeonInfo | None = None
        for did in snapshot.entered_dungeon_ids:
            info = self._dungeon_knowledge.get(did)
            if (
                info is None
                or not self._destination_allowed(snapshot, did)
                or did == DUNGEON_CHAMELEON_CAVE
                or did in conquered
                # No final guardian (the Glass castle, id 20): nothing to conquer, the game
                # never marks it conquered (owner 2026-11-18 「ガラスの城にはガーディアンがいない」).
                or info.guardian_id <= 0
                or not self._can_fight_in_dungeon(did)
                or conquest_budget.given_up(self, did)
            ):
                continue
            if info.max_depth <= 0 or info.max_depth > limit:
                continue  # cannot safely reach its guardian floor
            if not destruction_means.covers_depth(self, snapshot, info.max_depth):
                continue  # its guardian floor asks more *Destruction* uses than are owned
            if not self._guardian_fight_viable(snapshot, info):
                continue
            if best is None or info.max_depth > best.max_depth:
                best = info
        if best is not None:
            self._conquest_committed = best.id
        return best.id if best is not None else None

    def _unique_fight_projection(
        self,
        snapshot: Snapshot,
        hostiles: list[MonsterState],
        target: MonsterState,
        *,
        player_speed: int,
        extra_turns: int = 0,
        damage_per_attack: float | None = None,
    ) -> dict[str, int] | None:
        """``damage_per_attack``: another answer's damage per action, used when
        it beats the main hand (``_duel_fight_viable``'s ``ranged_order``).

        The main hand counts nothing while a blow at ``target`` does nothing
        (attack_expectation ``blows_cannot_hurt``, the measured zero of melee_effect
        among them): n1-c life-238 (2026-12-14) projected 18.4 damage an action against
        a 貧しげな傭兵 its 44 landed blows never hurt, and the town hunt walked to it."""
        weapon = next(
            (item for item in snapshot.equipment if item.slot == "main_hand"),
            None,
        )
        melee = (self._main_hand_dps(snapshot, weapon)
                 if weapon is not None and snapshot.player.main_hand_blows > 0
                 and not attack_expectation.blows_cannot_hurt(self, snapshot, target)
                 else 0.0)
        damage_per_attack = max(melee, damage_per_attack or 0.0)
        if damage_per_attack <= 0:
            return None
        attacks = max(1, ceil(target.hp / damage_per_attack))
        if attacks > UNIQUE_COMBAT_MAX_ATTACKS:
            return None

        # Only Healing recovers HP here: Cure Critical Wounds does not (owner
        # 2026-11-03 「致命傷の治癒は HP の回復の手段に数えない」).
        healing_doses = (
            [HEALING_POTION_HP]
            * self._exact_potion_count(snapshot, SV_POTION_HEALING)
        )
        reserve = max(1, ceil(snapshot.player.max_hp * UNIQUE_COMBAT_HP_RESERVE_RATIO))
        speed_snapshot = replace(
            snapshot,
            player=replace(snapshot.player, speed=player_speed),
        )
        per_turn_damage = self._predicted_damage(
            speed_snapshot, hostiles, turns=1
        )
        healing_doses = [
            heal_amount
            for heal_amount in healing_doses
            if heal_amount >= per_turn_damage
        ]
        # Each dose costs a turn. As in the fixed-quest threat budget, value the
        # strongest realizable doses first and never credit more doses than the
        # fight's attack window.
        healing_doses = healing_doses[:attacks]
        for healing_uses in range(len(healing_doses) + 1):
            turns = attacks + healing_uses + extra_turns
            operational = self._predicted_damage(
                speed_snapshot, hostiles, turns=turns
            )
            capacity = snapshot.player.hp + sum(healing_doses[:healing_uses])
            if operational <= capacity - reserve:
                return {
                    "attacks": attacks,
                    "healing_uses": healing_uses,
                    "turns": turns,
                    "operational": operational,
                    "expected": self._predicted_damage(
                        speed_snapshot, hostiles, turns=turns, expected=True
                    ),
                    "reserve": reserve,
                }
        return None

    @claims(ClaimOwner.COMBAT)
    def _unique_combat_consumable(
        self, snapshot: Snapshot, hostiles: list[MonsterState]
    ) -> str | None:
        """The supplied fight's consumable.  Threat tiers plan step 7 (owner answer 4, OQ-4,
        D3, D4, D7): where the tiers act, the selected T2 fight's supplies
        (``threat_tiers.supply_fight_key``); being UNIQUE alone selects nothing there.
        Elsewhere (quest plan floors) today's supplied unique / kill-quest fight."""
        if threat_tiers.supply_fight_applies(self, snapshot):
            return threat_tiers.supply_fight_key(self, snapshot, hostiles)
        player = snapshot.player
        unique_hostiles = [
            monster
            for monster in hostiles
            if self._consumable_fight_target(snapshot, monster)
        ]
        adjacent_uniques = [
            monster for monster in unique_hostiles if monster.distance <= 1
        ]

        # Retain the speed baseline while approaching the same visible unique,
        # but discard encounter state once it is gone or a different one replaces it.
        tracked_race_id = unique_hostiles[0].race_id if len(unique_hostiles) == 1 else None
        if tracked_race_id != self._unique_speed_race_id:
            self._unique_speed_race_id = tracked_race_id
            self._unique_speed_baseline = (
                player.speed if tracked_race_id is not None else None
            )
            self._unique_speed_attempted = False
            self._unique_speed_was_active = False
            if tracked_race_id != self._unique_combat_committed_race_id:
                self._unique_combat_committed_race_id = None

        if self._unique_speed_baseline is not None:
            if player.speed > self._unique_speed_baseline:
                self._unique_speed_was_active = True
            elif self._unique_speed_was_active:
                # The prior dose expired during a long fight. A further dose is
                # permitted if the fresh projection still justifies it.
                self._unique_speed_attempted = False
                self._unique_speed_was_active = False

        if (
            len(adjacent_uniques) != 1
            or len(unique_hostiles) != 1
            or player.afraid
            or player.blind
            or player.confused
            or player.paralyzed
            or any(monster.can_multiply for monster in hostiles)
            or any(
                monster.can_summon and monster.index != adjacent_uniques[0].index
                for monster in hostiles
            )
        ):
            return None

        target = adjacent_uniques[0]
        normal_plan = self._unique_fight_projection(
            snapshot,
            hostiles,
            target,
            player_speed=player.speed,
        )
        # Cure Critical Wounds is no HP recovery (owner 2026-11-03).
        healing_count = self._exact_potion_count(snapshot, SV_POTION_HEALING)
        speed_plan = None
        if (
            speed_dose.available(self, snapshot)
            and not self._unique_speed_attempted
            and not self._unique_speed_was_active
        ):
            speed_plan = self._unique_fight_projection(
                snapshot,
                hostiles,
                target,
                player_speed=player.speed + SPEED_POTION_BONUS,
                extra_turns=1,
            )

        # Speed potions are scarce. Spend one on a unique only when the normal
        # fight would consume a Potion of Healing and haste actually saves at
        # least one dose. A merely smaller damage projection is not enough.
        speed_is_material = speed_plan is not None and (
            (
                normal_plan is not None
                and normal_plan["healing_uses"] > 0
                and speed_plan["healing_uses"] < normal_plan["healing_uses"]
            )
            or (
                # The normal projection tried every realizable healing dose and
                # still failed; haste is worthwhile only if it makes the fight
                # viable while consuming fewer than that entire stock.
                normal_plan is None
                and healing_count > 0
                and speed_plan["healing_uses"] < healing_count
            )
        )
        chosen_plan = speed_plan if speed_is_material else normal_plan
        if chosen_plan is None:
            return None

        next_one = self._predicted_damage(snapshot, hostiles, turns=1)
        healing = self._find_exact_potion(snapshot, SV_POTION_HEALING)
        if healing is not None and HEALING_POTION_HP < next_one:
            healing = None
        if chosen_plan["healing_uses"] > 0 and healing is not None:
            missing_hp = player.max_hp - player.hp
            heal_amount = min(HEALING_POTION_HP, player.max_hp)
            if (
                missing_hp > 0
                and (
                    next_one >= player.hp - chosen_plan["reserve"]
                    or missing_hp * 4 >= heal_amount * 3
                )
            ):
                self._unique_combat_committed_race_id = target.race_id
                self.last_reason = "unique:quaff-healing"
                return reserved_item_command(self, snapshot, "quaff", healing)

        speed = (speed_dose.key(self, snapshot, "unique:quaff-speed",
                                rearm=("_unique_speed_attempted", False))
                 if speed_is_material else None)
        if speed is not None:
            self._unique_speed_attempted = True
            self._unique_combat_committed_race_id = target.race_id
            return speed
        return None

    def _q31_opening_hold_is_controlled(
        self,
        snapshot: Snapshot,
        profile: StrategyProfile | None,
        hostiles: list[MonsterState],
    ) -> bool:
        """Return whether Q31 is still inside its reviewed entrance defense."""
        if profile is None or profile.quest_id != 31 or not hostiles:
            return False
        hold_value = profile.engagement_plan.get("hold_position")
        if hold_value is None or snapshot.player.position != Position(*hold_value):
            return False
        initial_hold_budget = max(
            0, int(profile.engagement_plan.get("initial_hold_turns", 0))
        )
        opening_complete = (
            profile.quest_id in self._quest_strategy_post_wave_light_attempted
            or self._quest_strategy_initial_hold_turns.get(profile.quest_id, 0)
            >= initial_hold_budget
        )
        if opening_complete:
            return False
        player = snapshot.player
        if (
            player.afraid
            or player.blind
            or player.confused
            or player.paralyzed
            or any(monster.can_summon or monster.can_multiply for monster in hostiles)
        ):
            return False
        max_melee = max(
            0, int(profile.engagement_plan.get("max_simultaneous_melee", 0))
        )
        adjacent = sum(monster.distance <= 1 for monster in hostiles)
        return max_melee > 0 and adjacent <= max_melee

    def _q31_opening_hold_absorbs_threat(
        self,
        snapshot: Snapshot,
        profile: StrategyProfile | None,
        hostiles: list[MonsterState],
    ) -> bool:
        """Keep Q31's reviewed opening defense at the entrance choke point.

        Q31 deliberately carries Speed and healing to thin the mobile opening
        wave from [18,1].  Applying the generic three-turn worst-case teleport
        there scatters the wave across the map and turns every attempted return
        into another surround.  The hold remains valid while no more than the
        reviewed number of enemies can melee and expected damage is survivable.
        """
        if not self._q31_opening_hold_is_controlled(snapshot, profile, hostiles):
            return False
        return self._predicted_damage(
            snapshot, hostiles, turns=3, expected=True
        ) < snapshot.player.hp

    def _q31_stationary_engagement_absorbs_threat(
        self,
        snapshot: Snapshot,
        profile: StrategyProfile | None,
        hostiles: list[MonsterState],
    ) -> bool:
        """Do not abandon Q31 for a theoretical stationary-target surround.

        Willow and the Huorns are NEVER_MOVE fixed targets.  Their rare
        TELE_TO effects make the theoretical predictor place every visible
        target in melee over three turns, even though only the currently
        adjacent targets can attack normally.  Q31's reviewed sweep owns that
        risk until its explicit abort threshold is reached, provided the live
        expected projection remains survivable.
        """
        if profile is None or profile.quest_id != 31 or not hostiles:
            return False
        abort_ratio = self._quest_abort_hp_ratio(profile)
        if abort_ratio is not None and snapshot.player.hp_ratio <= abort_ratio:
            return False
        controlled_races = self._quest_never_move_races(profile)
        if not controlled_races or any(
            monster.race_id not in controlled_races
            or monster.can_summon
            or monster.can_multiply
            for monster in hostiles
        ):
            return False
        player = snapshot.player
        if player.afraid or player.blind or player.confused or player.paralyzed:
            return False
        max_melee = max(
            0, int(profile.engagement_plan.get("max_simultaneous_melee", 0))
        )
        adjacent = sum(monster.distance <= 1 for monster in hostiles)
        if max_melee <= 0 or adjacent > max_melee:
            return False
        return self._predicted_damage(
            snapshot, hostiles, turns=3, expected=True
        ) < player.hp

    def _q31_opening_heal_before_escape(
        self,
        snapshot: Snapshot,
        profile: StrategyProfile | None,
        hostiles: list[MonsterState],
    ) -> InventoryItem | None:
        """Spend the reviewed Q31 heal before scattering the opening wave."""
        if not self._q31_opening_hold_is_controlled(snapshot, profile, hostiles):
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
        return self._find_heal_potion(
            snapshot, expected_damage=expected_damage
        )

    def _kill_quest_descent_allowed(self, snapshot: Snapshot, grid: GridState | None = None) -> bool:
        """Central veto for every ordinary or quest-regeneration descent.

        ``grid`` is the stair asked about; a shaft may overshoot the quest floor.
        """
        active = self._taken_dungeon_kill_level_quest(snapshot)
        return (active is None
                or down_destination(snapshot.dungeon_level, grid) <= active[1].level)

    @claims(ClaimOwner.QUEST_REQUEST)
    def _kill_quest_floor_recovery_key(self, snapshot: Snapshot) -> str | None:
        """Recover an overshoot, or finish the downward half of regeneration."""
        active = self._taken_dungeon_kill_level_quest(snapshot)
        if active is None:
            self._quest_regen_id = None
            self._quest_regen_phase = None
            return None
        quest, info = active
        if quest.cur_num is None:
            return None
        here = snapshot.grid_at(snapshot.player.position)
        if snapshot.dungeon_level > info.level:
            if here is not None and self._is_upstairs_target(snapshot, here):
                self.last_reason = "quest:regen:ascend"
                return UP_STAIRS_KEY
            step = self._nearest_goal_step(snapshot, self._upstairs_goal(snapshot))
            if step is not None:
                self.last_reason = "quest:regen:ascend"
                return self._step_toward(snapshot, step)
            return None
        if (
            self._quest_regen_id == quest.id
            and self._quest_regen_phase == "descend"
            and snapshot.dungeon_level == info.level - 1
        ):
            destination_depth = down_destination(snapshot.dungeon_level, here)
            if (
                here is not None
                and here.is_descent
                and not self._destination_depth_allowed(snapshot, destination_depth)
            ):
                return WAIT_KEY
            if here is not None and here.is_descent and self._kill_quest_descent_allowed(snapshot, here):
                self.last_reason = "quest:regen:descend"
                return DOWN_STAIRS_KEY
            step = self._nearest_goal_step(
                snapshot,
                lambda grid: grid.is_descent and self._kill_quest_descent_allowed(snapshot, grid),
            )
            if step is not None:
                self.last_reason = "quest:regen:descend"
                return self._step_toward(snapshot, step)
        return None
