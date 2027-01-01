from __future__ import annotations
from hengbot.class_roles import plays_as_warrior
from hengbot.home_full_relief import relief_of
from hengbot import equipment_target, pack_full_room, magic_absorption, store_potion_stock, store_settlement
from hengbot.quest_strategies import heal_potion_svals
from hengbot.item_identity import same_memory
from hengbot import departure_shed, equipment_rules, finale_bm_tour, finale_descent, finale_hold, finale_prep, finale_teleport_tour
from hengbot import angband_finale, home_take_admission, overweight_departure
from hengbot import suppression_take
from hengbot import deep_climb, departure_leaf_classes, dive_floor, dive_haul, fled_floor_stairs, fundraising_route, home_claim_settlement, return_start
from hengbot import hunt_items, recall_wait_rest, recall_wait_unknown_path, restock_wait
from hengbot import arena, bm_tour, recall_stockout_travel, zul_trip
from hengbot import heroism_potion, quest_optional_carry, realm_spell_book, torch_release
from hengbot import trap_detection_scrolls
from hengbot import item_fate, launcher_upgrade, mining_oil_sale, spare_gear, surplus_artifact_sale
from hengbot import bm_destruction_fund, casting_stat_drain, destruction_means, destruction_reserve
from hengbot.town_pack_budget import (admit_route_piles, explicit_pickup_cells, explicit_pickup_cells_now,
                                      home_take_fits, native_travel_fits, refused_piles)
from hengbot import destruction_use, ability_gear, consumable_policy, me_capability, town_pack_headroom
from hengbot import item_use_route
from hengbot import guardian_bounce_fallback, guardian_rumor, home_identification, home_identify_backlog, home_pass_charge, town_end_mining, town_travel, unwieldable_digger
from hengbot import recall_wait_reach, status_cure, unseen_strike, walkout_dig
from hengbot import combat_answer, disenchant_avoid
from hengbot import random_quest_reserve, search_ban
from hengbot import pingpong_guard, town_end_dive, town_visit_plan
from hengbot import home_cap
from hengbot.town_visit_plan import (
    CONTINUE_OBSERVED_SHOP_REASON, CYCLE_BREAK_REASON, PROGRESS_APPROACH_REASON, PROGRESS_DEFECT_PREFIX, STAY,
    progress_defect_reason,
)

from hengbot.departure_readiness import readiness_table
from functools import partial, wraps
from weakref import WeakKeyDictionary
from hengbot.item_reservation import (
    claim_candidate_cache, decision_caches_enabled, decision_memo, reservation_query,
    outpost_fare_sale,
)
from hengbot.item_reservation import reserved_item_command, reservation_verdict, item_available
from hengbot.item_reservation import purchase_funded, purse_pays
from types import SimpleNamespace

from hengbot.town_hold import (
    ENTRANCE_OWNERS as CLAIM_ENTRANCE_OWNERS,
    EXPLORE_GOAL_OWNERS as CLAIM_EXPLORE_GOAL_OWNERS,
    LOOT_OWNERS as CLAIM_LOOT_OWNERS,
    MONSTER_CHASE_OWNERS as CLAIM_MONSTER_CHASE_OWNERS,
    goal_typing as claim_goal_typing,
)
from hengbot.town_hold import claim_family_of as town_claim_family_of
from hengbot.town_hold import errand_hold as town_errand_hold
from hengbot.town_hold import GOAL_REACH as CLAIM_GOAL_REACH

# Round 4 (F4): the escape ledger key that keeps the up-stairs target beside
# the cached ``return:upstairs-step`` (for the town hold; cleared with the ledger).
CLAIM_UPSTAIRS_TARGET_KEY = "claim:return:upstairs-target"
# A blind latched return rests until it sees (owner 2026-11-07).
RETURN_WAIT_SIGHT_REASON = "return:wait-sight"
NO_AC_DEPARTURE_REASON = "town:blocked:no-ac-worn"  # a worn NO_AC piece holds the departure (2026-11-21)
_town_store_position_indices = WeakKeyDictionary()
# The grids mapping and emitted window the retained town facts were last
# refreshed from (decision caches only; held outside checkpointed state).
_town_fact_inputs = WeakKeyDictionary()
# The decision's (input grids, merged grids, emitted window): the merged view
# holds the input's grid objects at every emitted cell.
_town_fact_views = WeakKeyDictionary()
# Maintainability review 2026-11-23 (a)-6: one decision asked the same town route up to four
# times (the progress vector, the retirement key, the declared walk, the Inn receipt), each a
# BFS over the town.  policy -> (decision board, {(id(board), route question): (board, floor,
# door, door size, rubble, route)}): the routes asked during one decision (its
# ``_map_predicate_snapshot``; a new decision starts an empty table), each for the very board
# asked and kept while the grid index the BFS walks is the same (its sets are held and compared
# by identity; the doors are also discarded in place, so their size is kept).  The hazard
# answers the BFS reads (_is_avoidable_hazard_grid's cache) are kept once given in a decision.
# Off under decision_caches_disabled.  Not policy state.
_town_route_memo = WeakKeyDictionary()


def _build_town_store_position_index(policy):
    index = {}
    for store_type, positions in policy._town_store_positions.items():
        for position in positions:
            index.setdefault(position, []).append(store_type)
    return index


def _emitted_cells(grids, emitted_window):
    """(position, grid) of each emitted cell present in ``grids``, in window order.

    One Position per cell: a large floor emits ~12,000 cells every decision.
    """
    for y, x in emitted_window:
        position = Position(y, x)
        grid = grids.get(position, _ABSENT_GRID)
        if grid is not _ABSENT_GRID:
            yield position, grid


_ABSENT_GRID = object()


def _town_store_position_index(policy):
    index = _town_store_position_indices.get(policy)
    if index is None:
        index = _build_town_store_position_index(policy)
        _town_store_position_indices[policy] = index
    return index


def _cache_claim_need_candidates(function):
    """Share one lazy candidate view across a single claims evaluation."""
    @wraps(function)
    def run(self, snapshot):
        with claim_candidate_cache(self, snapshot):
            return function(self, snapshot)
    return run
from hengbot.town_arbiter import ClaimOwner, claims
from hengbot.town_hold import TOWN_ERRAND_FAMILIES as CLAIM_TOWN_ERRAND_FAMILIES
from hengbot.policy_constants import AMMO_CARRY_TARGET, CALIBRATION_HOME_VISIT_LIMIT, FUNDRAISING_START_GOLD, TORCH_THROW_MAX_DEPTH, STAFF_IDENTIFY_MIN_CHARGES, STAFF_IDENTIFY_MIN_DEPTH, BUY_KEY, CHARACTER_DUMP_MACRO, DIRECTION_KEYS, DOWN_STAIRS_KEY, ENTER_DUNGEON_MACRO, ExplorationPathOutcome, FOOD_MIN_SVAL, FOOD_TYPE_MANA, INN_BUILDING_TYPE, INSCRIBE_KEY, FULL_IDENTIFY_DISMISS_SUFFIX, FUNDRAISING_GOLD_TARGET, IDENTIFY_FAIL_LIMIT, LEAVE_STORE_KEY, LANTERN_MIN_GOLD, MINING_RUNS_PER_SET, MIN_TERMINAL_FREE_PACK_SLOTS, NEIGHBOR_OFFSETS, PACK_CAPACITY, READ_KEY, RECALL_ISSUE_CONFIRM_TURNS, RECALL_MIN_DEPTH, SEARCH_KEY, SELL_KEY, STUCK_ESCAPE_LIMIT, STORE_STUCK_LIMIT, RESTOCK_WAIT_MACRO, RUMOR_COST, RUMOR_GOLD_RESERVE, RUMOR_READ_KEY, RUMOR_READS_PER_VISIT, TORCH_THROW_TARGET, town_travel_store_key, TOWN_CLAIM_ADVANCING_MOVE_REASONS, TOWN_CYCLE_MAX_DISTINCT, TOWN_CYCLE_WINDOW, TOWN_FAST_TRAVEL_MAX_POSITIONS, TOWN_FAST_TRAVEL_MIN_ROWS, TOWN_FAST_TRAVEL_WINDOW, TOWN_STOP_PASS_LIMIT, TOWN_TELEPORT_BUILDING_TYPES, CROSS_TOWN_SHORTFALL_CATEGORIES, CROSS_TOWN_TOWN_IDS, TOWN_TRAVEL_MIN_DISTANCE, TOWN_CYCLE_BREAK_LIMIT, UP_STAIRS_KEY, WAIT_KEY, WALK_OUT_MAX_DEPTH
from hengbot.model import DUNGEON_ANGBAND, DUNGEON_YEEK_CAVE, PLAYER_CLASS_WARRIOR, STORE_ALCHEMIST, STORE_ARMOURY, STORE_BLACK, STORE_BOOK, STORE_GENERAL, STORE_HOME, STORE_MAGIC, STORE_TEMPLE, STORE_WEAPON, SV_LITE_LANTERN, SV_LITE_TORCH, SV_POTION_SPEED, SV_POTION_CURE_CRITICAL, RESTORE_POTION_SVAL_BY_STAT, SV_SCROLL_IDENTIFY, SV_SCROLL_STAR_IDENTIFY, SV_SCROLL_REMOVE_CURSE, SV_SCROLL_STAR_REMOVE_CURSE, SV_STAFF_IDENTIFY, TVAL_FOOD, TVAL_LITE, TVAL_POTION, TVAL_SCROLL, TVAL_STAFF, TVAL_WAND, InventoryItem, MonsterState, Position, Snapshot, StoreItem, observed_item_state
from hengbot.policy_constants import ANGBAND_EXCHANGE_PACK_RETAINED, DESTRUCTION_GATE_LABEL, MORIVANT_LIBRARY_BUILDING_TYPE, OUTPOST_TOWN_ID, STORE_RESTOCK_WAIT_TURNS, EQUIPMENT_SLOT_KEY, FIXED_QUEST_REWARD_POSITIONS, FIXED_QUEST_TOWNS, HOME_KNOWLEDGE_MACRO, MIN_FREE_PACK_SLOTS, QUEST_STATUS_COMPLETED, QUEST_STATUS_FAILED, QUEST_STATUS_FINISHED, QUEST_STATUS_REWARDED, QUEST_STATUS_TAKEN, QUEST_STATUS_UNTAKEN, REPORT_FAILED_REASON, REST_MACRO, SECRET_WALL_DETECT, SECRET_WALL_SEARCH, TOWN_TELEPORT_COST
from hengbot.policy_identification import UNSEEN_LOOT_QUIET_TURNS
from hengbot.policy_types import (
    DecisionCandidate, QuestTravelDeclaration, TownMapRoute, TownTeleportRoute,
    TownTravelProgress, TownNeed, NeedSpec, TownErrandPlan,
)
from collections import deque
from hengbot.equipment_optimizer import equipment_identity
from hengbot.town_terminal import gather_store_buy, plan_stop_admission, town_end_key, verdict_store_buy
from hengbot.town_hold import hold_claims, offer_buffer, offered_steps, standing_claim
from dataclasses import dataclass, replace
import json
import os
import time
from hengbot import __version__
from hengbot.runtime_paths import runtime_path

# The accepted recall's surface decisions (town_hold registers both).
RECALL_COUNTDOWN_REASONS = frozenset({"town:wait-recall", "town:wait-recall-step-off"})
# Leaving an observed shop page: the observation's own name, and the shop
# owner's name when the buy stage continues past it (town rebuild 3-3c).
OBSERVE_AND_LEAVE_REASON = "shop:observe-and-leave"
# (town_visit_plan names it: the progress invariant's reasons are the plan's.)
VISIT_CLOSABLE_REASONS = frozenset({
    "departure-unsatisfiable", "no-actionable-claim-owner",
    "overweight-retained-only",
    "retired-equipment-transaction-failed",
    "equipment-departure-incomplete", "home-known-empty-withdrawal",
    "procurement-home-unavailable", "procurement-home-unroutable",
})

@dataclass(frozen=True)
class _TownNeedLookup:
    """Serializable registry callbacks, bound to the restored policy instance."""

    policy: object
    category: str
    ordering_class: str
    occurrence: int

    def lookup(self, snapshot):
        return self.policy._candidate_need(
            snapshot, self.category, self.ordering_class, self.occurrence,
        )

    def produces(self, snapshot):
        return self.lookup(snapshot) is not None

    def store_type(self, snapshot):
        return self.lookup(snapshot).store_type

    def satisfied(self, snapshot):
        return not self.produces(snapshot)


# The town needs that are sales: a store full this visit is never their stop again.
SALE_NEED_CATEGORIES = frozenset({
    "book-sale", "overweight-surplus", "organization-sale", "low-level-sale",
    "mana-food-sale", "device-sale", "weapon-sale", "light-sale",
})


class TownMixin:
    def _refresh_town_facts(self, snapshot: Snapshot) -> None:
        """Incrementally retain store/building facts for this floor visit."""
        if snapshot is self._town_fact_snapshot:
            return
        # A probe derived with dataclasses.replace shares the refreshed
        # snapshot's grids mapping, and the decision input agrees with its
        # merged view on the emitted window; with the same region every
        # retained fact is already current for either.
        inputs = _town_fact_inputs.get(self) if decision_caches_enabled() else None
        grids = getattr(snapshot, "grids", None)
        views = _town_fact_views.get(self)
        if (
            inputs is not None
            and self._town_fact_snapshot is not None
            and inputs[1] is self._emitted_t
            and self._town_fact_region == self._grid_region(snapshot)
            and (
                inputs[0] is grids
                or (
                    views is not None
                    and views[2] is self._emitted_t
                    and views[1] is inputs[0]
                    and views[0] is grids
                )
            )
        ):
            # A rerun would rewrite every emitted store cell and so drop the
            # entrance cache; keep that state identical to the uncached path.
            if inputs[2]:
                self._town_entrance_cache = None
            return
        self._town_fact_snapshot = snapshot
        in_town = getattr(snapshot, "in_town", False)
        if not in_town:
            self._town_visit_entrances.clear()
        region = self._grid_region(snapshot)
        if self._town_fact_region != region:
            self._town_fact_region = region
            self._town_store_positions = {}
            self._town_emitted_entrances = set()
            self._town_entrance_cache = None
            if decision_caches_enabled():
                _town_store_position_indices[self] = {}
            emitted = getattr(snapshot, "grids", {}).items()
        else:
            emitted = _emitted_cells(getattr(snapshot, "grids", {}), self._emitted_t)
        changed = False
        store_seen = False
        position_index = (
            _town_store_position_index(self)
            if decision_caches_enabled()
            else None
        )
        for position, grid in emitted:
            if position_index is None:
                for positions in self._town_store_positions.values():
                    if position in positions:
                        positions.discard(position)
                        changed = True
            else:
                previous_stores = position_index.pop(position, ())
                for store_type in previous_stores:
                    positions = self._town_store_positions.get(store_type)
                    if positions is not None and position in positions:
                        positions.discard(position)
                        changed = True
            if grid.store_number >= 0:
                # An own cell object: the entrance sets keep the first one
                # added, so checkpoint sharing must not depend on how many
                # refreshes ran in a decision.
                self._town_store_positions.setdefault(grid.store_number, set()).add(
                    Position(position.y, position.x)
                )
                if position_index is not None:
                    position_index[position] = [grid.store_number]
                changed = True
                store_seen = True
            was_entrance = position in self._town_emitted_entrances
            # Preserve 4f41982 exactly: older/synthetic GridState producers may
            # use None for a non-store even though current parsed snapshots use
            # -1. Entrance-cache work must not alter that routing predicate.
            is_entrance = grid.store_number is not None or grid.building_special >= 0
            if is_entrance:
                self._town_emitted_entrances.add(position)
            else:
                self._town_emitted_entrances.discard(position)
            if in_town and (
                grid.store_number >= 0
                or grid.building_special >= 0
                or grid.has_quest_enter
                or grid.has_quest_exit
            ):
                self._town_visit_entrances.add(position)
            changed = changed or was_entrance != is_entrance
        if changed:
            self._town_entrance_cache = None
        _town_fact_inputs[self] = (
            getattr(snapshot, "grids", None), self._emitted_t, store_seen,
        )

    def _town_arbiter_terminal_result(self, key: str) -> bool:
        """Classify visible stops without treating their emission as progress."""
        reason = self.last_reason or ""
        return key == WAIT_KEY and (
            reason.startswith("town:blocked:")
            or "terminal" in reason
            or reason.endswith(":unsatisfiable")
            or reason in {"policy:no-action", "stuck:wander"}
        )

    def _town_arbiter_progress_vector(
        self, snapshot: Snapshot, reason: str | None = None,
        candidate: DecisionCandidate | None = None,
    ) -> tuple[object, ...]:
        """Read durable facts plus the registered locomotion owner's distance."""
        departure = getattr(self, "_departure_block", {}) or {}
        core = self._owner_progress_core(snapshot)
        durable_core = replace(
            core,
            position=Position(0, 0),
            turn=0,
            decision_sequence=0,
            # Spending is not work: inventory/shelf/goal changes prove procurement.
            gold=0,
        )
        home_blocked = (
            self._town_store_blocked_under_applicable_bound(STORE_HOME)
            or STORE_HOME in self._town_visit_ledger.nonhome_attempted_without_effect
            or self._store_entry_failed_owner == STORE_HOME
        )
        relief = relief_of(self)
        # The pack returns to the same state after each surplus sale, and gold
        # deliberately cannot prove progress. Remaining decreases only after
        # an observed withdrawal and its disposal effect (policy_home.py).
        # Retain that space relief across every producer in the round trip,
        # including the next knowledge scan's recurrence/retirement check.
        home_relief = (
            ("home-full-relief", relief.town, relief.remaining)
            if relief is not None else None
        )
        durable = (
            durable_core,
            self._town_progress_fingerprint(snapshot),
            tuple(sorted((str(key), repr(value)) for key, value in departure.items())),
            bool(self._home_knowledge_current),
            bool(home_blocked),
            getattr(self, "_town_blocked_reason", None),
            getattr(self, "_descent_refusal_reason", None),
            bool(getattr(self, "_descent_blocked", False)),
        )
        if home_relief is not None:
            durable += (home_relief,)
        # The Home's stack count at its last sighting.  The relief's term above ends with the
        # relief, which ends at its last observed sale, before the census read that follows it:
        # two round trips that each sold Home wares and left the pack as it was read the same
        # vector at both censuses, and the second census was retired as a recurrence (n1-d
        # life-015 2026-12-20 19:58:32, ``finale-prep:read-home``).  The smaller Home is the
        # sale's progress; a take put back returns the count, so a ping-pong still recurs.
        durable += (("home-stacks", home_cap.last_seen_count(self)),)
        if guardian_rumor.pending(self):
            # Here spending is the work: a batch of reads changes nothing else
            # the board shows until a dungeon opens.
            durable += (("guardian-rumor", snapshot.player.gold),)
        arbiter = getattr(self, "_town_turn_arbiter", None)
        owner = (
            arbiter.owner_for_reason(reason or self.last_reason)
            if arbiter is not None
            else "unregistered"
        )
        goal: Position | None = None
        home_leg = self._town_equipment_home_route(snapshot, reason or self.last_reason)
        if home_leg is not None:
            _, home_goal = home_leg
            route = self._town_map_goal_route(snapshot, home_goal)
            if route is not None or snapshot.player.position == home_goal:
                return durable + ((
                    "locomotion", owner, snapshot.floor_key, home_goal,
                    route.remaining_edges if route is not None else 0,
                ),)
            return durable
        if owner == "store-router" or (
            owner == "equipment-txn"
            and (reason or self.last_reason) == "equipment-transaction:approach-home"
        ):
            goal = self._shopping_approach_goal
            if owner == "store-router" and (
                reason or self.last_reason
            ) == "town:travel-entrance":
                # The native-travel leg to the dungeon entrance registers no
                # store goal.  _town_travel_key set this decision's travel
                # state for the chosen entrance; its remaining BFS edges are
                # the walk's distance.  Every multi-cell leg that closes it is
                # a new vector, and a walk that stops closing it repeats this
                # vector and stays bounded by the owner's existing budget.
                state = getattr(self, "_town_travel_state", None)
                route = (
                    self._town_map_goal_route(snapshot, state.goal)
                    if state is not None else None
                )
                if route is None:
                    return durable
                return durable + ((
                    "locomotion", owner, snapshot.floor_key, route.target,
                    route.remaining_edges,
                ),)
        elif owner == "shop-buy":
            # The purchase owner's work is one store's shelf, as the store
            # router's work is one walk.  Its durable facts (gold, pack) do not
            # move until a purchase lands, so without the shelf every shop-buy
            # decision in one durable state read as the same work: the Home
            # stop's ``shop:observed-operation-uncomposable`` step-off counted
            # the first recurrence, and the first one-shot composed from the
            # Weapon Smith page counted the second and retired at its own
            # entry, dropping the bound tail (2026-10-02 09:03/09:04/09:27
            # ``town:blocked:owner-retired``).  Repeated attempts on the same
            # shelf repeat this vector and stay bounded by the existing
            # recurrence and budget.
            shelf = self._shop_buy_shelf_store(snapshot)
            if shelf is not None:
                part = ("shelf", owner, snapshot.floor_key, shelf)
                # The one-shot composed from this shelf's observed page is a
                # later step of the same work than the observation: the
                # observe-and-leave counted the shelf once and the staged
                # operation's release on the re-opened page counted it again,
                # so the release itself retired and its key became ESC on
                # every round (n1-a life-527 2026-11-15 23:56, a digging tool
                # at 88 with 161 gold, General Store [31,119],
                # town:blocked:stage-deadline:buy).  The posted operation
                # names its own step; a release that keeps failing returns to
                # the bare observation, which recurs and stays bounded.
                visit = getattr(self, "_store_visit", None)
                if (
                    visit is not None
                    and visit.store_type == shelf
                    and visit.operation_posted
                    and visit.operation_key is not None
                ):
                    part += (("operation", visit.operation_key),)
                return durable + (part,)
            return durable
        elif owner == "survival":
            goal = self._town_hunt_target
        elif owner == "departure":
            locomotion = self._town_departure_locomotion_clearance(snapshot, reason)
            if locomotion is not None:
                return durable + (locomotion,)
        elif owner == "quest-request" and self._valid_quest_travel_declaration(
            snapshot, candidate, reason
        ):
            declaration = candidate.route_declaration
            if declaration is None or declaration.bfs_rank is None:
                return durable
            return durable + ((
                "locomotion", "quest-request", declaration.source_town_id,
                declaration.floor, declaration.quest_id, declaration.stage,
                declaration.destination_town_id, declaration.goal,
                declaration.bfs_rank,
            ),)
        elif owner == "quest-request" and self._fixed_quest_teleport_walk_reason(
            snapshot, reason or self.last_reason
        ):
            # The other fixed quests' town-to-town travel (Q2 to Telmora, and
            # ``fixedquest:q2-teleport`` both ways) walks to this town's
            # teleport building through
            # _town_teleport_key and declares no route, so its vector held
            # only durable facts: every step after the first scored no
            # progress and the arbiter retired quest-request four steps into
            # the walk (2026-10-02 13:40/13:41 ``town:blocked:owner-retired``,
            # inn route edges 9 -> 5).  Measure the walk as the cross-town
            # walk to the same building is measured; a walk that stops
            # closing the route repeats this vector and stays bounded by the
            # owner's existing budget.
            positions = self._town_teleport_building_positions(snapshot)
            route = (
                self._town_teleport_building_route(snapshot, positions)
                if positions else None
            )
            if route is None:
                return durable
            return durable + ((
                "locomotion", owner, snapshot.floor_key, route.target,
                route.remaining_edges,
            ),)
        elif owner == "quest-request" and (reason or self.last_reason or "").startswith("bounty:"):
            slot = getattr(self, "_decision_goal", None)
            if slot is not None and slot[0] == owner and slot[1].cell is not None:
                goal = Position(*slot[1].cell)
            elif (reason or self.last_reason) == "bounty:approach":
                # Read-only callers may have no decision slot. Use the office
                # itself, never a previous supplier's destination.
                goal = next((position for position, grid in snapshot.grids.items()
                             if grid.building_type == 13), None)
            if goal is not None:
                route = self._town_map_goal_route(snapshot, goal)
                if route is not None:
                    return durable + ((
                        "locomotion", owner, snapshot.floor_key, route.target,
                        route.remaining_edges,
                    ),)
        elif owner == "quest-request" and (
            walk := self._declared_walk_part(snapshot, owner, reason)
        ) is not None:
            # A quest-request walk whose typing row is Reach and whose
            # producer declared its cell on this board (the Tower trips'
            # teleport walks and Tower approach): measured by the remaining
            # route to that cell like every other walk here (D49).
            return durable + (walk,)
        elif owner == "cross-town" and (
            walk := self._declared_walk_part(snapshot, owner, reason)
        ) is not None:
            # The Zul trip's step-by-step walk over the mountains to the Chaos
            # Tower (zul_trip._levitation_walk_step): without its distance the
            # arbiter retired cross-town nine steps into the walk.
            return durable + (walk,)
        elif owner == "cross-town" and (reason or self.last_reason) == zul_trip.SHOP_REASON:
            # The Zul trip's walk to the Levitation shop goes through the store
            # router's approach, whose Reach goal is the router's, so it is
            # measured here by the same remaining route: n1-b life-370
            # (2026-11-11 15:54) was retired three times on the way across Zul.
            route = self._town_map_goal_route(snapshot, self._shopping_approach_goal)
            if route is not None:
                return durable + ((
                    "locomotion", owner, snapshot.floor_key, route.target,
                    route.remaining_edges,
                ),)
        elif owner == "quest-request" and "approach" in (reason or self.last_reason or ""):
            quest_id = self._fixed_quest_target(snapshot)
            if quest_id is not None:
                positions = self._fixed_quest_entrance_positions(snapshot, quest_id)
                if not positions:
                    positions = self._fixed_quest_building_positions(snapshot, quest_id)
                if positions:
                    goal = min(
                        positions,
                        key=lambda pos: snapshot.player.position.distance_to(pos),
                    )
            if goal is None and self._town_map_active(snapshot):
                positions = tuple(
                    position
                    for entries in self._town_map.quest_entrances.values()
                    for position in entries
                )
                if positions:
                    goal = min(
                        positions,
                        key=lambda pos: snapshot.player.position.distance_to(pos),
                    )
        elif owner == "misc" and (reason or self.last_reason or "").startswith("explore"):
            # Deliberate G1 explorer position-as-progress exception: the restored open-town explorer pin requires it.
            path = getattr(self, "_explore_path", None)
            if path:
                goal = path[-1]
            else:
                identity = getattr(self, "_explore_goal_identity", None)
                if identity is not None:
                    goal = identity.position
                else:
                    pending = getattr(self, "_pending_one_step_explore", None)
                    if pending is not None:
                        goal = pending[1]
        elif (owner == "detectors"
              and (reason or self.last_reason or "").startswith(
                  PROGRESS_DEFECT_PREFIX)):
            # The progress seam hands this decision to another errand's walk
            # (_town_procurement_progress_key) under the detector's label.  A
            # store route that walk staged on this decision is measured like
            # the router's own: n1-a life-492 (2026-11-06 16:25:16-18) walked
            # back toward the Alchemist and Home under such labels, every step
            # scored no progress and the detectors retired twice in a burst.
            goal = self._staged_store_route_goal()
        elif owner == "misc" and (reason or self.last_reason) == "seek-loot":
            # A committed town-loot walk is locomotion, not a repeated durable
            # town fingerprint.  Admit each real step until the loot producer
            # picks up the target or clears it through a named blocker.
            goal = self._loot_target
            store_goal = self._staged_store_route_goal() if goal is None else None
            if store_goal is not None:
                # The loot is picked up and a store walk staged on this
                # decision carries the label on: measured as that walk.
                return durable + (self._locomotion_part(snapshot, owner, store_goal),)
        elif owner == "cross-town" and (
            (
                (
                    (reason or self.last_reason or "").startswith(
                        "town:morivant-full-identify:travel-"
                    )
                    # The return from Morivant is the same walk in the other
                    # direction: to Morivant's teleport building along the
                    # route _town_teleport_route steps on.  Without this part
                    # the walk registered no distance, every step after the
                    # first scored no progress and the arbiter retired the
                    # family nine cells into the walk (2026-09-25 20:41).
                    or (reason or self.last_reason)
                    == "town:morivant-full-identify:return"
                )
                and getattr(self, "_morivant_full_identify", None) is not None
            )
            # The stranded mining/scavenge return to the Outpost walks to the
            # same teleport building through the same route, so it registers
            # the same locomotion part.  Without it the walk registered no
            # distance at all, every step after the first scored no progress,
            # and the arbiter retired this family nine cells into the walk
            # (2026-09-24 02:27).
            or (reason or self.last_reason) == "town:cross-town-walk-in-return"
            # The cross-town shopping trip walks to the same teleport building
            # through _town_teleport_key.  Its vector held only durable facts,
            # so a walk that was closing the route was retired on a repeated
            # vector (2026-10-11 13:10 and 15:10, log-only records R9/R11).
            or (
                (reason or self.last_reason or "").startswith(
                    "town:cross-town-shopping:travel-"
                )
                and getattr(self, "_cross_town_shopping", None) is not None
            )
            # The arena's trip: the inn legs there and back.
            or (reason or self.last_reason or "").startswith(arena.INN_WALK_REASONS)
            # The Black Market tour's inn legs (bm_tour).
            or (reason or self.last_reason or "").startswith(bm_tour.TRAVEL_REASON)
        ):
            # The *Identify* expedition walks to this town's teleport building
            # along the route _town_teleport_route steps on.  Its remaining
            # BFS edges are the walk's distance: each real step closes it, and
            # a walk that stops closing it repeats this vector and stays
            # bounded by the owner's existing budget.
            positions = self._town_teleport_building_positions(snapshot)
            route = (
                self._town_teleport_building_route(snapshot, positions)
                if positions else None
            )
            if route is None:
                return durable
            return durable + ((
                "locomotion", owner, snapshot.floor_key, route.target,
                route.remaining_edges,
            ),)
        elif (
            owner == "cross-town"
            and (reason or self.last_reason) == "town:morivant-full-identify:library"
            and getattr(self, "_morivant_full_identify", None) is not None
        ):
            # The expedition's third walk, from Morivant's Inn to its Library,
            # measured the same way: the remaining edges of the town-map route
            # to the Library entrance the producer declares.
            library = (
                self._town_map.building_position(MORIVANT_LIBRARY_BUILDING_TYPE)
                if self._town_map_active(snapshot) else None
            )
            route = self._town_map_goal_route(snapshot, library)
            if route is None:
                return durable
            return durable + ((
                "locomotion", owner, snapshot.floor_key, route.target,
                route.remaining_edges,
            ),)
        elif owner == "cross-town" and (reason or self.last_reason) == arena.APPROACH_REASON and (
            walk := self._declared_walk_part(snapshot, owner, reason)
        ) is not None:
            return durable + (walk,)
        if goal is None:
            return durable
        if owner == "misc":
            return durable + (
                ("locomotion", owner, snapshot.floor_key, snapshot.player.position),
            )
        if owner in {"store-router", "equipment-txn"}:
            # The store walk is measured like the other walkers: by the
            # remaining edges of its route.  The straight-line distance read a
            # legitimate detour as no progress: n1-b life-364 (2026-11-10
            # 10:18) walked round the town wall to the Magic shop, the eight-way
            # distance stayed flat or came back to a value it had (rows 33 and
            # 58 of the walk) and the router retired twice in the walk.
            route = self._town_map_goal_route(snapshot, goal)
            if route is not None:
                return durable + ((
                    "locomotion", owner, snapshot.floor_key, route.target,
                    route.remaining_edges,
                ),)
        return durable + (
            self._locomotion_part(snapshot, owner, goal),
        )

    def _staged_store_route_goal(self) -> Position | None:
        """The store entrance a shopping approach staged on this decision.

        _stage_shopping_approach_key records the decision it staged on; a label
        given afterwards (the progress seam's) does not change the walk.
        """
        staged = getattr(self, "_staged_shop_approach", None)
        if staged is None or staged[1] != self._decision_sequence:
            return None
        return self._shopping_approach_goal

    def _town_equipment_home_route(
        self, snapshot, reason,
    ) -> tuple[tuple[str | int | None, ...], Position] | None:
        """Return the existing physical action and its fixed Home destination."""
        if reason not in {
            "equipment-transaction:approach-home",
            "equipment-transaction:travel-home",
            "equipment-transaction:travel-home:await-entry",
        }:
            return None
        session = self._equipment_transaction_session
        if (not snapshot.in_town or snapshot.store is not None
                or session is None or not session.executable
                or session.required_context != "home"
                or self._equipment_home_full_refused_this_visit()
                or self._town_store_blocked_under_applicable_bound(STORE_HOME)
                or self._store_entry_failed_owner == STORE_HOME):
            return None
        goal = self._shopping_approach_goal
        if self._shopping_approach_store_type != STORE_HOME or goal is None:
            return None
        if self._town_map_active(snapshot) and goal != self._town_map.store_position(STORE_HOME):
            return None
        action = session.current_action
        return (("equipment-home", session.target_loadout_id, session.index,
                 action.kind, action.item_identity, action.target_slot), goal)

    def _town_route_topology(self, snapshot):
        """The town map a retained route child is measured on, without monsters.

        _build_grid_index takes every cell a monster stands on out of the
        walkable floor/door/rubble sets.  A monster moving in view is not a
        change of the map: when it made the "topology" differ, a whole
        kill-mob chase recorded no displacement, and after the kill the floor
        matched the child again and its stale minimum came back (n1-a life 492
        2026-11-07 10:38, owner-retired-burst of the Q2 walk).  Occupied cells
        whose remembered terrain is floor/door/rubble are counted as such.
        """
        occupied = {(pos.y, pos.x) for pos, cell in snapshot.grids.items() if cell.has_monster}
        occupied.update((monster.position.y, monster.position.x)
                        for monster in snapshot.detected_monsters)
        floor = self._floor_t | (occupied & self._remembered_floor_t)
        door = self._door_t | (occupied & (self._remembered_door_t - self._blocked_doors))
        rubble = self._rubble_t | (occupied & (self._remembered_rubble_t - self._blocked_rubble))
        return (frozenset(floor), frozenset(door), frozenset(rubble),
                frozenset(self._town_entrance_cells(snapshot)))

    def _town_inn_route_receipt(self, snapshot, reason, key, *, consume=False):
        """Preview/settle retained INN and physical Home route children.

        Only final emission commits this process/visit-local observation. A
        foreign command's witnessed movement may re-baseline the same child;
        the baseline itself never supplies progress or renews its budget.
        """
        visit = ((snapshot.town_id, snapshot.floor_key)
                 if snapshot.in_town or snapshot.store is not None else None)
        previous = getattr(self, "_town_inn_accounting", None)
        sequence = self._decision_sequence
        if previous is not None and previous["sequence"] == sequence:
            return previous["receipt"]
        state = ({**previous, "routes": {owner: dict(child)
                                        for owner, child in previous["routes"].items()}}
                 if previous and previous["visit"] == visit else {
            "visit": visit, "routes": {}, "last": None,
        })
        owner = self._town_turn_arbiter.owner_for_reason(reason)
        position = snapshot.player.position
        operation = None
        home_leg = self._town_equipment_home_route(snapshot, reason)
        if home_leg is not None:
            operation, home_goal = home_leg
        if visit is not None and snapshot.store is None and reason == "fixedquest:q2-teleport":
            operation = ("q2-teleport", 1 if snapshot.town_id == 0 else 0)
        elif (visit is not None and snapshot.store is None
              and reason.startswith("town:cross-town-shopping:travel-")):
            expedition = self._cross_town_shopping
            if (expedition is not None and expedition.target_town_id is not None
                    and reason == f"town:cross-town-shopping:travel-{expedition.target_town_id}"):
                operation = ("shopping", expedition.trigger_town_id,
                             expedition.target_town_id, expedition.candidate_order)
        topology = (self._town_route_topology(snapshot)
                    if operation is not None or state["routes"] else None)
        receipt = {"owner": None, "qualified": False, "progress": None,
                   "productive": False, "minimum_before": None,
                   "minimum_after": None, "rebaseline": False,
                   "settled_owner": None, "operation_identity": None}
        last = state["last"]
        for route_owner, child in state["routes"].items():
            child["minimum_before"] = child["minimum"]
            route = self._town_map_goal_route(snapshot, child["target"])
            rank = (0 if position == child["target"] else
                    route.remaining_edges if route is not None else None)
            same_topology = topology == child["topology"]
            home_child = child["operation"][0] == "equipment-home"
            home_open = (not home_child or not (
                self._equipment_home_full_refused_this_visit()
                or self._town_store_blocked_under_applicable_bound(STORE_HOME)
                or self._store_entry_failed_owner == STORE_HOME))
            moved = (last is not None and last["position"] is not None
                     and position is not None and last["position"] != position)
            # Attribute the edge to the command that preceded this board,
            # even if the newly selected command belongs to another owner.
            legal_own_edge = (moved and last["owner"] == route_owner
                              and last["operation"] == child["operation"]
                              and last["walking"]
                              and (position in self._walkable_neighbors(snapshot, last["position"])
                                   or (home_child and last["key"] == "\x1b`n(."
                                       and (route is not None or position == child["target"]))))
            entry = (home_child and home_open and not child.get("entered", False)
                     and snapshot.store is not None and snapshot.store.store_type == STORE_HOME
                     and position == child["target"] and last is not None
                     and last["owner"] == route_owner
                     and last["operation"] == child["operation"] and last["walking"])
            if home_open and same_topology and (
                    entry or (rank is not None and legal_own_edge and rank < child["minimum"]
                              and not child.get("entered", False))):
                child["minimum"] = rank
                if entry:
                    child["entered"] = True
                destination = (child["operation"][1] if child["operation"][0] == "q2-teleport"
                               else child["operation"][2])
                receipt.update(productive=True, settled_owner=route_owner,
                               minimum_before=child["minimum_before"], minimum_after=rank,
                               operation_identity=(repr(child["operation"]) if home_child
                                                   else f"teleport:{destination}"))
                child["observed_progress"] = True
            else:
                child["observed_progress"] = False
            if (home_open and not child.get("entered", False)
                    and same_topology and moved and last["owner"] != route_owner
                    and last["key"] not in {"", WAIT_KEY}
                    and not last["reason"].startswith("periodic:")):
                child["displaced"] = True
            if owner == route_owner and operation != child["operation"]:
                # Retargeting/relabeling cannot inherit displacement proof.
                child["displaced"] = False
                child["qualified"] = False
        home_operation = operation is not None and operation[0] == "equipment-home"
        destination = (operation[1] if operation and operation[0] == "q2-teleport"
                       else operation[2] if operation and not home_operation else None)
        walking = (str(key) in DIRECTION_KEYS.values() or
                   (home_operation and (str(key) == "\x1b`n(." or
                    (reason == "equipment-transaction:travel-home:await-entry"
                     and position == home_goal and str(key) == WAIT_KEY))) or
                   (destination is not None and str(key)[:-2] in DIRECTION_KEYS.values()
                    and str(key)[-2:] == "m" + chr(ord("a") + destination)))
        if operation is not None and walking:
            if home_operation:
                route = self._town_map_goal_route(snapshot, home_goal)
                target = home_goal
                rank = (0 if position == target else
                        route.remaining_edges if route is not None else None)
            else:
                positions = self._town_teleport_building_positions(snapshot)
                route = self._town_teleport_building_route(snapshot, positions) if positions else None
                target = route.target if route is not None else None
                rank = route.remaining_edges if route is not None else None
            if rank is not None:
                child = state["routes"].get(owner)
                identity = (operation, target, topology)
                fresh = child is None or child["identity"] != identity
                admitted_before = child is not None
                if fresh:
                    child = {"identity": identity, "operation": operation,
                             "target": target, "topology": topology,
                             "minimum": rank, "displaced": False,
                             "qualified": home_operation, "observed_progress": False,
                             "entered": bool(home_operation and child
                                             and child["operation"] == operation
                                             and child.get("entered"))}
                    state["routes"][owner] = child
                before = child.get("minimum_before", child["minimum"])
                rebaseline = child["displaced"]
                if rebaseline:
                    child["minimum"] = rank
                    child["displaced"] = False
                    child["qualified"] = True
                receipt.update(owner=owner, qualified=child["qualified"],
                               progress=(None if fresh and not admitted_before else
                                         child["observed_progress"] and not rebaseline),
                               minimum_before=before, minimum_after=child["minimum"],
                               rebaseline=rebaseline,
                               operation_identity=(repr(operation) if home_operation
                                                   else f"teleport:{destination}"))
        state.update(sequence=sequence, receipt=receipt,
                     last={"position": position, "owner": owner,
                           "reason": reason, "operation": operation, "key": str(key),
                           "walking": walking})
        if consume:
            self._town_inn_accounting = state if visit is not None else None
        return receipt

    def _declared_walk_part(
        self, snapshot: Snapshot, owner: str, reason: str | None
    ) -> tuple[object, ...] | None:
        """The locomotion part of this decision's own declared Reach walk.

        Only the decision being judged (``reason`` is the last one), a Reach
        typing row of ``owner`` and a cell slot that ``owner`` wrote on this
        board: the claim ledger records the same goal.
        """
        if (reason or self.last_reason) != self.last_reason:
            return None
        row = claim_goal_typing(owner, self.last_reason)
        slot = getattr(self, "_decision_goal", None)
        if (row is None or row.kind != CLAIM_GOAL_REACH or not isinstance(slot, tuple)
                or slot[0] != owner or getattr(slot[1], "cell", None) is None):
            return None
        goal = Position(*slot[1].cell)
        route = self._town_map_goal_route(snapshot, goal)
        if route is None:
            return self._locomotion_part(snapshot, owner, goal)
        return ("locomotion", owner, snapshot.floor_key, route.target, route.remaining_edges)

    def _fixed_quest_teleport_walk_reason(
        self, snapshot: Snapshot, reason: str | None
    ) -> bool:
        """Whether ``reason`` is an undeclared fixed-quest walk to the inn.

        _fixed_quest_key names the walk ``fixedquest:q<id>-travel`` after the
        fixed-quest head; Q22's travel carries its own route declaration.
        ``fixedquest:q2-teleport`` (_telmora_q2_travel_key both ways, and
        _fixed_quest_key's return from Telmora) is the same _town_teleport_key
        walk to the current town's teleport building.
        """
        if reason == "fixedquest:q2-teleport":
            return True
        head = self._fixed_quest_head(snapshot)
        return (
            head is not None and head.id != 22
            and reason == f"fixedquest:q{head.id}-travel"
        )

    def _shop_buy_shelf_store(self, snapshot: Snapshot) -> int | None:
        """The store whose shelf a shop-buy decision acts on, from the board.

        The open store page names itself; outside, the store visit the
        decision opened or kept (a composed one-shot acquires its own), then
        the observed page awaiting composition, then the approached store.
        """
        if snapshot.store is not None:
            return snapshot.store.store_type
        visit = getattr(self, "_store_visit", None)
        if visit is not None and visit.store_type is not None:
            return visit.store_type
        observation = getattr(self, "_shop_observation", None)
        if observation is not None:
            return observation[0].store_type
        return getattr(self, "_shopping_approach_store_type", None)

    @staticmethod
    def _locomotion_part(
        snapshot: Snapshot, owner: str, goal: Position
    ) -> tuple[object, ...]:
        """The distance part of a walking owner's progress vector.

        It carries the walk's distance to its goal as the policy measures it,
        ``Position.distance_to`` -- the eight-way step count the claim ledger
        records for the walk's Reach goal -- beside the Manhattan sum the
        arbiter read alone before.  The sum stays flat on every diagonal step
        that closes one axis while opening the other, so a walk whose claimed
        distance fell on every decision read as no progress and its owner
        retired mid-walk (2026-09-25 06:23, store 7: claim distance 33 -> 20,
        arbiter progress on 3 of 14 steps).  A strictly falling step
        distance changes this part on every step and never repeats a value,
        so it is progress and never a recurrence.  The sum stays in the part
        so that every step that changed the old part still changes this one:
        the recorded bounty approach (tests/test_town_arbiter.py) opens its
        step distance 52 -> 53 -> 52 around an obstacle, which the step
        distance alone would read as a recurrence and retire.
        """
        position = snapshot.player.position
        return (
            "locomotion", owner, snapshot.floor_key,
            position.distance_to(goal),
            abs(position.y - goal.y) + abs(position.x - goal.x),
        )

    def _valid_quest_travel_declaration(
        self, snapshot: Snapshot, candidate: DecisionCandidate | None,
        reason: str | None = None,
    ) -> bool:
        context = getattr(self, "_decision_context", None)
        if not isinstance(candidate, DecisionCandidate) or context is None:
            return False
        declaration = candidate.route_declaration
        if declaration is None:
            return False
        common = (
            declaration.decision_identity == context.identity
            and declaration.candidate_identity is candidate.identity
            and candidate.decision_identity == context.identity
            and str(candidate) == declaration.composed_key
            and candidate.reason == (reason or self.last_reason)
            and declaration.source_town_id == self._effective_town_id(snapshot)
            and declaration.floor == snapshot.floor_key
            and declaration.goal is not None
            and declaration.first_step is not None
            and declaration.bfs_rank is not None
        )
        if not common:
            return False
        head = self._fixed_quest_head(snapshot)
        if declaration.producer_branch == "q22-travel":
            return (
                declaration.quest_id == 22 and declaration.stage == "travel"
                and candidate.reason == "fixedquest:q22-travel"
                and declaration.destination_town_id == 3
                and head is not None and head.id == 22
                and head.status == declaration.quest_status
            )
        if declaration.producer_branch == "return-1":
            return self._valid_return_1_declaration(candidate, declaration, head)
        if declaration.producer_branch == "return-3":
            return self._valid_return_3_declaration(snapshot, candidate, declaration)
        if declaration.producer_branch == "quest-enter-approach":
            quest = self._known_fixed_quests(snapshot).get(declaration.quest_id)
            info = self._quest_knowledge.get(declaration.quest_id)
            return (
                declaration.stage == "enter-approach"
                and candidate.reason == "quest:enter:approach"
                and declaration.source_town_id == declaration.destination_town_id
                and quest is not None
                and quest.status == declaration.quest_status == QUEST_STATUS_TAKEN
                and self.approved_quest_strategy(declaration.quest_id) is not None
                and info is not None and info.battlefield is not None
                and declaration.goal in self._fixed_quest_entrance_positions(
                    snapshot, declaration.quest_id
                )
            )
        if declaration.producer_branch == "quest-building-approach":
            quest = self._known_fixed_quests(snapshot).get(declaration.quest_id)
            expected = (
                "fixedquest:claim" if quest is not None
                and quest.status == QUEST_STATUS_COMPLETED
                else REPORT_FAILED_REASON if quest is not None
                and quest.status == QUEST_STATUS_FAILED
                else "fixedquest:request"
            )
            return (
                quest is not None
                and quest.status == declaration.quest_status
                and declaration.source_town_id == declaration.destination_town_id
                and candidate.reason.startswith(expected + ":")
                and declaration.stage in {"building-approach", "building-step-off"}
                and declaration.goal in (
                    self._fixed_quest_building_positions(
                        snapshot, declaration.quest_id
                    )
                    if declaration.stage == "building-approach"
                    else self._walkable_neighbors(snapshot, snapshot.player.position)
                )
            )
        if declaration.producer_branch == "quest-reward-approach":
            quest = self._known_fixed_quests(snapshot).get(declaration.quest_id)
            return (
                declaration.stage == "reward-approach"
                and candidate.reason == "fixedquest:reward-approach"
                and declaration.source_town_id == declaration.destination_town_id
                and quest is not None
                and quest.status == declaration.quest_status
                and self._fixed_quest_reward_pending == declaration.quest_id
                and declaration.goal in self._fixed_quest_reward_positions(
                    snapshot, declaration.quest_id
                )
            )
        return False

    @staticmethod
    def _valid_return_1_declaration(candidate, declaration, head) -> bool:
        return (
                declaration.stage == "prepare-return"
                and candidate.reason == "fixedquest:prepare-return"
                and declaration.source_town_id == 1
                and declaration.destination_town_id == 0
                and head is not None and head.id == declaration.quest_id
                and head.status == declaration.quest_status == QUEST_STATUS_UNTAKEN
                and declaration.qualifying_quest_ids == (head.id,)
            )

    def _valid_return_3_declaration(self, snapshot, candidate, declaration) -> bool:
        eligible_quests = tuple(sorted(
                (quest for quest in self._known_fixed_quests(snapshot).values()
                if self.fixed_quest_supported(quest.id)
                and quest.status == QUEST_STATUS_UNTAKEN
                and self.approved_quest_strategy(quest.id) is not None),
                key=self._fixed_quest_order,
            ))
        eligible = tuple(quest.id for quest in eligible_quests)
        return (
                declaration.stage == "prepare-return"
                and candidate.reason == "fixedquest:prepare-return"
                and declaration.source_town_id not in {0, 1}
                and declaration.destination_town_id == 0
                and declaration.qualifying_quest_ids == eligible
                and declaration.quest_id in eligible
            )

    def _q22_route_unavailable_clearance_key(
        self, snapshot: Snapshot
    ) -> object | None:
        """Stable public-fact identity for the eligible unresolved q22 trip."""
        # Clearance identity is an obligation fact, not the transient eligible
        # head (which disappears while hurt or otherwise unready).
        quest = self._known_fixed_quests(snapshot).get(22)
        strategy = self.approved_quest_strategy(22)
        if quest is None or quest.id != 22 or strategy is None:
            return None
        source = self._effective_town_id(snapshot)
        destination = FIXED_QUEST_TOWNS.get(22, 0)
        if (
            source == destination
            or snapshot.visited_town_ids is None
            or destination not in snapshot.visited_town_ids
        ):
            return None
        result = self._town_teleport_route(snapshot, destination)
        if result.failure is None:
            return None
        return (
            "q22-route-unavailable", 22, quest.status,
            ("approved-strategy", strategy.quest_id, strategy.generated_at),
            source, snapshot.floor_key, destination,
            ("visited-destination", destination), "eligible-route-unavailable",
        )

    def _prepare_return_route_unavailable_clearance_key(
        self, snapshot: Snapshot
    ) -> object | None:
        """Stable identity of an eligible but structurally unroutable return."""
        candidates = tuple(sorted(
            (quest for quest in self._known_fixed_quests(snapshot).values()
             if self.fixed_quest_supported(quest.id)
             and quest.status in {QUEST_STATUS_UNTAKEN, QUEST_STATUS_TAKEN,
                                  QUEST_STATUS_COMPLETED}
             and self.approved_quest_strategy(quest.id) is not None),
            key=self._fixed_quest_order,
        ))
        head = self._fixed_quest_head(snapshot)
        source = self._effective_town_id(snapshot)
        untaken = tuple(quest for quest in candidates
                        if quest.status == QUEST_STATUS_UNTAKEN)
        identity = self._return_1_unavailable_identity(source, head)
        if identity is None:
            identity = self._return_3_unavailable_identity(source, untaken)
        if identity is None:
            return None
        branch, obligation, ids = identity
        if self._town_teleport_route(snapshot, 0).failure is None:
            return None
        return (
            "prepare-return-route-unavailable", branch, obligation.id,
            obligation.status, ids, source, snapshot.floor_key, 0,
            "eligible-route-unavailable",
        )

    @staticmethod
    def _return_1_unavailable_identity(source, head):
        if source == 1 and head is not None and head.status == QUEST_STATUS_UNTAKEN:
            return "return-1", head, (head.id,)
        return None

    @staticmethod
    def _return_3_unavailable_identity(source, untaken):
        if source not in {0, 1} and untaken:
            return "return-3", untaken[0], tuple(quest.id for quest in untaken)
        return None

    def _town_departure_locomotion_clearance(
        self, snapshot: Snapshot, reason: str | None = None
    ) -> object | None:
        goal = self._descent_target_goal
        if goal is None:
            upward = (reason or "").startswith(("return:", "recall", "town:recall"))
            candidates = self._remembered_upstairs if upward else self._remembered_downstairs
            if candidates:
                goal = min(candidates, key=lambda pos: snapshot.player.position.distance_to(pos))
            elif snapshot.in_town and self._town_map_active(snapshot):
                goal = self._town_map_descent_entrance(snapshot)
        if goal is None:
            return None
        return self._locomotion_part(snapshot, "departure", goal)

    def _town_retirement_clearance_key(
        self, snapshot: Snapshot, owner: str, reason: str | None = None,
        candidate: DecisionCandidate | None = None,
    ) -> object:
        if owner == "quest-request":
            active_reason = reason or (candidate.reason if candidate else "")
            entry_active = active_reason.startswith("quest:enter:approach")
            q22_active = active_reason.startswith("fixedquest:q22-travel")
            prepare_return_active = active_reason.startswith(
                "fixedquest:prepare-return"
            )
            building_active = (
                active_reason.startswith("fixedquest:claim:approach")
                or active_reason.startswith("fixedquest:request:approach")
                or active_reason.startswith(REPORT_FAILED_REASON + ":approach")
            )
            reward_active = active_reason.startswith("fixedquest:reward-approach")
            quest_producer_active = (
                entry_active or q22_active or prepare_return_active
                or building_active or reward_active
            )
            retired_key = getattr(
                getattr(self, "_town_turn_arbiter", None), "_retired", {}
            ).get("quest-request")
            retained_slots = (
                retired_key
                if not quest_producer_active
                and isinstance(retired_key, tuple) and len(retired_key) == 3
                else (True, True, True)
            )
            entry_unresolved = None
            if entry_active:
                entry_unresolved = self._quest_entry_route_unavailable_clearance_key(
                    snapshot
                )
            elif building_active:
                entry_unresolved = self._quest_building_route_unavailable_clearance_key(
                    snapshot
                )
            elif reward_active:
                entry_unresolved = self._quest_reward_route_unavailable_clearance_key(
                    snapshot
                )
            elif not quest_producer_active and retained_slots[0] is not None:
                if (isinstance(retained_slots[0], tuple)
                        and retained_slots[0]
                        and retained_slots[0][0]
                        == "quest-building-approach-route-unavailable"):
                    entry_unresolved = (
                        self._quest_building_route_unavailable_clearance_key(snapshot)
                    )
                elif (isinstance(retained_slots[0], tuple)
                      and retained_slots[0]
                      and retained_slots[0][0]
                      == "quest-reward-approach-route-unavailable"):
                    entry_unresolved = (
                        self._quest_reward_route_unavailable_clearance_key(snapshot)
                    )
                else:
                    entry_unresolved = (
                        self._quest_entry_route_unavailable_clearance_key(snapshot)
                    )
            q22_unresolved = (
                self._q22_route_unavailable_clearance_key(snapshot)
                if (q22_active or (not quest_producer_active
                                   and retained_slots[1] is not None)) else None
            )
            prepare_return_unresolved = (
                self._prepare_return_route_unavailable_clearance_key(snapshot)
                if (prepare_return_active or (not quest_producer_active
                                              and retained_slots[2] is not None))
                else None
            )
            if (entry_unresolved is not None or q22_unresolved is not None
                    or prepare_return_unresolved is not None):
                return entry_unresolved, q22_unresolved, prepare_return_unresolved
        vector = self._town_arbiter_progress_vector(snapshot, reason, candidate)
        if owner != "departure":
            return vector
        return (
            "departure",
            snapshot.floor_key,
            bool(snapshot.in_town),
            snapshot.dungeon_level,
            PACK_CAPACITY - len(snapshot.inventory),
            tuple(sorted(self._recall_town_departure_conjuncts(snapshot).items())),
            self._town_departure_locomotion_clearance(snapshot, reason),
        )

    def _quest_entry_route_unavailable_clearance_key(
        self, snapshot: Snapshot
    ) -> object | None:
        quest_id = self._fixed_quest_target(snapshot)
        if quest_id is None or not snapshot.in_town:
            return None
        current_town = self._effective_town_id(snapshot)
        if current_town != FIXED_QUEST_TOWNS.get(quest_id, 0):
            # Cross-town travel owns the request until the entrance town is
            # reached.  An entry key here would mask that producer's vector.
            return None
        quest = self._known_fixed_quests(snapshot).get(quest_id)
        info = self._quest_knowledge.get(quest_id)
        strategy = self.approved_quest_strategy(quest_id)
        if (quest is None or quest.status != QUEST_STATUS_TAKEN
                or info is None or info.battlefield is None or strategy is None):
            return None
        positions = self._fixed_quest_entrance_positions(snapshot, quest_id)
        route = self._nearest_goal_route(
            snapshot,
            lambda grid: grid.has_quest_enter and grid.quest_id == quest_id,
        )
        if route is None:
            route = min(
                (candidate for candidate in (
                    self._town_map_goal_route(snapshot, position)
                    for position in positions
                    if position != snapshot.player.position
                ) if candidate is not None),
                key=lambda candidate: snapshot.player.position.distance_to(
                    candidate.first_step
                ),
                default=None,
            )
        if not positions or snapshot.player.position in positions or route is not None:
            return None
        return (
            "quest-enter-approach-route-unavailable", quest_id, quest.status,
            ("approved-strategy", strategy.quest_id, strategy.generated_at),
            ("battlefield", repr(info.battlefield)),
            current_town, snapshot.floor_key,
            ("entrance-obligation", tuple(sorted(positions))),
            "eligible-route-unavailable",
        )

    def _quest_building_route_unavailable_clearance_key(self, snapshot):
        quest_id = self._fixed_quest_target(snapshot)
        if quest_id is None or not snapshot.in_town:
            return None
        quest = self._known_fixed_quests(snapshot).get(quest_id)
        if quest is None or quest.status not in {
            QUEST_STATUS_UNTAKEN, QUEST_STATUS_COMPLETED, QUEST_STATUS_FAILED,
        }:
            return None
        positions = self._fixed_quest_building_positions(snapshot, quest_id)
        if not positions or snapshot.player.position in positions:
            return None
        route = self._nearest_goal_route(
            snapshot, lambda grid: grid.building_special == quest_id
        )
        if route is None:
            route = min(
                (candidate for candidate in (
                    self._town_map_goal_route(snapshot, position)
                    for position in positions
                ) if candidate is not None),
                key=lambda candidate: snapshot.player.position.distance_to(
                    candidate.first_step
                ), default=None,
            )
        if route is not None:
            return None
        return (
            "quest-building-approach-route-unavailable", quest_id, quest.status,
            self._effective_town_id(snapshot), snapshot.floor_key,
            ("building-obligation", tuple(sorted(positions))),
            "eligible-route-unavailable",
        )

    def _quest_reward_route_unavailable_clearance_key(self, snapshot):
        quest_id = self._fixed_quest_reward_pending
        if quest_id is None or not snapshot.in_town:
            return None
        quest = self._known_fixed_quests(snapshot).get(quest_id)
        if quest is None or quest.status not in {
            QUEST_STATUS_REWARDED, QUEST_STATUS_FINISHED,
        }:
            return None
        positions = self._fixed_quest_reward_positions(snapshot, quest_id)
        from hengbot.town_quest_reward import reward_pile
        visible = tuple(
            position for position in positions
            if reward_pile(self, snapshot, quest_id, snapshot.grid_at(position))
        )
        targets = visible or tuple(positions)
        route = min(
            (candidate for candidate in (
                self._town_map_goal_route(snapshot, position)
                for position in targets
            ) if candidate is not None),
            key=lambda candidate: snapshot.player.position.distance_to(
                candidate.first_step
            ), default=None,
        )
        if not positions or snapshot.player.position in positions or route is not None:
            return None
        return (
            "quest-reward-approach-route-unavailable", quest_id, quest.status,
            self._effective_town_id(snapshot), snapshot.floor_key,
            ("reward-obligation", tuple(sorted(positions))),
            "eligible-route-unavailable",
        )

    def _town_result_makes_progress(
        self, snapshot: Snapshot, key: str, *, reason: str | None = None
    ) -> bool:
        """Positively classify a town result by its effect, never its label."""
        if (
            key == LEAVE_STORE_KEY
            and (self.last_reason or "").startswith("home-errand:filed:")
        ):
            return True
        if (
            key == LEAVE_STORE_KEY
            and snapshot.store is not None
            and snapshot.store.store_type == STORE_HOME
            and self._home_entry_operation_posted
        ):
            return True
        if (
            self._home_entry_operation_posted
            and key not in {"", WAIT_KEY, LEAVE_STORE_KEY}
        ):
            return True
        if (
            self._store_visit is not None
            and self._store_visit.operation_posted
            and (self.last_reason or "").startswith("shop:one-shot-")
        ):
            # Outside composition intentionally returns WAIT while the bound
            # purchase tail waits for the re-entered store page.  The posted
            # operation, not the transport key, is the progress effect.
            return True
        if key in {"", WAIT_KEY, LEAVE_STORE_KEY}:
            if key == WAIT_KEY and (self.last_reason or "").startswith(
                "equipment-transaction:"
            ):
                fingerprint = self._town_progress_fingerprint(snapshot)
                if fingerprint in self._town_progress_history():
                    self._town_progress_invariant_defect = {
                        "marker": "TOWN_OSCILLATION_DEFECT",
                        "winning_rung": self.last_reason or "",
                        "repeated_fingerprint": repr(fingerprint),
                        "gold": snapshot.player.gold,
                    }
                    self._record_shop_selector_diagnostics(snapshot, key)
            return False
        if key and key.startswith((BUY_KEY, SELL_KEY, "{")):
            # Store purchase/sale and inscription producers have closed command
            # prefixes and directly mutate gold or inventory.
            return True
        if key in {"~9\x1b\x1b", HOME_KNOWLEDGE_MACRO}:
            stale_knowledge = (
                not self._home_knowledge_current
                or self._home_knowledge_invalidated
            )
            scan_not_already_emitted = not (
                self._home_knowledge_scan_requested
                or self._home_knowledge_scan_inflight
                or self._home_scan_source == "~9"
            )
            return bool(
                stale_knowledge
                and scan_not_already_emitted
                and (
                    self._home_knowledge_invalidated
                    or self._home_errand.needs_knowledge
                    or (self.last_reason or "").startswith(
                        "home:request-knowledge-scan"
                    )
                )
            )
        direction = next(
            (delta for delta, direction_key in DIRECTION_KEYS.items()
             if direction_key == key),
            None,
        )
        if (
            direction is not None
            and snapshot.store is None
            and self.last_reason == "seek-loot"
            and self._town_committed_loot()
        ):
            # The loot producer has already found a walkable route.  Its first
            # step may detour around terrain, so distance to a shop (or the
            # loot itself) is not a valid progress test for this owner.
            return True
        if direction is not None and (self.last_reason or "").endswith("home:scan-step-off") and not self._equipment_catalog.home_scan_complete:
            return True
        if (direction is not None
                and self._valid_quest_travel_declaration(snapshot, key, reason)):
            # The typed candidate carries this decision's quest route. A stale
            # supplier goal cannot turn a legal quest step back toward a shop.
            declaration = key.route_declaration
            route = self._town_map_goal_route(snapshot, declaration.goal)
            next_position = Position(snapshot.player.position.y + direction[0],
                                     snapshot.player.position.x + direction[1])
            if (route is not None and route.first_step == declaration.first_step
                    and next_position == route.first_step):
                return True
        goal = self._shopping_approach_goal
        slot = getattr(self, "_decision_goal", None)
        decision_reason = (
            (self.last_reason or "") if reason is None else reason
        )
        if (slot is not None and slot[0] in {"quest-request", "cross-town"}
                and slot[0] == self._town_turn_arbiter.owner_for_reason(decision_reason)
                and slot[1].kind == "Reach" and slot[1].cell is not None):
            # The producer's declared destination is authoritative.  A shop
            # route left by an earlier errand cannot judge this owner's walk.
            # Every reason the arbiter files under the slot's owner is that
            # walk's.  Cross-town: n1-b life-397 2026-11-14 17:18
            # arrived in Zul at (64,1) and the Zul trip's step over the
            # mountains toward its declared Chaos Tower (town:zul:approach-tower)
            # was judged against no goal, handed over to an Alchemist walk that
            # native travel cannot route over the mountains, and the visit
            # stopped no-key-exhausted.  Quest-request: n1-c life-249
            # 2026-12-24 10:30:51, the Magic-Eater staff sequence's last single
            # steps to the inn it declared (me-staff:travel-morivant) were judged
            # without the inn (from the second on, by the Black Market) and handed to
            # that shop's walk; eight rounds later the sequence stopped the bot.
            goal = Position(*slot[1].cell)
            if direction is not None:
                route = self._town_map_goal_route(snapshot, goal)
                next_position = Position(
                    snapshot.player.position.y + direction[0],
                    snapshot.player.position.x + direction[1],
                )
                if route is not None and next_position == route.first_step:
                    # A detour can increase straight-line distance while
                    # closing the walk's BFS distance. The arbiter observes
                    # that same distance on subsequent boards; an ineffective
                    # posted step still consumes the existing owner budget.
                    return True
            arrival = (goal.y - snapshot.player.position.y,
                       goal.x - snapshot.player.position.x)
            bounties = sum(1 for item in snapshot.inventory if item.is_bounty)
            if (direction is None and snapshot.store is None and bounties
                    and arrival in DIRECTION_KEYS
                    and key == DIRECTION_KEYS[arrival] + "c" + "y" * bounties
                    + LEAVE_STORE_KEY):
                # The final step lands on the declared office itself and hands
                # over every carried wanted remain.  The command, not the
                # unchanged pre-walk fingerprint, is the effect; a refused
                # hand-over still consumes the existing owner budget.
                return True
        if direction is not None:
            if goal is not None:
                before = snapshot.player.position.distance_to(goal)
                after = Position(
                    snapshot.player.position.y + direction[0],
                    snapshot.player.position.x + direction[1],
                ).distance_to(goal)
                if after < before:
                    return True
                if decision_reason.startswith("shop:") and snapshot.store is None:
                    # A walled detour keeps the straight-line distance while
                    # closing the walk's BFS distance (the Outpost's Home
                    # from the General store).  Judging it by distance alone
                    # let another supplier's approach replace every other
                    # step, so neither walk arrived (2026-10-30 n1-c, after
                    # the staff sequence released the kit purchases).
                    route = self._town_map_goal_route(snapshot, goal)
                    if route is not None and route.first_step == Position(
                        snapshot.player.position.y + direction[0],
                        snapshot.player.position.x + direction[1],
                    ):
                        return True
            fingerprint = self._town_progress_fingerprint(snapshot)
            if fingerprint in self._town_progress_history():
                # Movement without a closer claim goal revisits the same town
                # goal state even when it reaches a fresh map position.
                return False
            # Town movement is not goal progress.  Only an approach with a
            # measured supplier/landmark goal or an established reachable
            # movement owner can advance a live claim.  Wander and breakout
            # labels are deliberately absent from this town-only contract.
            reason = self.last_reason or ""
            return (
                reason in TOWN_CLAIM_ADVANCING_MOVE_REASONS
                or "step-off" in reason
                or reason.startswith("shop:")
            )
        # Keep this positive and closed.  Native store travel and dungeon entry
        # have explicit contracts that advance position/depth; an unknown macro
        # is not progress merely because it contains command characters.
        store_type = self._shopping_approach_store_type
        if (
            goal is not None
            and store_type is not None
            and key == town_travel_store_key(store_type)
        ):
            return True
        if town_travel.is_travel_macro(key) and any(
                offer[0] == key and str(offer[2]).startswith("route:") and offer[8] == "acting"
                for offer in offered_steps(self)):
            # A cell route, bounded by _town_travel_key's progress record.
            return True
        if key in {DOWN_STAIRS_KEY, ENTER_DUNGEON_MACRO}:
            return True
        if key not in {RESTOCK_WAIT_MACRO, "l", "s", "\x1b\x1b"}:
            # At this point direction, WAIT, leave, and the closed noop-macro
            # axis have all been rejected.  Remaining policy command macros
            # are inventory/equipment/Home actions that mutate goal state.
            # Their command shape alone is not evidence of progress: a
            # completed takeoff/restore cycle returns to the same measured
            # state even though every individual macro looked mutating.
            # The cycle is this same command from this same state.  The
            # fingerprint holds no position, so a command never tried from
            # it (the hungry zombie's first absorb after leaving Home, n1-b
            # life-276 2026-10-31) is not a revisit merely because walking
            # or a Home page produced the same state earlier.
            fingerprint = self._town_progress_fingerprint(snapshot)
            if (fingerprint, key) in self._town_progress_command_history():
                self._town_progress_invariant_defect = {
                    "marker": "TOWN_OSCILLATION_DEFECT",
                    "winning_rung": self.last_reason or "",
                    "repeated_fingerprint": repr(fingerprint),
                    "gold": snapshot.player.gold,
                }
                self._record_shop_selector_diagnostics(snapshot, key)
                return False
            return True
        return False

    def _town_progress_fingerprint(self, snapshot: Snapshot) -> tuple[object, ...]:
        """Measured town progress fields used by the result arbitration seam."""
        return (
            snapshot.floor_key,
            snapshot.player.food_state,
            snapshot.player.food_type,
            snapshot.player.exp,
            snapshot.dungeon_level,
            tuple(sorted(
                (self._town_progress_item_state(item) for item in snapshot.inventory),
                key=repr,
            )),
            tuple(sorted(
                (self._town_progress_item_state(item) for item in snapshot.equipment),
                key=repr,
            )),
            tuple(getattr(self._town_errand_plan, "completed_this_visit", ()) or ()),
            tuple(getattr(self._town_errand_plan, "blocked_this_visit", ()) or ()),
            self._equipment_catalog.home_scan_complete,
            self._home_knowledge_current,
            self._home_pending_item,
            tuple(self._home_pending_batch),
            self._home_atomic_withdraw_pending,
            self._home_atomic_deposit_pending,
            tuple(equipment_target.loadout_target_blockers(self)),
            self._equipment_transaction_session is not None,
            tuple(sorted(self._equipment_transaction_failed_items)),
        )

    def _town_progress_history(self) -> deque[tuple[object, ...]]:
        """Return the window, lazily upgrading restored pre-R6 policies."""
        history = getattr(self, "_town_progress_fingerprint_history", None)
        if history is None:
            history = deque(maxlen=TOWN_CYCLE_WINDOW)
            self._town_progress_fingerprint_history = history
        return history

    def _town_progress_command_history(self) -> deque[tuple[object, ...]]:
        """(fingerprint, emitted key) pairs of the same window as the history."""
        history = getattr(self, "_town_progress_command_window", None)
        if history is None:
            history = deque(maxlen=TOWN_CYCLE_WINDOW)
            self._town_progress_command_window = history
        return history

    def _town_progress_note_command(self, key: str | None) -> None:
        """Pair the final emitted key with the state its decision began in."""
        if getattr(self, "_town_progress_command_pending", False):
            self._town_progress_command_pending = False
            self._town_progress_last_command = key

    def _town_begin_progress_decision(self, snapshot: Snapshot) -> None:
        """Move the prior decision into the window, leaving current state fresh."""
        history = self._town_progress_history()
        commands = self._town_progress_command_history()
        if not snapshot.in_town:
            history.clear()
            commands.clear()
            self._town_progress_last_fingerprint = None
            self._town_progress_command_pending = False
            return
        previous = getattr(self, "_town_progress_last_fingerprint", None)
        if previous is not None:
            history.append(previous)
            commands.append(
                (previous, getattr(self, "_town_progress_last_command", None))
            )
        self._town_progress_last_fingerprint = self._town_progress_fingerprint(snapshot)
        self._town_progress_last_command = None
        self._town_progress_command_pending = True

    def _town_progress_allow_members(self, snapshot: Snapshot) -> frozenset[str]:
        """Return only members of the reviewed procurement preemptor set."""
        reason = self.last_reason or ""
        allowed: set[str] = set()
        if reason.startswith(("emergency:", "unseen-recall:", "guardian:")):
            allowed.add("emergency-lethal-danger")
        if reason in {
            "survival:mana-absorb", "town:eat-before-travel", "survival:eat"
        } and snapshot.player.food_state in {"weak", "fainting"}:
            allowed.add("weak-fainting-survival-absorb")
        if reason.startswith(("town:repetition-depart", "recall-entry:")):
            allowed.add("recall-entry-invariant")
        if any(
            monster.distance <= 4
            for monster in getattr(snapshot, "visible_monsters", ())
        ):
            allowed.add("nearby-threat-defer")

        observation = self._shop_observation
        if observation is not None:
            observed = replace(snapshot, store=observation[0])
            wanted = self._next_purchase_unreserved(observed)
            if wanted is not None:
                quantity = self._purchase_quantity(observed, wanted)
                reserve = self._fundraising_kit_reserve(observed)
                if (
                    reserve > 0
                    and snapshot.player.gold - wanted.price * quantity < reserve
                ):
                    allowed.add("reserve-already-satisfied")
        assert allowed <= self.TOWN_PROGRESS_ALLOW_SET
        return frozenset(allowed)

    def _town_procurement_progress_key(
        self, snapshot: Snapshot
    ) -> tuple[str, str] | None:
        """Compose the next step of an available approach->enter->buy route."""
        if self._defer_town_errand("store-router", "procurement-progress"):
            return None
        if self._fundraising_identify_staff_only_block(snapshot):
            for need in self._departure_blocking_town_needs(snapshot):
                if (
                    need.category == "identify-staff"
                    and need.store_type not in self._town_store_attempted
                ):
                    step = self._shopping_approach_step(
                        snapshot, need.store_type, router_plan_stop=True
                    )
                    if step is not None:
                        key = self._town_producer_entry(
                            "_shopping_approach_key",
                            lambda: self._shopping_approach_key(
                                snapshot, step, "shop:travel"
                            ),
                            family="store-router",
                        )
                        if key is not None:
                            return key, self.last_reason or "shop:travel"
        home_scan_pending = (
            not self._equipment_catalog.home_scan_complete
            and self._home_available_for_probe(snapshot)
            and (
                "home-scan-incomplete" in equipment_target.loadout_target_blockers(self)
                or (snapshot.player.food_type == FOOD_TYPE_MANA and snapshot.player.hungry)
            )
        )
        here = snapshot.grid_at(snapshot.player.position)
        if (
            home_scan_pending
            and snapshot.store is None
            and here is not None
            and here.store_number >= 0
            and self._store_leave_inflight is None
            and self._store_entry_posted_owner is None
            and self._store_entry_wait_owner is None
        ):
            reason = "home:scan-step-off"
            key = self._town_entrance_step_off_key(snapshot, reason)
            return key, self.last_reason or reason

        # An observed ordinary-shop shelf is paired with current gold at this
        # boundary.  It is the strongest counterfactual and composes first.
        transaction = self._town_producer_entry(
            "_atomic_shop_transaction_key",
            lambda: self._atomic_shop_transaction_key(snapshot),
            family=self._town_shop_entry_family(),
        )
        if transaction is not None:
            return transaction, self.last_reason

        # A21 remains Home-first.  Calling its established producer here makes
        # the A26 generic-food route unable to preempt a MANA acquisition.
        if snapshot.player.food_type == FOOD_TYPE_MANA and snapshot.player.hungry:
            mana = self._mana_food_survival_override_key(snapshot)
            if mana is not None and self._town_result_makes_progress(snapshot, mana):
                return mana, self.last_reason

        # The next item in an already selected Home batch belongs to that
        # continuation. A newly visible shop supplier must not redirect the
        # item-processing handoff before the batch producer consumes it.
        if self._home_pending_batch:
            return None

        # A27 bookkeeping belongs to candidate availability: stale terminal
        # ownership and an inert visit cannot make a released supplier appear
        # unreachable.  Posted operations remain authoritative.
        if self._town_blocked_reason in {
            "restock-store-unreachable",
        }:
            self._town_blocked_reason = None
            visit = self._store_visit
            if visit is not None and not visit.operation_posted:
                self._close_store_visit("town-progress-invariant-reroute")

        supplier = None
        blocked_stops = getattr(self._town_errand_plan, "blocked_this_visit", ()) or ()
        plan = getattr(self, "_town_errand_plan", None)
        pending_stops = plan.stops[plan.index:] if plan is not None else ()
        for store_type, known_stock in getattr(
            self, "_town_supplier_stock", {}
        ).items():
            if (store_type == STORE_HOME
                    or store_type in self._town_visit_ledger.nonhome_attempted_without_effect):
                continue
            stock_snapshot = replace(snapshot, store=known_stock)
            # A stop blocked earlier in this visit stays a supplier while the
            # plan still routes to it and its remembered page now offers a
            # departure-blocking purchase: a release sale elsewhere in the
            # visit (e.g. an Identify-staff swap) can make that page usable
            # after the stop was closed.  A need raised after the plan moved
            # past the stop belongs to the planner's own route instead.
            if store_type in blocked_stops and (
                store_type not in pending_stops
                or self._departure_blocking_page_purchase(stock_snapshot) is None
            ):
                continue
            wanted = self._next_purchase_unreserved(stock_snapshot)
            if (
                wanted is None
                or not self._town_blocked_purchase_is_composable(stock_snapshot)
            ):
                continue
            quantity = self._purchase_quantity(stock_snapshot, wanted)
            reserve = self._fundraising_kit_reserve(stock_snapshot)
            if snapshot.player.gold - wanted.price * quantity >= reserve:
                supplier = store_type
                break
        if supplier is None:
            return None
        step = self._shopping_approach_step(
            snapshot, supplier, router_plan_stop=True
        )
        if step is None:
            return None
        reason = PROGRESS_APPROACH_REASON
        key = self._shopping_approach_key(snapshot, step, reason)
        return key, self.last_reason or reason

    def _town_observed_purchase_is_composable(self, snapshot: Snapshot) -> bool:
        """Whether this ordinary-store page can fund a wanted purchase now: the buy order's own
        answer (``_next_purchase``, which names only a ware ``purchase_funded`` pays for, the
        fundraising kit's reserve kept), read purely.  A second sum here (the unreserved pick at
        ``_purchase_quantity`` against the kit reserve, without the Outpost fare) called a
        227-gold Word of Recall at quantity 0 composable with 725 gold and a 500 fare, and the
        leave was named the buy's continuation every round (n1-b life-424 2026-11-29 21:14)."""
        if snapshot.store is None or snapshot.store.store_type == STORE_HOME:
            return False
        with self._in_store_pure_scope():
            return self._next_purchase(snapshot) is not None

    def _continue_observed_shop(self, snapshot: Snapshot, key: str) -> None:
        """Name the leave of an observed, wanted, affordable shelf as the buy
        stage's continuation (town rebuild stage 3-3c).

        Observing such a shelf is the entry phase of the existing atomic
        contract.  Leaving is only its transport step: it is a defect until the
        saved page is composed on the adjacent outside snapshot.  A non-supplier
        store keeps ``shop:observe-and-leave`` so the router can advance toward
        another supplier.  The progress seam (``_town_procurement_decision``)
        used to relabel the observation; the shop owner now names its own
        result and the seam passes it through.
        """
        if not self._observed_shop_continues(snapshot):
            return
        self.last_reason = CONTINUE_OBSERVED_SHOP_REASON
        self._town_progress_invariant_defect = {
            "marker": "TOWN_PROGRESS_INVARIANT_DEFECT",
            "winning_rung": OBSERVE_AND_LEAVE_REASON,
            "progress_action": self.last_reason,
            "gold": snapshot.player.gold,
            "allow_set": (),
        }
        self._record_shop_selector_diagnostics(snapshot, key)

    def _observed_shop_continues(self, snapshot: Snapshot) -> bool:
        """Whether leaving this observed shop page continues the buy stage.

        The guards are the boards on which the progress seam left the
        observation's own name (it returned before naming the continuation):
        a Home sequence holding the store router, a board outside a town, a
        reviewed preemptor of the progress invariant (the allow set), a
        decision that began under equipment-transaction ownership, and the
        dark-without-recovery relabel that hid the name from the seam.
        """
        if not snapshot.in_town or self._dark_without_recovery(snapshot):
            return False
        if self._town_errand_defer_verdict("store-router", "procurement-decision")[1]:
            return False
        if self._town_progress_allow_members(snapshot):
            return False
        if self._equipment_transaction_owns_town_relocation(snapshot):
            return False
        if (snapshot.store is not None
                and self._store_settled_for_visit(snapshot.store.store_type, snapshot)):
            return False
        return self._town_observed_purchase_is_composable(snapshot)

    def _town_blocked_purchase_is_composable(self, snapshot: Snapshot) -> bool:
        """Whether the blocked store handler will stage its selected purchase."""
        store = snapshot.store
        if store is None or store.store_type == STORE_HOME:
            return False
        attempted_at = self._town_store_attempted.pop(store.store_type, None)
        try:
            departure_families = {
                need.category.split(":", 1)[0]
                for need in self._departure_blocking_town_needs(snapshot)
                if need.store_type == store.store_type
            }
        finally:
            if attempted_at is not None:
                self._set_town_store_attempted(store.store_type, attempted_at, "shop-exit-attempt")
        purchase = self._next_purchase(snapshot)
        purchase_families = {
            category.split(":", 1)[0]
            for category in (
                self._cross_town_item_categories(purchase)
                if purchase is not None
                else ()
            )
        }
        family_aliases = {
            "fundraising-oil": "oil",
            "fundraising-light": "light",
            "mining-digger": "digger",
        }
        departure_families = {
            family_aliases.get(family, family) for family in departure_families
        }
        purchase_families = {
            family_aliases.get(family, family) for family in purchase_families
        }
        if departure_families:
            return bool(departure_families.intersection(purchase_families))
        return purchase is not None and purchase.tval in {TVAL_WAND, TVAL_STAFF}

    @staticmethod
    def _preserve_unavailable_quest_candidate(key: str) -> bool:
        return (
            isinstance(key, DecisionCandidate)
            and key.reason in {
                "fixedquest:q22-travel:route-unavailable",
                "fixedquest:prepare-return:route-unavailable",
                "quest:enter:approach:route-unavailable",
                "fixedquest:reward-approach:route-unavailable",
            }
            and key.route_declaration is not None
            and key.route_declaration.stage in {
                "travel-route-unavailable", "prepare-return-route-unavailable",
                "enter-approach-route-unavailable",
                "reward-approach-route-unavailable",
            }
        )

    def _town_committed_loot(self) -> bool:
        """Whether the selected loot owner still has an eligible target."""
        target = getattr(self, "_loot_target", None)
        return target is not None and target in (
            getattr(self, "_known_loot", set())
            - getattr(self, "_deferred_loot", set())
        )

    def _town_seam_exempt(self, snapshot: Snapshot, reason: str) -> bool:
        """A surface decision the progress counterfactual must not relabel.

        The accepted recall owns the surface until it lands (_decide's own rule):
        the read scroll reopened the recall shortage, the counterfactual composed
        its supplier route and three retirements stopped the visit (n1-a life-474
        2026-11-03 21:36).  A town survival reason is never an errand's stall
        (owner 2026-10-31 「生存の扱いにして数えない」): relabelling n1-c life-133's
        walk to a monster charged it to the detectors (2026-11-04 21:12).  The
        arbiter's survival family is the one list of those reasons.
        """
        if snapshot.store is not None:
            return False
        if snapshot.player.recalling and reason in RECALL_COUNTDOWN_REASONS:
            return True
        return self._town_turn_arbiter.owner_for_reason(reason) == "survival"

    def _town_procurement_decision(
        self, snapshot: Snapshot, key: str, *, enforce: bool = True
    ) -> str | None:
        """The town visit's step after the owner has spoken (the progress seam).

        It keeps composable progress: an owner's stage transition
        (``town_visit_plan.TRANSITIONS``, town rebuild stage 3-3e) may replace
        the decision with another owner's step, in the registry's order; the
        guards between them leave the producer's decision as it is.  Every
        replacement is an owner's named transition, so the seam itself
        rewrites nothing.
        """
        for transition in (
            self._closing_equipment_weight_transition,
            self._store_router_hold_transition,
        ):
            moved = transition(snapshot)
            if moved is not STAY:
                return moved
        proposed_reason = self.last_reason or ""
        if offer_buffer(self).admitted_commands.get(key) == proposed_reason:
            if (
                key in {"~9\x1b\x1b", HOME_KNOWLEDGE_MACRO}
                and self._town_result_makes_progress(
                    snapshot, key, reason=proposed_reason
                )
            ):
                # ADMIT preserves the command and its emit-time bookkeeping.
                self._home_scan_source = "~9"
            return key
        if (key == "" and self._home_knowledge_scan_inflight
                and self._home_knowledge_scan_epoch is not None
                and proposed_reason == "home:scan-await-observation"
                and any(offer[0] == key and offer[1] == "home-scan"
                        and offer[3] == "home.knowledge.observe"
                        and offer[5] == "catalogue-adopted"
                        for offer in offered_steps(self))):
            # A declared posted census has its own finite observation bound.
            # Counterfactual travel cannot settle it or replace its await.
            return key
        moved = self._committed_loot_transition(snapshot, key, proposed_reason)
        if moved is not STAY:
            return moved
        self._town_begin_progress_decision(snapshot)
        if self._preserve_unavailable_quest_candidate(key):
            return key
        if self._town_seam_exempt(snapshot, proposed_reason):
            return key
        if snapshot.store is not None and proposed_reason in {
            "store:entry-await-observation",
            "home:route-claim-unfulfilled",
        }:
            # An observed store page is already owned by the store command
            # loop.  Its leave/no-op result is not a stalled surface route
            # for the progress invariant to replace with an approach step.
            return key
        result_makes_progress = self._town_result_makes_progress(
            snapshot, key, reason=proposed_reason
        )
        if not snapshot.in_town or result_makes_progress:
            if (
                key in {"~9\x1b\x1b", HOME_KNOWLEDGE_MACRO}
                and result_makes_progress
            ):
                # Record the observable source immediately at the emit seam;
                # posting confirmation separately records request/in-flight.
                self._home_scan_source = "~9"
            return key
        if self._town_progress_allow_members(snapshot):
            return key
        moved = self._bounty_route_nonprogress_transition(
            snapshot, key, proposed_reason
        )
        if moved is not STAY:
            return moved

        # Records the live route owners (``_town_claim_categories``) that the
        # town plan and the town end read.
        self._town_claims_active(snapshot)

        # Durable session ownership survives reason relabelling and blockers.
        if self._equipment_transaction_owns_town_relocation(snapshot):
            return key

        # The outside half of an already-posted Home take owns the decision
        # until inventory confirms it or its existing confirmation bound
        # expires.  A posted shop visit must not relabel that await as a buy.
        if (
            proposed_reason == "home:atomic-withdraw-await-confirmation"
            and self._home_atomic_withdraw_pending is not None
        ):
            return key
        # The shop owner names the leave of an observed shelf itself
        # (_continue_observed_shop, town rebuild 3-3c); the seam passes either
        # name through unchanged.
        if proposed_reason in {OBSERVE_AND_LEAVE_REASON, CONTINUE_OBSERVED_SHOP_REASON}:
            return key
        moved = self._posted_shop_operation_transition(
            snapshot, key, proposed_reason, enforce=enforce
        )
        if moved is not STAY:
            return moved

        if snapshot.store is not None:
            # Preserve the store producer's exit/continuation as its own step.
            # Its command language cannot accept survival or detector map
            # commands. Procurement resumes only on an observed outside board.
            return key
        progress = self._town_procurement_progress_key(snapshot)
        if progress is None:
            self.last_reason = proposed_reason
            return key
        if progress == (key, proposed_reason):
            self.last_reason = proposed_reason
            return key
        moved = self._identify_staff_supplier_transition(snapshot, progress)
        if moved is not STAY:
            return moved
        return self._progress_handover_transition(
            snapshot, key, proposed_reason, progress, enforce=enforce
        )

    # -- the owners' stage transitions (town_visit_plan.TRANSITIONS) ---------
    # Each answers STAY when its transition does not apply on this decision,
    # and declares its name (note_transition) when it replaces the decision.

    def _closing_equipment_weight_transition(self, snapshot: Snapshot):
        """home-visit: closing equipment over an overweight pack shows Home's
        weight relief (``closing-equipment-weight``).

        Closing equipment must expose the existing, independently failed
        weight gate even if refused deposits no longer produce a need.
        """
        if not (
            snapshot.store is None
            and self._equipment_home_full_refused_this_visit()
            and self._equipment_retired_worn_item_ids
            and self._inventory_overweight(snapshot)
            and (
                self._overweight_home_bound_exhausted()
                or self._home_rejected_deposits
            )
            and self._home_atomic_deposit_pending is None
            and self._home_atomic_withdraw_pending is None
        ):
            return STAY
        home_full = self._home_is_full(snapshot)
        if (not home_full
                and not self._overweight_home_bound_exhausted()
                and self._find_home_deposit(snapshot) is not None):
            # A deposit refused by a full Home is not a failed weight gate
            # once Home has room again and a deposit is left for it: the
            # full-Home relief's sale freed a slot and filed its retry batch,
            # and Home's weight route takes it under Home's own bounds (n1-b
            # life-397 2026-11-14 22:40, the sword and the crossbow refused
            # earlier kept this stop over the retry of the scale mail).
            return STAY
        town_visit_plan.note_transition(self, "closing-equipment-weight")
        if home_full:
            return self._town_producer_entry("_home_full_relief_key",
                lambda: self._home_full_relief_key(snapshot), family="home-visit")
        # The weight halt's one entry (overweight_departure): the relief answers before it stops.
        return overweight_departure.halt_or_relief(
            self, snapshot, overweight_departure.HOME_ROUTE_TERMINAL)

    def _store_router_hold_transition(self, snapshot: Snapshot):
        """store-router: a Home sequence holding the store router keeps the
        holder's step (``holder-keeps-store-router``).

        While the hold defers the router, a store-router decision becomes the
        holder's wait; any other decision ends the step unchanged (None).
        """
        if not self._defer_town_errand("store-router", "procurement-decision"):
            return STAY
        if town_claim_family_of(self, self.last_reason) != "store-router":
            return None
        town_visit_plan.note_transition(self, "holder-keeps-store-router")
        return self._town_holder_wait_key(
            town_errand_hold(self, "store-router"), snapshot
        )

    def _committed_loot_transition(
        self, snapshot: Snapshot, key: str, proposed_reason: str
    ):
        """floor-loot: an admitted town-loot walk continues until the pickup
        (``committed-loot``).

        The step sees the actual winning optional errand.  Keep an admitted
        town-loot walk until pickup or until the loot producer names a
        safety/defer release; never alternate owners.
        """
        if not (
            snapshot.store is None
            and self._town_committed_loot()
            and not self._emergency_return_active
            and (
                self._shopping_approach_store_type is not None
                or str(key).startswith("\x1b`n")
                or proposed_reason.startswith(("shop:", "town:enchant-"))
            )
        ):
            return STAY
        committed_loot = self._town_producer_entry(
            "town-progress-committed-loot", lambda: self._normal_loot_key(
                snapshot, self._strategic_hostiles(snapshot)), family="floor-loot")
        if committed_loot is None:
            return STAY
        town_visit_plan.note_transition(self, "committed-loot")
        self._town_begin_progress_decision(snapshot)
        return committed_loot

    @claims(ClaimOwner.QUEST_REQUEST)
    def _bounty_route_nonprogress_transition(
        self, snapshot: Snapshot, key: str, proposed_reason: str
    ):
        """quest-request: a repeated, ineffective step toward a bounty's
        declared cell names its route (``bounty-route-nonprogress``).

        Replacing it with another errand's approach re-arms the first producer
        and defeats both owners' bounds.
        """
        slot = getattr(self, "_decision_goal", None)
        if not (key in DIRECTION_KEYS.values()
                and proposed_reason.startswith("bounty:")
                and slot is not None and slot[0] == "quest-request"
                and slot[1].kind == "Reach" and slot[1].cell is not None
                and self._town_progress_fingerprint(snapshot)
                    in self._town_progress_history()):
            return STAY
        town_visit_plan.note_transition(self, "bounty-route-nonprogress")
        self._town_blocked_reason = f"route-nonprogress:{slot[0]}"
        self.last_reason = f"town:blocked:{self._town_blocked_reason}"
        self._offer_execution(
            WAIT_KEY, producer="town-plan", work_id=self.last_reason,
            state="releasing", cause=self._town_blocked_reason,
        )
        return WAIT_KEY

    @claims(ClaimOwner.SHOP_BUY)
    def _posted_shop_operation_transition(
        self, snapshot: Snapshot, key: str, proposed_reason: str,
        *, enforce: bool,
    ):
        """shop-buy: a posted shop operation's await is named its defect, not
        a new errand (``posted-shop-operation``).  A posted Home operation and
        a step that only re-buys the resource its winner consumes keep the
        producer's decision.
        """
        visit = self._store_visit
        if visit is None or not visit.operation_posted:
            return STAY
        if visit.store_type == STORE_HOME:
            return key
        progress_reason = "shop:one-shot-buy"
        if self._progress_only_restores_consumed_resource(
            snapshot, key, proposed_reason,
            progress_selection=self._purchase_selection_for_key(snapshot, key),
        ):
            self.last_reason = proposed_reason
            return key
        self._town_progress_invariant_defect = {
            "marker": "TOWN_PROGRESS_INVARIANT_DEFECT",
            "winning_rung": proposed_reason,
            "progress_action": progress_reason,
            "gold": snapshot.player.gold,
            "allow_set": (),
        }
        if enforce:
            town_visit_plan.note_transition(self, "posted-shop-operation")
            self.last_reason = progress_defect_reason(proposed_reason, progress_reason)
        return key

    @claims(ClaimOwner.FUNDRAISING)
    def _identify_staff_supplier_transition(
        self, snapshot: Snapshot, progress: tuple[str, str]
    ):
        """fundraising: the identify-staff shortage keeps its direct supplier
        route (``identify-staff-supplier``).

        The shortage owns this route; its shop reason passes the step so the
        posted visit is attributed to the supplier errand.
        """
        progress_key, progress_reason = progress
        if not (
            progress_reason == "shop:travel"
            and self._fundraising_identify_staff_only_block(snapshot)
        ):
            return STAY
        town_visit_plan.note_transition(self, "identify-staff-supplier")
        self._declare_reach(
            self._shopping_approach_goal, family="store-router"
        )
        self.last_reason = "shop:travel"
        self._record_shop_selector_diagnostics(snapshot, progress_key)
        return progress_key

    @claims(ClaimOwner.STORE_ROUTER)
    def _progress_handover_transition(
        self, snapshot: Snapshot, key: str, proposed_reason: str,
        progress: tuple[str, str], *, enforce: bool,
    ) -> str:
        """store-router: a town step that makes no progress hands over to the
        composable supplier walk (``progress-handover``), named as the
        producer's defect.  A walk that makes no progress either, or that only
        re-buys the resource the producer consumes, keeps the producer's step.
        """
        progress_key, progress_reason = progress
        if not self._town_result_makes_progress(snapshot, progress_key):
            self.last_reason = proposed_reason
            return key
        if self._progress_only_restores_consumed_resource(
            snapshot, key, proposed_reason,
            progress_selection=self._purchase_selection_for_key(
                snapshot, progress_key
            ),
        ):
            self.last_reason = proposed_reason
            return key
        self._town_progress_invariant_defect = {
            "marker": "TOWN_PROGRESS_INVARIANT_DEFECT",
            "winning_rung": proposed_reason,
            "progress_action": progress_reason,
            "gold": snapshot.player.gold,
            "allow_set": (),
        }
        if not enforce:
            self.last_reason = proposed_reason
            return key
        town_visit_plan.note_transition(self, "progress-handover")
        self.last_reason = progress_defect_reason(proposed_reason, progress_reason)
        self._record_shop_selector_diagnostics(snapshot, progress_key)
        return progress_key

    def _mining_walk_in_return_key(self, snapshot: Snapshot) -> str | None:
        """The mining walk-in's own departure from a town without its entrance."""
        if not (self._fundraising_mode in {"mine", "scavenge"}
                and self._town_walk_in_entrance(snapshot) is None):
            return None
        # No town owner answered and no claim remains to repair.  A
        # mining/scavenge plan refuses every recall destination
        # (_town_recall_destination) so that the bot walks in at level
        # one, and this town holds no entrance that walk can use --
        # _is_descent_target accepts a Yeek Cave entrance only from
        # town 0, and this town's map has no entrance of its own.  The
        # descent router therefore reports "no-known-downstairs", a
        # fully-known town offers no frontier, and the wander ran until
        # the arbiter retired the owner.
        #
        # USER DECISION 2026-09-24 (「採掘の段で、入口の無い町にいる
        # 時はどうしますか」 -> 「町0へ戻る（推奨）」): go back to the
        # Outpost through the same cross-town machinery the Morivant
        # *Identify* trip uses and walk in from there.  The mine phase
        # refuses recall destinations to conserve scrolls, so this
        # never reads a Word of Recall.  The reason keeps the
        # cross-town prefix, so the trip is owned and bounded by that
        # family's existing budget and retirement rules.
        if self._effective_town_id(snapshot) != OUTPOST_TOWN_ID:
            returning = self._town_teleport_key(snapshot, OUTPOST_TOWN_ID)
            if returning is not None:
                self.last_reason = "town:cross-town-walk-in-return"
                self._adopt_decision_goal()
                self._record_shop_selector_diagnostics(snapshot, returning)
                self._offer_execution(
                    returning, producer="cross-town",
                    work_id="town:cross-town-walk-in-return",
                    next_step="cross-town.return-for-walk-in",
                    arguments=(OUTPOST_TOWN_ID,),
                    expected_effect="outpost-reached",
                )
                return returning
        # The return is itself impossible (no fare, no reachable Inn,
        # no legal exit -- town_teleport_refusal records a refused
        # fare), or this is already the Outpost.  Name the missing
        # entrance instead of wandering.
        self._town_blocked_reason = "walk-in-entrance-unavailable"
        self.last_reason = f"town:blocked:{self._town_blocked_reason}"
        self._record_shop_selector_diagnostics(snapshot, WAIT_KEY)
        return WAIT_KEY

    def _fundraising_identify_staff_only_block(
        self, snapshot: Snapshot
    ) -> bool:
        purpose_record = getattr(self, "_fundraising_purpose_record", None)
        return (
            snapshot.in_town
            and self._fundraising_mode in {"prepare", "mine", "scavenge"}
            # A stockout time-pass prepares the mining kit precisely because
            # the ordinary identify-staff supplier was exhausted already.
            and (not self._identify_staff_mining_plan or any(
                ware.tval == TVAL_STAFF and ware.sval == SV_STAFF_IDENTIFY
                and self._identify_staff_acquisition_worthwhile(
                    snapshot, max(ware.charges, ware.pval))
                and ware.price + self._fundraising_kit_reserve(snapshot)
                    <= snapshot.player.gold
                for store, page in self._town_supplier_stock.items()
                if store in {STORE_MAGIC, STORE_BLACK}
                and store not in self._town_store_attempted
                for ware in page.items
            ))
            and self._supply_stockout_gold_target is None
            and self._planned_depth() >= STAFF_IDENTIFY_MIN_DEPTH
            and {
                name
                for name, ready in self._recall_town_departure_conjuncts(
                    snapshot
                ).items()
                if not ready
            }
            == {"identify_staff_ready"}
            and not (
                purpose_record is not None
                and getattr(purpose_record, "status", None) == "active"
            )
        )

    def _progress_only_restores_consumed_resource(
        self, snapshot: Snapshot, proposed_key: str, proposed_reason: str,
        *, progress_selection,
    ) -> bool:
        """Refuse a route that only re-buys the resource its winner consumes."""
        if not proposed_key.startswith(READ_KEY) or len(proposed_key) < 2:
            return False
        binding = getattr(self, "_read_binding", None)
        if binding is None or progress_selection is None:
            return False
        tval, sval, name, letter, resolved = binding
        if letter != proposed_key[1] or resolved is None:
            return False
        bound = next((item for item in snapshot.inventory if item.slot == letter), None)
        if bound is None or (bound.tval, bound.sval, bound.name) != (tval, sval, name):
            return False
        match = progress_selection.match
        selected = progress_selection.item
        if (selected.tval, selected.sval) != (bound.tval, bound.sval):
            return False
        quantity = progress_selection.quantity
        target = match.target
        if quantity is None or quantity <= 0 or target is None:
            return False
        stock = sum(
            item.count for item in snapshot.inventory
            if (item.tval, item.sval) == (bound.tval, bound.sval)
        )
        consumed = 1
        before_shortage = max(0, target - stock)
        after_shortage = max(0, target - (stock - consumed))
        if bound.is_recall_scroll:
            reserve = self._supply_ledger(snapshot, self._planned_depth())["recall"].required_departure
            if stock < reserve or stock - consumed + quantity < reserve:
                return False
        matches = self._matching_live_purchase_rungs(snapshot, bound)
        if any(
            candidate.rung_id != match.rung_id
            and (candidate.target is None or (candidate.shortage or 0) > 0)
            for candidate in matches
        ):
            return False
        refused = (
            consumed > 0 and before_shortage == 0 and after_shortage > 0
            and quantity <= after_shortage - before_shortage
        )
        if not refused:
            return False
        self._town_progress_invariant_defect = {
            "marker": "TOWN_PROGRESS_INVARIANT_SELF_RESTORE_REFUSED",
            "winning_rung": proposed_reason,
            "refused_progress_action": self.last_reason,
            "gold": snapshot.player.gold,
        }
        self._record_shop_selector_diagnostics(snapshot, proposed_key)
        return True

    def _town_entrance_step_off_key(
        self, snapshot: Snapshot, prior_reason: str | None
    ) -> str:
        """Select the established safe, least-visited exit from an entrance."""
        origin = snapshot.player.position
        candidates: list[Position] = []
        for dy, dx in NEIGHBOR_OFFSETS:
            candidate = Position(origin.y + dy, origin.x + dx)
            grid = snapshot.grids.get(candidate)
            if (
                grid is None
                or not grid.passable
                or grid.has_monster
                or grid.is_door
                or grid.has_entrance
                or grid.store_number >= 0
                or grid.building_special >= 0
                or grid.has_quest_enter
                or grid.has_quest_exit
                or candidate in self._warning_refused_cells
                or candidate in self._engagement_owned_avoid_cells
                or self._is_avoidable_hazard_grid(grid)
                or self._on_town_border(snapshot, candidate)
            ):
                continue
            candidates.append(candidate)
        # The least-visited exit whose walk is a step.  The walk applies its own gates
        # (the pack budget's refused pile, a confirm cell, a paralyzer's ring, a latched
        # warning) and answers WAIT for a refused cell: on an entrance that WAIT is the
        # entrance's activation, which the final emitted-envelope seam refuses as an
        # empty decision.  n1-b life-411 2026-11-18 14:27:03 (Home entrance, 20 of 23
        # slots): the least-visited exit held the chest the town chest pass had opened
        # there, the pile was refused, and the decision posted nothing
        # (no-key-exhausted) with two free exits beside it.
        chosen = None
        prior_last_reason = self.last_reason
        for candidate in sorted(candidates, key=lambda position: self._visit_counts[position]):
            walk = self._step_toward(snapshot, candidate)
            if walk != WAIT_KEY:
                chosen = (candidate, walk)
                break
            self.last_reason = prior_last_reason
        if chosen is None:
            if prior_reason == "equipment-transaction:abandon-blocked":
                # Escape is inert at the outside command loop and, unlike stay,
                # cannot enter the store beneath the player.  Preserve the
                # restoration owner's durable progress marker for harness/CLI
                # visibility when the emitter discloses no safe step-off cell.
                return LEAVE_STORE_KEY
            self.last_reason = "livelock:exhausted"
            return WAIT_KEY
        step, key = chosen
        if not (
            (prior_reason or "").startswith("town:blocked:")
            or prior_reason == "equipment-transaction:abandon-blocked"
        ):
            self.last_reason = f"town:entrance-step-off:{prior_reason or 'wait'}"
            self._declare_reach(step)
            producer = town_claim_family_of(self, prior_reason)
            if producer != town_claim_family_of(self, self.last_reason):
                # A physical entrance step is the current work's envelope.
                # It does not admit a new departure producer.
                self.last_reason = prior_reason
                self._declare_reach(step, family=producer)
            if key is not None:
                self._offer_execution(
                    key, producer=producer,
                    work_id="town:entrance-step-off",
                    next_step="departure.step-off-entrance",
                    arguments=(step.y, step.x),
                    expected_effect="entrance-cell-cleared",
                )
            else:
                self._offer_execution_no_step(
                    producer=producer, work_id="town:entrance-step-off",
                    cause="entrance-step-unavailable",
                )
        return key

    def _release_stale_town_block(self, snapshot: Snapshot) -> None:
        """Release snapshot-local verdicts; declared drive terminals persist."""
        del snapshot
        latch = self._cross_decision_latches["_town_blocked_reason"]
        reason = self._town_blocked_reason
        if (
            reason not in {*latch.permanent_values, *latch.retained_values}
            and not any(
                (reason or "").startswith(prefix)
                for prefix in latch.retained_prefixes
            )
        ):
            self._town_blocked_reason = None

    def _town_departure_ready(
        self, snapshot: Snapshot, ignore_free_slots: bool = False
    ) -> bool:
        if snapshot.player.class_id < 0:
            return True
        return all(
            self._town_departure_conjuncts(
                snapshot, ignore_free_slots=ignore_free_slots
            ).values()
        )

    def _departure_food_ready(self, snapshot: Snapshot) -> bool:
        # The first-run relaxation belongs only to a shallow income run.
        # A prepare latch or a safe recall fallback cannot relax a deep dive.
        if (self._fundraising_mode in {"mine", "scavenge"}
                and self._active_dungeon_target() == DUNGEON_YEEK_CAVE):
            return (not snapshot.player.hungry
                    and self._fundraising_food_ready(snapshot))
        return self._food_ready(snapshot)

    def _town_departure_conjuncts(
        self, snapshot: Snapshot, *, ignore_free_slots: bool = False,
        commit: bool = True,
    ) -> dict[str, bool]:
        """Evaluate and name every leaf of the ordinary town departure gate.

        ``commit=False`` is the departure terminal's material read
        (town_terminal.gather_departure): the equipment leaf without its
        confirmation writes."""
        player = snapshot.player
        free_slots_ok = (
            ignore_free_slots
            or self._town_pack_space_ready(snapshot)
        )

        home_required = self._home_available(snapshot)
        # The supply leaves are the one readiness table's (departure_readiness).
        supply = readiness_table(self, snapshot)
        return {
            "recall_departure_ready": supply.met("recall_departure_ready"),
            "remove_curse_ready": supply.met("remove_curse_ready"),
            "food_ready": self._departure_food_ready(snapshot),
            "light_ready": supply.met("light_ready"),
            # Fixed-quest carry belongs to the quest-entry contract, not the
            # ordinary dungeon departure contract.  Procurement still owns an
            # available supplier through the town-need registry, and the
            # fixed-quest readiness evaluator still refuses entry while its
            # required force is short.
            "quest_carry_ready": True,
            "teleport_ready": supply.met("teleport_ready"),
            "cure_critical_ready": supply.met("cure_critical_ready"),
            "identify_staff_ready": supply.met("identify_staff_ready"),
            # Every class (coordinator 2026-12-21, widening supervisor 2026-12-05's Magic-Eater
            # INT): no drained stat leaves without its Restore potion; its rescues are the
            # untried suppliers and the cross-town trip, else the town end departs with it
            # recorded (casting_stat_drain ``departure_ready``).
            "casting_stat_restored": casting_stat_drain.departure_ready(self, snapshot),
            "teleport_items_safe": not self._teleport_blocked_by_equipment(
                snapshot
            ),
            "free_pack_slots_ready": free_slots_ok,
            "inventory_weight_ready": not self._inventory_overweight(snapshot),
            "hp_full": player.hp >= player.max_hp,
            "mp_full": player.mp >= player.max_mp,
            "temporary_status_clear": self._temporary_status_clear(snapshot),
            "organization_complete": (
                len(snapshot.inventory) < PACK_CAPACITY
                or self._find_town_organization_surplus(snapshot) is None
            ),
            # The default read keeps its historical call (tests stub it).
            "equipment_departure_ready": (
                self._equipment_departure_ready(snapshot) if commit
                else self._equipment_departure_ready(snapshot, commit=False)),
            # A latch the release would drop is resolved on every read of the gate, not
            # only after the town key ran the release (n1-a life-535: the store page's
            # selector read it unresolved, the planner resolved, the visit looped).
            "home_candidate_resolved": (
                not home_required or not self._home_candidate_waiting
                or self._home_candidate_waiting_stale(snapshot)
            ),
            # A bounded Home pass can end with the page catalog still
            # incomplete. Once Home is blocked, defer unroutable catalog work.
            "home_catalog_ready": not home_required or (
                self._equipment_catalog.home_scan_complete
                or not self._home_catalog_routable(snapshot)
            ),
            "home_pending_item_clear": (
                not home_required or self._home_pending_item is None
            ),
            "home_pending_batch_clear": (
                not home_required or not self._home_pending_batch
            ),
            "home_batch_review_clear": (
                not home_required or not self._home_batch_review_items
            ),
            "home_atomic_withdraw_clear": (
                self._home_atomic_withdraw_pending is None
            ),
            "digger_withdrawal_resolved": (
                not self._home_digger_withdraw_pending
                or self._digger_fallback_bought_this_visit
            ),
            "identification_need_clear": (
                not home_required or self._identification_need is None
            ),
            # Owner 2026-11-04: gear the departure does not use goes to Home.
            # It never stops a visit (town_terminal.gather_town_end drops it).
            "spare_gear_stowed": not spare_gear.stow_pending(self, snapshot),
            # Owner 2026-11-15 「闇市で破壊の杖を見て所持金が足りない→予備装備売却処理→
            # 購入→出発」: the shelved staff is bought (or its fund ran out) before
            # the departure.  Like the spare gear it never stops a visit
            # (town_terminal.gather_town_end drops it).
            "destruction_staff_settled": bm_destruction_fund.settled(self, snapshot),
            # Owner 2026-11-18 「破壊を持っていないのに50F以降にいるのが不具合」: a 50F+ destination
            # (opened in town by a Home staff, destruction_use.holds_means) leaves only with the
            # means carried; the Home take (policy_home._home_procurement_batch_member) answers it.
            "destruction_carried": destruction_means.departure_carried(
                self, snapshot, self._intended_dive_depth(snapshot)),
            # Never depart mid-calibration or with its supplies still at Home.
        }

    def _town_pack_space_ready(self, snapshot: Snapshot) -> bool:
        """Accept four slots only after the town pipeline exhausted this pack."""
        free_slots = PACK_CAPACITY - len(snapshot.inventory)
        if free_slots >= MIN_FREE_PACK_SLOTS:
            return True
        if not snapshot.in_town or free_slots < MIN_TERMINAL_FREE_PACK_SLOTS:
            return False
        return self._terminal_pack_space_signature == self._town_pack_space_signature(
            snapshot
        )

    @staticmethod
    def _town_pack_space_shortage(snapshot: Snapshot) -> bool:
        """Whether the pack lacks the existing reserve for upcoming town work."""
        return PACK_CAPACITY - len(snapshot.inventory) < MIN_FREE_PACK_SLOTS

    def _town_space_deposit_actionable(self, snapshot: Snapshot) -> bool:
        """Whether an identified surplus can restore the town-work pack reserve.

        Only into a Home with room: the relief that carries the deposit (town_pack_headroom
        ``key``) walks no deposit to a full Home, and ``acquisition_waits`` holds every unstarted
        purchase on this answer.  n1-a life-546 2026-12-07 12:35 (Home 240/240, pack 23/23):
        the deposit read as actionable, no owner made it, every purchase was held (Word of Recall
        3 of 11 on two stocked shelves, 6.4M gold), and the recall restock wait passed time 13
        times until town:blocked:stage-deadline:buy.

        Nor into a Home this visit has settled (policy_shop ``_store_settled_for_visit``: two
        entries at one gold, pack and listing): no route walks into it again until the gold or the
        pack changes, so the deposit is made by no owner either.  n1-a life-550 2026-12-23 11:30:48
        (Lv50, 525,568 gold, food 10 of 12 Rations' worth with one trip eating 11): the Home was
        settled at decision 77181, the General Store's page held 99 Rations at 3 gold that stack
        on the carried pile, but the purchase waited on this deposit; the shelf evidence read the
        page as having no food (``_shelf_dry_run_absent``) and the town end named
        town:blocked:survival:food_ready.  While the Home's own page is open the settlement does
        not hold, so the deposit of that entry is still made.

        Nor while the player is hungry with nothing edible (town_pack_headroom
        ``food_comes_first``): the pass makes no deposit then.  n1-b life-472 2026-12-24 09:53:32
        (10,912 gold, pack 22 of 23, 73 Rations at 4 gold on the shelf): the purchase waited for
        the Home list, the list's ``~9`` for this deposit and the deposit for the food, until
        town:blocked:survival:food_ready.
        """
        return (
            snapshot.in_town
            and not snapshot.player.recalling
            and self._equipment_mutation.state.name == "IDLE"
            and not town_pack_headroom.food_comes_first(self, snapshot)
            and not (
                self._effective_town_id(snapshot) != 1
                and self._fixed_quest_prepare_return_required(snapshot)
            )
            and (self._town_pack_space_shortage(snapshot)
                 or town_pack_headroom.organizing(self, snapshot))
            and self._home_available(snapshot)
            and not self._home_is_full(snapshot)
            and not self._store_settled_for_visit(STORE_HOME, snapshot)
            and self._find_home_deposit(snapshot) is not None
        )

    @claims(ClaimOwner.STORE_ROUTER)
    def _town_space_deposit_key(self, snapshot: Snapshot) -> str | None:
        """Keep the established early rung as the town headroom owner's entry."""
        from hengbot.town_pack_headroom import early_key
        return early_key(self, snapshot)

    def _bounty_office_in_town(self, snapshot: Snapshot) -> bool:
        """This town has the Hunter's office: only the Outpost's building 13 is one
        (lib/edit/towns; Morivant's 13 is the Trump Tower, whose menu has no 'c')."""
        return self._effective_town_id(snapshot) in {OUTPOST_TOWN_ID, -1}

    def _town_order_step4_pending(self, snapshot: Snapshot) -> bool:
        """Whether recorded normal-order reward work exists here: wanted remains carried in
        a town with the Hunter's office.

        Elsewhere the remains keep for the Outpost.  n1-a life-531 (Morivant, 2026-11-19
        04:47-04:48) carried アルベリヒの死体 {賞金首}: pending read the remains alone, so
        every supplier it entered was left at once (bounty:leave-supplier) while the
        cash-out had no office to walk to, and the buy and quest stages alternated until
        town:blocked:stage-deadline:quest."""
        return bool(
            snapshot.in_town
            and any(item.is_bounty for item in snapshot.inventory)
            and self._bounty_office_in_town(snapshot)
        )

    @claims(ClaimOwner.QUEST_REQUEST)
    def _town_order_step4_key(self, snapshot: Snapshot) -> str | None:
        """Select normal-order step 4 through the permanent town owner."""
        if self._defer_town_errand("quest-request", "bounty-order-step4"):
            return None
        if not self._town_order_step4_pending(snapshot):
            if self._town_order_operation == "normal-step4-bounty":
                self._offer_execution_done(
                    producer="quest-request", work_id="normal-step4-bounty",
                    evidence=("bounty-office-not-in-town"
                              if any(item.is_bounty for item in snapshot.inventory)
                              else "bounty-removed"),
                )
                self._town_order_operation = None
                self._town_order_expected_observation = None
            return None

        self._town_order_operation = "normal-step4-bounty"
        self._town_order_expected_observation = "bounty-removed"
        if snapshot.store is None:
            arbiter = self._town_turn_arbiter
            reason = "bounty:approach"
            if not arbiter.may_select(
                reason, self._town_arbiter_progress_vector(snapshot, reason),
                retirement_key=self._town_retirement_clearance_key(
                    snapshot, "quest-request", reason),
            ):
                self._offer_execution_no_step(
                    producer="quest-request", work_id="normal-step4-bounty",
                    cause="bounty-route-nonprogress",
                )
                return None
        if snapshot.store is not None:
            # An ordinary supplier observation is not an in-flight operation:
            # no item command has been selected or posted yet.  Close that UI
            # without saving it for the step-5 one-shot continuation.
            self._shop_observation = None
            self.last_reason = "bounty:leave-supplier"
            self._offer_execution(
                LEAVE_STORE_KEY, producer="quest-request",
                work_id="normal-step4-bounty", state="releasing",
                cause=f"nothing-to-do-here:supplier:{snapshot.store.store_type}",
                expected_effect="outside-store",
            )
            return LEAVE_STORE_KEY
        return self._bounty_cashout_key(snapshot)

    def _town_order_select_required_supply(self, snapshot: Snapshot) -> int | None:
        """Record step 5 selection before its existing executor is entered."""
        if self._town_order_step4_pending(snapshot):
            return None
        supplier = self._actionable_departure_supplier(snapshot)
        if supplier is None:
            if self._town_order_operation == "normal-step5-required-supplies":
                self._town_order_operation = None
                self._town_order_expected_observation = None
            return None
        self._town_order_operation = "normal-step5-required-supplies"
        self._town_order_expected_observation = "departure-supplies-ready"
        return supplier

    def _recall_town_departure_conjuncts(
        self, snapshot: Snapshot, *, commit: bool = True,
    ) -> dict[str, bool]:
        """Return the complete leaf set consumed by a town recall decision."""
        values = (self._town_departure_conjuncts(snapshot) if commit
                  else self._town_departure_conjuncts(snapshot, commit=False))
        values.update(
            {
                # Recall lands deep even if an income-mode latch survives.
                "food_ready": self._food_ready(snapshot),
                "combat_weapon_ready": self._combat_weapon_ready(snapshot),
                "departure_home_pending_item_clear": self._home_pending_item is None,
                "departure_home_pending_batch_clear": not self._home_pending_batch,
                "departure_home_batch_review_clear": not self._home_batch_review_items,
                "departure_home_atomic_withdraw_clear": (
                    self._home_atomic_withdraw_pending is None
                ),
                "departure_identification_need_clear": (
                    self._identification_need is None
                ),
            }
        )
        return values

    def _recall_departure_board(self, snapshot: Snapshot) -> Snapshot:
        """The board this policy's armed town recall read was authorised on.

        Reading the departure recall consumes one scroll and arms the recall.
        That is the departure action's own input, not a readiness change: the
        recall supply leaf already counts the consumed scroll that way.  Every
        other leaf that reads the pack sees a different pack on the next board,
        though -- the terminal four-slot certificate signs the exact stack
        counts, so the read alone voided it and the canceller undid the read
        (live 2026-09-25 14:52, recall-read-cancel-pingpong: nine read/cancel
        pairs in two minutes).  While the read this policy issued is armed,
        undo exactly that effect, so the canceller evaluates the same conjunct
        map on the same board as the read point that authorised the recall.
        Any other board is returned unchanged.

        The countdown's game time is the read's own effect as well: the
        board is read at the read's turn.  A shop page the read point saw is
        shelf evidence only for a bounded number of turns, and its expiry
        during the countdown dropped the General Store's arrows and shots from
        the optimizer's obtainable ammunition, so the optimizer chose another
        ring for the same worn kit, equipment_departure_ready failed and the
        canceller undid the recall the read point had authorised; the read
        point then refused to read twice (n1-c life-214 2026-11-16 06:26,
        recall-readiness-contradiction).  Nothing the character holds or
        wears changed.
        """
        watch = self._town_recall_issue_watch
        if watch is None or not snapshot.in_town or not snapshot.player.recalling:
            return snapshot
        _destination, read_turn, pre_read_count = watch
        read_turn = min(read_turn, snapshot.turn)
        rod = getattr(self, "_town_recall_issue_rod", None)
        if rod is not None:
            # The zapped rod recharges; the scrolls are untouched.
            zapped = next((item for item in snapshot.inventory
                           if item.slot == rod.slot and item.is_recall_rod and item.charging), None)
            if zapped is None:
                return snapshot
            return replace(
                snapshot,
                turn=read_turn,
                player=replace(snapshot.player, recalling=False),
                inventory=[rod if item is zapped else item for item in snapshot.inventory],
            )
        stacks = [item for item in snapshot.inventory if item.is_recall_scroll]
        if len(stacks) != 1 or stacks[0].count != pre_read_count - 1:
            return snapshot
        consumed = stacks[0]
        return replace(
            snapshot,
            turn=read_turn,
            player=replace(snapshot.player, recalling=False),
            inventory=[
                replace(item, count=pre_read_count) if item is consumed else item
                for item in snapshot.inventory
            ],
        )

    @staticmethod
    def _town_pack_space_signature(
        snapshot: Snapshot,
    ) -> tuple[tuple[object, ...], ...]:
        """Return the exact inventory state certified by the terminal fallback."""
        return tuple(
            (item.slot, item.name, item.tval, item.sval, item.count)
            for item in snapshot.inventory
        )

    @claims(ClaimOwner.TOWN_PLAN)
    def _town_overflow_destroy_key(self, snapshot: Snapshot, *, try_relief: bool = False) -> str | None:
        """Keep the destroy primitive; the town dispatcher first requests relief.

        With no legal disposal left (the relief's Home deposit, sale and junk destruction gave no
        key, and ``_overflow_disposal_item`` names nothing) the pack below the
        ``MIN_TERMINAL_FREE_PACK_SLOTS`` floor gives way (MAINTAINABILITY.md rule 2, coordinator
        decision 2026-11-28): nothing is returned and the visit goes on with the pack as it is.  A
        fuller pack only picks up less; the free-slot floor is the departure's TOP_UP leaf
        ``free_pack_slots_ready`` (departure_leaf_classes), which the town end waives and records
        (``departure_block.town_end_waived``) at one free slot, or at none with no legal disposal
        left (coordinator 2026-11-28).  n1-a life-545 2026-11-28 03:01 stopped here as
        town:blocked:overflow-no-legal-disposal at 21 of 23 slots: twenty stacks were the
        retention reservations' kit and the 21st (a Mushroom of Restoring) no Home deposit, sale
        or destruction rule takes, so no disposal could reach the four-slot floor.
        """
        from hengbot.town_pack_budget import relief_key
        key = relief_key(self, snapshot) if try_relief else None
        if key is not None:
            return key
        return self._verified_destroy_key(
            snapshot, self._overflow_disposal_item, "town:destroy-overflow")

    @claims(ClaimOwner.IDENTIFICATION)
    def _town_device_processing_key(self, snapshot: Snapshot) -> str | None:
        if (snapshot.in_town and self._defer_town_errand(
                "identification", "device-processing")):
            return None
        if not snapshot.in_town:
            self._offer_execution_no_step(
                producer="identification", work_id="identify:device",
                cause="outside-town",
            )
            return None
        target = self._device_identification_target(snapshot)
        if target is None:
            self._offer_execution_no_step(
                producer="identification", work_id="identify:device",
                cause="no-device-target",
            )
            return None
        if self._unaware_consumable_awaits_identification(target):
            # Owner 2026-11-15 「鑑定の手段で調べる」: the carried means
            # (_unaware_consumable_identifiable_now) identifies it; with none
            # it is not a target (it waits on the shelf).
            key = self._carried_identify_command(snapshot, target, full=False)
            if key is None:
                self._offer_execution_no_step(
                    producer="identification", work_id="identify:device",
                    cause="unaware-consumable-source-unavailable",
                )
                return None
            self.last_reason = "identify:device"
            self._offer_execution(
                key, producer="identification",
                work_id=f"identify:device:{self._item_signature(target)}",
                next_step="identification.use-carried-source",
                arguments=(self._item_signature(target),),
                expected_effect="device-identified",
            )
            return key
        # The absorbed Identify serves what a staff would (owner 2026-10-30
        # 「以降、鑑定と財宝感知は取り込みで賄う」), first, as the carried
        # equipment flow (_carried_identify_command) casts it; a target its
        # failure watch gave up on asks a carried source instead.
        if self._item_signature(target) not in self._unidentifiable_sigs:
            absorbed = self._absorbed_identify_key(snapshot, target, full=False)
            if absorbed is not None:
                self._identification_need = None
                self._device_identification_candidate = None
                self.last_reason = "identify:device"
                self._offer_execution(
                    absorbed, producer="identification",
                    work_id=f"identify:device:{self._item_signature(target)}",
                    next_step="identification.use-absorbed-power",
                    arguments=(self._item_signature(target),),
                    expected_effect="device-identified",
                )
                return absorbed
        source = self._carried_identification_source(
            snapshot, full=False
        )
        if source is None:
            self._request_identification("normal")
            self._device_identification_candidate = self._item_signature(target)
            self._offer_execution(
                None, producer="identification", work_id="identify:device",
                next_step="identification.acquire-source",
                arguments=("normal", self._device_identification_candidate),
                expected_effect="reliable-identification-source-ready",
            )
            return None
        # Verify the identify lands: if the same device is still unknown and the
        # unknown-device count has not moved, the staff/scroll use did not take
        # (a stalled prompt) — defer it after a few tries rather than looping.
        unknown_devices = sum(
            1
            for it in snapshot.inventory
            if self._normal_identification_flow_candidate(it)
            and not it.is_equipment
        )
        watch = (self._item_signature(target), unknown_devices)
        if watch == self._device_identify_watch:
            self._device_identify_fail_streak += 1
            if self._device_identify_fail_streak >= IDENTIFY_FAIL_LIMIT:
                self._deferred_device_items.add(self._item_signature(target))
                self._device_identify_watch = None
                self._device_identify_fail_streak = 0
                self._offer_execution_no_step(
                    producer="identification", work_id="identify:device",
                    cause="device-identification-stalled",
                )
                return None
        else:
            self._device_identify_watch = watch
            self._device_identify_fail_streak = 0
        command, item = source
        self._identification_need = None
        self._device_identification_candidate = None
        self.last_reason = "identify:device"
        if command == READ_KEY:
            key = self._read_key(snapshot, item, target.slot)
        else:
            key = reserved_item_command(self, snapshot, command, item, suffix=target.slot)
        self._offer_execution(
            key, producer="identification",
            work_id=f"identify:device:{self._item_signature(target)}",
            next_step="identification.use-source",
            arguments=(self._item_signature(target), self._item_signature(item)),
            expected_effect="device-identified",
        )
        return key

    def _town_item_processing_key(self, snapshot: Snapshot) -> str | None:
        return self._town_producer_entry(
            "town-item-processing", lambda: self._town_item_processing_dispatch_key(snapshot),
            family="identification")

    def _town_item_processing_dispatch_key(self, snapshot: Snapshot) -> str | None:
        if not snapshot.in_town:
            self._offer_execution_no_step(
                producer="identification", work_id="identify:town-item",
                cause="outside-town",
            )
            return None
        self._activate_home_batch_item()
        if self._home_pending_item is None:
            target = self._first_item(
                snapshot,
                # The optimizer catalogs every carried equipment item, not only
                # jewellery. Select from that same domain dynamically: prime()'s
                # startup batch cannot see an ego weapon acquired later in the
                # run, which caused the 2026-07-20 incomplete-catalog deadlock.
                lambda item: item.is_equipment
                and self._item_signature(item) not in self._deferred_home_items
                and self._item_signature(item) not in self._unidentifiable_sigs
                and self._item_signature(item)
                not in self._town_unidentifiable_carried_sigs
                and self._identification_flow_candidate(item),
            )
            if target is None:
                self._offer_execution_no_step(
                    producer="identification", work_id="identify:town-item",
                    cause="no-carried-target",
                )
                return None
            full = target.known
            key = self._carried_identify_command(snapshot, target, full=full)
            if key is None:
                if (
                    self._item_signature(target) in self._unidentifiable_sigs
                    or self._item_signature(target)
                    in self._town_unidentifiable_carried_sigs
                ):
                    self._offer_execution_no_step(
                        producer="identification", work_id="identify:town-item",
                        cause="target-deferred",
                    )
                    return None
                signature = self._item_signature(target)
                if full and STORE_ALCHEMIST in self._town_store_attempted:
                    self._defer_full_identification(signature)
                    self._offer_execution_no_step(
                        producer="identification",
                        work_id=f"identify:town-item:{signature}",
                        cause="full-identification-deferred",
                    )
                else:
                    self._identification_candidate = signature
                    self._request_identification("full" if full else "normal")
                    self._offer_execution(
                        None, producer="identification",
                        work_id=f"identify:town-item:{signature}",
                        next_step="identification.acquire-source",
                        arguments=("full" if full else "normal", signature),
                        expected_effect="identification-source-ready",
                    )
                return None
            self._identification_need = None
            self._identification_candidate = None
            self.last_reason = "identify:full" if full else "identify:normal"
            self._offer_execution(
                key, producer="identification",
                work_id=f"identify:town-item:{self._item_signature(target)}",
                next_step="identification.use-carried-source",
                arguments=(self._item_signature(target), full),
                expected_effect="carried-item-identified",
            )
            return key
        if self._home_withdrawal_queued:
            # The in-store chooser has selected a Home identity, but the atomic
            # composer has not withdrawn it yet.  Surface item processing runs
            # before the Home approach owner, and an already-carried stack may
            # have the same name/tval/sval signature as the stored stack.  Do
            # not mistake that pre-existing stack for withdrawal success.  A
            # posted atomic command clears this queued state before the newly
            # observed inventory may be processed.
            self._offer_execution(
                None, producer="identification",
                work_id="identify:home-withdrawal-queued",
                next_step="home.withdraw-for-identification",
                expected_effect="target-withdrawn",
            )
            return None
        target = self._pending_inventory_item(snapshot)
        if target is None and self._home_full_relief_take_filed():
            # The pending Home item is the Home-full relief's filed take, not
            # an identification withdrawal: it is not carried because the
            # entrance's atomic take has not run yet.  Deferring it here as a
            # failed withdrawal also dropped this owner's own identification
            # wait (n1-a life-497 2026-11-09 08:46, the junk sweep's
            # 切れ味のダガー).
            self._offer_execution_no_step(
                producer="identification", work_id="identify:town-item",
                cause="home-full-relief-take",
            )
            return None
        if target is None:
            # The Home command can be rejected (for example by a prompt timing
            # mismatch). Do not alternate forever between leaving and re-entering
            # the store: defer this candidate for the current town visit and let
            # higher-priority resupply/fundraising continue.
            self._defer_home_item(
                self._home_pending_item, "town-item-processing-missing-pending"
            )
            self._release_identification_source_reservation(self._home_pending_item)
            self._home_pending_item = None
            self._home_pending_slot = None
            self._home_active_from_batch = False
            self._identification_need = None
            self._identification_candidate = None
            self._home_candidate_waiting = not self._home_pending_batch
            # The latch outlives an exhausted batch only with an owner of its own (a filed
            # identification take, an owed scan): left bare it read as an observed Home operation
            # that cannot be composed, and the entrance stepped off (n1-a life-508 row 54, the
            # batch's last entry an uncarried stack).
            self._release_stale_home_candidate_waiting(snapshot)
            self._town_blocked_reason = None
            self.last_reason = "home:withdraw-failed-deferred"
            if self._home_pending_batch:
                return self._town_item_processing_key(snapshot)
            self._offer_execution_no_step(
                producer="identification", work_id="identify:town-item",
                cause="home-withdrawal-failed-deferred",
            )
            return None
        if (
            self._home_atomic_withdraw_pending is not None
            and same_memory(self._home_atomic_withdraw_pending[0], self._home_pending_item)
        ):
            self._release_claim_goal(
                "target-unobserved", owners=("home-visit", "home-errand"),
                kinds=("Observe",), sources=("store-operation",),
            )
            # The errand that posted this take is settled with it: left posted, its
            # take was composed again and HomeErrandExecutor.post raised (n1-a
            # life-525 2026-11-15 13:40:36; policy._observe_home_atomic_withdrawal_outside).
            errand = self._home_errand
            if (errand.request is not None
                    and same_memory(errand.request.signature, self._home_atomic_withdraw_pending[0])):
                errand.observe_outside(self._home_atomic_withdraw_after_count(snapshot))
            self._home_atomic_withdraw_pending = None
            self._home_atomic_withdraw_move_identity = None

        if not target.known and target.pseudo_feeling != "average":
            key = self._carried_identify_command(
                snapshot,
                target,
                full=False,
                reservation_target=self._home_pending_item,
            )
            if key is None:
                self._request_identification("normal")
                self._offer_execution(
                    None, producer="identification",
                    work_id=f"identify:home-item:{self._home_pending_item}",
                    next_step="identification.acquire-source",
                    arguments=("normal", self._home_pending_item),
                    expected_effect="identification-source-ready",
                )
                return None
            self._identification_need = None
            if self._identification_source_reservation is not None:
                self._identification_source_reservation["state"] = "identifying"
            self.last_reason = "identify:normal"
            self._offer_execution(
                key, producer="identification",
                work_id=f"identify:home-item:{self._home_pending_item}",
                next_step="identification.use-carried-source",
                arguments=(self._item_signature(target), False),
                expected_effect="carried-item-identified",
            )
            return key

        if target.known and self._identification_flow_candidate(target):
            source = self._carried_identification_source(
                snapshot,
                full=True,
                reservation_target=self._home_pending_item,
            )
            if source is None:
                signature = self._item_signature(target)
                if STORE_ALCHEMIST in self._town_store_attempted:
                    self._defer_full_identification(signature)
                    self._offer_execution_no_step(
                        producer="identification",
                        work_id=f"identify:home-item:{signature}",
                        cause="full-identification-deferred",
                    )
                else:
                    self._request_identification("full")
                    self._offer_execution(
                        None, producer="identification",
                        work_id=f"identify:home-item:{signature}",
                        next_step="identification.acquire-source",
                        arguments=("full", signature),
                        expected_effect="identification-source-ready",
                    )
                return None
            command, item = source
            self._identification_need = None
            if self._identification_source_reservation is not None:
                self._identification_source_reservation["state"] = "identifying"
            self.last_reason = "identify:full"
            if command == READ_KEY:
                key = self._read_key(
                    snapshot, item, target.slot + FULL_IDENTIFY_DISMISS_SUFFIX
                )
            else:
                key = reserved_item_command(self, snapshot, command, item, suffix=target.slot + FULL_IDENTIFY_DISMISS_SUFFIX)
            self._offer_execution(
                key, producer="identification",
                work_id=f"identify:home-item:{self._item_signature(target)}",
                next_step="identification.use-carried-source",
                arguments=(self._item_signature(target), True),
                expected_effect="carried-item-fully-identified",
            )
            return key

        target_signature = self._item_signature(target)
        self._release_identification_source_reservation(self._home_pending_item)
        self._processed_home_items.add(target_signature)
        if self._home_active_from_batch:
            self._home_pending_item = None
            self._home_pending_slot = None
            self._home_active_from_batch = False
            self._identification_need = None
            self._identification_candidate = None
            self._home_candidate_waiting = False
            if self._home_pending_batch:
                return self._town_item_processing_key(snapshot)
            self.last_reason = "identify:batch-complete"
            self._offer_execution_done(
                producer="identification", work_id="identify:home-batch",
                evidence="batch-item-processed",
            )
            return None

        self._home_pending_item = None
        self._home_pending_slot = None
        self._home_active_from_batch = False
        self._identification_need = None
        self._identification_candidate = None
        self._home_candidate_waiting = not self._home_pending_batch
        if self._home_pending_batch:
            self.last_reason = "home:process-next-batch-item"
            self._offer_execution(
                WAIT_KEY, producer="home-visit", work_id="home:next-batch-item",
                next_step="home.process-next-batch-item",
                expected_effect="batch-item-selected",
            )
            return WAIT_KEY
        self.last_reason = "identify:complete"
        self._offer_execution_done(
            producer="identification", work_id="identify:home-item",
            evidence="home-item-processed",
        )
        return None

    def _town_destroy_key(self, snapshot: Snapshot) -> str | None:
        if not snapshot.in_town or not self._destroy_pending:
            self._offer_execution_no_step(
                producer="equipment-txn", work_id="equipment:destroy",
                cause="no-town-disposal-pending",
            )
            return None
        target = self._pending_disposal(snapshot)
        if target is None:
            self._clear_pending_disposal()
            self.last_reason = "equipment:destroy-complete"
            self._offer_execution_done(
                producer="equipment-txn", work_id="equipment:destroy",
                evidence="dominated-item-absent",
            )
            return None
        if self._destroy_attempts >= STORE_STUCK_LIMIT:
            self._town_blocked_reason = "dominated-item-destroy-failed"
            self.last_reason = "town:blocked:dominated-item-destroy-failed"
            return WAIT_KEY
        key = self._verified_destroy_key(
            snapshot,
            lambda current: target if self._pending_disposal(current) is not None else None,
            "equipment:destroy-unsellable-dominated",
        )
        if key is None and self.last_reason == "inventory:destroy-refused-superior-item":
            self._clear_pending_disposal()
            self.last_reason = "equipment:destroy-refused-superior-item"
            self._offer_execution_no_step(
                producer="equipment-txn", work_id="equipment:destroy",
                cause="superior-item-protected",
            )
            return None
        if key is not None:
            self._destroy_attempts += 1
            self._offer_execution(
                key, producer="equipment-txn", work_id="equipment:destroy",
                next_step="equipment.destroy-dominated-item",
                arguments=(self._item_signature(target),),
                expected_effect="dominated-item-removed",
            )
        else:
            self._offer_execution_no_step(
                producer="equipment-txn", work_id="equipment:destroy",
                cause="destroy-command-unavailable",
            )
        return key

    def _alchemist_untried(self) -> bool:
        """This visit has not tried the Alchemist yet: the ``stat-restore`` errand still goes
        there, and the Black Market's restore potion waits for it (policy_shop
        ``_restore_potion_waits_for_alchemist``)."""
        return STORE_ALCHEMIST not in self._town_store_attempted

    @reservation_query
    def _town_need_candidates(self, snapshot: Snapshot) -> list[TownNeed]:
        """Mechanically evaluate the predicates backing the town need registry."""
        needs: list[TownNeed] = []
        fundraising_active = (
            self._fundraising_mode in {"prepare", "mine", "scavenge"}
            and (
                snapshot.player.gold < FUNDRAISING_GOLD_TARGET
                # The D1 time-pass still needs its D3 kit above the target.
                or self._recall_stockout_run_outstanding(snapshot)
                # So does the Identify-staff stockout time-pass, which the
                # gold set-end keeps while the staff is short.
                or (
                    self._identify_staff_mining_plan
                    and not self._identify_staff_ready(snapshot)
                )
                or getattr(self, "_supply_stockout_gold_target", None) is not None
                # The no-safe-destination set has no gold objective.
                or getattr(self, "_no_safe_destination_set", False)
                # The town end's retry cycle needs its kit at any gold.
                or town_end_mining.outstanding(self)
            )
            and not self._opening_q34_active(snapshot)
        )
        star_reserve_surplus = (
            snapshot.player.gold >= FUNDRAISING_GOLD_TARGET
            and not self._recall_departure_shortage(snapshot)
        )

        def add_black_market() -> None:
            # The ordinary Black Market errand, once a visit (also the tour's, bm_tour).
            if STORE_BLACK not in self._town_store_attempted:
                add(STORE_BLACK, "black-market")

        home_settled = home_claim_settlement.settled(self, snapshot)

        def add(store_type: int, category: str, ordering_class: str = "normal") -> None:
            # Part B (SOL-DESIGN-store-reentry-20261003 3.3.3): an ordinary
            # shop's shelf observed while no restock can have happened proves
            # this stop fruitless (Phase 0 records the would-be skip only).
            if self._in_store_best_effort("_shelf_evidence_skips_need", snapshot, store_type, category):
                return
            if category in SALE_NEED_CATEGORIES and self.store_full(store_type):
                # A store full this visit is never a sale stop again (n1-c life-217
                # 2026-11-19 17:16: the full Magic shop was walked to again for a device).
                return
            if store_type == STORE_HOME and home_settled and category in home_claim_settlement.TAKE_CATEGORIES:
                return   # the last Home pass composed nothing on this same pack and Home
            needs.append(TownNeed(store_type, category, ordering_class))

        def add_identify_staff_suppliers() -> None:
            if self._identify_staff_ready(snapshot):
                return
            pages = {
                page.store_type: page
                for page in self._identify_staff_offer_pages(snapshot)
            }
            suppliers = (STORE_MAGIC, STORE_BLACK)
            # Keep an affordable remembered offer actionable even after its
            # store was visited; the shop selector may not have been able to
            # compose that purchase on the earlier page.
            for supplier in suppliers:
                page = pages.get(supplier)
                if page is not None and any(
                    item.tval == TVAL_STAFF
                    and item.sval == SV_STAFF_IDENTIFY
                    and item.price <= snapshot.player.gold
                    and self._identify_staff_acquisition_worthwhile(
                        snapshot, max(item.charges, item.pval)
                    )
                    for item in page.items
                ):
                    add(supplier, "identify-staff")
            # After Magic has been tried or observed, Black Market is the
            # fallback supplier. Fundraising preparation must keep this route
            # live too; otherwise its early return can turn a shop shortage
            # into an unsatisfiable departure before either shelf is checked.
            if STORE_MAGIC not in self._town_store_attempted and STORE_MAGIC not in pages:
                add(STORE_MAGIC, "identify-staff")
            elif (
                (STORE_MAGIC in self._town_store_attempted
                 or (STORE_MAGIC in pages and snapshot.store is None))
                and STORE_BLACK not in self._town_store_attempted
                and STORE_BLACK not in pages
            ):
                add(STORE_BLACK, "identify-staff")

        def add_ledger_shortages() -> None:
            """File each departure shortage of the supply ledger on the
            stores that supply it."""
            supply_categories = {
                "recall": "recall", "food": "food", "oil": "oil",
                "teleport": "teleport", "cure": "cure-critical",
                "remove-curse": "remove-curse", "star-remove-curse": "star-remove-curse",
            }
            ledger = self._supply_ledger(snapshot, self._planned_depth())
            for status in self._ledger_departure_shortages(ledger):
                if status.kind in {"remove-curse", "star-remove-curse"}:
                    continue  # Already filed before the fundraising-only return.
                for store_type in status.stores:
                    # A shelf observed in this town visit (the open page, or a
                    # remembered one younger than the restock turnover) answers
                    # whether this store supplies the shortage with the supply
                    # ledger's own predicate (``_supply_page_offers``: a matching
                    # ware -- a charged device for a MANA eater's food -- either
                    # within gold or on a store not yet attempted).  Without it
                    # the shortage stayed on a store the bot had just left with
                    # none of the ware while it was "not attempted" (it had
                    # bought something else there), so the router walked back to
                    # the empty shelf and the arbiter retired it before it
                    # reached the stocked supplier (live 2026-10-03 12:04:21:
                    # Alchemist without 致命傷の治療の薬 ahead of the Temple's 18).
                    # Without a page of this visit the earlier rule stands (the
                    # ledger itself also reads older pages, without freshness).
                    # A multi-page shelf is judged by the page that was observed.
                    observed = self._shortage_supplier_visit_page(
                        snapshot, store_type
                    )
                    if observed is not None:
                        supplies = self._supply_page_offers(
                            snapshot, status.kind, store_type, observed
                        )
                    else:
                        remembered = self._town_supplier_stock.get(store_type)
                        supplies = (
                            store_type not in self._town_store_attempted
                            or bool(
                                remembered is not None
                                and any(
                                    item.price <= snapshot.player.gold
                                    and self._store_item_is_supply(
                                        item, status.kind
                                    )
                                    for item in remembered.items
                                )
                            )
                        )
                    if store_type == STORE_HOME or supplies:
                        add(store_type, supply_categories[status.kind])

        curse_kind = self._required_remove_curse_kind(snapshot)
        if curse_kind is not None and self._usable_remove_curse_scroll(snapshot) is None:
            home_reserve = self._home_remove_curse_scroll(snapshot)
            if home_reserve is not None:
                # Owner 2026-11-03 「取り置きを使ってよい・そのために売ったり仕舞ったり
                # しない・それより詰まっていたら待つ」: Home is due only while the take
                # fits (the binder, _bind_home_star_remove_curse_withdrawal, asks the
                # same); until then the sales and deposits free the pack.  n1-a
                # life-532 2026-11-22: registered at 22 of 23 carried, Home led
                # every plan and the take never fitted.
                if home_take_fits(snapshot, home_reserve, 1, policy=self):
                    add(STORE_HOME, "home-star-remove-curse-use", "home-first")
            else:
                status = self._supply_ledger(snapshot, self._planned_depth())[curse_kind]
                for supplier in status.stores:
                    page = (snapshot.store if snapshot.store is not None
                            and snapshot.store.store_type == supplier
                            else self._town_supplier_stock.get(supplier))
                    if (self._supply_page_offers(snapshot, curse_kind, supplier, page)
                            if page is not None else supplier not in self._town_store_attempted):
                        add(supplier, "required-star-remove-curse"
                            if curse_kind == "star-remove-curse" else curse_kind)

        if (
            self._home_disposal_pass
            and snapshot.store is not None
            and snapshot.store.store_type == STORE_HOME
        ):
            # An opportunistic scan may share an already-owned Home visit, but
            # it is not executable Home work and must never create a visit by
            # itself.  With no surface need, the errand plan advances to real
            # work/departure instead of entering, scanning, and leaving.
            add(STORE_HOME, "idle-consumable-scan", "home-first")
        if self._home_disposal_pending is not None:
            signature, decision = self._home_disposal_pending
            target = self._home_disposal_inventory_item(snapshot)
            if decision == "sell" and target is not None:
                if not target.known and self._carried_identification_source(
                    snapshot, full=False
                ) is None:
                    add(STORE_ALCHEMIST, "home-disposal-identify")
                else:
                    add(self._home_disposal_store(signature), "home-disposal-sale")

        if snapshot.player.class_id < 0:
            if not self._shopping_abandoned and snapshot.player.gold >= LANTERN_MIN_GOLD:
                if not self._owns_lantern(snapshot):
                    add(STORE_GENERAL, "birth-supplies")
                if self._needs_food_restock(snapshot):
                    add(
                        STORE_MAGIC
                        if snapshot.player.food_type == FOOD_TYPE_MANA
                        else STORE_GENERAL,
                        "birth-supplies",
                    )
            return needs

        # A depositable surplus is the least destructive way to restore the
        # existing pack reserve needed by purchases, rewards, and identify
        # stack splits.  This shortage owner is intentionally independent of
        # identification, fundraising, and prior-visit store latches.  The Home
        # visit machinery still protects unknown/reserved items and bounds a
        # visit that can no longer compose a deposit.
        if self._town_space_deposit_actionable(snapshot):
            add(STORE_HOME, "space-deposit", "home-first")

        launcher = self._equipped_launcher(snapshot)
        ammo_short = (
            launcher is not None
            and self._count_matching_ammo(snapshot) < self._ammo_procurement_target(snapshot)
        )
        if ammo_short and self._home_available(snapshot):
            if (
                self._home_knowledge_current
                and self._queue_home_ammo_top_up(snapshot)
            ):
                add(STORE_HOME, "ammo-home-first", "home-first")

        # The approved fresh-character route is intentionally tiny: acquire
        # Q34's complete throwing-torch stock, then let _fixed_quest_key accept
        # it on the next decision.  In particular, do not let low-gold
        # fundraising turn its own missing digger/detection kit into an earlier
        # Home or Alchemist stop; that created a circular readiness lock where
        # Q34 waited for torches while fundraising hid their procurement need.
        if self._opening_q34_active(snapshot):
            equipped_weapon = next(
                (item for item in snapshot.equipment if item.slot == "main_hand"),
                None,
            )
            if (
                equipped_weapon is None
                and not self._pack_has_safe_melee_weapon(snapshot)
            ):
                add(STORE_HOME, "combat-weapon", "home-first")
                return needs
        if self._opening_q34_torch_shortage(snapshot) > 0:
            add(STORE_GENERAL, "quest-throwing-items", "opening-quest")
            return needs

        self._begin_pack_dominated_launcher_disposal(snapshot)
        if (
            self._pending_disposal_item is not None
            and (target := self._pending_disposal(snapshot)) is not None
        ):
            disposal_store = self._dominated_disposal_store(target)
            if disposal_store is not None and disposal_store not in self._disposal_store_attempts:
                add(disposal_store, "disposal")
        if self._pending_disposal_item is not None:
            return needs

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
        if (
            (
                self._no_teleport_rearm_pending
                or (equipped_weapon is not None and self._blocks_teleport(equipped_weapon))
                or (blocked_weapon_in_pack and not safe_weapon_equipped)
            )
            and not self._pack_has_safe_melee_weapon(snapshot)
        ):
            add(STORE_HOME, "safe-weapon", "home-first")
        if (
            self._equipped_digging_tool(snapshot) is not None
            and not self._pack_has_safe_melee_weapon(snapshot)
            and not self._combat_weapon_ready(snapshot)
        ):
            add(STORE_HOME, "combat-weapon", "home-first")
        book_sale = self._find_book_sale(snapshot)
        if book_sale is not None:
            add(self._book_sale_store_type(book_sale), "book-sale")
        weight_relief = (self._weight_relief_selection(snapshot)
                         if self._inventory_overweight(snapshot) else None)
        self._release_home_full_relief_for_weight(snapshot, weight_relief)
        if (self._overweight_surplus_disposal is None
                and relief_of(self) is None
                and weight_relief is not None
                and weight_relief.route == "sell-or-destroy"):
            self._overweight_surplus_disposal = {
                "town": self._effective_town_id(snapshot),
            }
        if self._overweight_surplus_disposal is not None and weight_relief is not None:
            candidates = weight_relief.surplus
            store = candidates[0][4][0] if candidates and candidates[0][4] else STORE_HOME
            add(store, "overweight-surplus")
        organization = self._find_town_organization_surplus(snapshot)
        organization_store = (
            self._town_organization_sale_store(snapshot, organization)
            if organization is not None
            else None
        )
        if organization_store is not None:
            add(organization_store, "organization-sale")
        elif (
            organization is not None
            and self._identification_need is None
            and self._town_organization_home_routable(snapshot, organization)
        ):
            # Required organization remains routable during fundraising; this
            # is the existing Home deposit need and deposit machinery.
            add(STORE_HOME, "deposit", "home-first")
        if (
            self._home_available(snapshot)
            and self._inventory_overweight(snapshot)
            and self._find_home_deposit(snapshot) is not None
        ):
            add(STORE_HOME, "weight-overload", "home-first")
        elif (
            self._identification_need is None
            and self._home_available(snapshot)
            and STORE_HOME not in self._town_store_attempted
            and not fundraising_active
            and self._find_home_deposit(snapshot) is not None
        ):
            add(STORE_HOME, "deposit", "home-first")
        if (STORE_HOME not in self._town_store_attempted
                and self._home_available(snapshot)
                and spare_gear.quest_digger_at_home(self, snapshot) is not None):
            add(STORE_HOME, "stored-digger", "home-first")
        procurement_probe = self._home_procurement_probe
        if procurement_probe is not None and (
            (
                procurement_probe[0] == TVAL_FOOD
                and procurement_probe[1] >= FOOD_MIN_SVAL
                and self._food_ready(snapshot)
            )
            or (
                procurement_probe[0] in {TVAL_WAND, TVAL_STAFF}
                and self._count_mana_food_devices(snapshot) > 0
            )
            or any(
                self._procurement_class_matches(item, procurement_probe)
                for item in snapshot.inventory
            )
        ):
            self._home_procurement_probe = None
            procurement_probe = None
        if (
            procurement_probe is not None
            and self._home_available(snapshot)
            and STORE_HOME not in self._town_store_attempted
        ):
            add(STORE_HOME, "procurement-home-first", "home-first")
        if self._needs_stat_restore(snapshot) and self._alchemist_untried():
            add(STORE_ALCHEMIST, "stat-restore")
        experience_supplier = self._experience_restore_supplier(snapshot)
        if experience_supplier is not None:
            add(experience_supplier, "experience-restore")
        elif self._experience_restore_check_wanted(snapshot):
            add(STORE_TEMPLE, "experience-restore-check")
        if self._queue_home_experience_potion(snapshot):
            add(STORE_HOME, "experience-potion-home", "home-first")
        # The 99F/100F preparation phase's ammunition step: every round to the Home (owner
        # 2026-11-23 「全て自宅に預ける」), through the ordinary deposit (finale_prep).
        if (finale_prep.ammo_routed(self, snapshot) and self._home_available(snapshot)
                and not any(need.store_type == STORE_HOME and need.category == "deposit"
                            for need in needs)):
            add(STORE_HOME, "deposit", "home-first")
        # The melee finale's tidy step: the stacks the descent does not carry, to the Home
        # through the ordinary deposit (finale_prep ``tidy_routed``).
        if (finale_prep.tidy_routed(self, snapshot) and self._home_available(snapshot)
                and not any(need.store_type == STORE_HOME and need.category == "deposit"
                            for need in needs)):
            add(STORE_HOME, "deposit", "home-first")
        # The 99F/100F preparation phase's supplies step: its Home withdrawal (finale_prep).
        if finale_prep.routed(self):
            add(STORE_HOME, finale_prep.CATEGORY, "home-first")
        if quest_optional_carry.routed(self):
            add(STORE_HOME, quest_optional_carry.CATEGORY, "home-first")
        low_level_sale = self._find_low_level_sale(snapshot)
        if low_level_sale is not None:
            add(STORE_ALCHEMIST, "low-level-sale")
        elif (
            snapshot.player.food_type == FOOD_TYPE_MANA
            and self._first_item(
                snapshot,
                lambda item: item.tval == TVAL_FOOD
                and self._retention_surplus(snapshot, item) > 0
                and self._item_signature(item) not in self._unsellable_items,
            )
            is not None
        ):
            add(STORE_GENERAL, "mana-food-sale")
        unknown_device = self._first_item(
            snapshot,
            lambda item: item.tval in {TVAL_WAND, TVAL_STAFF}
            and not item.known
            and self._item_signature(item) not in self._deferred_device_items,
        )
        device_processing_actionable = (
            unknown_device is not None
            and self._carried_identification_source(
                snapshot, full=False
            ) is not None
        )
        if (
            not device_processing_actionable
            and self._find_device_sale(snapshot) is not None
            and STORE_MAGIC not in self._town_store_attempted
        ):
            add(STORE_MAGIC, "device-sale")
        if self._find_weapon_sale(snapshot) is not None and STORE_WEAPON not in self._town_store_attempted:
            add(STORE_WEAPON, "weapon-sale")
        if self._find_light_sale(snapshot) is not None and STORE_GENERAL not in self._town_store_attempted:
            add(STORE_GENERAL, "light-sale")
        new_launcher_ammo = launcher_upgrade.ammo_work_tval(self, snapshot)
        if new_launcher_ammo is not None and (ammo_store := self._launcher_ammo_errand_store(
                snapshot, new_launcher_ammo)) is not None:
            add(ammo_store, launcher_upgrade.CATEGORY)

        if fundraising_active:
            if (
                self._digger_buy_fallback_available(snapshot)
                and STORE_GENERAL not in self._town_store_attempted
            ):
                add(STORE_GENERAL, "fundraising-digger")
            if not self._fundraising_kit_secured(snapshot):
                # Issue #66 (2026-10-19 00:20): once the Home kit route has
                # spent its pass budget without the withdrawal, the claim
                # ledger retires it (_town_claims_active).  The stock left at
                # Home then supplies nothing; a Home-only plan wandered.
                home_kit_route_live = all(
                    self._town_visit_ledger.need_attempts.get(spec.category, 0)
                    < spec.budget
                    for spec in self._town_need_registry()
                    if spec.category == "fundraising-kit"
                )
                if (
                    STORE_HOME not in self._town_store_attempted
                    and home_kit_route_live
                ):
                    add(STORE_HOME, "fundraising-kit", "home-first")
                if (
                    not self._has_withdrawable_digging_tool(snapshot)
                    or self._digger_buy_fallback_available(snapshot)
                ):
                    if STORE_GENERAL not in self._town_store_attempted:
                        add(STORE_GENERAL, "fundraising-digger")
                # Issue #66: Home holding some detection does not supply the
                # kit's requirement (_mining_detection_scroll_target, the
                # procurement target).  The part Home does not hold is routed
                # to its supplier instead of a Home-only plan (live 2026-10-18
                # 14:01: Home 1 of 5, Home closed, the bot wandered).
                home_detection = sum(
                    item.count
                    for item in (
                        snapshot.store.items
                        if snapshot.store is not None
                        and snapshot.store.store_type == STORE_HOME
                        else self._home_knowledge_items
                    )
                    if item.is_treasure_detection_scroll
                ) if home_kit_route_live else 0
                if (
                    not self._has_withdrawable_treasure_detection(snapshot)
                    or self._count_treasure_detection_scrolls(snapshot)
                    + home_detection
                    < self._mining_detection_scroll_target(snapshot)
                ):
                    if STORE_ALCHEMIST not in self._town_store_attempted:
                        add(STORE_ALCHEMIST, "fundraising-detection")
            if not self._fundraising_food_ready(snapshot):
                if (getattr(self, "_crossarea_fundraising_enforced", False)
                        and self._home_available_for_probe(snapshot)
                        and STORE_HOME not in self._town_store_attempted):
                    if not self._home_knowledge_current:
                        add(STORE_HOME, "fundraising-food", "home-first")
                    else:
                        # The eater's own food (rule 1), queued only when the take can happen
                        # (home_take_admission; n1-a life-545 2026-11-27 03:11).
                        home_food = self._home_food_candidate(snapshot)
                        if (home_food is not None and self._home_pending_item is None
                                and home_take_admission.admit(self, snapshot, home_food, 1)):
                            self._home_pending_item = self._item_signature(home_food)
                            self._home_pending_quantity = 1
                            add(STORE_HOME, "fundraising-food", "home-first")
                food_store = STORE_MAGIC if snapshot.player.food_type == FOOD_TYPE_MANA else STORE_GENERAL
                if food_store not in self._town_store_attempted:
                    add(food_store, "fundraising-food")
            if self._planned_mining_runs is None:
                remaining_cap = max(0, MINING_RUNS_PER_SET - self._mining_runs_completed)
                additional_runs = min(
                    remaining_cap,
                    self._count_treasure_detection_scrolls(snapshot),
                )
                planned_runs = self._mining_runs_completed + max(0, additional_runs)
            else:
                planned_runs = self._planned_mining_runs
            scrolls_needed = max(0, planned_runs - self._mining_runs_completed)
            if self._count_treasure_detection_scrolls(snapshot) < scrolls_needed:
                if STORE_HOME not in self._town_store_attempted:
                    add(STORE_HOME, "stored-detection", "home-first")
                if STORE_ALCHEMIST not in self._town_store_attempted:
                    add(STORE_ALCHEMIST, "mining-detection")
            if (
                self._fundraising_mode != "scavenge"
                and self._digging_tool_count(snapshot) < 2
                and self._count_treasure_detection_scrolls(snapshot) > 0
            ):
                if (
                    STORE_HOME not in self._town_store_attempted
                    and any(
                        owned.origin == "home" and self._home_digger_takeable(snapshot, owned.item)
                        for owned in self._equipment_catalog.items
                    )
                ):
                    add(STORE_HOME, "stored-digger", "home-first")
                if (
                    STORE_GENERAL not in self._town_store_attempted
                    and (
                        self._withdrawable_digging_tool_count(snapshot) < 2
                        or self._digger_buy_fallback_available(snapshot)
                    )
                ):
                    add(STORE_GENERAL, "mining-digger")
            if not self._fundraising_light_ready(snapshot):
                if STORE_GENERAL not in self._town_store_attempted:
                    add(STORE_GENERAL, "fundraising-light")
            if (
                self._owns_lantern(snapshot)
                and self._departure_oil_short(snapshot)
                and STORE_GENERAL not in self._town_store_attempted
            ):
                add(STORE_GENERAL, "fundraising-oil")
            if (
                mining_oil_sale.scroll_to_sell(self, snapshot) is not None
                and STORE_ALCHEMIST not in self._town_store_attempted
            ):
                add(STORE_ALCHEMIST, "mining-oil-sale")
            mandatory_supplies_ready = (
                self._fundraising_kit_secured(snapshot)
                and self._count_treasure_detection_scrolls(snapshot) >= scrolls_needed
                and self._fundraising_food_ready(snapshot)
                and self._fundraising_light_ready(snapshot)
                and not (
                    self._owns_lantern(snapshot)
                    and self._oil_below_departure_target(snapshot)
                )
            )
            if mandatory_supplies_ready:
                launcher = self._equipped_launcher(snapshot)
                if (
                    launcher is not None
                    and self._count_matching_ammo(snapshot) < self._ammo_procurement_target(snapshot)
                    and (ammo_store := self._launcher_ammo_errand_store(
                        snapshot, launcher.ammo_tval
                    )) is not None
                ):
                    add(ammo_store, "ammo")
                if (
                    self._fundraising_mode in {"prepare", "mine", "scavenge"}
                    and self._planned_depth() <= TORCH_THROW_MAX_DEPTH
                    and self._matching_ammo(snapshot) is None
                    and self._count_throwing_torches(snapshot) < torch_release.throwing_torch_target(self, snapshot, TORCH_THROW_TARGET)
                    and STORE_GENERAL not in self._town_store_attempted
                ):
                    add(STORE_GENERAL, "throwing-torches")
            if mandatory_supplies_ready:
                # Owner 2026-11-03 「道具の後に足りない分を買う」: once the kit
                # is secured, the remaining gold buys the departure-survival
                # shortfall (Cure Critical, identify-staff charges, ...).  n1-b
                # life-302 09:48 stopped on cure_critical_ready with 13,903
                # gold because the mining set filed only its kit.
                add_ledger_shortages()
                add_identify_staff_suppliers()
            elif self._fundraising_identify_staff_only_block(snapshot):
                # A deep planned departure blocked only on identify charges
                # needs its supplier route before fundraising can proceed.
                add_identify_staff_suppliers()
            if bm_tour.market_wanted(self, snapshot):
                # The Black Market tour's market (owner 2026-11-17) is no fundraising errand:
                # n1-a life-546 2026-12-10 21:56 (a stock-out time-pass at 13.9M gold) toured
                # three towns and entered none of their Black Markets.
                add_black_market()
            return needs

        bindable_home_identification = any(
            owned.origin == "home"
            and owned.identification_incomplete
            and self._item_signature(owned.item) not in self._deferred_home_items
            for owned in self._equipment_catalog.items
        )
        home_identification_unsatisfiable = (
            self._equipment_catalog.home_scan_complete
            and self._home_knowledge_current
            and self._identification_candidate is None
            and not bindable_home_identification
        )
        home_identification_claim = (
            self._home_errand.active
            or (
                self._identification_candidate is None
                and not home_identification_unsatisfiable
            )
            or any(
                owned.origin == "home"
                and same_memory(self._item_signature(owned.item),
                                self._identification_candidate)
                and self._item_signature(owned.item)
                not in self._deferred_home_items
                for owned in self._equipment_catalog.items
            )
        )
        if self._identification_need is not None:
            source = self._carried_identification_source(
                snapshot,
                full=self._identification_need == "full"
            )
            source_first = (source is None and STORE_ALCHEMIST not in self._town_store_attempted
                            and not home_identify_backlog.home_serves(self, snapshot))
            if source_first:
                add(STORE_ALCHEMIST, "identification-source", "before-withdrawal")
            if (
                (not source_first
                 # A need whose source this visit lacks does not hold the
                 # Home candidates a carried source identifies now (owner
                 # 2026-10-31 「鑑定の手段がある時に…取り出して鑑定」, 11-03
                 # 「*鑑定* 待ちは鑑定できない訪問なら今の装備で出発」).
                 # n1-a life-497 (2026-11-09 03:58): the carried 殺傷の矢
                 # waited for *Identify* with none on the shelf; two Home
                 # items an Identify staff identifies were never taken and
                 # the visit stopped under home_candidate_resolved.
                 or home_identification.candidates(self, snapshot))
                and self._home_candidate_waiting
                and home_identification_claim
                and self._home_available(snapshot)
            ):
                add(
                    STORE_HOME,
                    "identification-withdrawal",
                    "post-alchemist-home",
                )
        elif (
            self._home_candidate_waiting
            and home_identification_claim
            and self._home_available(snapshot)
        ):
            add(
                STORE_HOME,
                "identification-withdrawal",
                "post-alchemist-home",
            )

        if (
            self._identification_need is None
            and home_identify_backlog.purchase_wanted(self, snapshot)
            and STORE_ALCHEMIST not in self._town_store_attempted
            and self._identification_source_obtainability(snapshot, full=True)
            != "unavailable"
        ):
            # Retry excluded candidates on a later visit's fresh shelf. An
            # observed stockout ends this check without recreating the need or
            # the Home departure latch.
            add(STORE_ALCHEMIST, "identification-source", "before-withdrawal")

        add_ledger_shortages()
        if self._identification_need is not None:
            # Identification remains primary, while the supply ledger retains
            # its independent departure claims.  The Identify staff is one of
            # them whether or not another identification source is held (with
            # none, it is also the need's source: n1-b life-308 2026-11-04
            # 13:14).  Filed only without a source, the staff short of its
            # charges lost its supplier once *Identify* scrolls were bought:
            # n1-a life-508 2026-11-11 03:20, 19 of 20 charges,
            # town:blocked:survival:identify_staff_ready.
            add_identify_staff_suppliers()
            return needs
        quest_strategy = self._carry_procurement_strategy(snapshot)
        if quest_strategy is not None:
            force = quest_strategy.required_force
            carry_status = self._quest_carry_status(snapshot, force)
            missing_carries = {
                name for name, status in carry_status.items()
                if (
                    not bool(status["ready"])
                    and name not in self._abandoned_quest_carry_requirements
                )
            }
            if self._count_matching_ammo(snapshot) >= self._ammo_procurement_target(snapshot):
                missing_carries.discard("throwing_items.launcher_ammo")
            if "throwing_items.lit_torch" in missing_carries:
                home_torch = self._home_procurement_candidate(
                    (TVAL_LITE, SV_LITE_TORCH)
                )
                if home_torch is not None:
                    if self._home_pending_item is None:
                        self._home_pending_item = self._item_signature(home_torch)
                        torch_status = carry_status["throwing_items.lit_torch"]
                        self._home_pending_quantity = max(
                            1,
                            int(torch_status["required"]) - int(torch_status["measured"]),
                        )
                    add(STORE_HOME, "quest-throwing-items", "home-first")
                if (
                    STORE_GENERAL not in self._town_store_attempted
                    or self._quest_carry_remembered_affordable(
                        snapshot,
                        quest_strategy,
                        "throwing_items.lit_torch",
                        STORE_GENERAL,
                    )
                ):
                    add(STORE_GENERAL, "quest-throwing-items")
            self._abandon_unobtainable_quest_carries(snapshot, quest_strategy)
            home_launcher = self._preferred_home_quest_launcher(
                snapshot, quest_strategy
            )
            if "launcher" in missing_carries and home_launcher is not None:
                add(STORE_HOME, "quest-launcher", "home-first")
            if missing_carries & {
                "throwing_items.shot",
                "throwing_items.arrow",
                "throwing_items.bolt",
                "throwing_items.launcher_ammo",
            } or ("launcher" in missing_carries and home_launcher is None):
                remembered_affordable = any(
                    self._quest_carry_remembered_affordable(
                        snapshot, quest_strategy, name, STORE_WEAPON
                    )
                    for name in missing_carries
                    if STORE_WEAPON in self._quest_carry_supplier_stores(snapshot, name)
                )
                if (
                    STORE_WEAPON not in self._town_store_attempted
                    or remembered_affordable
                ):
                    add(STORE_WEAPON, "quest-ranged-kit")
            if any(name.startswith("required_scrolls.") for name in missing_carries):
                if (
                    STORE_ALCHEMIST not in self._town_store_attempted
                    or any(
                        self._quest_carry_remembered_affordable(
                            snapshot, quest_strategy, name, STORE_ALCHEMIST
                        )
                        for name in missing_carries
                        if name.startswith("required_scrolls.")
                    )
                ):
                    add(STORE_ALCHEMIST, "quest-scrolls")
            # Give every otherwise-unrepresented declared quest-carry supplier
            # a real town errand.  After a supplier is exhausted, evaluation
            # advances to the next untried supplier (or abandons the carry once
            # all of its suppliers have been tried).
            quest_carry_need_added = False
            for name in sorted(missing_carries):
                for supplier in self._quest_carry_supplier_stores(snapshot, name):
                    if any(
                        need.store_type == supplier
                        and need.category in {
                            "quest-carry",
                            "quest-ranged-kit",
                            "quest-scrolls",
                            "quest-throwing-items",
                        }
                        for need in needs
                    ):
                        continue
                    if (
                        supplier not in self._town_store_attempted
                        or self._quest_carry_remembered_affordable(
                            snapshot, quest_strategy, name, supplier
                        )
                    ):
                        add(supplier, "quest-carry")
                        quest_carry_need_added = True
                        break
                if quest_carry_need_added:
                    break
            if (
                self._exact_potion_count(snapshot, SV_POTION_SPEED)
                < me_capability.force_count(self, snapshot, force, "speed_potions")
                and STORE_BLACK not in self._town_store_attempted
            ):
                add(STORE_BLACK, "quest-speed")
            healing = self._strategy_heal_potion_count(snapshot, force)
            if healing < int(force.get("heal_potions", 0)):
                # Only a shop whose shelf tables can hold the force's kinds (store_potion_stock:
                # no Temple table holds a Potion of Healing).
                kinds = heal_potion_svals(force)
                for supplier in (STORE_TEMPLE, STORE_BLACK):
                    if (supplier not in self._town_store_attempted
                            and store_potion_stock.can_stock_potion(supplier, kinds)):
                        add(supplier, "quest-healing")
        if not self._light_ready(snapshot):
            if STORE_GENERAL in self._town_store_attempted:
                return needs
            add(STORE_GENERAL, "light")
        add_identify_staff_suppliers()
        # Ammo is an optional supply: restock when low, but never block the
        # visit on it. The Weapon Smith is tried first; the General Store when
        # the Weapon Smith was attempted or shows no affordable plain ammo.
        launcher = self._equipped_launcher(snapshot)
        if (
            launcher is not None
            and self._count_matching_ammo(snapshot) < self._ammo_procurement_target(snapshot)
            and (ammo_store := self._launcher_ammo_errand_store(
                snapshot, launcher.ammo_tval
            )) is not None
        ):
            add(ammo_store, "ammo")
        # Owner 2026-11-11 「恐怖耐性がないとき…持ち歩く数は仮に15服」: the Potion of Heroism
        # stock, an optional supply like the ammo (never blocks departure), at the Temple once
        # per visit while the gold above the full departure resupply buys one.
        if (
            STORE_TEMPLE not in self._town_store_attempted
            and self._heroism_errand_wanted(snapshot)
        ):
            add(STORE_TEMPLE, heroism_potion.CATEGORY)
        # Owner 2026-11-26 「盗賊は魔法を使える」: a caster's missing cast book at the Magic shop
        # (store/articles-on-sale.cpp), tried once a visit; never blocks the departure.
        # The Chaos realm's books are the Bookstore's (realm_spell_book.errand_store, 2026-12-14).
        book_store = realm_spell_book.errand_store(self, snapshot)
        if (not self._shelf_stop_tried(snapshot, book_store, realm_spell_book.CATEGORY)
                and realm_spell_book.errand_wanted(self, snapshot)):
            add(book_store, realm_spell_book.CATEGORY)
        # Supervisor 2026-12-14: the Scrolls of Detect Traps the destination's 48F/49F landing
        # lacks (trap_detection_scrolls), at the Alchemist once a visit; never blocks the
        # departure (without them the landing stays refused and the fallback applies).
        detect_traps_store = trap_detection_scrolls.scroll_errand_store(self, snapshot)
        if detect_traps_store is not None:
            add(detect_traps_store, trap_detection_scrolls.CATEGORY)
        # Owner 2026-11-20 「テレポートの巻物を大量に持つ」: the finale's 40, optional like the
        # Heroism stock (never blocks the departure).
        finale_store = self._angband_finale_errand_store(snapshot)
        if finale_store is not None:
            add(finale_store, angband_finale.CATEGORY)
        # Throwing torches for the early floors (user directive). Routed only
        # for fundraising trips (the shallow 1-10F fighting happens there);
        # ordinary visits still buy torches opportunistically when the General
        # Store is entered for another errand. Never blocks the visit.
        if (
            self._fundraising_mode in {"prepare", "mine", "scavenge"}
            and self._planned_depth() <= TORCH_THROW_MAX_DEPTH
            and self._matching_ammo(snapshot) is None
            and self._count_throwing_torches(snapshot) < torch_release.throwing_torch_target(self, snapshot, TORCH_THROW_TARGET)
            and STORE_GENERAL not in self._town_store_attempted
        ):
            add(STORE_GENERAL, "throwing-torches")
        carried_star_reserve = self._carried_star_remove_curse_count(snapshot) > 0
        if (
            self._required_remove_curse_kind(snapshot) is not None
            and self._home_remove_curse_scroll(snapshot) is None
            # A fresh policy must inspect Home before considering a new shop
            # purchase; otherwise it can buy while the reserve already sits on
            # an unobserved Home page.
            and self._home_star_remove_curse_count != 0
            and self._usable_remove_curse_scroll(snapshot) is None
            and not self._recall_departure_shortage(snapshot)
        ):
            add(STORE_HOME, "home-star-remove-curse-use", "home-first")
        if (
            star_reserve_surplus
            and self._star_remove_curse_shelf_seen
            and self._home_star_remove_curse_count is None
            and not carried_star_reserve
        ):
            add(STORE_HOME, "home-star-remove-curse-check", "home-first")
        if (
            star_reserve_surplus
            and self._star_remove_curse_shelf_seen
            and self._home_star_remove_curse_count == 0
            and not carried_star_reserve
            and not self._star_remove_curse_reserve_deposit_pending
        ):
            add(STORE_TEMPLE, "home-star-remove-curse-stock")
        # Reserve replenishment keeps its existing live-shelf rule. Required
        # worn-curse procurement was filed before the fundraising-only return.
        if self._affordable_star_remove_curse(snapshot) is not None:
            add(STORE_TEMPLE, "star-remove-curse")
        if (
            getattr(
                self, "_town_need_evaluation_include_launcher_enchant", True
            )
            and self._launcher_enchant_needed_svals(snapshot)
            and snapshot.player.gold > FUNDRAISING_START_GOLD
            and self._launcher_enchant_registration_actionable(snapshot)
        ):
            add(STORE_ALCHEMIST, "launcher-enchant")
        if (
            plays_as_warrior(snapshot.player.class_id)
            and not (
                self._home_knowledge_current
                and self._home_scan_item_count == 0
            )
            and (
                (
                    not self._equipment_catalog.home_scan_complete
                    and self._home_catalog_routable(snapshot)
                )
                or self._has_actionable_incomplete_home_item(snapshot)
                or self._has_selected_home_random_teleport_suppression(snapshot)
            )
        ):
            add(STORE_HOME, "equipment-catalog", "home-first")
        ability_store = ability_gear.supplier_store(self, snapshot)
        if ability_store is not None:
            add(ability_store, "ability-gear")
        add_black_market()
        return needs

    def _town_need_registry(self) -> tuple[NeedSpec, ...]:
        """Build the single ordered producer/satisfaction registry once."""
        cached = getattr(self, "_town_need_specs", None)
        cached_identify_occurrences = [
            getattr(getattr(spec.produces, "__self__", None), "occurrence", None)
            for spec in cached or ()
            if spec.category == "identify-staff"
        ]
        if cached is not None and cached_identify_occurrences == [0, 1] and any(spec.category == "overweight-surplus" for spec in cached):
            return cached
        entries = (
            ("idle-consumable-scan", "home-first", 1, False),  # Idle Home scans are opportunistic.
            ("home-disposal-identify", "normal", 1, False),  # Disposal identification is opportunistic.
            ("home-disposal-sale", "normal", 1, False),  # Disposal sales are opportunistic.
            ("birth-supplies", "normal", 2, True),  # Birth supplies are required before the opening departure.
            ("quest-throwing-items", "opening-quest", 1, True),  # Opening Q34 stock gates quest acceptance.
            ("quest-throwing-items", "home-first", 1, True),  # Stored required throwing stock gates departure.
            ("disposal", "normal", 1, False),  # Dominated-item disposal is opportunistic.
            ("safe-weapon", "home-first", 1, True),  # A teleport-safe weapon is a departure safety gate.
            ("combat-weapon", "home-first", 1, True),  # Combat weapon readiness gates departure.
            ("book-sale", "normal", 1, False),  # Book sales are opportunistic.
            ("organization-sale", "normal", 1, True),  # Recognized surplus gates departure.
            ("overweight-surplus", "normal", 1, True),
            ("weight-overload", "home-first", 1, True),  # Overweight inventory blocks departure.
            ("space-deposit", "home-first", 1, True),  # Pack reserve gates all later town transactions.
            ("deposit", "home-first", 1, False),  # Non-mandatory Home deposits are convenience work.
            ("stat-restore", "normal", 1, True),  # Drained stats make departure unsafe.
            ("experience-restore", "normal", 1, False),  # Restore before the Experience potion; never blocks departure.
            ("experience-restore-check", "normal", 1, False),  # One look at the Temple shelf per visit; never blocks departure.
            ("experience-potion-home", "home-first", 1, False),  # A stored Experience potion is withdrawn to drink.
            ("quest-optional-carry-home", "home-first", 1, False),  # Withdrawn before the quest; never a condition.
            ("finale-prep-home", "home-first", 1, False),  # The 99F/100F phase's supplies (finale_prep).
            ("low-level-sale", "normal", 1, False),  # Low-level sales are opportunistic.
            ("mana-food-sale", "normal", 1, False),  # Surplus food sales are opportunistic.
            ("device-sale", "normal", 1, False),  # Device sales are opportunistic.
            ("weapon-sale", "normal", 1, False),  # Inferior weapon sales are opportunistic.
            ("light-sale", "normal", 1, False),  # Surplus light sales are opportunistic.
            ("fundraising-kit", "home-first", 1, True),  # The mining kit gates a fundraising run.
            ("fundraising-digger", "normal", 1, True),  # A digger gates a fundraising run.
            ("fundraising-detection", "normal", 1, True),  # Detection gates a fundraising run.
            ("fundraising-food", "normal", 1, True),  # Food gates a fundraising run.
            ("stored-detection", "home-first", 1, True),  # Stored detection gates a fundraising run.
            ("mining-detection", "normal", 1, True),  # Purchased detection gates a fundraising run.
            ("stored-digger", "home-first", 1, True),  # A stored digger gates a fundraising run.
            ("mining-digger", "normal", 1, True),  # A purchased digger gates a fundraising run.
            ("fundraising-light", "normal", 1, True),  # Light gates a fundraising run.
            ("fundraising-oil", "normal", 1, True),  # Oil gates a fundraising run.
            ("mining-oil-sale", "normal", 1, True),  # Its proceeds buy that oil.
            ("identification-source", "before-withdrawal", 1, True),  # Identification is consumed by departure readiness.
            ("identification-withdrawal", "post-alchemist-home", 1, True),  # The identification handoff gates departure.
            # The ledger prepends Home when it holds supplies. Reserve a lookup
            # for it as well as every ordinary supplier; otherwise Home hides
            # the last shop and its purchase owner after a restart.
            ("recall", "normal", 3, True),  # Home, Temple, Alchemist.
            ("teleport", "normal", 2, True),  # Home, Alchemist.
            ("cure-critical", "normal", 3, True),  # Home, Temple, Alchemist.
            ("oil", "normal", 2, True),  # Home, General.
            ("food", "normal", 2, True),  # Food supply feeds the departure ledger.
            ("quest-throwing-items", "normal", 1, True),  # Required throwing stock gates the quest departure.
            ("quest-launcher", "home-first", 1, True),  # A required launcher gates the quest departure.
            ("quest-ranged-kit", "normal", 1, True),  # Required ranged gear gates the quest departure.
            ("quest-scrolls", "normal", 1, True),  # Required scrolls gate the quest departure.
            ("quest-carry", "normal", 1, True),  # Declared quest-carry suppliers gate departure.
            ("quest-speed", "normal", 1, True),  # Required speed potions gate the quest departure.
            ("quest-healing", "normal", 2, True),  # Required healing potions gate the quest departure.
            ("light", "normal", 1, True),  # Expedition light gates departure.
            ("identify-staff", "normal", 2, True),  # Primary and fallback suppliers each own a live route.
            ("ammo-home-first", "home-first", 1, False),  # Merge-safe Home ammo precedes optional buying.
            ("ammo", "normal", 1, False),  # Ordinary ammo restocking is optional.
            ("heroism", "normal", 1, False),  # The Heroism stock (owner 2026-11-11) is optional.
            ("realm-book", "normal", 1, False),  # A caster's cast books (realm_spell_book); optional.
            # The landing's Scrolls of Detect Traps (trap_detection_scrolls): the landing gate
            # itself refuses without them, the departure is not blocked.
            ("detect-traps", "normal", 1, False),
            # The 99F/100F Teleportation (owner 2026-11-20), optional like the Heroism: without
            # this entry the Alchemist/General errand was never a live claim (n1-c life-217
            # 2026-11-21 02:59: four towns walked, 26 of 40 carried, the circuit never due).
            ("angband-finale", "normal", 1, False),
            ("launcher-ammo", "normal", 1, False),  # launcher_upgrade.CATEGORY: seen through when ready to leave; never blocks.
            ("throwing-torches", "normal", 1, False),  # Non-quest throwing torches are optional.
            ("remove-curse", "normal", 4, True),  # Required worn-curse suppliers.
            ("home-star-remove-curse-use", "home-first", 1, True),
            ("home-star-remove-curse-check", "home-first", 1, False),
            ("home-star-remove-curse-stock", "normal", 1, False),
            ("required-star-remove-curse", "normal", 4, True),
            ("star-remove-curse", "normal", 1, False),  # Reserve replenishment stays optional.
            ("launcher-enchant", "normal", 1, False),  # Launcher enchanting is an optimization.
            ("equipment-catalog", "home-first", 1, False),  # Catalog completion yields to a ready departure.
            ("equipment-work", "home-first", 1, True),
            ("equipment-transaction", "home-first", 1, True),
            ("ability-gear", "normal", 1, False),  # The landing's own gate stops a departure without it.
            ("black-market", "normal", 1, False),  # Black Market browsing is opportunistic.
        )
        specs: list[NeedSpec] = []
        for category, ordering_class, count, departure_blocking in entries:
            for occurrence in range(count):
                lookup = _TownNeedLookup(
                    self, category, ordering_class, occurrence,
                )
                specs.append(
                    NeedSpec(
                        category=category,
                        store_type=lookup.store_type,
                        ordering_class=ordering_class,
                        produces=lookup.produces,
                        satisfied=lookup.satisfied,
                        departure_blocking=departure_blocking,
                    )
                )
        self._town_need_specs = tuple(specs)
        return self._town_need_specs

    @_cache_claim_need_candidates
    def _town_claims_active(self, snapshot: Snapshot) -> bool:
        """Record live route owners from the same registry used by projection."""
        self._retire_actionless_equipment_failure(snapshot)
        self._refresh_nonhome_effect_refusals(snapshot)
        claims: list[str] = []
        claimed_needs: list[TownNeed] = []
        departure_ready: bool | None = None
        terminal_optional_categories = {
            "ammo-home-first",
            "ammo",
            heroism_potion.CATEGORY,
            realm_spell_book.CATEGORY,
            trap_detection_scrolls.CATEGORY,
            angband_finale.CATEGORY,
            "throwing-torches",
            "launcher-enchant",
            "black-market",
            "deposit",
            "experience-restore",
            "experience-restore-check",
            "experience-potion-home",
            quest_optional_carry.CATEGORY,
            finale_prep.CATEGORY,
        }
        specs: dict[str, list[NeedSpec]] = {}
        for spec in self._town_need_registry():
            specs.setdefault(spec.category, []).append(spec)
        for need in self._enumerate_live_store_claims(snapshot):
            matching_specs = specs.get(need.category, ())
            spec = next(
                (
                    candidate for candidate in matching_specs
                    if candidate.produces(snapshot)
                    if candidate.resolve_store_type(snapshot) == need.store_type
                ),
                matching_specs[0] if matching_specs else None,
            )
            if (
                need.store_type == STORE_HOME
                and spec is not None
                and spec.departure_blocking
                and need.category == "weight-overload"
                and self._town_store_blocked_under_applicable_bound(STORE_HOME, need=need.category)
            ):
                deposit = self._overweight_home_deposit(snapshot)
                signature = (
                    (need.category, *self._item_signature(deposit))
                    if deposit is not None
                    else (need.category, "no-actionable-deposit")
                )
                installed = self._town_visit_ledger.blocked_store_work_signatures.get(
                    STORE_HOME
                )
                if (
                    deposit is not None
                    and signature != installed
                    and signature
                    not in self._town_visit_ledger.rearmed_work_signatures
                ):
                    self._town_visit_ledger.rearmed_work_signatures.add(signature)
                    self._rearm_town_store_for_new_work(
                        STORE_HOME, release_visit_bound=True
                    )
            equipment_owner = need.category in {
                "equipment-work", "equipment-transaction"
            }
            home_visit_budget_exhausted = (
                need.store_type == STORE_HOME
                and getattr(self, "_home_visit", None) is not None
                and self._home_visit.attempts_used
                >= self._home_visit.attempt_limit
            )
            if (
                need.store_type
                in self._town_visit_ledger.nonhome_attempted_without_effect
                or (
                    need.store_type == STORE_HOME
                    and (
                        home_visit_budget_exhausted
                        or self._town_store_blocked_under_applicable_bound(
                            need.store_type, need=need.category
                        )
                        or self._town_visit_ledger.approach_fails[need.store_type]
                        >= self._town_store_visit_limit(need.store_type)
                        or (
                            spec is not None
                            and self._town_visit_ledger.need_attempts.get(
                                need.category, 0
                            ) >= spec.budget
                            # Successful earlier shedding is not a failure of
                            # a later overload after required purchases. Home's
                            # real approach/pass/operation bounds still apply.
                            and need.category not in {"weight-overload", "overweight-surplus"}
                            and not equipment_owner
                            and not self._outstanding_equipment_work()
                        )
                    )
                )
            ):
                if (
                    need.store_type == STORE_HOME
                    and need.category == "weight-overload"
                    and self._inventory_overweight(snapshot)
                    and (
                        self._town_visit_ledger.approach_fails[STORE_HOME]
                        >= self._town_store_visit_limit(STORE_HOME)
                        or self._town_store_blocked_under_applicable_bound(
                            STORE_HOME
                        )
                    )
                ):
                    # Claim retirement is still the town-liveness outcome, but
                    # an overweight character has no alternate supplier.  Hand
                    # the exhausted route to Home's terminal, which _town_blocked_key raises
                    # only after the weight's relief (overweight_departure.blocked_relief).
                    overweight_departure.name_halt(self, overweight_departure.HOME_ROUTE_TERMINAL)
                continue
            if spec is not None and not spec.departure_blocking:
                if departure_ready is None:
                    departure_ready = self._town_departure_ready(snapshot)
                if departure_ready and (
                    need.category not in terminal_optional_categories
                    or not self._town_need_supplier_reachable(snapshot, need)
                    or (
                        snapshot.store is not None
                        and snapshot.store.store_type == need.store_type
                        and self._next_purchase(snapshot) is None
                    )
                    or self._observed_supplier_page_wants_nothing(snapshot, need)
                ):
                    continue
            if need.category not in claims:
                claims.append(need.category)
            claimed_needs.append(need)
        self._town_claim_categories = claims
        # The decision's need list: the terminal admission reads it as the
        # evidence that a server's need is live (town_terminal, design 3.5 (ii)).
        self._decision_claim_needs = (
            self._decision_sequence, snapshot, tuple(claimed_needs))
        return bool(claims)

    def _shortage_supplier_visit_page(
        self, snapshot: Snapshot, store_type: int
    ):
        """This town visit's shelf of a departure-supply store, or None.

        Home is never answered by a shop page.  For a shop it is the open
        page or the remembered one observed in this town before the restock
        turnover (``_current_town_supplier_page``); an older or other-town
        page is unknown stock, so the store stays a candidate supplier.
        """
        if store_type == STORE_HOME:
            return None
        return self._current_town_supplier_page(snapshot, store_type)

    def _observed_supplier_page_wants_nothing(
        self, snapshot: Snapshot, need: TownNeed
    ) -> bool:
        """Whether this visit's page of an optional supplier offers nothing.

        The in-store release above answers only while standing on the page.
        Once outside, the same page observed earlier this visit (same town,
        before any restock turnover) is the answer: nothing on it is wanted
        or affordable now, so walking back would observe the same refusal.
        """
        if need.store_type == STORE_HOME or (
            snapshot.store is not None
            and snapshot.store.store_type == need.store_type
        ):
            return False
        observation = self._town_supplier_stock_observations.get(need.store_type)
        page = self._town_supplier_stock.get(need.store_type)
        if (
            observation is None
            or page is None
            or observation[0] != self._effective_town_id(snapshot)
            or observation[1] > snapshot.turn
            or snapshot.turn - observation[1] >= STORE_RESTOCK_WAIT_TURNS
        ):
            return False
        # A counterfactual page must not rewrite this decision's shop telemetry.
        diagnostics = self._shop_selector_diagnostics
        saved = dict(diagnostics)
        try:
            return self._next_purchase(replace(snapshot, store=page)) is None
        finally:
            diagnostics.clear()
            diagnostics.update(saved)
            self._shop_selector_diagnostics = diagnostics

    def _enumerate_town_needs(self, snapshot: Snapshot) -> list[TownNeed]:
        """Return every currently true town errand from the shared registry."""
        needs: list[TownNeed] = []
        previous_snapshot = getattr(self, "_town_need_evaluation_snapshot", None)
        previous_candidates = getattr(
            self, "_town_need_evaluation_candidates", None
        )
        self._town_need_evaluation_snapshot = snapshot
        self._town_need_evaluation_candidates = self._town_need_candidates(snapshot)
        try:
            for spec in self._town_need_registry():
                if spec.produces(snapshot):
                    needs.append(
                        TownNeed(
                            spec.resolve_store_type(snapshot),
                            spec.category,
                            spec.ordering_class,
                        )
                    )
        finally:
            self._town_need_evaluation_snapshot = previous_snapshot
            self._town_need_evaluation_candidates = previous_candidates
        if (
            self._home_knowledge_current and self._home_scan_item_count == 0 and (self._equipment_transaction_session is None)
        ):
            needs = [
                need
                for need in needs
                if need.store_type != STORE_HOME
                or need.category in {"deposit", "weight-overload"}
            ]
        return needs

    def _departure_blocking_town_needs(self, snapshot: Snapshot) -> list[TownNeed]:
        """Return live errands whose NeedSpec says they gate departure."""
        needs: list[TownNeed] = []
        previous_snapshot = getattr(self, "_town_need_evaluation_snapshot", None)
        previous_candidates = getattr(
            self, "_town_need_evaluation_candidates", None
        )
        self._town_need_evaluation_snapshot = snapshot
        self._town_need_evaluation_candidates = self._town_need_candidates(snapshot)
        try:
            for spec in self._town_need_registry():
                if spec.departure_blocking and spec.produces(snapshot):
                    needs.append(
                        TownNeed(
                            spec.resolve_store_type(snapshot),
                            spec.category,
                            spec.ordering_class,
                        )
                    )
        finally:
            self._town_need_evaluation_snapshot = previous_snapshot
            self._town_need_evaluation_candidates = previous_candidates
        return needs

    def _town_need_supplier_reachable(
        self, snapshot: Snapshot, need: TownNeed
    ) -> bool:
        """Whether a need's supplier has a live or remembered town route."""
        # Routes depend on the store, not on the need's category or priority.
        # Town layouts are immutable; a newly selected map invalidates the key.
        key = (self._decision_sequence, need.store_type, id(self._town_map), self._town_map_active,
               tuple((town, id(layout)) for town, layout in self._town_maps.items()))
        return decision_memo(
            self, "_town_need_supplier_reachable", snapshot, key,
            lambda: self._compute_town_need_supplier_reachable(snapshot, need))

    def _compute_town_need_supplier_reachable(
        self, snapshot: Snapshot, need: TownNeed
    ) -> bool:
        """Read the observed or remembered route on a decision-memo miss."""
        store = getattr(snapshot, "store", None)
        if store is not None and store.store_type == need.store_type:
            return True
        if any(
            grid.store_number == need.store_type
            for grid in getattr(snapshot, "grids", {}).values()
        ):
            return True
        if not hasattr(snapshot, "town_id"):
            return False
        store_position = getattr(self._town_map, "store_position", None)
        return bool(
            self._town_map_active(snapshot)
            and callable(store_position)
            and store_position(need.store_type) is not None
        )

    def _departure_supplier_counterfactual(
        self, snapshot: Snapshot
    ) -> int | None:
        """Return a reachable, obtainable supplier for a failing town gate."""
        supplier, _ = self._departure_supplier_core(snapshot)
        if supplier is not None:
            self._rearm_town_store_for_new_work(
                supplier, release_visit_bound=True
            )
        return supplier

    def _actionable_departure_supplier(self, snapshot: Snapshot) -> int | None:
        """Purely find a reachable supplier that owns a failing departure gate."""
        supplier, _ = self._departure_supplier_core(snapshot)
        return supplier

    def _launcher_enchant_registration_actionable(self, snapshot: Snapshot) -> bool:
        """Allow optional work only while the durable town plan is still live."""
        supplier, exhausted = self._departure_supplier_core(snapshot)
        return not exhausted and (
            self._town_departure_ready(snapshot) or supplier is not None
        )

    def _departure_supplier_core(
        self, snapshot: Snapshot
    ) -> tuple[int | None, bool]:
        """Purely find a supplier and report durable owner exhaustion."""
        previous_include_launcher_enchant = getattr(
            self, "_town_need_evaluation_include_launcher_enchant", True
        )
        self._town_need_evaluation_include_launcher_enchant = False
        try:
            candidates = self._departure_blocking_town_needs(snapshot)
        finally:
            self._town_need_evaluation_include_launcher_enchant = (
                previous_include_launcher_enchant
            )
        ledger = self._supply_ledger(snapshot, self._planned_depth())
        supply_categories = {
            "recall": "recall", "food": "food", "oil": "oil",
            "teleport": "teleport", "cure": "cure-critical",
            "remove-curse": "remove-curse",
            "star-remove-curse": "required-star-remove-curse",
        }
        for status in self._ledger_departure_shortages(ledger):
            if status.obtainable:
                candidates.extend(
                    TownNeed(store, supply_categories[status.kind], "normal")
                    for store in status.stores
                )
        if (
            self._home_candidate_waiting
            and self._identification_need is not None
            and self._identification_need_unsatisfiable(snapshot)
            and self._identification_source_obtainability(
                snapshot, full=self._identification_need == "full"
            ) != "available"
            and snapshot.player.gold < FUNDRAISING_START_GOLD
        ):
            wanted_identification_sval = (
                SV_SCROLL_STAR_IDENTIFY
                if self._identification_need == "full"
                else SV_SCROLL_IDENTIFY
            )
            home_holds_source_or_kit = (
                self._home_knowledge_current
                and any(
                    item.count > 0
                    and self._item_signature(item) not in self._deferred_home_items
                    and (
                        (
                            item.tval == TVAL_SCROLL
                            and item.sval == wanted_identification_sval
                        )
                        or item.is_digging_tool
                    )
                    for item in self._home_knowledge_items[
                        : self._home_knowledge_valid_before
                    ]
                )
            )
            if home_holds_source_or_kit:
                return STORE_HOME, False
            # Home cannot own an identification target until a
            # usable source exists.  At poverty gold, an absent or remembered-
            # unaffordable source makes every dependent Home/store need inert
            # for this visit; exposing one as a supplier masks the established
            # fundraising settlement path.
            return None, False
        retired_worn_item_ids = getattr(
            self, "_equipment_retired_worn_item_ids", frozenset()
        )
        # Exhaustion belongs to the equipment owner. Independent supplies and
        # safe deposits still get their remedy before a departure verdict.
        equipment_exhausted = bool(retired_worn_item_ids) or (
            self._equipment_failure_unexecutable_this_visit(
                snapshot,
                equipment_target.loadout_target(self),
                require_confirmed=False,
                include_launcher_enchant=False,
            )
        )
        retired = set(getattr(self._town_turn_arbiter, "_retired", ()))
        for need in candidates:
            # A Home identification handoff for an equipment candidate belongs
            # to the exhausted equipment owner too. Independent supplies and
            # safe deposits remain eligible for their own departure remedies.
            if equipment_exhausted and need.category == "identification-withdrawal":
                continue
            if need.category in {"equipment-work", "equipment-transaction"} and (
                equipment_exhausted
                or self._equipment_home_full_refused_this_visit()
                or "equipment-opt" in retired
                or "equipment-txn" in retired
            ):
                continue
            # The supplier's store-buy verdict (town_terminal, S2): reachable,
            # and Home, unattempted, or a remembered ware that serves the need
            # (not merely any ware within gold, #66 #68 #94).
            if verdict_store_buy(gather_store_buy(self, snapshot, need)).admitted:
                return need.store_type, equipment_exhausted
        return None, equipment_exhausted

    def _order_town_stops(
        self, snapshot: Snapshot, stores: list[int], start: Position | None = None
    ) -> list[int]:
        """Nearest-neighbour order; numeric store order is the mapless fallback."""
        remaining = list(dict.fromkeys(stores))
        ordered: list[int] = []
        position = start or snapshot.player.position
        while remaining:
            if self._town_map_active(snapshot):
                store_type = min(
                    remaining,
                    key=lambda value: (
                        position.distance_to(self._town_map.store_position(value))
                        if self._town_map.store_position(value) is not None
                        else 10**9,
                        value,
                    ),
                )
                target = self._town_map.store_position(store_type)
                if target is not None:
                    position = target
            else:
                # Stable mapless circuit, chosen to retain the historical
                # high-value/service ordering while still batching by building.
                canonical = (
                    STORE_ARMOURY,
                    STORE_MAGIC,
                    STORE_WEAPON,
                    STORE_TEMPLE,
                    STORE_GENERAL,
                    STORE_ALCHEMIST,
                    STORE_BLACK,
                    STORE_HOME,
                )
                rank = {value: index for index, value in enumerate(canonical)}
                store_type = min(remaining, key=lambda value: (rank.get(value, 99), value))
            remaining.remove(store_type)
            ordered.append(store_type)
        return ordered

    @staticmethod
    def _town_need_phase(need: TownNeed) -> int:
        """Order mandatory town work before convenience and speculative buys."""
        if need.category in {
            "black-market",
            "ammo-home-first",
            "ammo",
            heroism_potion.CATEGORY,
            angband_finale.CATEGORY,
            "throwing-torches",
            "launcher-enchant",
        }:
            return 2
        return 0

    def _town_need_effective_phase(
        self, snapshot: Snapshot, need: TownNeed
    ) -> int:
        """Put concretely affordable curse service ahead of ordinary errands."""
        if need.category == "space-deposit":
            return -3
        if (
            need.category == "remove-curse"
            and self._normal_remove_curse_actionable_this_visit(snapshot)
        ):
            return -1
        if need.category == "identification-source":
            return -1
        if (
            need.category == "oil"
            and self._identification_need is not None
            and self._owns_lantern(snapshot)
        ):
            return -2
        return self._town_need_phase(need)

    def _order_town_needs(
        self,
        snapshot: Snapshot,
        needs: list[TownNeed],
        stores: list[int],
        start: Position,
    ) -> list[int]:
        """Order stores by need phase, then minimize travel inside each phase."""
        needed_store_types = {need.store_type for need in needs}
        unique_stores = [
            store_type
            for store_type in dict.fromkeys(stores)
            if store_type in needed_store_types
        ]
        phase_by_store = {
            store_type: min(
                self._town_need_effective_phase(snapshot, need)
                for need in needs
                if need.store_type == store_type
            )
            for store_type in unique_stores
        }
        ordered: list[int] = []
        current = start
        for phase in sorted(set(phase_by_store.values())):
            phase_order = self._order_town_stops(
                snapshot,
                [
                    store_type
                    for store_type in unique_stores
                    if phase_by_store[store_type] == phase
                ],
                current,
            )
            ordered.extend(phase_order)
            if phase_order and self._town_map_active(snapshot):
                current = self._town_map.store_position(phase_order[-1]) or current
        return ordered

    def _build_town_errand_plan(
        self, snapshot: Snapshot, needs: list[TownNeed]
    ) -> TownErrandPlan | None:
        needs = [need for need in needs
                 if plan_stop_admission(self, snapshot, need).admitted]
        previous = self._town_errand_plan
        leading_home = any(
            need.store_type == STORE_HOME and need.ordering_class != "post-alchemist-home"
            for need in needs
        )
        post_home = any(need.ordering_class == "post-alchemist-home" for need in needs)
        stores = {need.store_type for need in needs if need.store_type != STORE_HOME}
        stops: list[int] = [STORE_HOME] if leading_home else []
        start = self._town_map.store_position(STORE_HOME) if leading_home and self._town_map_active(snapshot) else snapshot.player.position
        ordered = self._order_town_needs(snapshot, needs, list(stores), start)
        if post_home and STORE_ALCHEMIST in ordered:
            alchemist_index = ordered.index(STORE_ALCHEMIST)
            ordered.insert(alchemist_index + 1, STORE_HOME)
        elif post_home:
            ordered.append(STORE_HOME)
        stops.extend(ordered)
        plan = (
            TownErrandPlan(
                stops,
                need_categories={
                    store_type: tuple(
                        need.category
                        for need in needs
                        if need.store_type == store_type
                    )
                    for store_type in dict.fromkeys(stops)
                },
            )
            if stops
            else None
        )
        if plan is not None:
            plan.requester_families = {
                store_type: self._router_plan_stop_families(
                    store_type, plan=plan
                )
                for store_type in dict.fromkeys(stops)
            }
        if plan is not None and previous is not None:
            # The route is a replaceable ordering projection, but completion
            # and blocking are visit facts.  Preserve them when changing the
            # projection so a rebuilt route cannot resurrect an exhausted stop.
            plan.completed_this_visit.extend(
                dict.fromkeys(previous.completed_this_visit)
            )
            plan.blocked_this_visit.extend(
                dict.fromkeys(previous.blocked_this_visit)
            )
        return plan

    def _retire_town_errand_plan_for_rebuild(self) -> None:
        """Retain visit facts while making the current route rebuildable."""
        plan = self._town_errand_plan
        if plan is not None:
            plan.index = len(plan.stops)

    @staticmethod
    def _town_workflow_progress_state(snapshot: Snapshot) -> tuple[object, ...]:
        """Project state changes that demonstrate town-workflow progress."""
        item_state = observed_item_state
        store = snapshot.store
        store_state = None if store is None else (
            store.store_type,
            getattr(store, "stock_num", None),
            getattr(store, "page_top", None),
            tuple(item_state(item) for item in store.items),
        )
        return (
            store_state,
            tuple(item_state(item) for item in snapshot.inventory),
            tuple(item_state(item) for item in snapshot.equipment),
            snapshot.player.gold,
        )

    def _observe_home_operation_effect(self) -> None:
        """A posted Home deposit or withdrawal's effect was observed.

        User decision 2026-09-16: a Home operation that succeeded resets the
        unsuccessful-pass count, and a block that count installed is released
        with it; the 300/3 limits stay.  Success is the observed effect,
        wherever it is confirmed: the outside board of an atomic deposit or
        withdrawal and the Home board that confirms an equipment-transaction
        deposit or withdrawal have no stop pass of their own, so without this
        seam the passes spent around them stayed charged.  A Home whose
        operation just took effect was reached, so its failed approaches are
        released too.  Only passes and approaches after the last observed
        effect can exhaust the bound for later Home work.
        """
        self._release_home_pass_bound()

    def _release_home_pass_bound(self) -> None:
        """The Home passes made so far say nothing of the Home work from here on: their count starts
        over, and a block the count installed goes with it."""
        ledger = self._town_visit_ledger
        ledger.unsatisfied_passes[STORE_HOME] = 0
        ledger.allowance_passes[STORE_HOME] = 0
        ledger.approach_fails.pop(STORE_HOME, None)
        # ``blocked_store_limits`` names a block the pass count installed; a
        # block with another origin (the equipment route-repeat terminal)
        # keeps its own authority.
        if (
            self._town_store_blocked_under_applicable_bound(STORE_HOME, need="observed-effect")
            and STORE_HOME in ledger.blocked_store_limits
        ):
            self._rearm_town_store_for_new_work(
                STORE_HOME, release_visit_bound=True
            )

    def _report_town_stop_pass(
        self,
        snapshot: Snapshot,
        store_type: int,
        *,
        goal_satisfied: bool,
        operation_completed: bool = False,
    ) -> None:
        """Report one handler pass to the plan that owns this town objective."""
        self._town_visit_ledger.store_visits[store_type] += 1
        if store_type == STORE_HOME and operation_completed:
            # A completed Home operation is reported only after its effect was
            # observed.  It therefore satisfies the meaning of this ledger:
            # prior unsuccessful passes no longer describe the current work.
            self._town_visit_ledger.unsatisfied_passes[store_type] = 0
            self._town_visit_ledger.allowance_passes[store_type] = 0
            if 0 < self._town_store_visit_limit(store_type):
                self._rearm_town_store_for_new_work(
                    store_type, release_visit_bound=True
                )
        store_needs = [
            need
            for need in self._enumerate_town_needs(snapshot)
            if need.store_type == store_type
        ]
        plan = self._town_errand_plan
        owned_categories = (
            plan.need_categories.get(store_type, ())
            if plan is not None
            else tuple(need.category for need in store_needs)
        )
        if (
            store_type == STORE_HOME and self._home_knowledge_current and (self._home_scan_item_count == 0) and (self._equipment_transaction_session is None)
        ):
            # Reconcile a plan built before the knowledge response.  Categories
            # whose only fulfillment was an empty-Home withdrawal no longer own
            # this stop; live deposit categories remain visible in store_needs.
            owned_categories = tuple(need.category for need in store_needs)
            if plan is not None and STORE_HOME not in plan.blocked_this_visit:
                plan.blocked_this_visit.append(STORE_HOME)
            self._town_blocked_reason = "home-known-empty-withdrawal"
        if not owned_categories:
            owned_categories = tuple(need.category for need in store_needs)
        registry_satisfied = True
        if owned_categories:
            previous_snapshot = getattr(
                self, "_town_need_evaluation_snapshot", None
            )
            previous_candidates = getattr(
                self, "_town_need_evaluation_candidates", None
            )
            self._town_need_evaluation_snapshot = snapshot
            self._town_need_evaluation_candidates = self._town_need_candidates(
                snapshot
            )
            try:
                registry_satisfied = all(
                    spec.satisfied(snapshot)
                    for spec in self._town_need_registry()
                    if spec.category in set(owned_categories)
                    and (
                        not spec.produces(snapshot)
                        or spec.resolve_store_type(snapshot) == store_type
                    )
                )
            finally:
                self._town_need_evaluation_snapshot = previous_snapshot
                self._town_need_evaluation_candidates = previous_candidates
        goal_satisfied = goal_satisfied and registry_satisfied
        for category in home_pass_charge.charged(self, store_type, tuple(owned_categories)):
            self._town_visit_ledger.need_attempts[category] = (
                self._town_visit_ledger.need_attempts.get(category, 0) + 1
            )
        if goal_satisfied:
            self._town_visit_ledger.satisfied_needs.update(
                (store_type, category) for category in owned_categories
            )
        if (
            plan is None
            or plan.index >= len(plan.stops)
            or plan.stops[plan.index] != store_type
        ):
            return
        if goal_satisfied:
            plan.completed_this_visit.append(store_type)
            plan.current_stop_passes = 0
            plan.index += 1
            return
        if store_type != STORE_HOME:
            if self._wanted_purchase_is_home_first_refused(snapshot, store_type):
                return
            if operation_completed:
                plan.current_stop_passes = 0
                return
            self._town_visit_ledger.pending_nonhome_effect_observation.add(
                store_type
            )
            plan.blocked_this_visit.append(store_type)
            plan.current_stop_passes = 0
            plan.index += 1
            self._set_town_store_attempted(store_type, snapshot.turn, "plan-stop-satisfied")
            return
        limit = self._town_store_visit_limit(store_type)
        # Only unsuccessful Home passes consume this bound.  A Home operation
        # whose effect was observed resets the counter above.
        if operation_completed:
            plan.current_stop_passes = 0
            return
        plan.current_stop_passes += 1
        self._town_visit_ledger.unsatisfied_passes[store_type] += 1
        if limit != TOWN_STOP_PASS_LIMIT:
            self._town_visit_ledger.allowance_passes[store_type] += 1
        self._observe_withdrawal_unsatisfied_pass(snapshot)
        if self._home_unsatisfied_passes() < limit:
            if operation_completed:
                plan.current_stop_passes = 0
            return
        plan.blocked_this_visit.append(store_type)
        if store_type == STORE_HOME:
            self._home_store_block_owner = None
        self._town_visit_ledger.blocked_stores.add(store_type)
        # A ledger block's authority is the bound that installed it.  Passes
        # remain cumulative, but a later owner with a different applicable
        # bound is denied only when its own bound is exhausted.
        self._town_visit_ledger.blocked_store_limits[store_type] = limit
        if store_type == STORE_HOME and self._inventory_overweight(snapshot):
            deposit = self._overweight_home_deposit(snapshot)
            self._town_visit_ledger.blocked_store_work_signatures[store_type] = (
                ("weight-overload", *self._item_signature(deposit))
                if deposit is not None
                else ("weight-overload", "no-actionable-deposit")
            )
        else:
            self._town_visit_ledger.blocked_store_work_signatures[store_type] = None
        self._release_blocked_store_latches(store_type)
        plan.current_stop_passes = 0
        plan.index += 1
        self._set_town_store_attempted(store_type, snapshot.turn, "plan-stop-advanced")
        if (
            store_type == STORE_HOME
            and self._equipment_transaction_session is not None
            and self._equipment_transaction_session.required_context == "home"
        ):
            self._abandon_blocked_equipment_transaction(snapshot)

    def _town_store_visit_limit(self, store_type: int) -> int:
        """Return the user-authorised visit-local terminal ceiling for Home.

        The authorised 300 Home visits cover outstanding equipment work,
        including applying an optimizer result after the optimizer succeeds.
        Mixed Home work within that interval is part of completing the work;
        Later Home work retains the ordinary hard terminal. Non-Home routing is
        state-based and must never ask for a visit limit.
        """
        if store_type != STORE_HOME:
            raise ValueError("non-Home stores have no visit-count limit")
        if store_type == STORE_HOME and self._outstanding_equipment_work():
            return CALIBRATION_HOME_VISIT_LIMIT
        return TOWN_STOP_PASS_LIMIT

    def _home_unsatisfied_passes(self) -> int:
        """Home's unsuccessful passes counted against the bound that applies now.

        The equipment allowance (CALIBRATION_HOME_VISIT_LIMIT, user-authorised
        for outstanding equipment work) counts every pass.  The ordinary
        TOWN_STOP_PASS_LIMIT of the Home work after it counts only the passes
        charged under it: the passes the equipment work spent under its own
        allowance are not the later work's failures.  n1-a life-531
        2026-11-19 14:17: an equipment transaction charged two approaches and
        its own deferred leave, ended, and the overweight deposit -- never
        tried since the full-Home relief made room -- stopped as
        overweight-home-unreachable (owner 2026-09-03: only a deposit that
        really fails is a stop; owner 2026-11-15: the overweight character
        deposits what it need not carry and departs).
        """
        ledger = self._town_visit_ledger
        passes = ledger.unsatisfied_passes[STORE_HOME]
        if self._town_store_visit_limit(STORE_HOME) == TOWN_STOP_PASS_LIMIT:
            passes -= min(passes, ledger.allowance_passes[STORE_HOME])
        return passes

    def _overweight_home_bound_exhausted(self) -> bool:
        """Home's existing pass/approach/visit bounds, as the router applies them."""
        ledger = self._town_visit_ledger
        limit = self._town_store_visit_limit(STORE_HOME)
        home_visit = getattr(self, "_home_visit", None)
        return bool(
            self._town_store_blocked_under_applicable_bound(STORE_HOME, need="weight-overload")
            or ledger.approach_fails[STORE_HOME] >= limit
            or self._home_unsatisfied_passes() >= limit
            or (home_visit is not None
                and home_visit.attempts_used >= home_visit.attempt_limit)
        )

    def _town_store_blocked_under_applicable_bound(self, store_type: int, *, need: str | None = None) -> bool:
        """Return whether the recorded block has authority over current work."""
        if store_type != STORE_HOME:
            return False
        if store_type not in self._town_visit_ledger.blocked_stores:
            return False
        if need == "observed-effect":
            return True
        if need is None:
            board = getattr(self, "_decision_input_snapshot", None)
            need = "weight-overload" if isinstance(board, Snapshot) and self._inventory_overweight(board) else "general"
        if self._home_store_block_owner == (self._town_visit_epoch, "home-full-deferred"):
            return need != "weight-overload"
        if (need == "weight-overload"
                and self._home_store_block_owner == (self._town_visit_epoch, "equipment-work")
                and store_type not in self._town_visit_ledger.blocked_store_limits):
            return False
        authority = self._town_visit_ledger.blocked_store_limits.get(store_type)
        return authority is None or authority == self._town_store_visit_limit(store_type)

    @staticmethod
    def _cross_town_item_categories(item: StoreItem) -> tuple[str, ...]:
        """Return expedition shortage categories concretely supplied by a ware."""
        categories: list[str] = []
        if item.is_recall_scroll:
            categories.append("recall")
        if item.is_teleport_scroll:
            categories.append("teleport")
        if angband_finale.is_recharging(item):
            # Owner 2026-11-26 「そろうまで出発しない（他の町も回る）」 (finale_teleport_tour).
            categories.append(finale_teleport_tour.RECHARGING_CATEGORY)
        if item.tval == TVAL_POTION and item.sval == SV_POTION_CURE_CRITICAL:
            categories.append("cure-critical")
        if item.is_oil:
            categories.append("oil")
        if item.tval == TVAL_FOOD and item.sval >= FOOD_MIN_SVAL:
            categories.append("food")
        if item.tval == TVAL_SCROLL and item.sval == SV_SCROLL_IDENTIFY:
            categories.append("identification-source:normal")
        if item.tval == TVAL_SCROLL and item.sval == SV_SCROLL_STAR_IDENTIFY:
            categories.append("identification-source:full")
        if item.tval == TVAL_STAFF and item.sval == SV_STAFF_IDENTIFY:
            categories.append("identify-staff")
        if item.tval == TVAL_LITE and item.sval in {
            SV_LITE_TORCH,
            SV_LITE_LANTERN,
        }:
            categories.append("light")
        if item.tval == TVAL_SCROLL and item.sval in {
            SV_SCROLL_REMOVE_CURSE, SV_SCROLL_STAR_REMOVE_CURSE,
        }:
            categories.append("remove-curse")
            if item.sval == SV_SCROLL_STAR_REMOVE_CURSE:
                categories.append("star-remove-curse")
        for stat, sval in RESTORE_POTION_SVAL_BY_STAT.items():
            if item.tval == TVAL_POTION and item.sval == sval:
                categories.append(f"stat-restore:{stat}")
        return tuple(categories)

    def _observe_cross_town_shelf(self, snapshot: Snapshot) -> None:
        """Record positive or negative shelf facts for live local suppliers."""
        store = snapshot.store
        if store is None:
            return
        offered: dict[str, list[tuple[int, int]]] = {}
        for item in store.items:
            for category in self._cross_town_item_categories(item):
                offered.setdefault(category, []).append(
                    (
                        item.price,
                        max(1, item.pval)
                        if category == "identify-staff"
                        else max(1, item.count),
                    )
                )
        observed_categories = set(offered)
        observed_categories.update(
            category
            for category in (
                "recall",
                "teleport",
                finale_teleport_tour.RECHARGING_CATEGORY,
                "cure-critical",
                "oil",
                "food",
                "identification-source:normal",
                "identification-source:full",
                "identify-staff",
                "light",
                "remove-curse",
                "star-remove-curse",
                *(f"stat-restore:{stat}" for stat in RESTORE_POTION_SVAL_BY_STAT),
            )
            if store.store_type in self._cross_town_supplier_types(snapshot, category)
        )
        for category in observed_categories:
            self._town_visit_ledger.shelf_observations[
                (store.store_type, category)
            ] = tuple(offered.get(category, ()))

    def _cross_town_supplier_types(
        self, snapshot: Snapshot, category: str
    ) -> tuple[int, ...]:
        """Return every local store eligible to supply an expedition shortage."""
        supply_kind = {
            "recall": "recall",
            "teleport": "teleport",
            "cure-critical": "cure",
            "oil": "oil",
            "food": "food",
            "remove-curse": "remove-curse",
            "star-remove-curse": "star-remove-curse",
        }.get(category)
        if supply_kind is not None:
            ledger = self._supply_ledger(snapshot, self._planned_depth())
            return tuple(
                dict.fromkeys(
                    store_type
                    for status in ledger.values()
                    if status.kind == supply_kind
                    for store_type in status.stores
                )
            )
        if category == finale_teleport_tour.RECHARGING_CATEGORY:
            return finale_teleport_tour.RECHARGING_SUPPLIERS
        if category.startswith("identification-source:"):
            return (STORE_ALCHEMIST,)
        if category == "identify-staff":
            return (STORE_MAGIC, STORE_BLACK)
        if category == "light":
            return (STORE_GENERAL,)
        if category == "remove-curse":
            return (STORE_TEMPLE,)
        if category.startswith("stat-restore:"):
            # The Alchemist's table lists every restore potion (store/articles-on-sale.cpp
            # ALCHEMIST); the Black Market's random stock had Restore Intelligence too (n1-d
            # life-001 2026-12-05, turns 2082195 and 2094068), so its page is evidence as well.
            return (STORE_ALCHEMIST, STORE_BLACK)
        return ()

    def _cross_town_shortages(
        self, snapshot: Snapshot
    ) -> list[tuple[str, int]]:
        """Return shop-purchasable departure shortages, including latched ones."""
        shortages: list[tuple[str, int]] = []
        ledger = self._supply_ledger(snapshot, self._planned_depth())
        category = {
            "recall": "recall",
            "teleport": "teleport",
            "cure": "cure-critical",
            "oil": "oil",
            "food": "food",
            "remove-curse": "remove-curse",
            "star-remove-curse": "star-remove-curse",
        }
        for status in ledger.values():
            missing = max(0, status.required_departure - status.count)
            # Owner 2026-11-17 「他の町に買いに行く。」 replaces 2026-09-13
            # 「帰還の巻物が品切れなら採掘して待つ。他の街までいかない。」: Word of
            # Recall is a cross-town category too.  Its circuit is started where
            # the time-pass was (recall_stockout_travel), and the time-pass is
            # the fallback once every town is tried.
            if missing:
                shortages.append((category[status.kind], missing))
        # Owner 2026-11-20 「4つの街を回ってテレポートの巻物を買い足す処理をつけて」: while the
        # 99F/100F circuit travels, its Teleportation shortage is the plan's (finale_teleport_tour).
        if finale_teleport_tour.circuit(self) is not None:
            finale = finale_teleport_tour.shortage(self, snapshot)
            ordinary = next((quantity for name, quantity in shortages if name == "teleport"), 0)
            if finale > ordinary:
                shortages = [entry for entry in shortages if entry[0] != "teleport"]
                shortages.append(("teleport", finale))
            # Owner 2026-11-26 「そろうまで出発しない（他の町も回る）」: the Scrolls of Recharging.
            recharging = finale_teleport_tour.recharging_shortage(self, snapshot)
            if recharging > 0:
                shortages.append((finale_teleport_tour.RECHARGING_CATEGORY, recharging))
        if self._identification_need is not None:
            shortages.append(
                (
                    "identification-source:full"
                    if self._identification_need == "full"
                    else "identification-source:normal",
                    1,
                )
            )
        identify_charges = sum(
            item.charges
            for item in snapshot.inventory
            if item.tval == TVAL_STAFF and item.sval == SV_STAFF_IDENTIFY
        )
        if not self._identify_staff_ready(snapshot):
            shortages.append(
                ("identify-staff", max(1, STAFF_IDENTIFY_MIN_CHARGES - identify_charges))
            )
        if not self._light_ready(snapshot):
            shortages.append(("light", 1))
        for stat in snapshot.player.drained_stats:
            if self._carried_restore_potion(snapshot, stat) is None:
                shortages.append((f"stat-restore:{stat}", 1))
        return shortages

    def _cross_town_unobtainable_categories(
        self, snapshot: Snapshot, shortages: list[tuple[str, int]]
    ) -> tuple[str, ...]:
        """Require shelf evidence from every local supplier before escalation."""
        unobtainable: list[str] = []
        for category, quantity in shortages:
            if category in CROSS_TOWN_SHORTFALL_CATEGORIES:
                # A departure supply this town cannot complete (owner 2026-11-17 「他の町に買いに
                # 行く。」, extended by the coordinator 2026-12-03 from Word of Recall to every
                # required supply): the affordable units every local supplier offers -- this
                # visit's page, else the page remembered in its restock window
                # (``_cross_town_shelf_evidence``) -- and the Home's own stack fall short of the
                # departure count.  n1-a life-546 2026-12-03 17:14: Cure Critical Wounds 0 of 10,
                # the Temple's remembered page held 2, the Alchemist's none; the visit went to a
                # 1F mining wait for a restock with 930922 gold.
                if self._cross_town_local_shortfall(snapshot, category, quantity):
                    unobtainable.append(category)
                continue
            if category == "recall":
                # Recall's suppliers include Home's scrolls only when they
                # cover the shortage: the time-pass's own judgement is the one
                # this town's stock-out is (recall_stockout_travel).  A supplier the visit did
                # not enter is still known by the page remembered in its restock window, as for
                # the other departure supplies (``_cross_town_local_shortfall``): the time-pass's
                # judgement reads that supplier as a seller (``_supply_store_obtainable``) while
                # the supply gap and the shopping (``_shelf_stop_tried``) read it as tried.
                # n1-a life-546 2026-12-09 13:37: Word of Recall 2 of 11, the Alchemist's page
                # of this visit and the Temple's remembered page without a scroll, 9.5M gold;
                # no rescue answered (supplier-visit skips a purchase gap, the mining had no
                # digger) and the visit stopped town:blocked:survival:recall_departure_ready
                # (tests/test_n1a_546_recall_stockout_halt_1209_recorded.py).
                if (self._recall_stockout_persists(snapshot)
                        or self._cross_town_local_shortfall(snapshot, category, quantity)):
                    unobtainable.append(category)
                continue
            suppliers = set(self._cross_town_supplier_types(snapshot, category))
            evidence = [
                self._town_visit_ledger.shelf_observations.get(
                    (store_type, category)
                )
                for store_type in suppliers
            ]
            if suppliers and all(observation is not None for observation in evidence):
                # An empty tuple proves an observed stock-out. Non-empty
                # evidence proves local failure only when every matching ware
                # costs more than the player's current gold. In particular, an
                # affordable visible ware vetoes attempts, drift and latches.
                if all(
                    not observation
                    or all(price > snapshot.player.gold for price, _units in observation)
                    for observation in evidence
                ):
                    unobtainable.append(category)
        return tuple(dict.fromkeys(unobtainable))

    def _cross_town_shelf_evidence(
        self, snapshot: Snapshot, store_type: int, category: str
    ) -> tuple | None:
        """``(price, units)`` of ``category`` on ``store_type``'s shelf: this visit's observation
        (``_observe_cross_town_shelf``), else the page the shop showed in its restock window
        (policy_instore ``_shelf_evidence`` pages, the town plan's own shelf evidence); None when
        neither is known."""
        observed = self._town_visit_ledger.shelf_observations.get((store_type, category))
        if observed is not None:
            return observed
        return self._remembered_shelf_rows(
            snapshot, self._effective_town_id(snapshot), store_type, category)

    def _remembered_shelf_rows(
        self, snapshot: Snapshot, town: int, store_type: int, category: str
    ) -> tuple | None:
        """``(price, units)`` of ``category`` on the page ``store_type`` of ``town`` last showed,
        less what was bought from it since; None once the shelf can have restocked."""
        pages = self._in_store_attribute("_shelf_evidence").get("pages", {})
        record = pages.get((town, store_type))
        if record is None or not self._shelf_evidence_valid(record, snapshot.turn):
            return None
        page = self._shelf_page_after_trades(record)
        return tuple((item.price, max(1, item.count)) for item in page.items
                     if category in self._cross_town_item_categories(item))

    def _cross_town_known_sold_out(
        self, snapshot: Snapshot, town: int, categories: list[str]
    ) -> bool:
        """Whether every supplier of ``categories`` in the other town ``town`` was seen without one
        the purse pays, and cannot have restocked since (``_remembered_shelf_rows``)."""
        for category in categories:
            suppliers = [store for store in self._cross_town_supplier_types(snapshot, category)
                         if store != STORE_HOME]
            rows = [self._remembered_shelf_rows(snapshot, town, store, category)
                    for store in suppliers]
            if not rows or any(row is None or any(purse_pays(self, snapshot, price) for price, _ in row)
                               for row in rows):
                return False
        return True

    def _cross_town_local_shortfall(
        self, snapshot: Snapshot, category: str, quantity: int
    ) -> bool:
        """Whether every local supplier of ``category`` is known and, with the Home's stack,
        offers fewer affordable units than the ``quantity`` short (``_cross_town_unobtainable``)."""
        suppliers = set(self._cross_town_supplier_types(snapshot, category))
        if not suppliers:
            return False
        units = 0
        for store_type in suppliers:
            evidence = self._cross_town_shelf_evidence(snapshot, store_type, category)
            if evidence is None:
                return False
            # The composer's own purse test (item_reservation ``purchase_funded``) per row.
            units += sum(count for price, count in evidence if purchase_funded(
                self, snapshot, SimpleNamespace(price=price, tval=0, count=count), 1))
        home = self._town_visit_ledger.shelf_observations.get((STORE_HOME, category)) or ()
        units += sum(count for _price, count in home)
        return units < quantity

    def _cross_town_trip_holds_town(self, snapshot: Snapshot) -> bool:
        """A cross-town trip is under way here: the one answer the plain ways home wait for.

        The Word of Recall circuit (recall_stockout_travel) and the Black Market tour
        (bm_tour) came to this town for its shops.  The owners whose plain way back
        to the Outpost answers "not in the Outpost" (the fixed-quest return, the
        stale Q2 errand's return, the Magic-Eater's staff sequence) wait until the
        trip ends: answering the arrival they sent n1-c life-216 back from Telmora
        on every leg (2026-11-17 17:28, loop-detected).

        The ordinary supplier circuit (``_cross_town_shopping``: any other short supply) is such
        a trip too, while it stands in a supplier town with its shelf or its next leg open
        (``_cross_town_quest_hold``, that circuit's own answer).  Left out of this list, n1-c
        life-250's staff sequence took it home from Telmora, Morivant and Angwil before it saw a
        shop (2026-12-25 04:43:12-04:43:18, Cure Critical, 500 gold a leg, then
        town:blocked:survival:cure_critical_ready).
        """
        from hengbot import armor_smith, wand_tower_recharge  # import cycle
        circuit = self._cross_town_shopping
        return (recall_stockout_travel.circuit(self) is not None
                or finale_teleport_tour.circuit(self) is not None
                or (circuit is not None
                    and circuit.trigger_town_id != self._effective_town_id(snapshot)
                    and self._cross_town_quest_hold(snapshot))
                or bm_tour.holds_town(self, snapshot)
                or finale_bm_tour.holds_town(self, snapshot)
                or finale_prep.holds_town(self, snapshot)
                # The town errands' trips away from their origin (supervisor 2026-12-20,
                # town-errand-trips-1220: n1-a life-550's wands' trip sent back from Morivant).
                or armor_smith.holds_town(self, snapshot)
                or wand_tower_recharge.holds_town(self, snapshot))

    def _cross_town_candidate_order(self, snapshot: Snapshot) -> tuple[int, ...]:
        """The visited inn towns other than this one, cheapest fare first.

        The Outpost (town 0) is the cheaper inn destination (_town_teleport_dispatch_key),
        the other towns cost the same, and no town's shelf is known before it is
        visited (shelves are per visit), so the ascending town id is the order.  Zul is
        never a candidate (CROSS_TOWN_TOWN_IDS, owner 2026-11-17).
        """
        current = self._effective_town_id(snapshot)
        if snapshot.visited_town_ids is None:
            return ()
        return tuple(
            town_id
            for town_id in sorted(set(snapshot.visited_town_ids))
            if town_id != current and town_id in CROSS_TOWN_TOWN_IDS
        )

    def _recall_stockout_run_outstanding(self, snapshot: Snapshot) -> bool:
        """Whether the D1 recall-stockout time-pass still owes its run.

        Bounded by the stockout itself: once recall is no longer short or a
        supplier becomes actionable, the run is an ordinary set again.  A
        completed run is not outstanding; the next supplier page starts the
        next one.
        """
        return bool(
            getattr(self, "_recall_stockout_mining_plan", False)
            and self._fundraising_mode in {"prepare", "mine", "scavenge"}
            and self._mining_runs_completed < self._effective_mining_run_target()
            and self._recall_stockout_persists(snapshot)
        )

    def _end_fundraising_set_at_gold_target(self, snapshot: Snapshot) -> None:
        """End a funded set without waiting for its town errands to exhaust."""
        if (
            self._fundraising_mode in {"prepare", "mine", "scavenge"}
            and not (
                self._identify_staff_mining_plan
                and not self._identify_staff_ready(snapshot)
            )
            and snapshot.player.gold >= FUNDRAISING_GOLD_TARGET
            # D1 time-pass, not a funding set: the D2 gold end does not apply
            # to its outstanding run while the recall stockout persists.
            and not self._recall_stockout_run_outstanding(snapshot)
            # The town end's mining cycle runs to its one run (town_end_mining).
            and not town_end_mining.outstanding(self)
            and getattr(self, "_supply_stockout_gold_target", None) is None
            # No safe recall landing: the set runs to its run count whatever
            # the gold (user decision 2026-10-19).
            and not getattr(self, "_no_safe_destination_set", False)
        ):
            self._fundraising_mode = None
            self._planned_mining_runs = None
            # The set's run count ends with the set, exactly as the run-count
            # end does.  Carried into the next set it zeroed the detection
            # scroll target, so Home never handed back the stored scrolls and
            # prepare fell through to scavenge (live 2026-10-02 22:34).
            self._mining_runs_completed = 0
            self._identify_staff_mining_plan = False
            self._recall_stockout_mining_plan = False
            self._town_store_attempted.clear()

    def _town_terminal_transitions(self, snapshot: Snapshot) -> None:
        """Apply ordered state changes only after the plan walk is exhausted."""
        if self._town_restock_suppressed or snapshot.player.class_id < 0:
            return
        self._defer_unavailable_equipment_full_identification(snapshot)
        self._end_fundraising_set_at_gold_target(snapshot)
        if self._pending_disposal_item is not None:
            target = self._pending_disposal(snapshot)
            if target is None:
                self._clear_pending_disposal()
            else:
                store_type = self._dominated_disposal_store(target)
                if store_type is None or store_type in self._disposal_store_attempts:
                    self._destroy_pending = True
            return
        if self._fundraising_mode in {"prepare", "mine", "scavenge"}:
            if self._planned_mining_runs is None:
                self._activate_partial_mining_plan(snapshot)
            detection_low = (self._count_treasure_detection_scrolls(snapshot)
                             < self._mining_detection_scroll_target(snapshot))
            # The plan walk is exhausted: a supplier it left untried is one no plan stop goes to,
            # so the set settles now (coordinator 2026-12-15).  The settlement asks the supplier
            # that holds the answer itself (``_settle_fundraising_detection``: Home's known scrolls,
            # else the Alchemist), or turns to the scavenge.  n1-a life-548 (2026-12-15 14:12, Lv1,
            # 6 gold): the poverty set waited for a Home attempt no plan stop made, and the town
            # end closed it and stopped town:blocked:survival:recall_departure_ready.
            if detection_low:
                if self._count_treasure_detection_scrolls(snapshot) > 0:
                    self._activate_partial_mining_plan(snapshot)
                    self._fundraising_mode = "mine"
                    return
                self._settle_fundraising_detection(snapshot)
            if not self._fundraising_light_ready(snapshot) and STORE_GENERAL in self._town_store_attempted:
                self._retry_after_store_restock(snapshot, (STORE_GENERAL,))
            return
        if self._identification_need is not None:
            plan = self._town_errand_plan
            exhausted = set(plan.completed_this_visit) | set(plan.blocked_this_visit) if plan is not None else set()
            if home_identify_backlog.home_serves(self, snapshot):
                self._rearm_town_store_for_new_work(STORE_HOME)
                return
            if STORE_ALCHEMIST not in self._town_store_attempted and STORE_ALCHEMIST not in exhausted:
                return
            source_obtainability = self._identification_source_obtainability(
                snapshot, full=self._identification_need == "full"
            )
            if source_obtainability != "unavailable":
                if self._carried_identification_source(
                    snapshot,
                    full=self._identification_need == "full"
                ) is None:
                    self._retain_identification_source_owner()
                return
            if self._identification_need == "full":
                if self._conquest_target(snapshot) is not None:
                    self._defer_identification_for_conquest(snapshot)
                    if snapshot.player.gold < FUNDRAISING_START_GOLD:
                        self._start_fundraising(snapshot, fundraising_route.IDENTIFICATION_RETRY)
                    return
                if self._start_fundraising(snapshot, fundraising_route.IDENTIFICATION_RETRY):
                    return
                if STORE_ALCHEMIST in self._town_restock_rechecked:
                    self._defer_identification_for_conquest(snapshot)
                    self._town_restock_wait_until = None
                    self._town_restock_waiting_for = ()
                    return
                self._retry_after_store_restock(snapshot, (STORE_ALCHEMIST,))
                return
            pending = self._pending_inventory_item(snapshot)
            candidate = (
                self._item_signature(pending)
                if pending is not None
                else self._identification_candidate
            )
            if candidate is not None and any(
                    self._item_signature(owned.item) == candidate
                    for owned in self._equipment_catalog.items):
                self._defer_identification_candidate(
                    candidate, "full-identify-expedition-capacity")
            elif self._device_identification_candidate is not None:
                self._deferred_device_items.add(self._device_identification_candidate)
            self._home_pending_item = None
            self._home_pending_slot = None
            self._identification_need = None
            self._identification_candidate = None
            self._device_identification_candidate = None
            self._home_candidate_waiting = True
            if self._home_available(snapshot) and not self._equipment_catalog.home_scan_complete:
                self._rearm_town_store_for_new_work(STORE_HOME)
            return
        recall = self._supply_ledger(snapshot, self._planned_depth())["recall"]
        recall_stores = (STORE_TEMPLE, STORE_ALCHEMIST)
        if (not self._recall_ready(snapshot) or not self._recall_departure_ready(snapshot)) and all(store in self._town_store_attempted for store in recall_stores):
            if recall.count == 0:
                if (
                    self._town_restock_wait_until is None
                    and all(
                        store in self._town_restock_rechecked
                        for store in recall_stores
                    )
                ):
                    if not self._food_ready(snapshot):
                        food_store = (
                            STORE_MAGIC
                            if snapshot.player.food_type == FOOD_TYPE_MANA
                            else STORE_GENERAL
                        )
                        self._town_store_attempted.pop(food_store, None)
                    else:
                        self._town_blocked_reason = (
                            "restocked-recall-unavailable"
                        )
                    return
                self._retry_after_store_restock(
                    snapshot, recall_stores, ware=restock_wait.RECALL)
                return
            # Above the dive's own line (``_recall_adequate``) the shortfall of the stock target
            # neither mines nor waits: the town end departs with it (restock_wait, n1-b life-427
            # 2026-12-03 07:02).
            if not self._recall_departure_ready(snapshot) and not self._recall_adequate(snapshot):
                if self._start_fundraising(snapshot, fundraising_route.DEPARTURE_SHORTAGE):
                    return
                self._retry_after_store_restock(
                    snapshot, recall_stores, ware=restock_wait.RECALL)
                return
        shortages = (
            (not self._food_ready(snapshot), STORE_MAGIC if snapshot.player.food_type == FOOD_TYPE_MANA else STORE_GENERAL),
            (not self._light_ready(snapshot), STORE_GENERAL),
            (not self._teleport_ready(snapshot), STORE_ALCHEMIST),
            # A provision (departure_leaf_classes) waits behind Cure Critical: its wait, asked first,
            # would hold the one wait of the visit (n1-b life-476 2027-01-01: 16 of 20 charges).
            (not self._identify_staff_ready(snapshot) and self._cure_critical_ready(snapshot), STORE_MAGIC),
        )
        for missing, store_type in shortages:
            if missing and store_type in self._town_store_attempted:
                if not self._start_fundraising(snapshot, fundraising_route.DEPARTURE_SHORTAGE):
                    self._retry_after_store_restock(snapshot, (store_type,))
                return
        cure_stores = (STORE_TEMPLE, STORE_ALCHEMIST)
        def cure_tried():
            # A shelf still known sold out from the last visit is tried: no route walks into it before
            # its restock (n1-c life-250 2026-12-25 13:26:31, 1 potion of 10, the Temple not entered
            # this visit, so no wait began).
            return all(self._shelf_stop_tried(snapshot, store, "cure-critical") for store in cure_stores)
        # A begun wait runs to its own release, which opens the shops again: the attempts it began on
        # expire first (STORE_RETRY_TURNS) when the shelves were seen several waits ago.
        cure_waiting = (self._town_restock_wait_until is not None
                        and restock_wait.wait_ware(self) == restock_wait.CURE)
        reopen = self._reopen_supply_shops
        if not self._cure_critical_ready(snapshot) and (cure_waiting or cure_tried()):
            if not self._start_fundraising(snapshot, fundraising_route.DEPARTURE_SHORTAGE):
                released = self._retry_after_store_restock(snapshot, cure_stores, ware=restock_wait.CURE)
                if cure_waiting and released is not None:
                    if cure_tried():
                        # Still known sold out, so no route goes there: the wait goes on.
                        self._retry_after_store_restock(snapshot, cure_stores, ware=restock_wait.CURE)
                    else:
                        reopen(cure_stores)
            return
        if not self._cure_critical_ready(snapshot):
            # No wait runs and a shelf seen is past its restock window (``_shelf_evidence_page``): it
            # is no longer known sold out, so no wait begins on it, while its remembered page, which
            # no window ends, still says it does not sell the potion, so no route goes there either.
            # Look again; a shelf still without the potion is tried and the wait begins.  n1-b
            # life-472 2026-12-28 10:44:18 and 11:13:57: hungry in the wait, it bought a Ration, and
            # a confirmed purchase of any ware ends the wait (policy ``_choose_key``); it stopped
            # town:blocked:survival:cure_critical_ready.
            expired = [store for store in cure_stores
                       if store in self._town_supplier_stock
                       and self._shelf_evidence_page(snapshot, store) is None
                       and not self._shelf_stop_tried(snapshot, store, "cure-critical")]
            if expired:
                reopen(expired)
                return
        if self._retry_processed_home_identification(snapshot) or self._start_identification_fundraising(snapshot):
            return
        self._town_restock_wait_until = None

    def _reopen_supply_shops(self, stores) -> None:
        """Let ``stores`` be visited again after a restock: the visit's plan holds the shops as
        completed stops, and their pages seen before the restock say no shop sells the ware
        (``_supply_store_obtainable``)."""
        for store in stores:
            self._town_supplier_stock.pop(store, None)
            self._rearm_town_store_for_new_work(store)

    def _find_town_organization_surplus(
        self, snapshot: Snapshot
    ) -> InventoryItem | None:
        """Return surplus recognized by the existing sale/deposit authorities."""
        if (
            snapshot.store is not None
            and snapshot.store.store_type == STORE_HOME
            and not self._equipment_catalog.home_scan_complete
        ):
            # Complete the already-owned Home catalog/transaction pass before
            # organization changes pack letters or consumes its reserved slots.
            return None
        # The free-strategy slots' surplus artifacts go first, the lowest valued first
        # (surplus_artifact_sale ``organization_ware``, coordinator 2026-12-12).
        surplus_ware = surplus_artifact_sale.organization_ware(self, snapshot)
        if surplus_ware is not None:
            return surplus_ware
        finder_candidates = (
            self._find_book_sale(snapshot),
            self._find_low_level_sale(snapshot),
            self._find_device_sale(snapshot),
            self._find_weapon_sale(snapshot),
            self._find_light_sale(snapshot),
            # Owner 2026-11-13: carried kinds no consumer uses (item_use_route).
            item_use_route.sale_candidate(self, snapshot),
        )
        candidates = [candidate for candidate in finder_candidates if candidate is not None]
        candidates.extend(
            item
            for item in snapshot.inventory
            if item_fate.sold_not_shelved(self, snapshot, item) or (
                self._home_deposit_candidate(item, snapshot)
                and not item.is_ammo
                and not item.is_torch
                # Ordinary convenience deposits keep their established
                # fundraising suppression. Organization owns this Home-only
                # case once every sale outlet has actually refused the item.
                and (
                    self._item_signature(item) in self._unsellable_items
                    or self._town_organization_sale_store(snapshot, item) is not None
                )
            )
            or self._is_surplus_digging_tool(snapshot, item)
        )
        return self._first_item(
            replace(snapshot, inventory=list(dict.fromkeys(candidates))),
            lambda item: not item.is_recall_scroll
            and self._entire_stack_is_surplus(snapshot, item)
            and not item.is_bounty
            # A deposit the full Home refused stays out, unless its fate sells it for room
            # (item_fate ``SELL``/``ROOM_SALE``, policy_home ``_home_full_deposit_sold_for_room``):
            # the refusal is the room it is sold for.  n1-a life-546 2026-12-13 (the exchange
            # room-sale fixture): the 焼棄の青龍刀 refused by the exchange's deposit was never
            # offered to the Weaponsmith and left carried.
            and (self._item_signature(item) not in self._home_rejected_deposits
                 or self._home_full_deposit_sold_for_room(snapshot, item))
            and (
                self._town_organization_sale_store(snapshot, item) is not None
                or self._town_organization_home_routable(snapshot, item)
            ),
        ) or town_pack_headroom.find_sale(self, snapshot) or pack_full_room.sale(self, snapshot)

    def _town_organization_home_routable(
        self, snapshot: Snapshot, item: InventoryItem
    ) -> bool:
        """Whether the existing Home deposit route can still take this surplus."""
        at_home = snapshot.store is not None and snapshot.store.store_type == STORE_HOME
        return (
            self._home_available(snapshot)
            and not self._home_deposit_abandoned
            and self._item_signature(item) not in self._home_rejected_deposits
            and (
                at_home
                or (
                    STORE_HOME not in self._town_store_attempted
                    and not self._town_store_blocked_under_applicable_bound(STORE_HOME)
                )
            )
        )

    def _town_organization_sale_store(
        self, snapshot: Snapshot, item: InventoryItem
    ) -> int | None:
        # A stack that only waits for a deposit into the full Home is sold in the dive-ending
        # shape although the ranking keeps it (pack_full_room, coordinator 2026-12-22).
        despite_ranking = pack_full_room.sells_despite_ranking(self, snapshot, item)
        if (
            self._item_signature(item) in self._unsellable_items
            or self._sale_retains_digging_tool(snapshot, item)
            # A ware whose sale the shop's admission refused this visit (retained or held,
            # store_settlement ``settle_item``): no walk back into a shop for it.
            or store_settlement.item_settled(self, store_settlement.SELL,
                                             self._sale_item_identity(item))
            # The owner's table shelves these at Home (consumable_policy), unless
            # no consumer uses them (item_use_route): those are sold.
            or (consumable_policy.shelved_at_home(item) and not despite_ranking
                and not item_use_route.surplus(self, snapshot, item))
            or (not despite_ranking and not item_fate.ranked_gear_saleable(self, snapshot, item))
        ):
            return None
        for store_type in (
            STORE_WEAPON,
            STORE_ARMOURY,
            STORE_MAGIC,
            STORE_GENERAL,
            STORE_TEMPLE,
        ):
            if (
                self._store_accepts_sale(store_type, item)
                and self._town_need_supplier_reachable(
                    snapshot, TownNeed(store_type, "organization-sale", "")
                )
                and store_type not in self._store_sale_refused
                # A completed purchase/observation visit does not prove that
                # this surplus was offered for sale. Reconsider that outlet
                # under pack pressure before falling back to destruction.
                # Actual sale refusals above still close it on every page.
                and (
                    store_type not in self._town_store_attempted
                    or self._town_pack_space_shortage(snapshot)
                    or town_pack_headroom.organizing(self, snapshot)
                )
            ):
                return store_type
        # Every store of the ware's kind is full this visit (store/sell-order.cpp): the
        # Black Market buys every kind (store/service-checker.cpp), the last outlet.
        kind_stores = [store_type for store_type in (
            STORE_WEAPON, STORE_ARMOURY, STORE_MAGIC, STORE_GENERAL, STORE_TEMPLE)
            if self._store_accepts_sale(store_type, item)]
        if (kind_stores and all(self.store_full(store_type) for store_type in kind_stores)
                and self._store_accepts_sale(STORE_BLACK, item)
                and not self.store_full(STORE_BLACK)
                and self._town_need_supplier_reachable(
                    snapshot, TownNeed(STORE_BLACK, "organization-sale", ""))):
            return STORE_BLACK
        return None

    def _native_travel_sightless(self, snapshot: Snapshot) -> bool:
        """Whether the game refuses every native-travel step on this board.

        travel-execution.cpp ``decide_travel_step_dir`` stops travel with
        "目が見えない！" when blind or ``no_lite()``: the own grid is unseen.

        A town board with no light of the player's own (radius 0) is refused
        too: a lit cell (a store entrance at night) shows the own grid, the
        travel's next step into the dark street is refused (n1-b life-343
        2026-11-08 04:54, the inn travel from the lit Magic shop entrance), and
        the walk serves where the travel cannot."""
        return (not self._own_grid_visible(snapshot)
                or self._town_light_out(snapshot))

    @staticmethod
    def _native_travel_refused_beside_monster(snapshot: Snapshot) -> bool:
        """Whether a visible neighbour can refuse the travel's first step.

        travel-execution.cpp ``decide_travel_step_dir`` returns no direction
        ("道筋が見つかりません！") for a visible monster in the three to five
        grids ahead, and the refusal takes no game turn, so the monster never
        moves: n1-c life-122 2026-11-03, a friendly sparrow below the player
        and the same travel seven times on one turn until
        quest:blocked:me-staff.  One walked step takes a turn.
        """
        position = snapshot.player.position
        return any(position.distance_to(monster.position) <= 1
                   for monster in snapshot.visible_monsters)

    def _town_travel_key(
        self, snapshot: Snapshot, goal: Position, macro: str, reason: str
    ) -> str | None:
        """Bound native travel by observed progress; otherwise use BFS walking."""
        route_kind = "entrance" if reason == "town:travel-entrance" else "store"
        family = town_claim_family_of(self, reason)
        work_id = f"route:{route_kind}:{goal.y},{goal.x}"
        def no_route(cause: str) -> None:
            self._offer_execution_no_step(
                producer=family, work_id=work_id, cause=cause,
            )
        if snapshot.player.hallucinated:
            # grid-selector.cpp tgt_pt_prepare offers only the player's own
            # grid while hallucinated: the landmark finds nothing, '.' on the
            # own grid is ignored and the point prompt stays open (n1-c
            # life-146 shop:travel).  Owner decision 2026-11-06: walk instead
            # of place-specified movement while hallucinated.  Every native
            # travel macro is issued through this method.
            no_route("hallucinated")
            return None
        if not native_travel_fits(self, snapshot):
            no_route("pack-budget-floor-pickup")
            return None
        if goal not in snapshot.grids:
            # An undisclosed goal cannot support native travel.  The emitted
            # grid set is not, however, an authoritative projection of
            # point_target's live candidate vector; a disclosed goal may still
            # be rejected.  That failure is handled after the recovery nudge.
            no_route("goal-undisclosed")
            return None
        if self._native_travel_sightless(snapshot):
            # The refused macro produces no new board, so walk instead.
            no_route("own-grid-unseen")
            return None
        if self._native_travel_refused_beside_monster(snapshot):
            no_route("visible-monster-adjacent")
            return None
        position = snapshot.player.position
        distance = position.distance_to(goal)
        if distance < TOWN_TRAVEL_MIN_DISTANCE:
            no_route("near-goal-walk-required")
            return None
        if self._town_travel_fallback is not None:
            if self._town_travel_fallback == goal:
                no_route("native-travel-fallback-latched")
                return None
            self._town_travel_fallback = None
        state = self._town_travel_state
        if state is not None and state.goal == goal:
            if state.record(distance, snapshot.turn) == "fallback":
                self._town_travel_fallback = goal
                self._release_claim_goal("town-travel:stalled", goal, owners=CLAIM_ENTRANCE_OWNERS)
                self._town_travel_state = None
                no_route("native-travel-stalled")
                return None
        else:
            self._town_travel_state = TownTravelProgress(
                goal, distance, 0, 0, snapshot.turn
            )
        self.last_reason = reason
        self._declare_reach(goal)
        self._offer_execution(
            macro, producer=family,
            work_id=work_id,
            next_step="route.resume",
            arguments=(route_kind, (goal.y, goal.x)),
            expected_effect=f"arrive:{goal.y},{goal.x}",
            continuation="route.resume", budget_ref="town-travel",
        )
        return macro

    def _town_clear_traveler_key(
        self, snapshot: Snapshot, goal: Position | None = None
    ) -> str | None:
        """The town hunt's answer on a walk's board, the adjacent monster's blow included.

        The hunt hands a beatable hostile beside the player to the ladder's
        melee rung (``combat_answer.adjacent_attack``).  A walk that asks the
        hunt here (the store approach, the entrance travel) answers the board
        itself and the ladder's melee is never reached, so the hunt's own
        verdict -- this monster is killed -- is carried out here with that
        rung's answer.  Otherwise the walk stepped away from the monster the
        hunt walked back to on the next board: n1-c life-222 (2026-11-24
        19:23-19:24, Lv23 Magic-Eater) walked toward a 戦傷兵士 under
        town:kill-mob-approach and, beside it, away to Home under
        equipment-transaction:approach-home (the transaction that had taken
        off a ring owns every town decision, policy ``_decide``), 130 boards
        to town:blocked:stage-deadline:equipment.  The town end's forced departure
        (``_town_blocked_key``, its Tower trip and Black Market tour legs) asks here
        for the same reason (n1-a life-546, 2026-12-13).
        """
        return self._town_kill_mob_key(snapshot, strike_adjacent=True)

    def _town_friendly_unbeatable(
        self, snapshot: Snapshot, monster: MonsterState
    ) -> bool:
        """Whether ``monster`` is of a friendly race this character cannot defeat.

        Judged from the race lore the player can recall (its average HP,
        FORCE_MAXHP included, and its blows) through the unique fight
        projection on a duel at the current HP.  Covers a friendly already
        angered (no longer ``friendly`` on the board).
        """
        knowledge = self._monrace_knowledge.get(monster.race_id)
        if monster.pet or not (
            monster.friendly or (knowledge is not None and knowledge.friendly)
        ):
            return False
        return self._town_monster_unbeatable(snapshot, monster)

    def _town_monster_unbeatable(
        self, snapshot: Snapshot, monster: MonsterState
    ) -> bool:
        """Whether this character cannot defeat ``monster`` in a duel now.

        The same race-lore duel projection as ``_town_friendly_unbeatable``,
        for any town monster that is not a pet.  Each action is the stronger of
        the main hand and the adjacent chooser's answer (me_ranged_first): the
        town fights use that order (owner 2026-10-31 「近接以外の攻撃手段も街で
        使う」), and melee alone judged a Battle-scarred veteran unbeatable for a
        Lv7 Magic-Eater whose Q34 halberd dealt 0.3 an action, after its Magic
        Missile had already sent the veteran fleeing (n1-b life-336 2026-11-07
        09:05, quest:blocked:opening-route recovery-hostile-unreachable).
        """
        if monster.pet:
            return False
        knowledge = self._monrace_knowledge.get(monster.race_id)
        opponent = monster
        if knowledge is not None:
            hp = knowledge.average_hp or knowledge.max_hp
            opponent = replace(
                monster, hp=hp, max_hp=hp, speed=knowledge.speed,
                max_melee_damage=max(monster.max_melee_damage,
                                     knowledge.max_melee_damage),
            )
        return not self._duel_fight_viable(
            snapshot, replace(opponent, friendly=False), snapshot.player.hp,
            # A friendly is attacked by the blow alone ("+" + direction).
            ranged_order=not monster.friendly,
        )

    # The (index, race) of the monster the hunt walks to; read only while
    # ``_town_hunt_target`` (its cell) is set, so every reset of the cell ends it.
    _town_hunt_commit: tuple[int, int] | None = None

    def _town_hunt_order(
        self, snapshot: Snapshot, targets: list[MonsterState]
    ) -> list[MonsterState]:
        """``targets`` with the monster the hunt walks to kept first.

        The hunt re-picked the nearest visible monster on every board, so a
        target that left sight on one step was traded for another and the
        next step went back: n1-b life-389 (2026-11-13 14:09, Outpost) walked
        '8' at (24,59) toward a sleeping urchin at (9,62) and '2' at (23,59),
        where the urchin was out of sight, toward a sleeping mercenary at
        (40,57), for 400+ boards.  The kept monster stays first until it is
        killed or out of sight (the last-known walk below then goes to its
        cell, an empty list here), unreachable, or no longer a target; a
        monster beside the player is still fought first.
        """
        committed = self._town_hunt_commit if self._town_hunt_target is not None else None
        if committed is None:
            return targets
        here = snapshot.player.position
        if any(here.distance_to(monster.position) <= 1 for monster in targets):
            return targets
        kept = [monster for monster in targets if (monster.index, monster.race_id) == committed]
        if kept:
            return kept + [monster for monster in targets if monster is not kept[0]]
        if any((monster.index, monster.race_id) == committed
               for monster in snapshot.visible_monsters):
            # In sight but no longer a target (a pet, or no longer beatable).
            self._town_hunt_commit = None
            return targets
        return []

    def _town_friendly_blow_offered(self, target, key: str) -> str:
        """The town hunt's blow at a friendly ``target`` (``key``), offered to the executor."""
        self._offer_execution(
            key, producer="survival",
            work_id=f"town-monster:{target.index}:{target.race_id}",
            next_step="town-monster.attack-friendly",
            arguments=(target.index, target.race_id),
            expected_effect="monster-removed",
        )
        return key

    def _town_hunt_adjacent_strike(self, snapshot: Snapshot) -> str | None:
        """The ladder's melee rung's answer to the hostiles beside the player.

        The same call as ladder_combat's rung 2 (``combat_answer.adjacent_attack``,
        its survival blow and its chase completion), on the hostiles the hunt
        fights: every adjacent visible non-pet hostile but what disenchants the
        gear (owner 2026-11-05).  None (fear refusing the blow with no other
        answer) leaves the board to the caller, as the rung leaves it below.
        """
        here = snapshot.player.position
        adjacent = disenchant_avoid.not_avoided(self, snapshot, [
            monster for monster in snapshot.visible_monsters
            if monster.hostile and not monster.pet
            and here.distance_to(monster.position) <= 1
        ])
        answer = combat_answer.adjacent_attack(
            self, snapshot, adjacent, "melee",
            blow=lambda target: self._town_producer_entry(
                "_direction_key#2",
                partial(combat_answer.direct_blow, self, snapshot, target),
                family="survival"),
            on_engage=lambda: self._complete_claim_goal(
                "closed-to-melee", owners=CLAIM_MONSTER_CHASE_OWNERS,
                monsters={(monster.index, monster.race_id) for monster in adjacent},
            ))
        return None if answer is None else answer.key

    @claims(ClaimOwner.SURVIVAL)
    def _town_kill_mob_key(
        self, snapshot: Snapshot, *, strike_adjacent: bool = False
    ) -> str | None:
        """Approach and kill every visible town monster except the player's pets.

        A direction key merely swaps places with a friendly in Hengband's
        ``exe_movement``.  The alter command instead reaches ``do_cmd_attack``
        through ``exe_alter``; a normal Warrior then receives the friendly-fire
        confirmation, answered inline by the trailing ``y``.

        A hostile beside the player is left to the ladder's melee rung; with
        ``strike_adjacent`` (a walk's caller, ``_town_clear_traveler_key``,
        that answers before that rung) the rung's own answer is given here.
        """
        if not snapshot.in_town or snapshot.dungeon_level != 0:
            self._town_hunt_target = None
            self._offer_execution_no_step(
                producer="survival", work_id="town-kill-mob",
                cause="outside-town",
            )
            return None
        # Supplier travel calls this global hunt before emitting its route.
        # Starvation must keep that route, even when the hunt remembers a
        # monster outside sight. Preserve the hunt for after feeding; actual
        # route blockers can still be attacked by movement, and the earlier
        # emergency ladder handles threats that kill before starvation.
        if snapshot.player.hungry and self._find_edible(snapshot) is None:
            self._offer_execution_no_step(
                producer="survival", work_id="town-kill-mob",
                cause="food-survival-owns-route",
            )
            return None
        player = snapshot.player
        # An AQUATIC race cannot leave water (monster-info.cpp
        # monster_can_enter_terrain), so walking to one the player is not
        # adjacent to never catches it while the errands starve (#71).  An
        # adjacent one is still fought; nothing remembers its cell, so the
        # last-known walk below never follows it either.
        # USER DECISION 2026-10-31 (D32): 「勝てない時は攻撃しない」 -- a
        # friendly the character cannot defeat is neither attacked nor
        # approached (Farmer Maggot killed n1-c life 34 and n1-b life 268 in
        # town after this hunt angered him and then re-approached him between
        # flee steps).  An angered one is still answered by the survival
        # rungs when it attacks; this hunt only stops chasing it.
        # USER DECISION 2026-10-31 (死2): 「本当に物資がなく、街の敵にも勝てない
        # くらい弱いなら…諦めて戦闘を試みる」 -- the same holds for a hostile
        # town monster: the hunt never walks toward one this character cannot
        # defeat (n1-c lives 050, 053, 056 approached a Scruffy-looking horse
        # or a Battle-scarred veteran between flee steps until they died).
        unbeatable = {
            monster.index for monster in snapshot.visible_monsters
            if self._town_monster_unbeatable(snapshot, monster)
        }
        targets = sorted(
            (
                monster for monster in snapshot.visible_monsters
                if not monster.pet
                and (
                    player.position.distance_to(monster.position) <= 1
                    or "AQUATIC" not in getattr(
                        self._monrace_knowledge.get(monster.race_id), "flags", ()
                    )
                )
                and monster.index not in unbeatable
            ),
            key=lambda monster: monster.distance,
        )
        if any(
            monster.hostile
            and player.position.distance_to(monster.position) <= 1
            and monster.index in unbeatable
            for monster in snapshot.visible_monsters
        ):
            # An angered one beside the player is attacking: the survival
            # rungs answer it, not a hunt for another monster.
            self._offer_execution_no_step(
                producer="survival", work_id="town-kill-mob",
                cause="unbeatable-attacker-delegated",
            )
            return None
        # For the town hold (S2b.1b): the last-known cell this producer may be
        # walking to, before the loop below overwrites it.
        last_known = self._town_hunt_target
        targets = self._town_hunt_order(snapshot, targets)
        for target in targets:
            self._town_hunt_target = target.position
            if player.position.distance_to(target.position) <= 1:
                # S2b.1b round 2, for the town hold: acting on a monster in sight
                # again -- the friendly-fire attack here, or the ordinary
                # adjacent melee this ``None`` hands to -- ends the walk to
                # where one was last seen, as the approach below does.
                self._release_claim_goal(
                    "last-known-reacquired", last_known,
                    owners=(ClaimOwner.SURVIVAL,),
                )
                # The early return above keeps this in town: dungeon id 0.
                if target.friendly and self._can_fight_in_dungeon(0):
                    # The friendly blow ('+' and the confirm) leaves by the blow exit
                    # (combat_answer.armed_blow_key): the re-arm first while a digger is in hand.
                    return combat_answer.armed_blow_key(
                        self, snapshot, target, "town:kill-mob-friendly",
                        blow=lambda struck: self._town_friendly_blow_offered(
                            struck, "+" + self._direction_key(player.position, struck.position) + "y"))
                if strike_adjacent:
                    strike = self._town_hunt_adjacent_strike(snapshot)
                    if strike is not None:
                        return strike
                # Preserve the ordinary adjacent-hostile melee path and reason.
                self._offer_execution_no_step(
                    producer="survival",
                    work_id=f"town-monster:{target.index}:{target.race_id}",
                    cause="adjacent-hostile-melee-delegated",
                )
                return None
            step = self._nearest_goal_step(
                snapshot,
                lambda grid, target=target: grid.position.distance_to(target.position) <= 1,
            )
            if step is not None:
                # S2b.1b, for the town hold: a monster in sight again ends the walk
                # to where one was last seen (its separate ``last-known``
                # Reach claim, rev 9.3 R5).
                self._release_claim_goal(
                    "last-known-reacquired", last_known,
                    owners=(ClaimOwner.SURVIVAL,),
                )
                self.last_reason = "town:kill-mob-approach"
                self._town_hunt_commit = (target.index, target.race_id)
                self._declare_monster((target.index, target.race_id))
                key = self._step_toward(snapshot, step)
                if key is not None:
                    self._offer_execution(
                        key, producer="survival",
                        work_id=f"town-monster:{target.index}:{target.race_id}",
                        next_step="town-monster.approach",
                        arguments=(target.index, target.race_id),
                        expected_effect="monster-adjacent",
                    )
                else:
                    self._offer_execution_no_step(
                        producer="survival", work_id="town-kill-mob",
                        cause="approach-step-unavailable",
                    )
                return key
        if self._town_hunt_target is not None:
            # S2b.1b, for the town hold: this producer chases only what it sees.  A
            # chased monster still perceived by detection alone is not
            # ``target-lost`` at the exit, yet the chase of its identity ends
            # here; the walk below is the separate ``last-known`` claim.
            self._release_claim_goal(
                "target-out-of-sight",
                owners=(ClaimOwner.SURVIVAL,),
                monsters={
                    (monster.index, monster.race_id)
                    for monster in snapshot.detected_monsters
                },
            )
            # Rev 9.3 (R5): the chased monster left perception.  Its identity
            # claim is released at the exit (``target-lost``); this walk to
            # where it was last seen is a separate Reach claim, noted
            # ``last-known``, closed here when it arrives or is given up.
            if player.position.distance_to(self._town_hunt_target) <= 1:
                self._complete_claim_goal(
                    "last-known-reached", self._town_hunt_target,
                    owners=(ClaimOwner.SURVIVAL,),
                )
                self._town_hunt_target = None
                self._offer_execution_done(
                    producer="survival", work_id="town-monster:last-known",
                    evidence="last-known-reached",
                )
                return None
            step = self._nearest_goal_step(
                snapshot,
                lambda grid: grid.position.distance_to(
                    self._town_hunt_target
                ) <= 1,
            )
            if step is not None:
                self.last_reason = "town:kill-mob-approach"
                self._declare_reach(self._town_hunt_target)
                key = self._step_toward(snapshot, step)
                if key is not None:
                    self._offer_execution(
                        key, producer="survival",
                        work_id="town-monster:last-known",
                        next_step="town-monster.approach-last-known",
                        arguments=(self._town_hunt_target.y,
                                   self._town_hunt_target.x),
                        expected_effect="last-known-reached",
                    )
                else:
                    self._offer_execution_no_step(
                        producer="survival", work_id="town-monster:last-known",
                        cause="last-known-step-unavailable",
                    )
                return key
            self._release_claim_goal(
                "last-known-unreachable", self._town_hunt_target,
                owners=(ClaimOwner.SURVIVAL,),
            )
            self._town_hunt_target = None
        self._offer_execution_no_step(
            producer="survival", work_id="town-kill-mob",
            cause="no-target-or-last-known-unreachable",
        )
        return None

    def _town_cancel_unsafe_recall_key(self, snapshot: Snapshot) -> str | None:
        if not snapshot.in_town or not snapshot.player.recalling:
            return None
        pending_destination = (
            self._pending_recall_dungeon_id
            if self._pending_recall_dungeon_id is not None
            else snapshot.recall_dungeon_id
        )
        active_destination = self._active_dungeon_target()
        destination_changed = (
            pending_destination != active_destination
            and self._recall_selection_key(snapshot, active_destination) is not None
            and self._recall_destination_safe(snapshot, active_destination)
        )
        blocks_teleport = self._teleport_blocked_by_equipment(snapshot)
        unready_blockers = self._recall_unready_blockers(
            snapshot, pending_destination
        )
        if (
            self._startup_town_recall
            and not destination_changed
            and not blocks_teleport
        ):
            # On attach, catalog/deposit/pack readiness is reconstructed over
            # subsequent observations and is not grounds to cancel a recall
            # that Hengband already owns.  Wrong destination and NO_TELE are
            # observable hard hazards, so they retain normal cancellation.
            return None
        if (
            self._emergency_recall_sanctioned
            and not destination_changed
            and not blocks_teleport
        ):
            return None
        if not destination_changed and not blocks_teleport and not unready_blockers:
            return None
        if not destination_changed and not blocks_teleport and not self._departure_refusals(
            self._recall_departure_board(snapshot),
            snapshot.dungeon_recall_depths.get(pending_destination, 0),
        ):
            # A recall still authorised by every departure leaf cannot safely
            # be cancelled for a contradictory duplicate readiness predicate.
            self._town_blocked_reason = "recall-readiness-contradiction"
            self.last_reason = "town:blocked:recall-readiness-contradiction"
            return self._town_blocked_key(snapshot)
        recall = self._find_recall_scroll(snapshot)
        if recall is None:
            return None
        if destination_changed or blocks_teleport:
            self._emergency_recall_sanctioned = False
        if destination_changed:
            self._pending_recall_dungeon_id = None
            self.last_reason = "town:cancel-wrong-recall-destination"
        elif blocks_teleport:
            self.last_reason = "town:cancel-unsafe-recall"
        else:
            self.last_reason = "town:cancel-unready-recall"
            # Class bound: the town read point will not read again this
            # visit (see _town_special_key), so read/cancel cannot alternate.
            self._town_visit_unready_recall_cancelled = True
        self._release_claim_goal(
            "cancelled", owners=("departure",), kinds=("Observe",),
            sources=("floor-change",),
        )
        key = self._read_key(snapshot, recall)
        self._offer_execution(
            key, producer="departure", work_id="town:cancel-recall",
            next_step="recall.cancel.send",
            arguments=(recall.slot,), expected_effect="recall-cancelled",
        )
        return key

    @claims(ClaimOwner.CURSE_ENCHANT)
    def _town_remove_curse_key(self, snapshot: Snapshot) -> str | None:
        """Read a Remove Curse scroll during town prep when a cursed item is worn,
        so it can be swapped/upgraded and its penalties lifted before diving."""
        if (snapshot.in_town and self._defer_town_errand(
                "curse-enchant", "remove-curse")):
            return None
        if not snapshot.in_town or not self._has_cursed_equipment(snapshot):
            self._offer_execution_no_step(
                producer="curse-enchant", work_id="remove-curse",
                cause="no-town-curse-work",
            )
            return None
        player = snapshot.player
        if player.blind or player.confused:
            self._offer_execution_no_step(
                producer="curse-enchant", work_id="remove-curse",
                cause="cannot-read-scroll",
            )
            return None
        scroll = self._usable_remove_curse_scroll(snapshot)
        if scroll is None:
            self._offer_execution_no_step(
                producer="curse-enchant", work_id="remove-curse",
                cause="no-remove-curse-scroll",
            )
            return None
        targets = [item for item in snapshot.equipment if item.is_cursed
                   and self._item_signature(item) not in getattr(self, "_permanent_cursed_items", ())]
        cursed = next((item for item in targets if self._curse_unremovable(item)),
                      next(iter(targets), None))
        if cursed is None:
            self._offer_execution_no_step(
                producer="curse-enchant", work_id="remove-curse",
                cause="cursed-item-unavailable",
            )
            return None
        self._remove_curse_watch = (
            self._item_signature(cursed),
            scroll.sval,
            sum(
                item.count for item in snapshot.inventory
                if item.is_scroll and item.aware and item.sval == scroll.sval
            ),
        )
        self._star_remove_curse_reserve_withdraw_pending = False
        self.last_reason = "town:remove-curse"
        key = self._read_key(snapshot, scroll)
        self._offer_execution(
            key, producer="curse-enchant", work_id="remove-curse",
            next_step="curse.remove.send",
            arguments=(self._item_signature(cursed), scroll.sval),
            expected_effect="equipped-curse-removed",
        )
        return key

    def _random_teleport_suppression_pending(self, snapshot: Snapshot) -> tuple:
        """The catalogued items the suppression producer would inscribe."""
        # choose_key normally performs this synchronization before dispatch,
        # but keeping the action self-contained ensures its catalog predicate
        # is evaluated against this exact observation.
        self._refresh_carried_equipment_catalog(snapshot)
        preparation = self._prepare_equipment_optimization(snapshot)
        selected_ids = self._equipment_preparation_selected_ids(preparation)
        # Only a wielded item teleports (player-status-flags.cpp
        # update_curses walks INVEN_WIELDING_SLOTS), so a Home item is worth
        # taking out to inscribe only when the loadout will wear it.  An
        # unselected one would be taken and put straight back by the spare
        # gear rule (spare_gear.note_taken, owner 2026-11-04), every visit
        # (n1-b life-338 2026-11-07 21:52, owner-retired-burst).
        return tuple(
            owned
            for owned in self._equipment_catalog.items
            if self._needs_random_teleport_suppression(owned, selected_ids)
            and (owned.origin != "home" or owned.id in selected_ids)
        )

    def _random_teleport_suppression_target(self, snapshot: Snapshot):
        """The first (owned, action) a suppression producer can emit, or None."""
        pending = self._random_teleport_suppression_pending(snapshot)
        targets = (
            (owned, self._random_teleport_suppression_producer_action(
                snapshot, owned
            ))
            for origin in ("pack", "equipped", "home")
            for owned in pending
            if owned.origin == origin
        )
        return next(
            ((owned, action) for owned, action in targets if action is not None),
            None,
        )

    def _random_teleport_inscription_comes_first(self, snapshot: Snapshot) -> bool:
        """A pending random-teleport inscription answers before an earlier
        rung walks.

        A store page leaves for that inscription before anything else
        (_shop_core), so a rung that walks back into the store repeats the
        leave and neither is ever done: the pack pass (n1-a life-474 2026-11-03
        21:30, Magic Shop x4, owner-retired-burst) and the Magic-Eater staff
        sequence (n1-c life-127 2026-11-04 07:36, no-progress:buy twice).
        """
        if snapshot.store is not None:
            return False
        target = self._random_teleport_suppression_target(snapshot)
        return target is not None and target[1][0] == "key"

    @claims(ClaimOwner.EQUIPMENT_TXN)
    def _town_random_teleport_suppression_key(
        self, snapshot: Snapshot
    ) -> str | None:
        """Suppress visible or still-hidden random teleport before equipping."""
        if not snapshot.in_town:
            self._offer_execution_no_step(
                producer="equipment-txn", work_id="suppress-random-teleport",
                cause="outside-town",
            )
            return None

        actionable = self._random_teleport_suppression_target(snapshot)
        if actionable is not None:
            owned, (action_kind, action_value) = actionable
            if action_kind == "key":
                key = action_value
                if snapshot.store is not None:
                    self.last_reason = "equipment:leave-store-to-suppress-random-teleport"
                    self._offer_execution(
                        key, producer="equipment-txn",
                        work_id="suppress-random-teleport",
                        next_step="store.leave-for-teleport-suppression",
                        expected_effect="store-exited",
                    )
                    return key
                self.last_reason = (
                    "equipment:suppress-random-teleport"
                    if owned.origin == "pack"
                    else "equipment:suppress-equipped-random-teleport"
                )
                self._offer_execution(
                    key, producer="equipment-txn",
                    work_id="suppress-random-teleport",
                    next_step="equipment.inscribe-teleport-suppression",
                    arguments=(equipment_identity(owned.item),),
                    expected_effect="random-teleport-suppressed",
                    continuation="equipment.suppression.observe",
                )
                return key

            home_owned = owned
            home_signature = action_value
            # A deferral made for another purpose no longer refuses this take
            # (suppression_take.deferral_refuses): lift it for the take's one
            # retry, or the Home latches drop the deferred pending take.
            suppression_take.release_for_take(self, home_signature)
            # The completed ~9 catalogue owns the identity and shelf ordinal.
            # Arm the ordinary derived-address withdrawal only outside; its
            # entrance path owns visit bounds, posting, page arithmetic, the
            # take command, and the exit.
            self._home_pending_item = home_signature
            self._home_random_teleport_withdrawal = self._home_pending_item
            self._offer_execution(
                None, producer="equipment-txn",
                work_id="suppress-random-teleport:home",
                next_step="home.withdraw-for-teleport-suppression",
                arguments=(self._home_pending_item,),
                expected_effect="item-withdrawn",
            )
            return None
        latched = self._home_random_teleport_withdrawal
        if (
            latched is not None
            and snapshot.store is None
            and self._home_atomic_withdraw_pending is None
            and not any(
                owned.origin == "home" and self._item_signature(owned.item) == latched
                for owned in self._random_teleport_suppression_pending(snapshot)
            )
        ):
            # A Home take this producer armed for an item it no longer
            # targets (the loadout stopped selecting it, or it was armed
            # before only worn items were targets) is released here, before
            # the entrance composes it.
            if same_memory(self._home_pending_item, latched):
                self._home_pending_item = None
                self._home_pending_slot = None
            self._home_random_teleport_withdrawal = None
        self._offer_execution_no_step(
            producer="equipment-txn", work_id="suppress-random-teleport",
            cause="no-suppression-target",
        )
        return None

    def _observe_town_equipment_work(self, snapshot: Snapshot) -> None:
        """The inscription owner closes only its named item's observed effect."""
        register = hold_claims(self)
        if register is None:
            return
        for claim in (register.current, *register.suspended):
            declaration = getattr(claim, "execution", None)
            if (claim is None or not claim.is_open
                    or claim.owner.value != "equipment-txn"
                    or declaration is None or declaration.state != "awaiting"
                    or declaration.work_id != "suppress-random-teleport"
                    or declaration.expected_effect != "random-teleport-suppressed"
                    or len(declaration.arguments) != 1):
                continue
            identity = declaration.arguments[0]
            if any(self._suppression_target_matches(item, identity)
                   and "." in item.inscription
                   for item in (*snapshot.inventory, *snapshot.equipment)):
                if claim is register.current:
                    register.complete("random-teleport-suppressed")
                else:
                    register.close_suspended(claim.claim_id, "complete",
                        "random-teleport-suppressed")

    def _suppression_target_matches(self, item, identity) -> bool:
        if isinstance(identity, str):
            return equipment_identity(item) == identity
        # Compatibility with already posted pre-batch-3 declarations: the
        # emitter decorates the name when the inscription is observed.
        return self._sale_item_identity(item) == tuple(identity)

    def _town_cycle_detected(self) -> bool:
        """A full window of town decisions collapsing to a handful of distinct
        (reason, position) signatures with no progress is a repetition cycle,
        whatever subsystem drives it."""
        history = self._town_signature_history
        recent = list(history)[-TOWN_FAST_TRAVEL_WINDOW:]
        travel_rows = [row for row in recent if "travel" in row[0]]
        if (
            len(recent) == TOWN_FAST_TRAVEL_WINDOW
            and len(travel_rows) >= TOWN_FAST_TRAVEL_MIN_ROWS
            and len({(row[1], row[2]) for row in travel_rows})
            <= TOWN_FAST_TRAVEL_MAX_POSITIONS
        ):
            # A failed native-travel command is not repaired by clearing generic
            # shopping state.  Escalate this first observed fast cycle directly
            # to the existing visible town stop instead of waiting for a second
            # 48-decision cycle.
            self._town_cycle_breaks = max(
                self._town_cycle_breaks, TOWN_CYCLE_BREAK_LIMIT - 1
            )
            return True
        if len(history) < TOWN_CYCLE_WINDOW:
            return False
        return len(set(history)) <= TOWN_CYCLE_MAX_DISTINCT

    def _break_town_cycle(self, snapshot: Snapshot) -> None:
        """Cut every fuel line the known cycle shapes run on. Latching all the
        stores sends the errand router to its no-store path (the departure
        gates take over); the session/disposal/travel resets kill the other
        observed drivers. The latches expire on the normal STORE_RETRY_TURNS
        schedule, so a later town visit shops normally again."""
        # This repair starts a fresh observation epoch.  In particular, a
        # wander-limit detection may leave the generic no-progress count at 60;
        # carrying that debt forward makes 36 legitimate entrance-walk steps
        # look like a second cycle and stops the bot before it can depart.
        self._town_signature_history.clear()
        self._town_no_progress_count = 0
        self._town_wander_streak = 0
        ledger = self._supply_ledger(snapshot, self._planned_depth())
        shortages = (
            self._ledger_departure_shortages(ledger)
            if self._last_return_trigger in {
                "recall-low",
                "teleport-low",
                "cure-low",
                "next-depth-kit",
                "escape-kit-empty",
            }
            else []
        )
        preserved_stores = {
            store
            for status in shortages
            if status.obtainable
            for store in status.stores
        }
        attempted_stores = dict(self._town_store_attempted)
        self._town_store_attempted.clear()
        try:
            departure_needs = [
                need
                for need in self._departure_blocking_town_needs(snapshot)
                if self._town_need_supplier_reachable(snapshot, need)
            ]
        finally:
            self._town_store_attempted.update(attempted_stores)
        preserved_stores.update(need.store_type for need in departure_needs)
        for store_type in range(STORE_BOOK + 1):
            if store_type in preserved_stores:
                self._town_store_attempted.pop(store_type, None)
            else:
                self._set_town_store_attempted(
                    store_type,
                    snapshot.turn,
                    "repetition-preserve-exhausted-store",
                    if_absent=True,
                )
        self._abandon_blocked_equipment_transaction(snapshot)
        self._clear_pending_disposal()
        self._close_store_visit("abandoned-with-restore")
        self._shopping_stuck = True
        self._release_town_travel_claim("town-travel:abandoned-with-restore")
        self._town_travel_state = None
        self._town_travel_fallback = None
        # A cycle can begin only after the ordinary departure route has already
        # spent/expired its navigation-ledger budget.  The repair is a fresh
        # observation epoch, so re-arm the entrance as well as clearing the
        # store/native-travel state; otherwise the forced repetition owner has
        # no selectable goal and can only WAIT forever.
        self._nav_ledger.reset()
        self._town_restock_wait_until = None
        # Cycle recovery must obey the same detection admission as exhaustion.
        if (
            (self._fundraising_mode is None
             and snapshot.player.gold < FUNDRAISING_START_GOLD
             # Owner 2026-11-25 「帰還の深さ50F以上なら潜る」: no poverty set from 50F.
             and not fundraising_route.dives(self, snapshot, fundraising_route.POVERTY)
             # Nor while the stay's mining runs could not wield (unwieldable_digger).
             and not unwieldable_digger.refuses(self))
            or self._fundraising_mode == "prepare"
            or (self._fundraising_mode == "mine"
                and not self._fundraising_departure_ready(snapshot))
            or (self._fundraising_mode == "scavenge"
                and not self._scavenge_allowed(snapshot))
        ):
            detection_store = self._settle_fundraising_detection(snapshot)
            if detection_store is not None:
                preserved_stores.add(detection_store)
                departure_needs = [
                    need for need in self._departure_blocking_town_needs(snapshot)
                    if self._town_need_supplier_reachable(snapshot, need)
                ]
        # After a cycle the goal is DEPARTURE, not errands: without this, a
        # restock-retry path starts a fresh in-town wait, un-latches the very
        # stores above when it expires, and the cycle resumes.
        self._town_restock_suppressed = not preserved_stores
        self._town_suppression_claim_stores.update(preserved_stores)
        self._town_errand_plan = (
            self._build_town_errand_plan(snapshot, departure_needs)
            if departure_needs
            else (
                TownErrandPlan(sorted(preserved_stores))
                if preserved_stores
                else None
            )
        )

    def _town_blocked_store_context(self, snapshot: Snapshot) -> bool:
        here = snapshot.grid_at(snapshot.player.position)
        return snapshot.store is not None or (
            self._last_snapshot_was_store
            and here is not None
            and here.is_store
        )

    def _town_blocked_entrance_has_composable_operation(
        self, snapshot: Snapshot
    ) -> bool:
        """Yield a blocked entrance when its owner can compose a Home take."""
        if snapshot.store is not None or not self._home_knowledge_current:
            return False
        here = snapshot.grid_at(snapshot.player.position)
        if here is None or here.store_number != STORE_HOME or not self._home_page_size:
            return False
        if (
            self._shopping_approach_store_type != STORE_HOME
            or self._home_atomic_withdraw_pending is not None
        ):
            return False
        addressable = tuple(
            item
            for index, item in enumerate(self._home_knowledge_items)
            if index < self._home_knowledge_valid_before
        )
        session = self._equipment_transaction_session
        action = session.current_action if session is not None else None
        if action is not None and action.kind == "withdraw":
            return any(
                item.is_equipment
                and equipment_identity(item) == action.item_identity
                for item in addressable
            )
        requested = self._bound_home_take_signatures(posted=False)
        return any(self._item_signature(item) in requested for item in addressable)

    def _departure_minimum(self, snapshot: Snapshot, depth: int) -> dict:
        """Read the HARD leaves only; missing evidence is never permission.

        No optimizer, catalogue scan, observer or state normalization runs here.
        """
        # The supply leaves are the one readiness table's, at its one depth
        # (departure_readiness): the ordinary gate's verdicts.  ``depth`` (the
        # landing) is the depth gates' only.  The minimum re-read every supply
        # at the landing as well, and kept a recall count of its own: a target
        # the purchases never followed stopped the town end with the ordinary
        # gate satisfied (n1-a life-512, n1-c life-203 11-12).
        supply = readiness_table(self, snapshot, pure=True)

        checks = {
            "recall_departure_ready": lambda: supply.met("recall_departure_ready"),
            "food_ready": lambda: supply.met("food_ready"),
            "light_ready": lambda: supply.met("light_ready"),
            "cure_critical_ready": lambda: supply.met("cure_critical_ready"),
            "teleport_ready": lambda: supply.met("teleport_ready"),
            "identify_staff_ready": lambda: supply.met("identify_staff_ready"),
            "remove_curse_ready": lambda: supply.met("remove_curse_ready"),
            "teleport_items_safe": lambda: not self._teleport_blocked_by_equipment(
                snapshot),
            "temporary_status_clear": lambda: self._temporary_status_clear(snapshot),
            "hp_full": lambda: snapshot.player.max_hp > 0
                and snapshot.player.hp >= snapshot.player.max_hp,
            "mp_full": lambda: snapshot.player.max_mp >= 0
                and snapshot.player.mp >= snapshot.player.max_mp,
            "combat_weapon_ready": lambda: self._combat_weapon_ready(snapshot)
                and self._equipped_digging_tool(snapshot) is None,
            # Owner 2026-11-22 「城の50Fに帰還してすぐ38〜42Fへ登る」 (deep_climb.departure_gaps).
            "depth_abilities": lambda: depth >= 1
                and not deep_climb.departure_gaps(self, snapshot, depth),
            "inventory_weight_ready": lambda: (
                None if self._inventory_weight_limit(snapshot) is None
                else not self._inventory_overweight(snapshot)),
            "equipment_observed": lambda: snapshot.equipment_observed,
            "home_atomic_withdraw_clear": lambda: self._home_atomic_withdraw_pending is None
                and self._home_atomic_deposit_pending is None,
            "store_transfer_clear": lambda: self._store_buy_inflight is None
                and self._batch_sell_pending is None and (
                    self._store_visit is None or not self._store_visit.operation_posted
                    or self._store_visit.operation_effect_observed),
            "equipment_transfer_clear": lambda: not (
                self._equipment_transaction_session
                or self._equipment_transaction_owned_items
                or self._equipment_transaction_restoring
                or self._equipment_transaction_restore_remainder
                or self._equipment_transaction_restore_terminal
                or self._equipment_transaction_posted_catalog_update is not None
                or (self._morivant_full_identify is not None
                    and self._morivant_full_identify.temporary_deposits)),
            "free_pack_slots_ready": lambda: PACK_CAPACITY - len(snapshot.inventory) >= 1,
        }
        values = {}
        for name, predicate in checks.items():
            try:
                value = predicate()
                values[name] = None if value is None else bool(value)
            except (AttributeError, TypeError, ValueError):
                values[name] = None
        # MAINTAINABILITY.md rule 2 (n1-a life-545 2026-11-27): the minimum holds a top-up
        # leaf to its adequacy, not to the target the ordinary gate and the purchases keep.
        for name in departure_leaf_classes.adequate_top_ups(
                self, snapshot, tuple(name for name, value in values.items()
                                      if value is not True)):
            values[name] = True
        failed = [name for name, value in values.items() if value is not True]
        return {"values": values, "failed": failed,
                "unknown": [name for name, value in values.items() if value is None],
                "holds": not failed}

    def _record_visit_departure(self, snapshot, cause, minimum, outcome, method, depth, closed_work):
        free = PACK_CAPACITY - len(snapshot.inventory)
        self._record_departure_event(snapshot, {
            "cause": cause,
            "class": "H" if outcome == "hard_stop" else "V", "outcome": outcome,
            "minimum": minimum,
            "closed_work_under_five": [cause] if free < MIN_FREE_PACK_SLOTS else [],
            "closed_work": closed_work,
            "entry_method": method, "destination_depth": depth,
            "worn_kit_ids": [equipment_identity(item) for item in snapshot.equipment],
        })
        print(f"<keep-running> {outcome} cause={cause} free={free} method={method}", flush=True)

    def _record_departure_event(self, snapshot, fields):
        """One row of keep-running-events.jsonl: the free slots and the visit's shed beside
        ``fields``.  Its writers: the visit's forced end above, and every dive's first board
        (departure_shed ``record_dive_start``)."""
        record = {
            "time": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "process_session_id": f"{os.getpid()}:{self._calibration_session_id}",
            "build": os.environ.get("HENGBOT_BUILD_VERSION", __version__),
            "turn": snapshot.turn, "character_level": snapshot.player.level,
            "visit_epoch": self._town_visit_epoch,
            "free_pack_slots": PACK_CAPACITY - len(snapshot.inventory),
            "shed": departure_shed.visit_shed(self), **fields,
        }
        path = runtime_path("keep-running-events.jsonl")
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")
            stream.flush()

    def _release_lost_visit_departure(self, snapshot: Snapshot) -> bool:
        """Hand a committed departure whose minimum no longer holds back.

        Owner rule (2026-10-31): a departure condition that fails after the
        commit (HP lost in a town fight, a flask broken) must be satisfied
        again by the ordinary owners instead of waiting under the repetition
        latch.  The same minimum force_visit_departure committed on is
        re-evaluated.  The released cause is forgotten (``_visit_departure_recorded``): once the
        owners have satisfied the minimum again, the town end commits the same departure again,
        and with it still unmet it ends visibly as before (the mine, fallback or hard-stop
        branches).  A re-commit needs the minimum to hold and a release needs it to fail, so each
        round follows a change of the board.  n1-d life-014 2026-12-19 19:15:56-58: committed
        (top-up-adequate), released when the optimizer opened a Home deposit session
        (equipment_transfer_clear), identified, rested and deposited, then the recorded cause refused
        the departure and the supply stock-out rung stopped under departure-unsatisfiable.
        """
        if not (snapshot.in_town and self._visit_departure_committed
                and not snapshot.player.recalling):
            return False
        _minimum, _destination, depth = self._visit_departure_minimum(snapshot)
        if not self._departure_refusals(snapshot, depth):
            return False
        self._visit_departure_recorded.discard(self._visit_departure_committed)
        self._visit_departure_committed = None
        if self._town_blocked_reason == "repetition":
            self._town_blocked_reason = None
        return True

    def _departure_refusals(self, snapshot: Snapshot, depth: int) -> tuple[str, ...]:
        """The leaves that refuse this board's departure: the one answer every reader of "may this
        character depart / is this recall still good" reads (MAINTAINABILITY.md rule 3).

        A departure the town end committed (``_visit_departure_committed``: the forced departure,
        the waivable departure of departure_leaf_classes) is held to what it was committed on, the
        departure minimum at ``depth`` (``_departure_minimum``: TOP_UP leaves at their adequacy
        line, the weight's waiver from overweight_departure); the leaves it waived
        (``departure_block.town_end_waived``, the OPTIONAL ones such as the better loadout) are not
        asked again.  Any other departure is the read point's full conjunct map
        (``_recall_town_departure_conjuncts``).  n1-a life-545 2026-11-28 09:34: the recall the
        forced departure read was cancelled as unready because the canceller asked the full map
        (the better loadout waiting on a pack slot), and the read point then stopped under
        town:blocked:recall-readiness-contradiction.
        """
        if self._visit_departure_committed:
            return tuple(self._departure_minimum(snapshot, depth)["failed"])
        return tuple(name for name, value in
                     self._recall_town_departure_conjuncts(snapshot).items() if not value)

    def _repetition_walk_in_open(self, snapshot: Snapshot) -> bool:
        """Whether the repetition remedy's walk-in enters the active dungeon on this board: the
        descent is open, a committed departure's minimum holds at the entrance depth
        (``_departure_refusals``), and the town-to-dungeon boundary admits the entry
        (``_dungeon_entry_allowed``).  The one answer for both the entry on the entrance and the
        route toward it."""
        depth = self._dungeon_entry_depth(snapshot, self._active_dungeon_target(), via_recall=False)
        return (not self._descent_is_blocked(snapshot)
                and (not self._visit_departure_committed
                     or not self._departure_refusals(snapshot, depth))
                and self._dungeon_entry_allowed(
                    snapshot, via_recall=False, minimum=bool(self._visit_departure_committed),
                    destination_depth=depth))

    def _visit_departure_minimum(self, snapshot: Snapshot) -> tuple[dict, str | None, int]:
        """The departure minimum at the visit's own landing, its destination and depth."""
        destination, dungeon = self._town_recall_destination(
            snapshot, guardian_gate=False, safety_gate=False)
        depth = self._dungeon_entry_depth(snapshot, dungeon, via_recall=destination is not None)
        return self._departure_minimum(snapshot, depth), destination, depth

    def force_visit_departure(self, snapshot: Snapshot, cause: str, *,
                              waive_top_ups: bool = False) -> str | None:
        """Close exhausted visit work: depart, or mine once while unmet.

        Owner 2026-11-02 「満たせなければ採掘を1サイクル行い再度トライ。条件
        未達の出発は拒否する。」: the departure leaves only when every
        departure condition holds (town_terminal.verdict_town_end); with a
        condition unmet it starts one mining cycle (town_end_mining) when the
        cycle can start, else the existing fallbacks and the hard stop.
        """
        from hengbot.town_terminal import (
            TOWN_END_STEP_OFF, adopted_set_key, gather_town_end, verdict_town_end)
        if self._visit_departure_committed:
            return self._town_blocked_key(snapshot)
        here = snapshot.grid_at(snapshot.player.position)
        if (snapshot.store is None and here is not None and here.store_number >= 0
                and self._home_catalogue_scan_owed() and self._home_available(snapshot)):
            # The Home list is read before the departure judgement: its
            # outside ``~9`` waits for a board off a store entrance (n1-c
            # life-107 18:38, the visit closed on the Black Market entrance
            # with only the unread Home list unmet).  Step off; the next
            # board reads the list and judges the departure again.
            self._town_blocked_reason = None
            return self._town_entrance_step_off_key(snapshot, TOWN_END_STEP_OFF)
        if cause in self._visit_departure_recorded:
            return None
        # The equipment exchange the Angband gate waits for, refused only by the pack's room:
        # its pack relief, or its named stop (policy_equipment ``_angband_exchange_departure_key``).
        exchange = self._angband_exchange_departure_key(snapshot)
        if exchange is not None or self._town_blocked_reason == ANGBAND_EXCHANGE_PACK_RETAINED:
            return exchange
        minimum, destination, depth = self._visit_departure_minimum(snapshot)
        settlement = (getattr(self, "_owner_retired_progress", None) or {}).get("last_settlement", {})
        closed_work = {"reason": self.last_reason, "blocked_reason": self._town_blocked_reason,
                       "operation_identity": settlement.get("operation_identity")}
        # Mark before calling existing fallback producers, which can themselves
        # resolve a terminal through _town_blocked_key.
        self._visit_departure_recorded.add(cause)
        end = verdict_town_end(gather_town_end(self, snapshot, waive_top_ups=waive_top_ups))
        if end.kind == "adopt":
            # The open set is the town end's 1F cycle (town_end_mining ``adopt``, coordinator
            # 2026-12-15), as the mine verdict's own cycle below.
            return adopted_set_key(self, snapshot, end.conditions)
        if end.kind == "close":
            # Coordinator 2026-12-03 (c): an open mining set never ends in a stop; it is
            # closed for the visit and the verdict read again.
            town_end_mining.close_unfinishable(self, snapshot)
            end = verdict_town_end(replace(
                gather_town_end(self, snapshot, waive_top_ups=waive_top_ups),
                mining_set_open=False, mining_startable=False))
        if end.kind == "mine":
            key = town_end_mining.start(self, snapshot, end.conditions)
            self._town_blocked_reason = None
            self._record_visit_departure(snapshot, cause, minimum, "mining_cycle",
                                         "yeek-income", depth,
                                         {**closed_work, "unmet": list(end.conditions)})
            return key
        if minimum["holds"] and end.kind == "depart":
            self._break_town_cycle(snapshot)
            self._town_blocked_reason = "repetition"
            self._town_cycle_breaks = TOWN_CYCLE_BREAK_LIMIT
            self._visit_departure_committed = cause
            key = self._town_blocked_key(snapshot)
            if key == ENTER_DUNGEON_MACRO:
                depth = self._dungeon_entry_depth(
                    snapshot, self._active_dungeon_target(), via_recall=False)
                minimum = self._departure_minimum(snapshot, depth)
            self._record_visit_departure(snapshot, cause, minimum, "forced_departure",
                                         "walk" if key == ENTER_DUNGEON_MACRO else
                                         "recall" if destination else "walk", depth, closed_work)
            return key
        key = None
        transfer_clear = all(minimum["values"][name] is True for name in (
            "home_atomic_withdraw_clear", "store_transfer_clear", "equipment_transfer_clear"))
        # A visit that closed a mining set it could not complete opens none again
        # (town_end_mining ``closed_unfinishable``).
        transfer_clear = transfer_clear and not town_end_mining.closed_unfinishable(self)
        if transfer_clear and self._supply_stockout_cycles < 3:
            key = self._supply_stockout_mining_key(snapshot)
        if transfer_clear and key is None and self._start_no_safe_destination_fundraising(snapshot, depth):
            self.last_reason = "fundraising:no-safe-destination"
            key = WAIT_KEY
            self._offer_execution(
                key, producer="fundraising", work_id="fundraise:no-safe-destination",
                next_step="fundraising.prepare", expected_effect="fundraising-set-started")
        if key is not None:
            self._town_blocked_reason = None
        self._record_visit_departure(snapshot, cause, minimum,
                                     "fallback" if key is not None else "hard_stop",
                                     "yeek-income" if key is not None else "none", depth, closed_work)
        return key

    def _town_blocked_key(self, snapshot: Snapshot) -> str | None:
        """Leave an open/interleaved store UI before handling a town block.

        A repeated town cycle is recoverable once its shopping fuel lines have
        been cut: own the route to the dungeon entrance until the character is
        out of town.  Treating that case like an unrecoverable block used to
        issue WAIT forever outside a store, so the CLI could only stop the bot.
        The wait or step another blocked reason returns here reaches the
        choose_key exit, where town_blocked_carry keeps only the step off an
        entrance and turns the rest into the block's halt (no key, 2026-11-30).
        """
        # MAINTAINABILITY.md rule 2: a weight halt is no stop while the weight's relief answers
        # (overweight_departure ``blocked_relief``: sell, shed, or depart at no speed lost; the
        # deposit is retried on a later visit).  n1-c life-226 2026-11-29 21:05: 134.4 lb on a
        # 130.0 lb limit (no slowdown), Home's passes spent by the equipment transaction and a
        # scan, stopped on Home's entrance as town:blocked:overweight-home-unreachable.
        relieved = overweight_departure.blocked_relief(self, snapshot)
        if relieved is not overweight_departure.UNANSWERED:
            return relieved
        if self._town_blocked_reason == "repetition":
            # The repetition remedy's departure (committed or not) after the visit's target
            # changed (the staff bought on the Black Market tour after the town end): the
            # Angband-gate exchange answers first (policy_equipment
            # ``_angband_exchange_departure_key``); its refused worn-kit departure is no unnamed
            # town:blocked:repetition.
            exchange = self._angband_exchange_departure_key(snapshot)
            if exchange is not None or self._town_blocked_reason == ANGBAND_EXCHANGE_PACK_RETAINED:
                return exchange
        if (self._town_blocked_reason in VISIT_CLOSABLE_REASONS
                and not self._visit_departure_committed):
            departure = self.force_visit_departure(snapshot, self._town_blocked_reason)
            if departure is not None:
                return departure
        self.last_reason = f"town:blocked:{self._town_blocked_reason}"
        if self._town_blocked_reason == "repetition" and snapshot.store is not None:
            store = snapshot.store
            if self._town_blocked_purchase_is_composable(snapshot):
                # Keep the ordinary two-visit one-shot contract: this page only
                # records the shelf, then the outside entrance page binds the
                # exact purchase before re-entry releases its command tail.
                self._shop_observation = (store, self._decision_sequence)
                self.last_reason = OBSERVE_AND_LEAVE_REASON
                self._offer_execution(
                    LEAVE_STORE_KEY, producer="shop-buy",
                    work_id="shop:blocked-observe-shelf",
                    next_step="store.leave.send",
                    arguments=(store.store_type,),
                    expected_effect="outside-store",
                )
                self._continue_observed_shop(snapshot, LEAVE_STORE_KEY)
            else:
                self._close_store_visit("repetition-block-abandoned")
            return LEAVE_STORE_KEY
        if (
            self._town_blocked_reason is not None
            and self._town_blocked_reason.startswith("equipment-transaction:")
        ):
            blocked_reason = self._town_blocked_reason
            blocked_owner = f"town:blocked:{blocked_reason}"
            if not self._owner_may_select(snapshot, blocked_owner):
                self._town_blocked_reason = None
                return None
            unobserved_withdrawal = blocked_reason.startswith(
                "equipment-transaction:withdraw-item-unobserved:"
            )
            self._abandon_blocked_equipment_transaction(snapshot)
            # Abandoning releases the failed executable plan, but this caller
            # is the terminal owner.  Preserve the cause so the next outside
            # snapshot cannot rebuild the same Home need and enter unowned.
            if unobserved_withdrawal:
                self._town_blocked_reason = blocked_reason
            if snapshot.store is not None:
                self._post_owner_expectation(
                    snapshot, blocked_owner, "store_type", "inventory", "equipment"
                )
                return LEAVE_STORE_KEY
            here = snapshot.grid_at(snapshot.player.position)
            if here is not None and here.is_store:
                neighbors = self._walkable_neighbors(
                    snapshot, snapshot.player.position
                )
                if neighbors:
                    self._post_owner_expectation(
                        snapshot, blocked_owner, "position", "inventory", "equipment"
                    )
                    return self._step_toward(snapshot, neighbors[0])
                self._post_owner_expectation(
                    snapshot, blocked_owner, "position", "inventory", "equipment"
                )
                return "2"
            self._post_owner_expectation(
                snapshot, blocked_owner, "inventory", "equipment", "gold"
            )
            return WAIT_KEY if unobserved_withdrawal else None
        if snapshot.store is None:
            here = snapshot.grid_at(snapshot.player.position)
            if here is not None and here.is_store:
                pending_withdrawals = {
                    signature
                    for signature in (
                        self._home_pending_item,
                        *self._home_pending_batch,
                    )
                    if signature is not None
                }
                home_withdrawal_ready = (
                    self._town_blocked_reason == "repetition"
                    and not self._visit_departure_committed
                    and here.store_number == STORE_HOME
                    and self._home_atomic_withdraw_pending is None
                    and self._home_knowledge_current
                    and bool(pending_withdrawals.intersection(
                        self._item_signature(item)
                        for item in self._home_knowledge_items
                    ))
                )
                if not home_withdrawal_ready:
                    neighbors = self._walkable_neighbors(
                        snapshot, snapshot.player.position
                    )
                    if neighbors:
                        return self._step_toward(snapshot, neighbors[0])
                    # Interleaved main-loop snapshots can omit surrounding town
                    # cells immediately after leaving a store. Still step off the
                    # door instead of sending another ESC into the town command loop.
                    return "2"
        if self._town_blocked_store_context(snapshot):
            return LEAVE_STORE_KEY
        if self._town_blocked_reason == "repetition":
            # The forced departure's walks and legs below (the Tower trip, the Black Market tour's
            # inn leg, the entrance route) answer before the ladder's melee rung, so the hunt's
            # adjacent monster is struck here (``_town_clear_traveler_key``), as on the store
            # approach.  n1-a life-546 (2026-12-13 12:14-12:17): the hunt walked '3' beside a
            # sleeping あてどなくふらつく商人 at (53,74), handed it to the melee rung that this
            # rung outranks, and the tour's inn leg walked '7' back, 300+ boards until stalled
            # (the 2026-11-24 defect again; tests/test_town_mob_home_pingpong_1124_recorded.py
            # TownHuntCallerGuardTest lists every caller that leaves the blow to that rung).
            clear_traveler = self._town_clear_traveler_key(snapshot)
            if clear_traveler is not None:
                return clear_traveler
            if not self._visit_departure_committed:
                required_store = self._next_required_store_type(snapshot)
                if (
                    self._store_visit is not None
                    and not self._store_visit.operation_posted
                    and required_store is not None
                    and self._store_visit.store_type != required_store
                ):
                    # A captured outside snapshot can resume after the store-page
                    # eject above.  Release the abandoned owner before asking the
                    # approach router to bind the store that is required now.
                    self._close_store_visit("repetition-block-abandoned")
                shopping_step = self._shopping_approach_step(
                    snapshot, router_plan_stop=True
                )
                if shopping_step is not None:
                    self.last_reason = "town:repetition-required-shopping"
                    return self._shopping_approach_key(
                        snapshot,
                        shopping_step,
                        "town:repetition-required-shopping",
                    )
            here = snapshot.grid_at(snapshot.player.position)
            # The walk-in is one answer: the entrance's own entry (the descent and the final
            # town-to-dungeon boundary).  The route toward the entrance is taken only while that
            # entry would be made, so every step of town:repetition-depart ends in the departure;
            # a refused entry leaves the walk-in to the recall rung below.  n1-c life-227
            # 2026-11-30 07:31-07:33: the boundary refused the committed departure on the
            # entrance (a Home digger take still flagged pending), the refusal's wait was
            # rewritten to a step-off under town:blocked:repetition, and the route walked back,
            # one step each, until loop-detected.
            walk_in_open = self._repetition_walk_in_open(snapshot)
            if (
                here is not None
                and self._is_active_dungeon_entrance(here)
                and walk_in_open
            ):
                self.last_reason = "town:repetition-depart:enter"
                self._offer_execution(
                    ENTER_DUNGEON_MACRO, producer="departure",
                    work_id="town:repetition-enter",
                    next_step="stair.descend.send",
                    expected_effect="floor-change",
                    continuation="departure.observe-arrival",
                )
                return ENTER_DUNGEON_MACRO
            step = self._descent_step(snapshot) if walk_in_open else None
            if step is not None:
                travel = self._entrance_travel_key(
                    snapshot, self._descent_target_goal
                )
                # Every departure rung must yield when it cannot advance.
                # In particular, a rejected native-travel command or a
                # degenerate BFS step must not hide the recall rung below.
                if travel not in (None, WAIT_KEY):
                    return travel
                walk = self._step_toward(snapshot, step)
                if walk != WAIT_KEY:
                    self.last_reason = "town:repetition-depart"
                    if walk is not None:
                        self._offer_execution(
                            walk, producer="departure",
                            work_id="town:repetition-descent-route",
                            next_step="departure.approach-descent",
                            expected_effect="descent-target-reached",
                        )
                    else:
                        self._offer_execution_no_step(
                            producer="departure",
                            work_id="town:repetition-descent-route",
                            cause="walk-step-unavailable",
                        )
                    return walk
            if not snapshot.player.recalling:
                # In town the read is the ordinary read point's (``_town_recall_device``: a charged
                # Rod of Recall, the caster's spell, then a scroll), so a forced departure below
                # the recall line keeps its scrolls for the way home: a zapped rod spends none.
                device = self._town_recall_device(snapshot) if snapshot.in_town else None
                spent = 0 if device is not None and device.is_recall_rod else 1
                if snapshot.in_town and (
                    (not self._food_ready(snapshot)
                     and not self._food_waived_for_departure(snapshot))
                    or self._dungeon_recall_units(snapshot) - spent < 1
                ):
                    # A repetition remedy may defer optional readiness, but
                    # it cannot recall into a dungeon without carried food
                    # and a scroll left to return with.
                    return WAIT_KEY
                # The night before a 50F+ dive (me_inn_refill.destruction_key), the
                # same one answer as the ordinary read point: the 50F+ gate counted
                # the absorbed *Destruction* at the count the inn gives back, so the
                # forced departure takes the night too.  n1-b life-427 (2026-12-02
                # 22:38-23:13): fourteen town:repetition-depart:recall reads with the
                # charges short; the 58F arrivals of 23:13:19 and 23:13:26 read the
                # means-spent Recall on their first board, and the next departure
                # stopped under town:blocked:destruction-means-spent-loop.
                if snapshot.in_town:
                    # The town end's forced departure reads here, never at the ordinary read
                    # point: the same one answer to the Black Market tour (bm_tour, owner
                    # 2026-11-17 「帰還で町に戻るたび」).  n1-a life-546 (2026-12-06..10) had
                    # every return end here and never toured with 13.9M gold and no staff.
                    if self._visit_departure_committed:
                        # The Tower's recharge of a carried or Home Staff of *Destruction* the
                        # same way, before the tour (owner 2026-11-28
                        # 「盗賊が破壊の杖をチャージして使い回せるようにして」;
                        # wand_tower_recharge ``staff_departure_key``).
                        from hengbot import wand_tower_recharge
                        wand_trip = wand_tower_recharge.staff_departure_key(self, snapshot)
                        if wand_trip is not None:
                            return wand_trip
                        tour = bm_tour.town_key(self, snapshot)
                        if tour is not None:
                            return tour
                    from hengbot import me_inn_refill
                    night = me_inn_refill.destruction_key(self, snapshot)
                    if night is not None:
                        return night
                    # The refill owed but held by a monster beside the player: the fight, then
                    # the rest (me_inn_refill.destruction_held), not the read with charges short.
                    held = me_inn_refill.destruction_held(self, snapshot)
                    if held:
                        from hengbot import combat_answer
                        answer = combat_answer.adjacent_attack(self, snapshot, held, "no-wait:melee")
                        if answer is not None:
                            return answer.key
                # The game's read rule, as at the ordinary read point: on an
                # unlit cell (the town at night with no light) the read is
                # refused with no turn passing, and asking again repeats the
                # refused key (n1-b life-321: twelve 「明かりがないので見えない。」).
                recall = (
                    (device if snapshot.in_town else self._find_recall_scroll(snapshot))
                    if self._can_read_now(snapshot) else None
                )
                if recall is not None:
                    selection = ""
                    strict_departure_gate = False
                    recall_dungeon_id = snapshot.recall_dungeon_id
                    if snapshot.in_town:
                        recall_dest, recall_dungeon_id = (
                            self._town_recall_destination(snapshot)
                        )
                        if recall_dest is None:
                            gated_dest, gated_dungeon = (
                                self._town_recall_destination(
                                    snapshot, guardian_gate=False
                                )
                            )
                            if gated_dest is None:
                                return WAIT_KEY
                            strict_departure_gate = not bool(self._visit_departure_committed)
                            if self._departure_refusals(snapshot, self._dungeon_entry_depth(
                                    snapshot, gated_dungeon, via_recall=True)):
                                # The same departure gate as the ordinary
                                # read point: a pending withdrawal or purchase
                                # (e.g. the Speed potion that makes the
                                # guardian beatable) keeps the target and its
                                # latch.  The rung keeps what it did for a
                                # refused destination before the switch
                                # existed: wait.
                                return WAIT_KEY
                            # The forced departure would land on a guardian
                            # floor the kit cannot pass.  This rung reads its
                            # recall now, so it switches here exactly like
                            # the ordinary departure's read point below does,
                            # and stops visibly when nothing qualifies,
                            # instead of waiting under the repetition block.
                            if not self._guardian_blocked_recall_switch(
                                snapshot, gated_dungeon
                            ):
                                self._town_blocked_reason = (
                                    "guardian-bounce-no-alternate"
                                )
                                return self._town_blocked_key(snapshot)
                            if guardian_rumor.pending(self) or (
                                    self._target_dungeon_id == DUNGEON_ANGBAND
                                    and self._rumor_unlock_pending):
                                # The guardian alternate may be locked Angband,
                                # or a dungeon still to open.  Release forced
                                # departure so the existing inn rumor owner can
                                # open it on the next board.
                                self._town_blocked_reason = None
                                self.last_reason = "town:unsafe-recall-fallback"
                                self._offer_execution(
                                    WAIT_KEY, producer="departure",
                                    work_id="town:guardian-recall-fallback",
                                    next_step="recall.observe-fallback",
                                    expected_effect="safe-destination-selected",
                                )
                                return WAIT_KEY
                            recall_dest, recall_dungeon_id = (
                                self._town_recall_destination(snapshot)
                            )
                            if recall_dest is None:
                                return WAIT_KEY
                        if self._visit_departure_committed and self._departure_refusals(
                                snapshot, self._dungeon_entry_depth(snapshot,
                                recall_dungeon_id, via_recall=True)):
                            return WAIT_KEY
                        if not self._dungeon_entry_allowed(
                            snapshot,
                            via_recall=True,
                            minimum=bool(self._visit_departure_committed),
                            destination_depth=self._dungeon_entry_depth(
                                snapshot, recall_dungeon_id, via_recall=True
                            ),
                        ):
                            return WAIT_KEY
                        selection = self._recall_selection_key(
                            snapshot, recall_dungeon_id
                        )
                        if selection is None:
                            return WAIT_KEY
                    from hengbot.town_terminal import may_take_board, rung_terminal
                    previous = getattr(self, "_terminal_blocked_recall", None)
                    self._terminal_blocked_recall = (
                        recall_dungeon_id, bool(self._visit_departure_committed), strict_departure_gate)
                    try:
                        terminal = rung_terminal(self, "_town_blocked_key", snapshot)
                        if snapshot.in_town and not may_take_board(
                                self, "_town_blocked_key", "departure", snapshot, terminal):
                            return WAIT_KEY
                        self.last_reason = "town:repetition-depart:recall"
                        self._emergency_recall_sanctioned = True
                        key = self._town_recall_device_key(snapshot, recall, selection)
                    finally:
                        self._terminal_blocked_recall = previous
                    self._offer_execution(
                        key, producer="departure",
                        work_id=f"town:repetition-recall:{recall_dungeon_id}",
                        next_step=("recall.rod.send" if recall.is_recall_rod
                                   else "recall.scroll.send"),
                        arguments=(recall.slot, recall_dungeon_id),
                        expected_effect="recall-activated",
                        continuation="recall.observe-arrival",
                    )
                    return key
            else:
                # The recall this rung (or an earlier departure) read is
                # counting down.  That wait is the departure in progress, not
                # a repetition: under the blocked label the stall report's
                # terminal stopped the bot before the recall could fire.  A
                # store door was already stepped off above.
                self.last_reason = "town:wait-recall"
                wait = recall_wait_rest.key(self, snapshot)
                self._offer_execution(
                    wait, producer="departure",
                    work_id="town:recall-countdown",
                    next_step="recall.observe-arrival",
                    expected_effect="floor-change",
                )
                return wait
        return WAIT_KEY

    def _town_recall_destination(
        self, snapshot: Snapshot, *, guardian_gate: bool = True,
        safety_gate: bool = True,
    ) -> tuple[str | None, int]:
        """Choose the voluntary town-recall destination without issuing it.

        ``guardian_gate=False`` names the destination that would be chosen
        if landings on a blocked guardian floor were not refused; the
        departure gate below uses it to tell that refusal apart.
        ``safety_gate=False`` also ignores the landing's depth gates: an
        unsafe recall target is switched to a safe fallback landing at the
        departure read point, which still reads one recall.
        """
        def safe(dungeon_id: int) -> bool:
            if not self._destination_allowed(snapshot, dungeon_id):
                return False
            if not safety_gate:
                return True
            if self._recall_destination_safe(snapshot, dungeon_id):
                return True
            return not guardian_gate and self._recall_refused_only_for_guardian(
                snapshot, dungeon_id
            )

        recall_dest = None
        recall_dungeon_id = self._target_dungeon_id
        if not self._destination_allowed(snapshot, recall_dungeon_id):
            # A retained destination can be queried for departure supplies
            # before observe replaces it. Budget the scroll read for the same
            # safe alternate; exclusion does not turn that trip into a walk.
            alternate = self._alternate_dungeon
            if (alternate is None
                    or not self._destination_allowed(snapshot, alternate)
                    or alternate not in snapshot.entered_dungeon_ids):
                alternate = self._pick_alternate_dungeon(
                    snapshot, require_shallower=False,
                )
            if alternate is None:
                return None, recall_dungeon_id
            recall_dungeon_id = alternate
        if (
            recall_dungeon_id == DUNGEON_ANGBAND
            and snapshot.angband_recall_unlocked
            and safe(DUNGEON_ANGBAND)
        ):
            recall_dest = "angband"
        elif (
            recall_dungeon_id not in (DUNGEON_ANGBAND, DUNGEON_YEEK_CAVE)
            and recall_dungeon_id in snapshot.entered_dungeon_ids
            and safe(recall_dungeon_id)
        ):
            recall_dest = "alt-dungeon"
        elif (
            recall_dungeon_id == DUNGEON_YEEK_CAVE
            and self._fundraising_mode not in {"mine", "scavenge"}
            and not self._taken_kill_quest_requires_walk_in(snapshot)
            and self._deepest_level >= RECALL_MIN_DEPTH
            and not self._recall_cannot_reach(snapshot, DUNGEON_YEEK_CAVE)
            and safe(DUNGEON_YEEK_CAVE)
        ):
            recall_dest = "yeek-cave"
        return recall_dest, recall_dungeon_id

    def _unsafe_recall_target_fallback(
        self, snapshot: Snapshot, dungeon_id: int, depth: int
    ) -> int | None:
        """The safe landing selected for a refused recall target (``depth`` its landing), else None.

        A landing refused only for its guardian reaches the departure's unsafe-target branch
        while a mining set is open (the guardian valve skips it then): the valve's choice still
        answers it, any landing but a blocked guardian floor, deeper allowed.  The too-deep
        answer (below the refused and the over-extended depths) has none for a guardian floor:
        n1-a life-547 2026-12-15 00:37 (Orc cave 23F, Azog; the identify-staff mining set
        unable to start) stopped on town:blocked:no-safe-recall-destination with Angband 22F
        open.
        """
        guardian_only = self._recall_refused_only_for_guardian(snapshot, dungeon_id)
        return self._activate_safe_recall_fallback(
            snapshot, depth,
            guardian_bounced_dungeon=dungeon_id if guardian_only else None)

    def _guardian_blocked_recall_switch(
        self, snapshot: Snapshot, dungeon_id: int
    ) -> bool:
        """Leave a recall target whose landing is a blocked guardian floor.

        The one switch both recall-reading rungs use: the guardian valve's
        choice (user decision 2026-09-25, 「倒せない階でなければ深くても可」),
        never the refused dungeon.  With no landing it may be a rumor away
        (guardian_rumor); with no rumor the Yeek cave, else the mining set
        (guardian_bounce_fallback, supervisor 2026-12-07: never a stop).  False
        only when none of them can start; the caller then stops visibly on
        guardian-bounce-no-alternate.

        Each True is followed by the caller's wait; the waits of one visit for one
        bounced dungeon are bounded (guardian_bounce_fallback ``SWITCH_WAITS``): once
        spent, a selection did not hold and the switch takes the mining set directly
        (n1-b life-443 2026-12-09).
        """
        if guardian_bounce_fallback.spent(self, snapshot, dungeon_id):
            made = guardian_bounce_fallback.spent_answer(self, snapshot, dungeon_id)
        else:
            made = self._activate_safe_recall_fallback(
                snapshot,
                self._dungeon_entry_depth(snapshot, dungeon_id, via_recall=True),
                guardian_bounced_dungeon=dungeon_id,
            ) is not None or guardian_rumor.arm(self, snapshot, dungeon_id) or (
                guardian_bounce_fallback.switch(self, snapshot, dungeon_id))
        if made:
            guardian_bounce_fallback.count(self, snapshot, dungeon_id)
        return made

    def _guardian_rumor_no_inn_step_key(self, snapshot: Snapshot) -> str:
        """The rumor owner has no step: leave the inn tile, or stop visibly.

        Leaving the inn stands the character on its tile, and only walking on
        again opens the menu for the next batch.  With no way to the inn at all
        no rumor opens a dungeon: the guardian switch's last answers
        (guardian_bounce_fallback), and the visible stop only when none starts.
        """
        here = snapshot.grid_at(snapshot.player.position)
        if here is not None and here.building_type == INN_BUILDING_TYPE:
            self.last_reason = "town:rumor"
            return self._town_entrance_step_off_key(snapshot, self.last_reason)
        bounced = self._guardian_rumor_bounced
        guardian_rumor.release(self)
        if bounced is not None and guardian_bounce_fallback.switch(self, snapshot, bounced):
            self.last_reason = "town:unsafe-recall-fallback"
            self._offer_execution(
                WAIT_KEY, producer="departure",
                work_id="town:guardian-recall-fallback",
                next_step="recall.observe-fallback",
                expected_effect="safe-destination-selected",
            )
            return WAIT_KEY
        self._town_blocked_reason = "guardian-bounce-no-alternate"
        return self._town_blocked_key(snapshot)

    @claims(ClaimOwner.SHOP_BUY)
    def _town_restock_wait_key(
        self, snapshot: Snapshot, *, circuit_asked: bool = False
    ) -> str | None:
        """Offer a live stock-turnover remedy, including one installed now.

        ``circuit_asked``: this board asked the supplier circuit
        (``_cross_town_shopping_key``) just before and it gave no leg.  The Cure
        Critical wait answers only there: another town comes before waiting
        (coordinator 2026-12-03), and the earlier callers leave it installed.
        """
        if restock_wait.wait_ware(self) == restock_wait.CURE:
            if not circuit_asked:
                return None
            if not restock_wait.wait_bound_left(self):
                # As the recall's: a wait the deadline would turn into a stop is no wait.
                restock_wait.drop_wait(self)
                return None
        if (restock_wait.recall_wait_installed(self)
                and not restock_wait.recall_wait_admissible(self, snapshot)):
            # The recall's wait cannot end in a purchase the departure needs (restock_wait):
            # the recall departure owner below hands the visit to the town end.
            restock_wait.drop_wait(self)
            return None
        if (
            not self._town_restock_suppressed
            and self._town_restock_wait_until is not None
            and snapshot.turn < self._town_restock_wait_until
        ):
            self.last_reason = self._restock_wait_reason(snapshot)
            return RESTOCK_WAIT_MACRO
        return None

    def _mining_set_runs_done(self) -> bool:
        """The open mining set has made its planned runs (the run-count end)."""
        return (
            (self._fundraising_mode == "mine"
             or (self._fundraising_mode == "scavenge"
                 and (getattr(self, "_supply_stockout_gold_target", None) is not None
                      or getattr(self, "_no_safe_destination_set", False))))
            and self._mining_runs_completed >= self._effective_mining_run_target()
        )

    def _end_mining_set(self) -> None:
        """End the open mining set after its planned runs (the run-count end)."""
        self._no_safe_destination_set = False
        self._fundraising_mode = None
        self._mining_runs_completed = 0
        self._planned_mining_runs = None
        self._identify_staff_mining_plan = False
        self._recall_stockout_mining_plan = False
        self._town_store_attempted.clear()
        self._town_restock_suppressed = False
        self._town_errand_plan = None
        self._supply_stockout_gold_target = None

    def _town_special_key(self, snapshot: Snapshot) -> str | None:
        full_identify_trip = self._morivant_full_identify_key(snapshot)
        if full_identify_trip is not None:
            return full_identify_trip
        if not snapshot.in_town or snapshot.player.class_id < 0:
            return None
        if self._town_cycle_pending:
            # _observe caught a repetition cycle (see _town_cycle_detected).
            # First offense: cut every fuel line the known cycle shapes run on
            # (errand router latches, transaction session, disposal target,
            # travel state) and carry on. A second cycle in the same town
            # visit means the repair did not hold — stop visibly instead of
            # burning supplies for hours.
            self._town_cycle_pending = False
            self._town_cycle_breaks += 1
            if self._town_cycle_breaks >= TOWN_CYCLE_BREAK_LIMIT:
                # Re-apply the repair before the forced departure.  A second
                # detector can be raised by a different errand subsystem after
                # the first pass, so this closes any state it reopened.
                self._break_town_cycle(snapshot)
                self._town_blocked_reason = "repetition"
                return self._town_blocked_key(snapshot)
            self._break_town_cycle(snapshot)
            if (
                self._fundraising_mode in {"mine", "scavenge"}
                and not self._fundraising_light_ready(snapshot)
            ):
                self._town_blocked_reason = "departure-no-light"
                return self._town_blocked_key(snapshot)
            # Once ordinary town work has been suppressed there is no useful
            # router left to own the walk to an entrance. Leaving this unset
            # handed the next turn back to generic navigation, where a large
            # town could accumulate another full wander window before the
            # second detector finally forced departure. Preserve the visible
            # one-turn cycle-break marker, then let _town_blocked_key own every
            # following turn until the character leaves town. Fundraising is
            # deliberately excluded: its scavenge/mine mode owns a different
            # shallow-dungeon departure route.
            if self._town_restock_suppressed and self._fundraising_mode is None:
                self._town_blocked_reason = "repetition"
            self.last_reason = CYCLE_BREAK_REASON
            return WAIT_KEY
        if self._town_blocked_reason is not None:
            return self._town_blocked_key(snapshot)

        if (
            self._fundraising_mode in {"prepare", "scavenge"}
            and self._fundraising_supplies_ready(snapshot)
        ):
            # Store-route suppression prevents another futile shopping cycle;
            # it must not freeze the activity mode after the complete mining
            # kit is already in the pack. Promotion itself neither clears nor
            # revisits a store latch, so it is safe while suppression remains.
            self._fundraising_mode = "mine"
            self._mining_runs_completed = 0
            # Promotion changes the dungeon activity, not the stock that was
            # just observed in town.  Clearing every visit latch here made the
            # current errand plan revisit the same empty/unaffordable shop
            # immediately, producing Alchemist -> entrance -> Alchemist trips.
            # Genuine stock turnover is re-armed by _retry_after_store_restock.

        plan = self._town_errand_plan
        plan_exhausted = plan is not None and plan.index >= len(plan.stops)
        if (
            self._fundraising_mode == "prepare"
            and not self._fundraising_supplies_ready(snapshot)
            and (
                # Waiting for rumor money: no recall target owns the gates, and
                # with no shop left to visit only this ends the wait.
                (guardian_rumor.pending(self) and (plan is None or plan_exhausted))
                or (plan_exhausted
                    and self._town_recall_destination(snapshot, guardian_gate=False)[0] is None)
            )
        ):
            # The final shop may have supplied only part of the mining kit.
            # Resolve the exhausted walk-in plan now, while its result is
            # observable; a recall destination still owns its departure gates.
            self._break_town_cycle(snapshot)
            self.last_reason = "fundraise:fallback-exhausted-plan"
            return WAIT_KEY

        if (
            self._target_dungeon_id == DUNGEON_ANGBAND
            and snapshot.angband_recall_unlocked
            and not self._identify_staff_ready(snapshot)
            and STORE_MAGIC in self._town_visit_ledger.blocked_stores
            and self._town_store_blocked_under_applicable_bound(STORE_HOME, need="identify-staff")
        ):
            # Once both Identify suppliers are exhausted, that shortage has no
            # live town owner left to protect.  Preserve the deeper destination
            # gate as the visible terminal instead of letting stockout mining or
            # its restock wait hide the unsafe recall refusal.
            destination_depth = self._dungeon_entry_depth(
                snapshot, DUNGEON_ANGBAND, via_recall=True
            )
            if not self._destination_depth_allowed(snapshot, destination_depth):
                self._town_blocked_reason = self.last_reason
                return self._town_blocked_key(snapshot)

        # A resumed bot does not retain the in-memory partial batch selected
        # after shop stock ran out. Reconstruct it from supplies already carried
        # before applying the departure gate.
        if self._fundraising_mode == "mine" and self._planned_mining_runs is None:
            self._activate_partial_mining_plan(snapshot)
        player = snapshot.player
        if (
            player.hp < player.max_hp
            or player.mp < player.max_mp
            or not self._temporary_status_clear(snapshot)
        ) and player.food_state in {"normal", "full", "gorged"}:
            self.last_reason = "town:recover"
            self._offer_execution(
                REST_MACRO, producer="survival", work_id="town:recover",
                next_step="player.rest", expected_effect="hp/mp/status-recovered",
            )
            return REST_MACRO

        if (
            self._planned_depth() >= STAFF_IDENTIFY_MIN_DEPTH
            and self._fundraising_mode not in {"prepare", "mine", "scavenge"}
            and not self._identify_staff_ready(snapshot)
            and (
                self._home_knowledge_current
                or STORE_MAGIC in self._town_store_attempted
            )
            and self._identify_staff_procurement_impossible(snapshot)
        ):
            stockout_key = self._identify_staff_stockout_key(snapshot)
            # None: no mining set opens for the stay (unwieldable_digger); the board goes on.
            if stockout_key is not None:
                return stockout_key

        restock = self._town_restock_wait_key(snapshot)
        if restock is not None:
            return restock

        if self._fundraising_mode == "mine":
            # A mining set no digger can be had for scavenges 1F instead (one answer).
            self._settle_diggerless_scavenge(snapshot)
        if self._fundraising_mode in {"mine", "scavenge"}:
            if not self._fundraising_departure_ready(snapshot):
                # Do not let this early fundraising wait starve the ordinary
                # town pack-pressure pipeline below.  Descent deliberately
                # rejects a completely full pack, so waiting here can only
                # become a cycle; falling through lets identification, safe
                # destruction, and the terminal overflow fallback free a slot.
                if len(snapshot.inventory) >= PACK_CAPACITY:
                    return None
                plan = self._town_errand_plan
                if plan is not None and plan.index >= len(plan.stops):
                    # Every planned shop owner has already run, so another wait
                    # cannot improve the departure kit.  Apply the same bounded
                    # fallback as the generic town-cycle detector immediately;
                    # waiting for its 30-decision window produced a visible
                    # departure-blocked loop outside the final shop.
                    self._break_town_cycle(snapshot)
                    self.last_reason = "fundraise:fallback-exhausted-plan"
                    return None
                # Once every store route has been abandoned, preferred food is
                # optional for a shallow scavenge dive.  A working light was
                # checked when the cycle was broken and remains a hard gate.
                if (
                    self._town_restock_suppressed
                    and self._fundraising_mode == "scavenge"
                    and self._fundraising_light_ready(snapshot)
                ):
                    return None
                here = snapshot.grid_at(snapshot.player.position)
                if here is not None and here.is_store:
                    neighbors = self._walkable_neighbors(
                        snapshot, snapshot.player.position
                    )
                    if neighbors:
                        self.last_reason = "fundraise:departure-blocked-step-off"
                        return self._step_toward(snapshot, neighbors[0])
                # Admission governs the fundraising wait, not the pack,
                # exhausted-plan or entrance remedies above. A refused wait
                # yields to live town work. After cycle recovery has exhausted
                # that work and S2 has named the close, retain the existing
                # visible handoff instead of resuming the errand.
                from hengbot.town_terminal import (
                    fundraising_intended_terminal, may_take_board,
                )
                terminal = fundraising_intended_terminal(self, snapshot)
                if not may_take_board(self, "_fundraising_key#1", "fundraising",
                                      snapshot, terminal):
                    if (not self._town_restock_suppressed
                            or terminal not in self._town_visit_ledger.closed_terminals):
                        return None
                self.last_reason = "fundraise:departure-blocked"
                self.prompt_owner_handoff = "town:blocked:departure-no-light"
                return WAIT_KEY
            return None

        rumor_needed = (
            self._rumor_unlock_pending and not snapshot.angband_recall_unlocked
        ) or self._town_travel_rumor_pending is not None or guardian_rumor.pending(self)
        if rumor_needed and self._defer_town_errand("rumor", "read-rumor"):
            return None
        # Revealing a destination is a town prerequisite, not an expedition: the travel and
        # guardian rumors are read before the dive loadout is complete.  The Angband-unlock
        # rumor keeps the departure's supplies first, but it does not wait for them: every
        # owner above has declined this board, so a wait here had no producer and held the
        # board until the repetition guard.  The departure below (its gate, its rescues, the
        # town end) settles the unready leaf, and the rumor is read on the board where the
        # departure is ready.  n1-e life-006 2026-12-08 22:14 (Mind Flayer Magic-Eater Lv24):
        # the mining run's hands were still lent (mining_loadout.hands_lent), so the visit's
        # swap (5 actions) could not start and equipment_departure_ready stayed False; only a
        # departure question ends the lending (departure_asks_weapon), and the 45 waits
        # (town:rumor-wait-supplies) never reached one before town:blocked:repetition.
        if (
            rumor_needed
            and self._town_travel_rumor_pending is None
            and not guardian_rumor.pending(self)
            and not self._town_departure_ready(snapshot)
        ):
            self._offer_execution_no_step(
                producer="rumor", work_id="rumor:supplies",
                cause="departure-unready:departure-decides",
            )
            rumor_needed = False
        if rumor_needed:
            rumor_reserve = max(RUMOR_GOLD_RESERVE, self._outpost_return_fare(snapshot))
            if player.gold < rumor_reserve + RUMOR_COST:
                if unwieldable_digger.refuses(self):
                    # No mining set opens for the stay: no wait for its gold either; the
                    # town's other owners and the town end settle the board.
                    return None
                if not guardian_rumor.pending(self) or self._fundraising_mode != "prepare":
                    # For a dungeon, once per set: the next boards belong to the
                    # kit's shops, and what they could not sell stays attempted.
                    self._town_store_attempted.clear()
                fundraising_route.open_set(self, snapshot, fundraising_route.RUMOR_FUNDS)
                self.last_reason = "town:rumor-needs-funds"
                self._offer_execution(
                    WAIT_KEY, producer="rumor", work_id="rumor:funds",
                    next_step="rumor.wait-for-funds",
                    expected_effect="rumor-funds-available",
                )
                return WAIT_KEY
            self._claim_target_capture = []
            try:
                step = self._nearest_goal_step(
                    snapshot, lambda grid: grid.building_type == INN_BUILDING_TYPE
                )
            finally:
                step_target = self._take_claim_target()
            if step is None and self._town_map_active(snapshot):
                # At night / far off, the inn is unlit and absent from the emitted
                # grids; route to its remembered position from the static town map
                # (unless we are already standing on it, where a path-to-self is
                # empty). Mirrors the store / Hunter's Office approach.
                inn_pos = self._town_map.building_position(INN_BUILDING_TYPE)
                if inn_pos is not None and player.position != inn_pos:
                    step = self._town_map_goal_step(snapshot, inn_pos)
                    step_target = inn_pos
            if step is not None:
                self.last_reason = "town:rumor"
                self._declare_reach(step_target)
                # _nearest_goal_step returns only the FIRST step of the path. The
                # rumor keys must ride along ONLY when that step lands on the inn
                # (walking onto it opens the building menu, which then consumes
                # them); while still approaching, send the bare move — otherwise
                # 'u'+exit leak into the town command loop and the inn is never
                # entered, so Angband recall never unlocks.
                target = snapshot.grids.get(step)
                if target is not None and target.building_type == INN_BUILDING_TYPE:
                    # Read a whole batch of rumors this one visit (menu stays open
                    # between reads), capped by what we can afford above the
                    # reserve, then leave. The next snapshot shows whether the
                    # Angband-unlock rumor came up (angband_recall_unlocked).
                    reads = min(
                        RUMOR_READS_PER_VISIT,
                        max(1, (player.gold - rumor_reserve) // RUMOR_COST),
                    )
                    self.last_reason = "town:rumor-batch"
                    key = self._step_toward(
                        snapshot,
                        step,
                        tail=RUMOR_READ_KEY * reads + LEAVE_STORE_KEY,
                    )
                    if key is not None:
                        self._offer_execution(
                            key, producer="rumor", work_id="rumor:inn-batch",
                            next_step="rumor.read-batch",
                            arguments=(reads,),
                            expected_effect="rumor-batch-observed",
                        )
                    else:
                        self._offer_execution_no_step(
                            producer="rumor", work_id="rumor:inn-batch",
                            cause="inn-entry-step-unavailable",
                        )
                    return key
                travel = town_travel.building_key(self, snapshot, step_target, "town:rumor")
                if travel is not None:
                    return travel
                key = self._step_toward(snapshot, step)
                if key is not None:
                    self._offer_execution(
                        key, producer="rumor", work_id="rumor:inn-route",
                        next_step="rumor.approach-inn",
                        arguments=(step_target.y, step_target.x),
                        expected_effect="inn-reached",
                    )
                else:
                    self._offer_execution_no_step(
                        producer="rumor", work_id="rumor:inn-route",
                        cause="inn-approach-step-unavailable",
                    )
                return key
            # Inn unreachable, or we are already standing on it. Do NOT latch a
            # sticky WAIT block — that froze the bot on the inn tile forever
            # (town "5-loop"). Fall through to the recall logic below so the run
            # continues (dive again) instead of waiting on an unreachable rumor.

            self._offer_execution_no_step(
                producer="rumor", work_id="rumor:inn-route",
                cause="inn-route-unavailable",
            )
            if guardian_rumor.pending(self):
                return self._guardian_rumor_no_inn_step_key(snapshot)

        # Return to the dungeon by Word of Recall once we have depth to justify it:
        # to Angband once its recall is unlocked (Yeek Cave conquered), otherwise
        # back into a deep Yeek Cave run (recall lands at the deepest level, far
        # faster than re-walking from the entrance). Fundraising deliberately mines
        # level 1, so it keeps walking to the entrance instead.
        recall_dest, recall_dungeon_id = self._town_recall_destination(snapshot)
        # A destination refused only because its landing is a guardian floor
        # the current kit cannot pass still runs the whole departure flow:
        # its supplies, scrolls and readiness gates are those of a recall that
        # will be read (to the switched landing), and the refusal is recorded
        # as a failed departure leaf. Switch at the recall read point, or after
        # the other remedies have no remaining step, before a terminal verdict.
        guardian_blocked = False
        # An open mining set owns the departure (its walk-in): a refused landing is no recall
        # target then, as for the no-safe-destination set (guardian_bounce_fallback opens one
        # for a guardian bounce with no other landing, supervisor 2026-12-07).
        if recall_dest is None and self._fundraising_mode not in {"prepare", "mine", "scavenge"}:
            gated_dest, gated_dungeon = self._town_recall_destination(
                snapshot, guardian_gate=False
            )
            if gated_dest is not None:
                guardian_blocked = True
                recall_dest, recall_dungeon_id = gated_dest, gated_dungeon
        # A completed scan with no pending Home or identification owner cannot
        # legitimately defer departure.  This also repairs old visit state
        # created before disposal completion released the latch at its source.
        self._release_vanished_identification_candidate(snapshot)
        self._release_stale_home_candidate_waiting(snapshot)
        # A consumed/moved item can leave the old in-memory pointer behind even
        # though there is no longer an errand capable of clearing it.  Do this
        # immediately before the departure gate so an inert latch cannot turn a
        # ready recall into generic town wandering.
        if (
            self._home_pending_item is not None
            and self._home_atomic_withdraw_pending is None
            and self._pending_inventory_item(snapshot) is None
            and not self._home_candidate_waiting
        ):
            self._home_pending_item = None
            self._home_pending_slot = None
            self._identification_candidate = None
            self._identification_need = None
        if (
            self._identification_need is not None
            and self._home_pending_item is None
            and not self._home_pending_batch
            and not self._home_batch_review_items
            and not self._home_candidate_waiting
        ):
            self._identification_need = None
            self._identification_candidate = None
        # Free pack space is a hard departure requirement. A full Home or an
        # unreachable shop must not become permission to Recall over-packed.
        # Combat readiness remains an independent hard gate as well.
        departure_conjuncts = self._recall_town_departure_conjuncts(snapshot)
        departure_ok = all(departure_conjuncts.values())
        if departure_ok and getattr(self, "_supply_stockout_gold_target", None) is None:
            self._supply_stockout_cycles = 0
        if recall_dest is not None and (not departure_ok or guardian_blocked):
            block_conjuncts = dict(departure_conjuncts)
            if guardian_blocked:
                block_conjuncts["recall_landing_not_guardian_blocked"] = False
            self._departure_block = self._departure_block_state(
                snapshot, block_conjuncts
            )
        else:
            self._departure_block = {}
        self._departure_block_sequence = self._decision_sequence
        # Stock turnover is needed for walk-in destinations too. The child
        # only starts procurement preparation; its own mining entry gate still
        # governs the eventual trip, independently of ordinary dive equipment.
        if not guardian_blocked and not departure_ok:
            stockout = self._supply_stockout_mining_key(snapshot)
            if stockout is not None:
                return stockout
        recall_only_block = (
            recall_dest is not None
            and not snapshot.player.recalling
            and tuple(
                name for name, ready in departure_conjuncts.items() if not ready
            ) == ("recall_departure_ready",)
        )
        if recall_only_block:
            if not guardian_blocked and not self._town_claims_active(snapshot):
                stockout = self._supply_stockout_mining_key(snapshot)
                if stockout is not None:
                    return stockout
            # This owner is deliberately selected before the generic
            # unsatisfiable terminal.  A Word of Recall circuit under way
            # travels on (owner 2026-11-17 「他の町に買いに行く。」,
            # recall_stockout_travel); otherwise it re-observes the two local
            # recall suppliers and, with no town left, waits/mines here.
            if recall_stockout_travel.circuit(self) is not None:
                travel = self._town_producer_entry(
                    "_cross_town_shopping_key",
                    lambda: self._cross_town_shopping_key(snapshot), family="cross-town")
                if travel is not None:
                    return travel
            return self._recall_restock_key(snapshot)
        if (
            recall_dest is not None
            and not snapshot.player.recalling
            and self._town_recall_device(snapshot) is None
        ):
            if not guardian_blocked and not self._town_claims_active(snapshot):
                stockout = self._supply_stockout_mining_key(snapshot)
                if stockout is not None:
                    return stockout
            # A zero-scroll visit cannot execute this recall objective.
            # Suppliers may both be latched after genuine stock failure;
            # wait for turnover instead of falling through to dungeon-style
            # town exploration while carrying an unreachable objective.
            return self._recall_restock_key(snapshot)
        if (
            recall_dest is not None and departure_ok
            and recall_dungeon_id == DUNGEON_ANGBAND
            and self._town_recall_issue_watch is None
            and finale_hold.black_market_due(self, snapshot)
        ):
            # Owner 2026-11-23 「4つの町の闇市を巡回して買い足し、目標に届くまで99Fへは行かない。」:
            # the Restore Mana the finale's only supply short, whatever the recall depth (a
            # Reset Recall's 95F took the ordinary departure, n1-b life-416 2026-11-24 02:21).
            circuit = finale_hold.black_market_key(self, snapshot)
            if circuit is not None or not finale_bm_tour.diving(self, snapshot):
                return circuit
            # Owner 2026-11-25 「1F採掘は明らかに効率が悪いので適当なダンジョンに潜って稼いでくれ」:
            # short of the gold, the circuit yields to the ordinary departure below (the
            # recall's own destination), never a mining run (finale_bm_tour ``_funds_key``).
        if recall_dest is not None and departure_ok:
            if not snapshot.player.recalling and getattr(
                self, "_town_visit_unready_recall_cancelled", False
            ):
                # Class bound (recall-read-cancel-pingpong, 2026-09-25): a
                # recall read this visit was already cancelled as unready.
                # The canceller judges the read point's own conjunct map on
                # the read's own board, so that cancel followed a leaf that
                # changed after the read; reading again would open another
                # read/cancel round at two scrolls a round.  Stop visibly on
                # the existing contradiction terminal instead.
                self._town_blocked_reason = "recall-readiness-contradiction"
                return self._town_blocked_key(snapshot)
            self._cross_town_shopping = None
            # A read scroll leaves the stack; a zapped rod starts recharging.
            recall_count = self._recall_issue_stock(snapshot)
            issue_watch = self._town_recall_issue_watch
            if not snapshot.player.recalling and issue_watch is not None:
                watched_destination, issue_turn, pre_read_count = issue_watch
                if watched_destination != recall_dungeon_id:
                    self._town_recall_issue_watch = None
                    self._pending_recall_dungeon_id = None
                elif recall_count < pre_read_count or snapshot.turn <= issue_turn:
                    # A reduced stack proves that the read succeeded even when a
                    # stale/interleaved snapshot temporarily reports recalling
                    # as false.  An unchanged snapshot at the command turn is
                    # likewise not evidence of rejection.  Wait for the engine's
                    # next authoritative state instead of spending another scroll.
                    self.last_reason = "town:await-recall-confirmation"
                    self._offer_execution(
                        WAIT_KEY, producer="departure",
                        work_id=f"town:recall-confirm:{recall_dungeon_id}",
                        next_step="recall.observe-activation",
                        expected_effect="recall-activated",
                    )
                    return WAIT_KEY
                else:
                    # The turn advanced without consuming the scroll: the read
                    # was genuinely rejected, so allow one ordinary retry.
                    self._town_recall_issue_watch = None
                    self._pending_recall_dungeon_id = None
            if snapshot.player.recalling:
                here = snapshot.grid_at(snapshot.player.position)
                if here is not None and here.is_store:
                    neighbors = self._walkable_neighbors(
                        snapshot, snapshot.player.position
                    )
                    if neighbors:
                        self.last_reason = "town:wait-recall-step-off"
                        self._declare_reach(neighbors[0])
                        key = self._step_toward(snapshot, neighbors[0])
                        if key is not None:
                            self._offer_execution(
                                key, producer="departure",
                                work_id="town:recall-step-off",
                                next_step="recall.step-off-store",
                                expected_effect="store-cell-cleared",
                            )
                        else:
                            self._offer_execution_no_step(
                                producer="departure",
                                work_id="town:recall-step-off",
                                cause="step-off-unavailable",
                            )
                        return key
                self.last_reason = "town:wait-recall"
                wait = recall_wait_rest.key(self, snapshot)
                self._offer_execution(
                    wait, producer="departure",
                    work_id="town:recall-countdown",
                    next_step="recall.observe-arrival",
                    expected_effect="floor-change",
                )
                return wait
            if (
                not self._char_dump_done_this_visit
                and self._departure_dump_enabled
                and not snapshot.player.blind
                and not snapshot.player.confused
                and self._periodic_filler_is_safe(snapshot)
            ):
                # Snapshot the full character sheet just before committing to the
                # dive, so the human can review stats/resistances/equipment per dive.
                self._char_dump_done_this_visit = True
                self.last_reason = "town:character-dump"
                # The dump is read for calibration like the periodic one; its
                # own baseline, not an older dump's, proves the file is new.
                self._prepare_character_sheet_dump()
                self._offer_execution(
                    CHARACTER_DUMP_MACRO, producer="bookkeeping",
                    work_id="town:departure-character-dump",
                    next_step="character.dump-before-departure",
                    expected_effect="character-dump-confirmed",
                    continuation="recall.read",
                )
                return CHARACTER_DUMP_MACRO
            if not snapshot.player.recalling:
                from hengbot.me_powerful_activation import spare_identify_key
                spare_identify = spare_identify_key(self, snapshot)
                if spare_identify is not None:
                    return spare_identify
                from hengbot import armor_smith
                smith = armor_smith.town_key(self, snapshot)
                if smith is not None:
                    return smith
                from hengbot import wand_tower_recharge
                wand_trip = wand_tower_recharge.town_key(self, snapshot)
                if wand_trip is not None:
                    return wand_trip
                from hengbot import arena
                arena_errand = arena.town_key(self, snapshot)
                if arena_errand is not None:
                    return arena_errand
                # Owner 2026-11-17 「資金10万以上のときはすべての町の闇市を確認する」
                # 「帰還で町に戻るたび」: every other town's Black Market, once per return.
                tour = bm_tour.town_key(self, snapshot)
                if tour is not None:
                    return tour
                # Owner 2026-11-15 (n1-b life-405): the 50F+ gate counted the absorbed
                # *Destruction* at the count the inn gives back; the night before the recall.
                from hengbot import me_inn_refill
                night = me_inn_refill.destruction_key(self, snapshot)
                if night is not None:
                    return night
            if self._can_read_now(snapshot):
                recall = self._town_recall_device(snapshot)
                if recall is not None and guardian_blocked:
                    # The recall would be read now and would land on a
                    # guardian floor the current kit cannot pass: whatever
                    # made it the target (a conquest latch committed on an
                    # earlier kit, a latched alternate whose landing has since
                    # reached its guardian floor), the dive would come
                    # straight back (guardian-kit-insufficient). At this read
                    # point every departure leaf is ready; a departure-blocking
                    # withdrawal or purchase still pending (a consumable that
                    # can make the guardian beatable again) keeps the target
                    # and the latch. Switch the way the guardian valve
                    # does, and with no landing left stop visibly (user
                    # decisions 2026-09-25, guardian-recall-pingpong r2/r3).
                    # Optional town claims do not hold the switch back, just
                    # as they do not hold back the recall read below (live
                    # 06:22:31: identification-withdrawal and equipment-work
                    # claims were live when the recall was read).
                    if self._guardian_blocked_recall_switch(
                        snapshot, recall_dungeon_id
                    ):
                        self.last_reason = "town:unsafe-recall-fallback"
                        self._offer_execution(
                            WAIT_KEY, producer="departure",
                            work_id="town:guardian-recall-fallback",
                            next_step="recall.observe-fallback",
                            expected_effect="safe-destination-selected",
                        )
                        return WAIT_KEY
                    if self._equipment_work_home_route_available():
                        self._offer_execution_no_step(
                            producer="departure",
                            work_id="town:guardian-recall-fallback",
                            cause="equipment-home-route-takes-priority",
                        )
                        return None
                    # Only optional equipment work left that Home can no longer serve: depart to
                    # the deepest dungeon the character may enter (town_end_dive, coordinator
                    # 2026-12-18); with none, the guardian stop below.
                    if self._outstanding_equipment_work():
                        dive = town_end_dive.key(self, snapshot, recall_dungeon_id)
                        if dive is not None:
                            return dive
                    self._town_blocked_reason = "guardian-bounce-no-alternate"
                    return self._town_blocked_key(snapshot)
                if recall is not None:
                    destination_depth = self._dungeon_entry_depth(
                        snapshot, recall_dungeon_id, via_recall=True
                    )
                    if not self._dungeon_entry_allowed(
                        snapshot,
                        via_recall=True,
                        destination_depth=destination_depth,
                    ):
                        self._offer_execution(
                            WAIT_KEY, producer="departure",
                            work_id="town:recall-entry-gate",
                            next_step="recall.wait-for-entry-kit",
                            expected_effect="entry-kit-ready",
                        )
                        return WAIT_KEY
                    # Owner 2026-11-20 「4つの街を回ってテレポートの巻物を買い足す処理をつけて」:
                    # short of the 99F/100F Teleportation after this town's suppliers, the
                    # other towns' shops before the read (finale_teleport_tour).
                    # A loop done with the scrolls still short: one night at the inn
                    # first (owner 2026-11-20 「一周する毎に宿屋で一泊する」).
                    night = finale_teleport_tour.night_key(self, snapshot)
                    if night is not None:
                        return night
                    if (finale_teleport_tour.due(self, snapshot)
                            and finale_teleport_tour.start(self, snapshot)):
                        travel = self._town_producer_entry(
                            "_cross_town_shopping_key",
                            lambda: self._cross_town_shopping_key(snapshot), family="cross-town")
                        if travel is not None:
                            return travel
                    night = finale_teleport_tour.night_key(self, snapshot)
                    if night is not None:
                        return night
                    # The 99F/100F preparation phase short of its recall step: the town has
                    # nothing left to do for that step, so it stops and the 95F read goes on.
                    finale_prep.departure_reached(self, snapshot)
                    # Owner 2026-11-21 「AC0では打撃を受けると即死抽選がある。優先対処。」: no departure
                    # in a worn banned piece (equipment_rules.LOADOUT_BANNED_FLAGS: 宵闇のローブ); the
                    # loadout search leaves it out, so the town's swap takes it off first (n1-b
                    # life-411 2026-11-21 12:41 left in it).
                    if equipment_rules.wears_loadout_banned(snapshot):
                        self.last_reason = NO_AC_DEPARTURE_REASON
                        self._offer_execution(
                            WAIT_KEY, producer="departure", work_id="town:no-ac-worn",
                            next_step="recall.wait-for-no-ac-swap",
                            expected_effect="no-ac-piece-taken-off")
                        return WAIT_KEY
                    selection = self._recall_selection_key(
                        snapshot, recall_dungeon_id
                    )
                    if selection is None:
                        self._offer_execution_no_step(
                            producer="departure",
                            work_id="town:recall-selection",
                            cause="selection-unavailable",
                        )
                        return None
                    # The dispatcher's reactions are not a departure. Ask the
                    # departure terminal only at the branch that sends a read,
                    # before arming its watch or publishing an execution offer.
                    def read_recall():
                        recall_count = self._recall_issue_stock(snapshot)
                        self._town_recall_issue_rod = recall if recall.is_recall_rod else None
                        self._pending_recall_dungeon_id = recall_dungeon_id
                        self._town_recall_issue_watch = (
                            recall_dungeon_id,
                            snapshot.turn,
                            recall_count,
                        )
                        # The departure stage's own record of the pack the
                        # read was authorised with (town rebuild stage 3-3b).
                        self._town_recall_read_pack_slots = len(snapshot.inventory)
                        self._town_recall_read_worn = self._recall_worn_identity(snapshot)
                        self.last_reason = f"town:recall-to-{recall_dest}"
                        key = self._town_recall_device_key(snapshot, recall, selection)
                        self._offer_execution(
                            key, producer="departure",
                            work_id=f"town:recall:{recall_dungeon_id}",
                            next_step=("recall.rod.send" if recall.is_recall_rod
                                       else "recall.scroll.send"),
                            arguments=(recall.slot, recall_dungeon_id),
                            expected_effect="recall-activated",
                            continuation="recall.observe-arrival",
                        )
                        return key

                    previous = self._terminal_town_recall_read
                    self._terminal_town_recall_read = True
                    try:
                        return self._town_producer_entry(
                            "_town_special_key", read_recall, family="departure")
                    finally:
                        self._terminal_town_recall_read = previous

        # Owner 2026-11-02 「満たせなければ採掘を1サイクル行い再度トライ」: while
        # the town end's mining cycle is open its departure is the mining
        # walk-in, which keeps its own gates (town_end_mining); the dive's
        # unmet conditions are what the cycle retries afterwards.
        if (recall_dest is not None and not departure_ok
                and not town_end_mining.outstanding(self)):
            blocker = self._terminal_equipment_blocker(snapshot)
            # Equipment evaluation can exhaust the shop plan and install a
            # supply remedy. Offer it even when another hard leaf also fails;
            # replenishing supplies does not authorise dungeon departure.
            restock = self._town_restock_wait_key(snapshot)
            if restock is not None:
                return restock
            exhausted_shop_supply = any(
                need.store_type in self._town_visit_ledger.nonhome_attempted_without_effect
                for need in self._departure_blocking_town_needs(snapshot)
            ) if self._town_visit_ledger.nonhome_attempted_without_effect else False
            if blocker is not None and not exhausted_shop_supply:
                self._town_blocked_reason = blocker
                return self._town_blocked_key(snapshot)
            # The errand registry and its bounded store passes have no remaining
            # owner, yet some departure prerequisite is still false.  Expose
            # that otherwise-unclassified gate through the existing visible
            # terminal instead of handing town back to generic stuck:wander.
            if not self._town_claims_active(snapshot):
                expedition = self._cross_town_shopping_key(snapshot)
                if expedition is not None:
                    return expedition
                supplier = self._departure_supplier_counterfactual(snapshot)
                if supplier is not None:
                    self._town_blocked_reason = None
                    return None
                stockout = (self._supply_stockout_mining_key(snapshot)
                            if not guardian_blocked else None)
                if stockout is not None:
                    return stockout
                if (
                    self._planned_depth() >= STAFF_IDENTIFY_MIN_DEPTH
                    and not self._identify_staff_ready(snapshot)
                    and not self._identify_staff_mining_plan
                    and self._identify_staff_procurement_impossible(snapshot)
                ):
                    # The observed Home/shop routes and the counterfactual
                    # supplier have no executable procurement left. A generic
                    # prepare mode is not yet the one-run stockout time-pass;
                    # install that plan before declaring departure impossible.
                    # None: no mining set opens for the stay (unwieldable_digger).
                    stockout_key = self._identify_staff_stockout_key(snapshot)
                    if stockout_key is not None:
                        return stockout_key
                # The supplier/terminal evaluators above can install a remedy
                # on this very board, after the early restock check already ran.
                # Offer its existing producer before declaring no owner left.
                restock = self._town_restock_wait_key(snapshot, circuit_asked=True)
                if restock is not None:
                    return restock
                if guardian_blocked and not snapshot.player.recalling:
                    # All procurement/deposit owners above have had their
                    # opportunity. A different unresolved leaf (including
                    # weight with no safe surplus) must not silence the
                    # decided guardian remedy. Select the safe target only;
                    # the next board still has to satisfy every departure
                    # gate before a recall can be read.
                    if self._guardian_blocked_recall_switch(
                        snapshot, recall_dungeon_id
                    ):
                        self.last_reason = "town:unsafe-recall-fallback"
                        self._offer_execution(
                            WAIT_KEY, producer="departure",
                            work_id="town:guardian-recall-fallback",
                            next_step="recall.observe-fallback",
                            expected_effect="safe-destination-selected",
                        )
                        return WAIT_KEY
                    self._town_blocked_reason = "guardian-bounce-no-alternate"
                    return self._town_blocked_key(snapshot)
                # No owner is left: the one town fallback ends the visit (owner
                # 2026-11-02 「決まった終わり方だけにする」).  Stopping here
                # first kept its release of an identification wait from running
                # (n1-a life-476 2026-11-04 04:36, 06:12, n1-c life-123 04:15).
                return town_end_key(self, snapshot)
        # Destination safety is a departure assertion, not an errand-router
        # precondition.  Run it only after every town owner above has had the
        # opportunity to act; otherwise an unsafe deep recall can starve a live
        # supply plan before its next shop stop.  With no town claim left, make
        # the genuine no-destination state a visible terminal instead of an
        # unlatched WAIT that is reconsidered forever.
        # One rule for every recall target (no-safe-destination-2 item 9,
        # live 2026-10-02 17:00:27): an alternate dungeon (Castle 12, landing
        # 22 needs resist_conf) is refused exactly like Angband.  The target
        # is a recall target of _town_recall_destination (its Angband and
        # alt-dungeon conditions without the safety gate), so Angband before
        # its recall unlock, and the walk-in Yeek cave, stay outside this rule
        # as before.
        unsafe_target_id = self._target_dungeon_id
        if (
            (
                unsafe_target_id == DUNGEON_ANGBAND
                and snapshot.angband_recall_unlocked
            ) or (
                unsafe_target_id not in (DUNGEON_ANGBAND, DUNGEON_YEEK_CAVE)
                and unsafe_target_id in snapshot.entered_dungeon_ids
            )
        ) and (
            # Ability refusal only; a guardian-landing refusal is the switch
            # at the read point above.
            not guardian_blocked
            and not self._recall_destination_safe(snapshot, unsafe_target_id)
        ):
            # Owner 2026-11-21 「帰還の深さが96F以上なら遠征以外で鉄獄へ帰還しない」 with 2026-11-19
            # 「鉄獄50F以降は浅い階層へのフォールバックをやめる」: no fallback, the finale's preparation
            # (n1-b life-416 2026-11-23 21:10-21:16 fell back to the Castle 64F; finale_hold).
            if finale_hold.applies(self, snapshot):
                held = finale_hold.town_key(self, snapshot)
                if held is not None or not finale_bm_tour.diving(self, snapshot):
                    return held
                # Owner 2026-11-25 (the 96F+ case): short of the finale's gold, the deepest
                # other dungeon the character may explore, never a 1F mining run.
                return self._finale_funds_dive_key(snapshot, unsafe_target_id)
            destination_depth = self._dungeon_entry_depth(
                snapshot, unsafe_target_id, via_recall=True
            )
            if self._unsafe_recall_target_fallback(
                snapshot, unsafe_target_id, destination_depth
            ) is not None:
                self.last_reason = "town:unsafe-recall-fallback"
                self._offer_execution(
                    WAIT_KEY, producer="departure",
                    work_id="town:unsafe-recall-fallback",
                    next_step="recall.observe-fallback",
                    expected_effect="safe-destination-selected",
                )
                return WAIT_KEY
            # An owned set (Home included) meeting the destination's band is the visit's target
            # from its first search (destination_band_floor, equipment review E4 owner Q4), and
            # the gates count its pieces (owner Q3): nothing to engage here any more (n1-c
            # life-218 2026-11-21).
            if self._town_claims_active(snapshot):
                return None
            # Outstanding equipment work suppresses this departure terminal
            # only while its bounded Home route remains available.  Once Home
            # is blocked or its ceiling is consumed, the work is optional and
            # the departure goes to the deepest dungeon the character may enter
            # (town_end_dive, coordinator 2026-12-18: the missing ability is found
            # by exploring; a stop or a 1F trip finds nothing; n1-a life-550
            # 2026-12-18 06:47, 07:40).
            if self._equipment_work_home_route_available():
                return None
            if self._outstanding_equipment_work():
                dive = town_end_dive.key(self, snapshot, unsafe_target_id)
                if dive is not None:
                    return dive
            if not self._destination_depth_allowed(snapshot, destination_depth):
                gate_reason = self.last_reason
                # Gold not short: the deepest enterable dungeon goes before the 1F
                # fundraising (coordinator 2026-12-18, n1-a life-550 13:11:45).
                dive = town_end_dive.before_fundraise(self, snapshot, unsafe_target_id)
                if dive is not None:
                    return dive
                # The town end closed this visit's 1F set as one it cannot complete and waits for
                # the missing ware's restock (gate_ware_wait): the same wait answers here.  The
                # set opened again only spent its plan, and the gate stopped the visit (n1-b
                # life-472 2026-12-24 15:21:12 and 15:28:37, resist_conf for 21F).
                if town_end_mining.closed_unfinishable(self):
                    from hengbot import gate_ware_wait  # gate_ware_wait reads policy_shop's neighbours
                    wait = gate_ware_wait.town_end_key(self, snapshot, ("depth_abilities",))
                    if wait is not None:
                        return wait
                # No safe landing anywhere: fundraise at the Yeek cave instead
                # of stopping (user decision 2026-10-02, no-safe-destination-2
                # item 4); the gate itself is not relaxed.
                # 「条件を満たす一番深い所へ ... どこも満たさなければ資金集め」
                # (owner 2026-11-10): whatever the missing ability.
                if self._start_no_safe_destination_fundraising(
                    snapshot, destination_depth, any_missing=True
                ):
                    self.last_reason = (
                        f"fundraising:no-safe-destination:{gate_reason}"
                    )
                    self._offer_execution(
                        WAIT_KEY, producer="fundraising",
                        work_id="fundraise:no-safe-destination",
                        next_step="fundraising.prepare",
                        expected_effect="fundraising-set-started",
                    )
                    return WAIT_KEY
                self._town_blocked_reason = gate_reason
                return self._town_blocked_key(snapshot)
            self._town_blocked_reason = "no-safe-recall-destination"
            return self._town_blocked_key(snapshot)
        blocking_needs = (
            self._departure_blocking_town_needs(snapshot)
            if self._town_visit_ledger.nonhome_attempted_without_effect
            else []
        )
        if blocking_needs and all(
            need.store_type in self._town_visit_ledger.nonhome_attempted_without_effect
            for need in blocking_needs
        ) and not self._town_claims_active(snapshot):
            expedition = self._cross_town_shopping_key(snapshot)
            if expedition is not None:
                return expedition
            stockout = (self._supply_stockout_mining_key(snapshot)
                        if not guardian_blocked else None)
            if stockout is not None:
                return stockout
            restock = self._town_restock_wait_key(snapshot, circuit_asked=True)
            if restock is not None:
                return restock
            self._town_blocked_reason = "departure-unsatisfiable"
            return self._town_blocked_key(snapshot)
        return None

    def _finale_funds_dive_key(self, snapshot: Snapshot, refused_id: int) -> str | None:
        """The finale's Black Market gold with Angband's recall refused for its 96F+ depth.

        Owner 2026-11-25 (the recommended answer): 鉄獄以外で探索できる一番深いダンジョン（城・山など）に
        帰還して稼ぎ、目標額に届いたら決戦の準備に戻る.  The alternate-dungeon pick's deepest entered
        landing below the refused one that passes the landing checks (``_pick_alternate_dungeon``:
        the depth requirements, the guardian floor; the refused Angband excluded).  Neither the
        Angband hold of 50F+ (owner 2026-11-19, a fallback away from Angband) nor the fallback depth
        floor (owner 2026-11-13, the deepest reached less 20F) bounds it: this dive earns the gold
        and goes back to the finale, it is no fallback (``depth_floor=False``, as the random-quest
        hold's intended destination).  Held as ``finale_bm_tour.DIVE_REASON`` until the next town
        board after the dive (``finale_bm_tour.settle_dive``).  None fits: a named stop.
        """
        if self._alternate_dungeon_reason == finale_bm_tour.DIVE_REASON:
            # Picked on an earlier board of this visit: the pick skips the alternate it leaves.
            self._alternate_dungeon = None
        destination_depth = self._dungeon_entry_depth(snapshot, refused_id, via_recall=True)
        alternate = self._pick_alternate_dungeon(
            snapshot, max_entry_depth=max(1, destination_depth - 1), prefer_deepest=True,
            refused_dungeon=refused_id, depth_floor=False)
        if alternate is None or alternate == refused_id:
            self._alternate_dungeon_reason = None
            self._town_blocked_reason = finale_bm_tour.NO_DIVE_DESTINATION
            return self._town_blocked_key(snapshot)
        self._alternate_dungeon = alternate
        self._alternate_dungeon_reason = finale_bm_tour.DIVE_REASON
        setattr(self, dive_floor.STATE, None)
        self._target_dungeon_id = alternate
        self._target_dungeon_reason = finale_bm_tour.DIVE_REASON
        # The finale's loadout stays worn (angband_finale ``preparing``): the dive is for its gold.
        self._conquest_committed = None
        self.last_reason = finale_bm_tour.DIVE_TOWN_REASON
        self._offer_execution(
            WAIT_KEY, producer="departure", work_id=finale_bm_tour.DIVE_TOWN_REASON,
            next_step="recall.observe-fallback", expected_effect="safe-destination-selected",
        )
        return WAIT_KEY

    def _supply_stockout_mining_key(self, snapshot: Snapshot) -> str | None:
        return self._town_producer_entry(
            "supply-stockout-mining",
            lambda: self._supply_stockout_mining_dispatch_key(snapshot),
            family="fundraising",
        )

    @claims(ClaimOwner.FUNDRAISING)
    def _supply_stockout_mining_dispatch_key(self, snapshot: Snapshot) -> str | None:
        """One normal mining run per exhausted supply retry, at most three.

        Called only after cross-town shopping and local procurement have no
        owner left. Every failed ordinary departure leaf must name a supply
        requirement with no actionable supplier; other failures keep their
        existing remedies. The mining driver retains its own departure gate.
        Where the one rule dives instead (fundraising_route ``dives``), the
        departure leaves without its waivable top-ups; with a leaf that is not
        waivable this owner has no step (None) and the callers go on.
        """
        if self._fundraising_mode is not None or snapshot.player.recalling:
            return None
        from hengbot.town_terminal import stockout_mining_supply_terminal

        failed = tuple(self._departure_block_state(snapshot)["failed"])
        if stockout_mining_supply_terminal(self, snapshot, failed=failed) is None:
            return None
        # ``no-actionable-supplier`` covers both an exhausted shelf and stock
        # that the player cannot currently afford. Shelf observations are
        # historical: a previously seen ware may already have sold, and an
        # unaffordable ware still needs the same bounded funding run. In either
        # case, declining this owner leaves departure with no state-changing
        # remedy, so use the one-run funding retry below.
        # No mining set opens for the stay either (unwieldable_digger): the mandatory supply has
        # no route left, the same named stop as the spent cycles.
        if (getattr(self, "_supply_stockout_cycles", 0) < 3
                and fundraising_route.dives(self, snapshot, fundraising_route.SUPPLY_STOCKOUT)):
            # The one rule (fundraising_route ``dives``: 50F+, gold not short, the dive can leave
            # by recall): no 1F set; the departure leaves without the top-ups its line already
            # holds (town_terminal ``waived_departure_key``, the town end's TOP_UP waiver).  n1-d
            # life-014 2026-12-19 17:06:19: Word of Recall 9 of 11 (line 4), the Temple's one
            # scroll bought, 11,721 gold, recall depth 50F; the refused set was a stop.
            from hengbot.departure_leaf_classes import town_end_waivable
            from hengbot.town_terminal import purchase_gaps, waived_departure_key
            if set(town_end_waivable(self, snapshot, failed)) == set(failed):
                # The target's landing abilities are no leaf of the ordinary gate, but the waived
                # departure's minimum asks them: the town end's own answer for them first (the
                # deepest dungeon the character may enter, town_end_dive ``town_end_key``).
                # n1-c life-249 2026-12-24 05:17:14: Word of Recall 10 of 11, Angband 71F without
                # speed+10; the refused waiver was town:blocked:departure-unsatisfiable.
                minimum, _destination, _depth = self._visit_departure_minimum(snapshot)
                unmet = tuple(dict.fromkeys((*minimum["failed"], *failed)))
                dive = town_end_dive.town_end_key(
                    self, snapshot, unmet, purchase_gaps(self, snapshot, unmet))
                if dive is not None:
                    return dive
                departure = waived_departure_key(self, snapshot, failed)
                if departure is not None:
                    return departure
            # The rule opens no set here, so this owner has no step: the supplier circuit, the
            # restock wait and the town end answer (each names the stop itself when none does).
            # n1-c life-250 2026-12-25 09:38:06: Cure Critical 1 of 10, sold out in the Outpost,
            # 58,518 gold, recall depth 53F; the stop here came before the circuit was asked.
            return None
        if (getattr(self, "_supply_stockout_cycles", 0) >= 3
                or not fundraising_route.open_set(self, snapshot, fundraising_route.SUPPLY_STOCKOUT)):
            self._town_blocked_reason = "departure-unsatisfiable"
            return self._town_blocked_key(snapshot)
        self._supply_stockout_gold_target = snapshot.player.gold + 5_000
        self._planned_mining_runs = 1
        self._mining_runs_completed = 0
        self._identify_staff_mining_plan = False
        self._recall_stockout_mining_plan = False
        self._town_restock_suppressed = False
        self._town_restock_waiting_for = ()
        self._town_restock_wait_until = None
        self._town_store_attempted.clear()
        self._cross_town_shopping = None
        self._retire_town_errand_plan_for_rebuild()
        self.last_reason = "fundraise:supply-stockout-mining"
        self._offer_execution(
            WAIT_KEY, producer="fundraising", work_id="fundraise:supply-stockout",
            next_step="fundraising.prepare-one-mining-run",
            expected_effect="supply-suppliers-rearmed",
        )
        return WAIT_KEY

    def _departure_block_state(
        self, snapshot: Snapshot, conjuncts: dict[str, bool] | None = None
    ) -> dict[str, object]:
        """Expose the exact enumeration consumed by the departure decision."""
        town_ledger = {
            "store_visits": dict(self._town_visit_ledger.store_visits),
            "need_attempts": dict(self._town_visit_ledger.need_attempts),
            "approach_fails": dict(self._town_visit_ledger.approach_fails),
            "unsatisfied_passes": dict(
                self._town_visit_ledger.unsatisfied_passes
            ),
            "blocked_stores": sorted(self._town_visit_ledger.blocked_stores),
            "passes_since_progress": self._town_visit_ledger.passes_since_progress,
            "drift_warnings": list(self._town_visit_ledger.drift_warnings),
        }
        town_claims = list(getattr(self, "_town_claim_categories", ()))
        values = dict(conjuncts or self._recall_town_departure_conjuncts(snapshot))
        selected_gate = "town_departure_ready"
        failures = [name for name, value in values.items() if not value]
        return {
            "failed": failures,
            "values": values,
            "gate": selected_gate,
            "ready": not failures,
            "diagnostics": {
                "free_pack_slots": PACK_CAPACITY - len(snapshot.inventory),
                "minimum_free_pack_slots": MIN_FREE_PACK_SLOTS,
            },
            "town_claims": town_claims,
            "town_ledger": town_ledger,
        }

    def _outpost_return_fare(self, snapshot: Snapshot) -> int:
        """The gold every spend in a town away from the Outpost leaves for the way home.

        The one reserve of a cross-town stay: purchases (item_reservation ``purchase_funded``),
        the black-market funds (bm_destruction_fund), the Morivant rumours and the Zul cures
        (zul_trip ``_cure_key``) all spend only above it.  Zul has no inn
        (TOWN_TELEPORT_BUILDING_TYPES; spells-world.cpp tele_town lists the towns an inn sends
        to): its way home is the walk to an inn town and that inn's TOWN_TELEPORT_COST, so it
        keeps the same fare (n1-a life-550 2026-12-21 18:11: a Zul cure left 114 gold and the
        walk back reached Angwil without the fare).  Once the recovery has handed the way home
        to a fundraising dive (``_outpost_fare_dive``) there is no fare left to keep: the dive's
        food and supplies are bought with what the purse holds.  Legacy boards without a
        recoverable town id keep their old budget.
        """
        if getattr(self, "_outpost_fare_dive", False):
            return 0
        from hengbot.policy_constants import ZUL_TOWN_ID
        town = self._effective_town_id(snapshot)
        return (TOWN_TELEPORT_COST
                if (snapshot.in_town or snapshot.store is not None)
                and town > OUTPOST_TOWN_ID
                and (town in TOWN_TELEPORT_BUILDING_TYPES or town == ZUL_TOWN_ID) else 0)

    def _outpost_fare_recovery_key(self, snapshot: Snapshot) -> str | None:
        """Own a broke traveller's sale and return until Outpost arrival.

        Ordinary surplus goes first. Then release reserved supply units above
        the existing return minimum, most releasable units first. An exact,
        scoped sale grant leaves all other retention users unchanged.
        """
        if not (snapshot.in_town or snapshot.store is not None):
            return None
        if self._effective_town_id(snapshot) == OUTPOST_TOWN_ID:
            self._outpost_fare_recovering = False
            self._outpost_fare_dive = False
            return None
        dive = getattr(self, "_outpost_fare_dive", False)
        fare_in_purse = snapshot.player.gold >= TOWN_TELEPORT_COST
        if self._effective_town_id(snapshot) not in TOWN_TELEPORT_BUILDING_TYPES:
            # No inn here (Zul): the walk to an inn town comes first (zul_trip).  Short of
            # the fare with the dive open, the stay's food is bought with the purse
            # (``_outpost_return_fare`` 0), as in an inn town after a failed sale.
            if not (dive or fare_in_purse) and fundraising_route.dives(
                    self, snapshot, fundraising_route.POVERTY):
                self._outpost_fare_dive = True
            return None
        if not (dive or self._outpost_return_fare(snapshot)):
            return None
        if dive:
            # The dive (below) owns the way home until it brings the fare: then the
            # ordinary return to the Outpost, where the Home is.
            if not fare_in_purse:
                return None
            self._outpost_fare_dive = False
            self._outpost_fare_recovering = True
        active = getattr(self, "_outpost_fare_recovering", False)
        if not active and fare_in_purse:
            return None
        if not active:
            if snapshot.store is None and not snapshot.player.recalling:
                # Use carried identification sources before choosing what to
                # liquidate. An available useful action is not a stuck trip.
                key = self._town_producer_entry(
                    "_town_equipped_identification_key",
                    lambda: self._town_equipped_identification_key(snapshot, macro=True))
                if key is not None:
                    return key
                key = self._town_item_processing_key(snapshot)
                if key is not None:
                    return key
                key = self._town_producer_entry(
                    "_town_device_processing_key",
                    lambda: self._town_device_processing_key(snapshot))
                if key is not None:
                    return key
            self._outpost_fare_recovering = True
            self._outpost_fare_sale_prices = {}
            self._town_blocked_reason = None
            # The failed shopping/quest trip has a named exit. It must not
            # resume in the middle of the emergency return after a sale.
            self._cross_town_shopping = None
            self._telmora_q2_errand = False
            hold_claims(self).release("outpost-fare-recovery")
        if snapshot.store is None:
            holder = standing_claim(self)
            execution = getattr(holder, "execution", None)
            if (holder is not None and holder.owner == ClaimOwner.SHOP_SELL
                    and execution is not None
                    and execution.work_id.startswith("outpost-fare:")
                    and execution.expected_effect == "outside-store"):
                self._complete_claim_goal("outpost-fare-store-exited",
                                          owners=(ClaimOwner.SHOP_SELL,))
        if snapshot.player.recalling:
            # Never read another recall for town transport, including a
            # cancellation that the follow posting contract would reject.
            self.last_reason = "town:blocked:outpost-fare-recall-active"
            return WAIT_KEY
        if (snapshot.store is not None and self._batch_sell_pending is not None
                and self._batch_sell_pending["phase"] == "await-sale"):
            # Observe the sale under its ordinary owner before the return can
            # replace it. This also closes its retained inventory claim.
            if snapshot.player.gold <= self._batch_sell_pending["before_gold"]:
                # No fare was earned. Reuse the existing refused-store latch
                # instead of re-inscribing the same unsold item indefinitely.
                self._store_sale_refused.add(snapshot.store.store_type)
            pending = self._batch_sell_pending
            earned = snapshot.player.gold - pending["before_gold"]
            entry = pending["entries"][0]
            if earned > 0 and earned % entry["quantity"] == 0:
                prices = getattr(self, "_outpost_fare_sale_prices", {})
                prices[(snapshot.store.store_type, entry["signature"])] = (
                    earned // entry["quantity"])
                self._outpost_fare_sale_prices = prices
            key = self._town_producer_entry(
                "_batch_sell_key", lambda: self._batch_sell_key(snapshot, []),
                family="shop-sell")
            if key is not None:
                if key == LEAVE_STORE_KEY:
                    self._close_store_visit("completed")
                self._offer_execution(
                    key, producer="shop-sell", work_id="outpost-fare:sale-observe",
                    next_step="store.leave.send", expected_effect="outside-store",
                )
                return key
        if snapshot.player.gold >= TOWN_TELEPORT_COST:
            if snapshot.store is not None:
                self._close_store_visit("outpost-fare-earned")
                self.last_reason = "shop:outpost-fare-earned-leave"
                self._offer_execution(
                    LEAVE_STORE_KEY, producer="shop-sell", work_id="outpost-fare:leave",
                    next_step="store.leave.send", expected_effect="outside-store",
                )
                return LEAVE_STORE_KEY
            key = self._town_producer_entry(
                "town-teleport", lambda: self._town_teleport_key(
                    snapshot, OUTPOST_TOWN_ID, producer="cross-town",
                    reason="town:cross-town-outpost-fare-return"), family="cross-town")
            if key is not None:
                return key
            self.last_reason = "town:blocked:outpost-fare-return-route-unavailable"
            return WAIT_KEY
        from hengbot.model import StoreState
        stores = (STORE_WEAPON, STORE_ARMOURY, STORE_MAGIC,
                  STORE_GENERAL, STORE_TEMPLE, STORE_ALCHEMIST)
        options = []
        # All reachable ordinary surplus is considered before any reservation.
        for store_type in stores:
            if store_type in self._store_sale_refused:
                continue
            view = replace(snapshot, store=StoreState(store_type))
            for item in self._current_store_sale_candidates(view):
                surplus = self._retention_surplus(snapshot, item)
                if not item.is_recall_scroll and surplus > 0:
                    if (snapshot.store is None and self._shopping_approach_step(
                            snapshot, store_type, requester="shop-sell") is None):
                        self._store_sale_refused.add(store_type)
                        break
                    options.append((store_type, item, surplus))
        dive_earns = fundraising_route.dives(self, snapshot, fundraising_route.POVERTY)
        if not options:
            # Then the Home's surplus (owner 2026-12-21 「自宅に換金アイテムが大量にあるのだから
            # 換金すればよいだろう」): the Home is the same stock in every town, so its census and
            # the existing sweep's take and sale come before any reserved supply or the dive.
            from hengbot import home_cash_sale
            remedy = home_cash_sale.fare_remedy(self, snapshot)
            at_home = snapshot.store is not None and snapshot.store.store_type == STORE_HOME
            if remedy == home_cash_sale.FARE_SWEEP or (remedy == home_cash_sale.FARE_READ and at_home):
                # The Home stage owns the board: its census, the sweep's take, the sale.
                return None
            if remedy == home_cash_sale.FARE_READ:
                if snapshot.store is not None:
                    self._close_store_visit("outpost-fare-home-census")
                    self.last_reason = "shop:outpost-fare-seek-sale-leave"
                    self._offer_execution(
                        LEAVE_STORE_KEY, producer="shop-sell", work_id="outpost-fare:leave",
                        next_step="store.leave.send", expected_effect="outside-store",
                    )
                    return LEAVE_STORE_KEY
                step = self._shopping_approach_step(snapshot, STORE_HOME, requester="shop-sell")
                if step is not None:
                    self.last_reason = "shop:outpost-fare-sale-approach"
                    return self._town_producer_entry(
                        "_shopping_approach_key",
                        lambda: self._shopping_approach_key(snapshot, step, self.last_reason),
                        family="shop-sell")
                home_cash_sale.fare_census_refused(self, snapshot)
            ledger = self._supply_ledger(snapshot, self._planned_depth())
            reserved = []
            for item in snapshot.inventory:
                kept, _ = self._retention_reservation_detail(snapshot, item)
                if (not kept or item.is_recall_scroll or not item.known
                        or not item_available(self, snapshot, item, "shop-sell", "sell")):
                    continue
                # Only these existing supply rules distinguish a return
                # minimum from the larger departure/quest reservation.
                # Other equipment, mining tools and utility reserves stay.
                status = next((status for kind, status in ledger.items()
                               if kind != "recall" and self._store_item_is_supply(
                                   item, kind)), None)
                if status is None or (status.kind == "food"
                                      and snapshot.player.food_type == FOOD_TYPE_MANA):
                    continue
                # A character that can earn the fare by the fundraising dive (below) sells
                # nothing below what the next departure buys back (the procurement target,
                # ``required_departure``): the dive lives on that food and those escapes, and
                # a broke traveller cannot rebuy them.  n1-a life-550 2026-12-21 18:11: all
                # 14 rations (return floor 0) and 3 of 15 Teleports (target 15) fetched 112
                # of the 386 gold missing and left it with no food in Angwil.  A shallower
                # character has no dive for the gold: it keeps releasing down to the return
                # floor (#47, life-192).
                floor = (max(status.required_return, status.required_departure)
                         if dive_earns else status.required_return)
                available = min(item.count, status.count - floor)
                if available <= 0:
                    continue
                for store_type in stores:
                    if (store_type not in self._store_sale_refused
                            and self._store_accepts_sale(store_type, item)
                            and self._item_signature(item) not in self._unsellable_items):
                        reserved.append((store_type, item, available))
            # Plentiful means units releasable above the existing return floor;
            # pack order and normal store order provide deterministic ties.
            options = sorted(reserved, key=lambda option: -option[2])
        if not options and dive_earns:
            # No legal sale funds the fare: the existing fundraising dive earns it from
            # here.  Word of Recall keeps the wilderness position (world-movement-processor.cpp
            # recall_player: the way up sets no position), so it brings the character back
            # to this town; the fare then sends it home (above).
            self._outpost_fare_recovering = False
            self._outpost_fare_dive = True
            print("<outpost-fare-dive> no legal sale funds the Outpost fare: the fundraising "
                  f"dive earns it (gold {snapshot.player.gold})", flush=True)
            return None
        if snapshot.store is not None:
            store_type = snapshot.store.store_type
            pending = self._batch_sell_pending
            choice = next((option for option in options if option[0] == store_type
                           and (pending is None or self._sale_item_identity(option[1])
                                == pending["entries"][0]["signature"])), None)
            # Do not sell a less plentiful reservation just because we happen
            # to be in that shop; leave and approach the globally chosen one.
            if choice is not None and options[0][1] is choice[1]:
                _, item, available = choice
                price = getattr(self, "_outpost_fare_sale_prices", {}).get(
                    (store_type, self._sale_item_identity(item)))
                deficit = TOWN_TELEPORT_COST - snapshot.player.gold
                # No sale price is exported for pack items. First sell one
                # unit, observe its actual proceeds, then ceil the remaining
                # fare at that observed price. Never estimate a buy/sell ratio.
                quantity = min(available, (deficit + price - 1) // price if price else 1)
                with outpost_fare_sale(self, snapshot, item, quantity):
                    key = self._town_producer_entry(
                        "_batch_sell_key", lambda: self._batch_sell_key(snapshot, [item]),
                        family="shop-sell")
                if key is not None:
                    if key == LEAVE_STORE_KEY:
                        self._close_store_visit("outpost-fare-sale-ended")
                    self._offer_execution(
                        key, producer="shop-sell", work_id="outpost-fare:sale",
                        next_step="shop.sale.send", expected_effect="inventory/gold-effect",
                        continuation="shop.page.observe",
                    )
                    return key
            self._close_store_visit("outpost-fare-no-sale-here")
            self.last_reason = "shop:outpost-fare-seek-sale-leave"
            self._offer_execution(
                LEAVE_STORE_KEY, producer="shop-sell", work_id="outpost-fare:leave",
                next_step="store.leave.send", expected_effect="outside-store",
            )
            return LEAVE_STORE_KEY
        for store_type, item, available in options:
            step = self._shopping_approach_step(
                snapshot, store_type, requester="shop-sell")
            if step is not None:
                self.last_reason = "shop:outpost-fare-sale-approach"
                return self._town_producer_entry(
                    "_shopping_approach_key",
                    lambda: self._shopping_approach_key(snapshot, step, self.last_reason),
                    family="shop-sell")
            self._store_sale_refused.add(store_type)
        self.last_reason = "town:blocked:outpost-fare-no-sale"
        self._offer_execution_no_step(
            producer="town-plan", work_id="outpost-fare:recover",
            cause="no-reachable-unneeded-sale",
        )
        return WAIT_KEY

    @claims(ClaimOwner.STORE_ROUTER)
    def _town_teleport_key(
        self, snapshot: Snapshot, destination_town_id: int, *,
        producer: str = "store-router", reason: str = "town:teleport",
    ) -> str | None:
        previous = getattr(self, "_terminal_town_travel", None)
        self._terminal_town_travel = (producer, destination_town_id)
        try:
            return self._town_producer_entry(
                "town-teleport", lambda: self._town_teleport_dispatch_key(
                    snapshot, destination_town_id, producer=producer, reason=reason),
                family=producer,
            )
        finally:
            self._terminal_town_travel = previous

    def _town_teleport_dispatch_key(
        self, snapshot: Snapshot, destination_town_id: int, *,
        producer: str, reason: str,
    ) -> str | None:
        current_town_id = self._effective_town_id(snapshot)
        required_gold = (
            TOWN_TELEPORT_COST
            if destination_town_id == 0
            else 2 * TOWN_TELEPORT_COST
        )
        if snapshot.player.gold < required_gold:
            self.town_teleport_refusal = {
                "current_town_id": current_town_id,
                "destination_town_id": destination_town_id,
                "gold": snapshot.player.gold,
                "required_gold": required_gold,
            }
            self.last_reason = "town:teleport-refused-fare"
            return None
        result = self._town_teleport_route(snapshot, destination_town_id)
        travel = self._town_teleport_travel_key(
            snapshot, result, destination_town_id, producer, reason)
        if travel is not None:
            return travel
        if result.key is not None:
            self.last_reason = reason if result.route is not None else reason + "-step-off"
            if result.route is not None:
                self._declare_reach(
                    result.route.target, family=producer,
                    note="teleport-walk" if producer == "store-router" else None)
            return self._offer_town_teleport_leg(
                result.key, destination_town_id, producer, reason)
        return None

    def _offer_town_teleport_leg(
        self, key: str, destination_town_id: int, producer: str, reason: str
    ) -> str:
        """Declare ``key`` as a move of the inn leg to ``destination_town_id``.

        Its continuation (town.teleport.resume) asks the leg again, so a
        held leg moves as the leg would: the travel command where it serves,
        else the step.
        """
        self._offer_execution(
            key, producer=producer,
            work_id=f"teleport:{destination_town_id}",
            next_step="town.teleport.resume",
            arguments=(destination_town_id, reason),
            expected_effect=f"town:{destination_town_id}",
            continuation="town.teleport.resume", budget_ref="town-travel",
        )
        return key

    def _town_teleport_route(
        self, snapshot: Snapshot, destination_town_id: int
    ) -> TownTeleportRoute:
        """Select the exact teleport route and retain its graph rank."""
        positions = self._town_teleport_building_positions(snapshot)
        if positions is None:
            return TownTeleportRoute(failure="no-inn-type")
        if snapshot.player.position in positions:
            neighbors = self._walkable_neighbors(snapshot, snapshot.player.position)
            if neighbors:
                return TownTeleportRoute(
                    key=self._step_toward(snapshot, neighbors[0])
                )
            return TownTeleportRoute(failure="no-legal-exit")
        route = self._town_teleport_building_route(snapshot, positions)
        if route is None:
            return TownTeleportRoute(
                failure="no-inn-target" if not positions else "no-legal-path"
            )
        suffix = (
            "m" + chr(ord("a") + destination_town_id)
            if route.first_step in positions else ""
        )
        return TownTeleportRoute(
            route=route,
            key=self._step_toward(snapshot, route.first_step, tail=suffix),
        )

    def _town_teleport_route_key(
        self, snapshot: Snapshot, result: TownTeleportRoute,
        destination_town_id: int, reason: str,
    ) -> str | None:
        """The move along ``result``: the travel to the inn's side, else its step.

        For the producers that declare the route themselves (the fixed
        quests' q22 travel and prepare-return, both quest-request): the
        declaration's composed key is this move, its goal and BFS rank stay
        the route's; a held travel resumes as the inn leg
        (_town_teleport_travel_key).
        """
        return self._town_teleport_travel_key(
            snapshot, result, destination_town_id, "quest-request", reason,
        ) or result.key

    def _town_teleport_travel_key(
        self, snapshot: Snapshot, result: TownTeleportRoute,
        destination_town_id: int, producer: str, reason: str,
    ) -> str | None:
        """The game's travel to the inn's side while the route has not reached it.

        Owner 2026-11-01 「街での移動は可能な限りトラベルコマンドを活用して」
        (``town_travel``); the step onto the inn keeps its 'm' + destination
        tail, and where travel cannot serve this board the caller walks
        ``result.key``.  The travel is the leg's own move
        (_offer_town_teleport_leg): a held travel resumes by asking the leg
        again, not by the generic route.resume single step.
        """
        route = result.route
        if route is None or route.first_step in (
                self._town_teleport_building_positions(snapshot) or ()):
            return None
        travel = town_travel.building_key(self, snapshot, route.target, reason)
        if travel is None:
            return None
        return self._offer_town_teleport_leg(travel, destination_town_id, producer, reason)

    def _town_teleport_building_positions(
        self, snapshot: Snapshot
    ) -> frozenset[Position] | None:
        """The current town's teleport-building cells; None without one."""
        inn_type = TOWN_TELEPORT_BUILDING_TYPES.get(self._effective_town_id(snapshot))
        if inn_type is None:
            return None
        positions = frozenset(
            grid.position for grid in snapshot.grids.values()
            if grid.building_type == inn_type
        )
        if not positions and self._town_map_active(snapshot):
            position = self._town_map.building_position(inn_type)
            positions = frozenset({position}) if position is not None else frozenset()
        return positions

    def _town_teleport_building_route(
        self, snapshot: Snapshot, positions: frozenset[Position]
    ) -> TownMapRoute | None:
        """The route the teleport walk steps along; emits and records nothing."""
        return min(
            (candidate for candidate in (
                self._town_map_goal_route(snapshot, position) for position in positions
            ) if candidate is not None),
            key=lambda candidate: snapshot.player.position.distance_to(
                candidate.first_step
            ),
            default=None,
        )

    def _read_dungeon_recall_scroll_key(
        self, snapshot: Snapshot, recall: InventoryItem
    ) -> str | None:
        key = self._town_producer_entry(
            "_read_dungeon_recall_scroll_key",
            lambda: self._read_key(snapshot, recall), family="departure", board=snapshot)
        if key is None:
            return None
        recall_count = self._recall_issue_stock(snapshot)
        self._dungeon_recall_issue_watch = (
            snapshot.floor_key,
            snapshot.turn,
            recall_count,
        )
        self._post_owner_expectation(
            snapshot, "return:recall", "inventory", "recalling", "floor"
        )
        return key

    @claims(ClaimOwner.DEPARTURE)
    def _dungeon_recall_confirmation_key(
        self, snapshot: Snapshot
    ) -> str | None:
        """Share the pending dungeon-recall read guard between all issuers."""
        issue_watch = self._dungeon_recall_issue_watch
        if snapshot.player.recalling or issue_watch is None:
            self._offer_execution_no_step(
                producer="departure", work_id="return:recall-confirmation",
                cause="recall-confirmation-not-pending",
            )
            return None
        if not self._owner_may_select(
            snapshot, "return:await-recall-confirmation"
        ):
            self._dungeon_recall_issue_watch = None
            self._offer_execution_no_step(
                producer="departure", work_id="return:recall-confirmation",
                cause="recall-owner-unavailable",
            )
            return None
        watched_floor, issue_turn, pre_read_count = issue_watch
        if watched_floor != snapshot.floor_key:
            self._dungeon_recall_issue_watch = None
            self._offer_execution_no_step(
                producer="departure", work_id="return:recall-confirmation",
                cause="floor-changed",
            )
            return None
        recall_count = self._recall_issue_stock(snapshot)
        if snapshot.turn <= issue_turn or (
            recall_count < pre_read_count
            and snapshot.turn <= issue_turn + RECALL_ISSUE_CONFIRM_TURNS
        ):
            # Treat both the unchanged command-turn redraw and a consumed
            # scroll within the confirmation window as pending states. The
            # exported recalling flag can lag behind either, so reading again
            # can consume a second scroll.
            self.last_reason = "return:await-recall-confirmation"
            self._post_owner_expectation(
                snapshot,
                self.last_reason,
                "inventory",
                "recalling",
                "floor",
            )
            self._offer_execution(
                WAIT_KEY, producer="departure",
                work_id="return:recall-confirmation",
                next_step="recall.observe-activation",
                expected_effect="recall-activated",
            )
            return WAIT_KEY
        # The turn advanced without consuming the scroll: the command was
        # genuinely rejected, so one ordinary retry is safe.
        self._dungeon_recall_issue_watch = None
        self._owner_expectations.release("return:recall")
        self._offer_execution_no_step(
            producer="departure", work_id="return:recall-confirmation",
            cause="recall-command-rejected",
        )
        return None

    def _should_start_town_return(self, snapshot: Snapshot) -> bool:
        # Records WHICH condition ends the run in self._last_return_trigger, so the
        # decision log shows why every dive returned (see the depth_safety telemetry).
        if snapshot.in_town:
            return False
        # Owner 2026-11-24 「決戦装備にしたら速やかに最下層まで降りること。寄り道は不要。」: on the
        # finale expedition's way down to its floor (finale_descent) the return is the finale's
        # own line (finale_hold's, as on the relay floor), hunger with nothing to eat and the
        # Healing and *Healing* potions spent (owner 2026-11-25 (b)-5); no ordinary supply
        # return and no pack-full (n1-c life-221 2026-11-24 16:55:51 recalled
        # from 95F under pack-full after the loot walk filled the pack).
        if finale_descent.applies(self, snapshot):
            if snapshot.player.hungry and self._find_edible(snapshot) is None:
                return_start.set_trigger(self, "food-hungry")
                return True
            if finale_descent.return_due(self, snapshot):
                # The same line as the relay floor's; that floor keeps its trigger's name.
                return_start.set_trigger(self, (
                    finale_hold.RETURN_TRIGGER if finale_hold.relay_floor(self, snapshot)
                    else finale_descent.RETURN_TRIGGER))
                return True
            # Owner 2026-11-25 (maintainability review contradictions 1125, answer (b)-5,
            # 「回復の薬が尽きたら帰還する」, the Healing and the *Healing*, and its addition the same
            # day: on the relay floor as well): the pickup, the waiting and the pack-full return
            # stay off.
            if finale_descent.healing_spent(snapshot):
                return_start.set_trigger(self, finale_descent.HEALING_TRIGGER)
                return True
            return False
        # n1-e life-004 (2026-12-08): a Magic-Eater in the Anti-magic cave fights and escapes
        # with nothing the dungeon lets through; it goes back to town (magic_absorption).
        if magic_absorption.return_due(self, snapshot):
            return_start.set_trigger(self, magic_absorption.RETURN_TRIGGER)
            return True
        # A guardian floor climbed from (dive_floor ``climbing``, guardian_landing ``climb_floor``):
        # a Word of Recall out of it keeps the saved depth on it.
        if self._guardian_descent_blocked(snapshot) and not dive_floor.climbing(self, snapshot):
            return_start.set_trigger(self, "guardian-kit-insufficient")
            # Read by the dive judgement in _observe: this dive's own return.
            self._dive_guardian_return = True
            return True
        # Only a pack this dive filled (dive_haul ``filled_pack``): a pack the town sent out full
        # goes on with the dive (n1-a life-546 2026-12-09).
        if dive_haul.filled_pack(self, snapshot):
            return_start.set_trigger(self, "pack-full")
            return True
        # Hungry with nothing edible left ends ANY run — including mining and
        # scavenge dives, which the suppression below otherwise exempts from
        # every supply threshold. A fundraising character starved to death
        # behind that exemption (2026-07-17): income policy owns its economics,
        # never the character's survival.
        if snapshot.player.hungry and self._find_edible(snapshot) is None:
            return_start.set_trigger(self, "food-hungry")
            return True
        if (getattr(self, "_crossarea_fundraising_enforced", False)
                and self._fundraising_mode in {"mine", "scavenge"}):
            from hengbot.policy_fundraising import fundraising_run_verdict
            purpose = getattr(self, "_fundraising_run_purpose", None)
            if purpose is not None:
                verdict = fundraising_run_verdict(
                    self._fundraising_facts(snapshot), purpose
                )
                if verdict.must_return:
                    return_start.set_trigger(self, "fundraising-run-exhausted")
                    return True
        # Income dives own their completion/return policy in _fundraising_key.
        # Ordinary expedition supply thresholds must not bounce a freshly
        # launched scavenge or mining run straight back to town.
        if self._fundraising_mode in {"mine", "scavenge"}:
            return False
        ledger = self._supply_ledger(snapshot, snapshot.dungeon_level)
        if snapshot.player.class_id >= 0:
            if (
                self._deepest_floor_escape_kit_empty(snapshot)
                and (
                    ledger["teleport"].obtainable
                    or snapshot.dungeon_level > WALK_OUT_MAX_DEPTH
                )
            ):
                return_start.set_trigger(self, "escape-kit-empty")
                return True
            if random_quest_reserve.teleport_reserve_spent(self, snapshot):
                return_start.set_trigger(self, random_quest_reserve.RETURN_TRIGGER)
                return True
            if random_quest_reserve.blind_cures_spent(self, snapshot):
                return_start.set_trigger(self, random_quest_reserve.BLIND_CURES_RETURN_TRIGGER)
                return True
            # A resistance gap at the CURRENT floor -- not the next one, which
            # _is_descent_target already gates before a descent is taken -- means
            # the character is standing somewhere its present gear no longer
            # covers: Word of Recall can land at the save-backed deepest floor
            # after a resistance-granting item was swapped/stashed, or an amulet
            # swap mid-dive can drop a required resistance. Nothing previously
            # caught an EXISTING gap, only a prospective one on the next stairs.
            # Leaving the depth (the return itself) clears this, so it cannot
            # flap. DEPTH_ABILITY_REQUIREMENTS only starts at 20F, so shallow
            # (and Yeek Cave mining, capped at 13F) floors never trigger it.
            # Owner 2026-11-22 「城の50Fに帰還してすぐ38〜42Fへ登る」: on the Castle's climb the
            # 50F row starts no return (deep_climb).
            gap = deep_climb.floor_gaps(self, snapshot, destruction_use.gap_here(
                self, snapshot,
                self._missing_required_abilities(snapshot, snapshot.dungeon_level)))
            if gap:
                # Owner 2026-11-14 「50F以降で破壊手段なしの探索は許可しない。」: the *Destruction*
                # label alone is the means spent (destruction_use.means_spent_recall_key).
                return_start.set_trigger(self, (
                    destruction_use.MEANS_SPENT_TRIGGER
                    if gap == {DESTRUCTION_GATE_LABEL} else "resist-gap"))
                return True
            # Supervisor 2026-12-21 (n1-e life-022): the *Destruction* uses left fell to the
            # reserve on a 50F+ floor; the same return, earlier (destruction_reserve).
            if destruction_reserve.return_due(self, snapshot):
                return_start.set_trigger(self, destruction_reserve.RETURN_TRIGGER)
                return True
            # Owner 2026-11-21 「巻物が尽きたら取り込んだテレポートの杖、杖も尽きたら帰還して補給」: on the
            # floor the finale's regeneration climbed to, its own line, not the supply ledger
            # (n1-b life-416 2026-11-23 21:09:12 recalled from 98F under teleport-low with the
            # absorbed staff charged; finale_hold).
            relay = finale_hold.relay_floor(self, snapshot)
            if relay and finale_hold.return_due(self, snapshot):
                return_start.set_trigger(self, finale_hold.RETURN_TRIGGER)
                return True
            # Owner 2026-11-25: the relay floor recalls with the Healing and the *Healing* spent
            # too (finale_descent ``healing_spent``; the descent's branch above asks it first
            # wherever finale_descent applies).
            if relay and finale_descent.healing_spent(snapshot):
                return_start.set_trigger(self, finale_descent.HEALING_TRIGGER)
                return True
            ledger_shortages = [] if relay else self._ledger_return_shortages(
                ledger,
                snapshot.dungeon_level,
            )
            ledger_shortages = [
                status for status in ledger_shortages
                if status.kind in {"recall", "teleport", "cure"}
            ]
            if ledger_shortages:
                return_start.set_trigger(self, {
                    "recall": "recall-low",
                    "teleport": "teleport-low",
                    "cure": "cure-low",
                }[ledger_shortages[0].kind])
                return True
            # Supervisor 2026-12-05 (n1-d life-001): the drained INT that leaves the absorbed
            # offence or escape unreliable, with no Restore Intelligence carried, goes home for it
            # (casting_stat_drain.return_due: not before the shops can have restocked since the
            # town was left in that state).
            if casting_stat_drain.return_due(self, snapshot):
                return_start.set_trigger(self, casting_stat_drain.RETURN_TRIGGER)
                return True
            if snapshot.dungeon_level >= 1:
                if not self._expedition_light_ready(snapshot):
                    return_start.set_trigger(self, "light-low")
                    return True
            equipped_light = self._worn_light(snapshot)
            if equipped_light is None:
                return_start.set_trigger(self, "no-light")
                return True
            if (
                equipped_light.known
                and equipped_light.sval <= SV_LITE_LANTERN
                and equipped_light.fuel <= 0
                and self._light_refill_item(snapshot) is None
            ):
                return_start.set_trigger(self, "light-empty")
                return True
            knows_downstairs = bool(self._remembered_downstairs) or any(
                grid.known and grid.has_down_stairs
                for grid in snapshot.grids.values()
            )
            if (knows_downstairs and not relay
                    and self._next_depth_supply_shortage(snapshot)):
                return_start.set_trigger(self, "next-depth-kit")
                return True
        # Hunger-without-food already returned True above (it runs before the
        # fundraising exemption); with something edible carried, the survival
        # gate eats instead of ending the run. Note the trigger fires only at
        # the ACTUAL hungry bands (hungry/weak/fainting), not below Full —
        # "normal" is a wide band with ample margin to reach town, and bailing
        # there abandoned deep dives far too eagerly.
        return False

    def _return_route_key(
        self, key: str | None, *, step: str, work_id: str,
        expected_effect: str = "return-route-progress",
    ) -> str | None:
        """The return producer names its selected movement or search step."""
        if key is None:
            self._offer_execution_no_step(
                producer="departure", work_id=work_id,
                cause=f"{step}-unavailable",
            )
        else:
            self._offer_execution(
                key, producer="departure", work_id=work_id,
                next_step=step, expected_effect=expected_effect,
                continuation="return.seek-exit",
            )
        return key

    def _return_exit_locked(self, snapshot: Snapshot) -> bool:
        """The ordinary town return may not leave this floor (quest lock).

        Shared by the return owner and the emergency-return loot gate.
        """
        return (
            self._one_shot_quest_exit_lock_held(snapshot)
            and not self._light_releases_quest_exit(snapshot)
        )

    def _one_shot_quest_exit_lock_held(self, snapshot: Snapshot) -> bool:
        """The quest lock before the light release (pure move)."""
        active_fixed = self._active_fixed_quest_id(snapshot)
        return bool(
            self._quest_floor_exit_locked(snapshot)
            or active_fixed is not None and self._fixed_quest_is_once(active_fixed)
        )

    def _light_releases_quest_exit(self, snapshot: Snapshot) -> bool:
        """USER DECISION 2026-10-25「油を持って入り、微かなら帰る」(B).

        A faint light with nothing to refill or wield releases the one-shot
        quest lock; the ordinary light-low return then leaves (the quest
        fails).
        """
        from hengbot import angband_finale_battle  # import cycle
        return (
            not snapshot.in_town
            # The 99F/100F battle's floors open by its recall cases alone (_quest_floor_exit_locked).
            and not angband_finale_battle.applies(self, snapshot)
            and self._light_judgment(snapshot).releases_one_shot_quest
            and self._one_shot_quest_exit_lock_held(snapshot)
        )

    def _emergency_return_progressing(self, snapshot: Snapshot) -> bool:
        """Whether the emergency return is actually under way on this board.

        USER DECISION 2026-10-02 19:0x 「帰還が進んでいる間だけ止める」: normal
        loot is shut out by ``_emergency_return_active`` only while the
        return progresses -- Word of Recall read and waiting (game-reported
        ``recalling``, or a recall read whose activation is still being
        confirmed), or the latched return walking to the exit.  On a floor
        the return may not leave (quest exit lock) and with no recall under
        way, the flag no longer blocks pickups.
        """
        if not self._emergency_return_active:
            return False
        if snapshot.player.recalling:
            return True
        if self._dungeon_recall_issue_watch is not None:
            return True
        return self._returning_to_town and not self._return_exit_locked(snapshot)

    def _recall_wait_collect_key(self, snapshot: Snapshot) -> str | None:
        """The calm recall wait's pickup (loot-before-recall, user 2026-09-23; owner 2026-11-17
        「待ちの残りで届く所まで」, recall_wait_reach; owner 2026-11-18 「見える敵がいなければ拾う」,
        ``_loot_before_recall_calm``), else None.  The return owner's wait asks it, and so does
        deep_recall_loot before the emergency ladder in the wait of deep_teleport's Recall
        (owner 2026-11-23).  On 50F+, with no known way within the reach, the walk crosses the
        cells the map does not hold (recall_wait_unknown_path, owner 2026-11-23 「見ていない
        マスも通って向かう」)."""
        if not self._loot_before_recall_calm(snapshot):
            return None
        self._rearm_navigation_ledger_loot()
        hostiles = self._strategic_hostiles(snapshot)
        # Supervisor 2026-11-28 (rule 3): the hunt piles first, nearest first, within the same
        # reach (hunt_items ``walk_key``; replaces the 2026-11-17 Q3 order for them only).
        collecting = hunt_items.walk_key(
            self, snapshot, hostiles,
            max_path_distance=recall_wait_reach.max_path_distance(self, snapshot),
            kill_drops_too=False)
        if collecting is None:
            collecting = self._normal_loot_key(
                snapshot,
                hostiles,
                max_path_distance=recall_wait_reach.max_path_distance(self, snapshot),
                seek_reason="return:seek-loot",
            )
        if collecting is None:
            collecting = recall_wait_unknown_path.key(self, snapshot, hostiles)
        if collecting is not None:
            self._offer_execution(
                collecting, producer="departure",
                work_id="return:collect-before-recall",
                next_step="return.collect-visible-loot",
                expected_effect="visible-loot-collected",
                continuation="recall.observe-arrival",
            )
        return collecting

    @claims(ClaimOwner.DEPARTURE)
    def _return_to_town_key(
        self,
        snapshot: Snapshot,
        hostiles: list[MonsterState],
        *,
        allow_recall: bool = True,
    ) -> str | None:
        player = snapshot.player
        if snapshot.in_town:
            self._dungeon_recall_issue_watch = None
            self._offer_execution_no_step(
                producer="departure", work_id="return-to-town",
                cause="already-in-town",
            )
            return None
        if self._return_exit_locked(snapshot):
            # A quest exit is represented as up-stairs, but ordinary pack/light/
            # supply returns must never fail a one-shot quest. Survival escapes
            # run earlier and remain intentionally permitted.
            self._returning_to_town = False
            self._note_return_end()
            self._last_return_trigger = None
            self._offer_execution_no_step(
                producer="departure", work_id="return-to-town",
                cause="quest-exit-locked",
            )
            return None
        if self._should_start_town_return(snapshot) or player.recalling:
            return_start.start(self)
        if not self._returning_to_town:
            self._offer_execution_no_step(
                producer="departure", work_id="return-to-town",
                cause="return-not-requested",
            )
            return None

        # Owner 2026-11-07 「敵がいなくなったら目が見えるまで休む。」  n1-c life-156
        # (迷宮12階): its attacker dead, the blind player walked the latched return
        # 21 cells and took an up-shaft to 10F blind, landing beside the unseen
        # attackers that killed it.  Blind, with no unseen attacker left (none hit
        # it since it went blind, or a kill followed the last blow:
        # status_cure.attacker_gone) and nothing hitting or in sight, rest until
        # it sees (status_cure.wait_for_sight_key) before any walk or stair; a
        # biter between its blows keeps the walk and its strikes (n1-a life-466,
        # n1-b life-299).  A running Recall keeps its own wait.
        if (not player.recalling and status_cure.attacker_gone(self, snapshot)
                and (sight := status_cure.wait_for_sight_key(
                    self, snapshot, RETURN_WAIT_SIGHT_REASON, producer="departure")) is not None):
            return sight
        here = snapshot.grid_at(player.position)
        # Never up the stair back to the floor an escape by stairs just left (fled_floor_stairs;
        # n1-a life-535: the emergency's '>' from the summoner's 40F, then this '<' loaded the
        # same 40F, 19 times): with Recall read it waits below, else Recall or another up stair.
        if here is not None and self._is_upstairs_target(snapshot, here):
            self.last_reason = "return:ascend"
            self._offer_execution(
                UP_STAIRS_KEY, producer="departure",
                work_id=f"return:ascend:{snapshot.floor_key}",
                next_step="stair.ascend.send",
                expected_effect="floor-change",
                continuation="departure.observe-arrival",
            )
            return UP_STAIRS_KEY

        pending_recall = self._dungeon_recall_confirmation_key(snapshot)
        if pending_recall is not None:
            return pending_recall

        if player.recalling:
            # loot-before-recall (user 2026-09-23, 「見えている分は全部拾う」
            # / 「待ち時間だけに統一（推奨）」): the scroll has been read and
            # its countdown (randint0(21) + 15 game turns) cannot be shortened
            # or cancelled, so the decisions it costs are spent collecting what
            # is visible rather than standing on the spot the drop fell on.
            # Nothing above this rung changes: survival, the emergencies and
            # every escape rule already outrank the whole return owner, and the
            # calm test is re-decided on every board, so one hostile appearing
            # (or any non-zero threat prediction) restores the wait on that
            # same decision.  Whatever is not collected when the recall fires
            # is abandoned, exactly as before.  Owner 2026-11-17 「待ちの残りで
            # 届く所まで」: only the items the rest of the countdown surely
            # reaches (recall_wait_reach); none to walk back to.
            collecting = self._recall_wait_collect_key(snapshot)
            if collecting is not None:
                return collecting
            self.last_reason = "return:wait-recall"
            wait = recall_wait_rest.key(self, snapshot)
            self._offer_execution(
                wait, producer="departure", work_id="return:recall-wait",
                next_step="recall.observe-arrival",
                expected_effect="floor-change",
            )
            return wait

        # A previously latched return bypasses the ordinary light-upkeep block
        # later in _decide.  Refill here before trying to read Word of Recall:
        # Hengband rejects reading in darkness without consuming a turn, which
        # otherwise repeats READ_KEY + slot until the loop watchdog stops us.
        if not player.confused:
            darkness_recovery = self._darkness_recovery_key(snapshot)
            # The same bypass skips the ordinary low-fuel refill. A known worn
            # lantern shows its fuel, and another light source can keep the
            # own grid visible after it burns out, so refill it from carried
            # oil whether or not the grid is dark (issue #65).
            worn_light = next(
                (item for item in snapshot.equipment if item.is_light), None
            )
            if (
                darkness_recovery is None
                and worn_light is not None
                and worn_light.known
                and worn_light.is_lantern
            ):
                refill = self._light_refill_item(snapshot)
                if refill is not None:
                    self.last_reason = "refill-light"
                    darkness_recovery = reserved_item_command(
                        self, snapshot, "refill", refill
                    )
            if darkness_recovery is None:
                # An exhausted worn light beside a carried lantern and oil:
                # another source can keep the own grid visible, so the dark
                # rule does not run; wield the lantern for the refill (#85).
                lantern = self._empty_lantern_to_restore(snapshot)
                if lantern is not None:
                    self.last_reason = "restore-lantern"
                    darkness_recovery = self._equipment_wield(
                        snapshot, "light-loadout", lantern, "light"
                    )
            if darkness_recovery is not None:
                self._offer_execution(
                    darkness_recovery, producer="departure",
                    work_id="return:darkness-recovery",
                    next_step="return.restore-light",
                    expected_effect="light-restored",
                    continuation="return.seek-exit",
                )
                return darkness_recovery
        dark_locomotion = self._dark_locomotion_key(snapshot)
        if dark_locomotion is not None:
            self._offer_execution(
                dark_locomotion, producer="departure",
                work_id="return:dark-locomotion",
                next_step="return.move-in-darkness",
                expected_effect="return-route-progress",
            )
            return dark_locomotion

        recall = self._find_recall_scroll(snapshot)
        if (
            allow_recall
            # Where the dungeon's top leaves for the wilderness (Angband), walking
            # out only reaches the floor that reads Recall anyway: read it here
            # (loop 3, #47, n1-c life-055; life-139, 8 minutes on 2F whose one
            # '<' was a shaft to the wilderness).
            and (snapshot.dungeon_level > WALK_OUT_MAX_DEPTH
                 or self._walk_out_ends_in_wilderness())
            and recall is not None
            and not player.blind
            and not player.confused
            and self._can_read_scrolls(snapshot)
            and self._owner_may_select(snapshot, "return:recall")
        ):
            self.last_reason = "return:recall"
            key = self._read_dungeon_recall_scroll_key(snapshot, recall)
            self._offer_execution(
                key, producer="departure", work_id="return:recall",
                next_step="recall.scroll.send",
                arguments=(recall.slot,),
                expected_effect="recall-activated",
                continuation="recall.observe-arrival",
            )
            return key

        # Every walk home below (to a known up-stair, a secret wall, the
        # frontier) answers a melee blow of an unseen attacker with a strike
        # first (owner 2026-11-01 21h, answer 3 「どちらも先に反撃」;
        # unseen_strike).  n1-b life-299 (2026-11-03 01:26, オークの洞窟19階):
        # blind, its cures spent, it walked 26 cells to the known up-stair
        # bitten by a ヴラスタ on every step (HP 505 -> 252).
        # An up-stair one step away is the one walk that still escapes it
        # (owner 2026-11-03 「階段が隣などとても近くにある場合を除き徒歩での
        # 逃走は絶対に間に合わない。」).
        if not unseen_strike.up_stair_beside(self, snapshot) and (
                strike := unseen_strike.key(
                    self, snapshot, hostiles, unseen_strike.RETURN_REASON)) is not None:
            return strike

        self._claim_target_capture = []
        try:
            upstairs_step = self._escape_state.read_once(
                snapshot,
                "return:upstairs-step",
                lambda: self._nearest_goal_step(
                    snapshot, lambda grid: self._is_upstairs_target(snapshot, grid)),
            )
        finally:
            upstairs_step_target = self._take_claim_target()
        # Round 4 (F4), for the town hold: ``read_once`` caches the step for the
        # decision, so a second read captures nothing; keep the target beside
        # the cached step in the same per-decision ledger.
        if upstairs_step_target is not None:
            self._escape_state.ledger[CLAIM_UPSTAIRS_TARGET_KEY] = upstairs_step_target
        else:
            upstairs_step_target = self._escape_state.ledger.get(
                CLAIM_UPSTAIRS_TARGET_KEY
            )
        assert upstairs_step is None or isinstance(upstairs_step, Position)
        wall_owner = (
            self._escape_state.owner == "return"
            and self._escape_state.rung == "return:seek-secret-wall"
        )
        # A latched return owns the decision before the ordinary stuck-escape
        # rung below _decide, so a long wander or wall search would otherwise
        # reach the broader navigation no-progress limit first. Once the
        # existing stuck bound expires, use a carried readable Recall scroll
        # if no reachable upstairs route was found above, ahead of the search.
        if (
            upstairs_step is None
            and self._stuck_escape_streak >= STUCK_ESCAPE_LIMIT
            and not player.blind
            and not player.confused
            and self._can_read_scrolls(snapshot)
        ):
            recall = self._find_recall_scroll(snapshot)
            if recall is not None:
                self._stuck_escape_streak = 0
                if wall_owner:
                    self._escape_state.release()
                self._note_return_start(None)
                self.last_reason = "stuck:recall-escape"
                return self._read_dungeon_recall_scroll_key(snapshot, recall)

        if wall_owner:
            if upstairs_step is None:
                self._escape_state.stable_decisions = 0
            else:
                self._escape_state.stable_decisions += 1
                if self._escape_state.stable_decisions >= 2:
                    self._escape_state.release()
                    self.last_reason = "return:seek-upstairs"
                    if self._escape_state.owner != "disengage":
                        self._escape_state.enter("return", self.last_reason)
                    self._declare_reach(upstairs_step_target)
                    return self._return_route_key(
                        self._step_toward(snapshot, upstairs_step),
                        step="return.seek-upstairs",
                        work_id="return:upstairs-route",
                    )

            # A temporary occupant can split a one-tile corridor in the
            # remembered movement graph for one decision. Once that hands the
            # exit search to the wall owner, keep consuming its existing search
            # budgets instead of letting a single clear redraw reverse course.
            # A carried digger digs toward the way up instead of searching
            # (owner 2026-11-02, walkout_dig).
            if upstairs_step is None and (dig := walkout_dig.key(self, snapshot)) is not None:
                return dig
            if (
                not self._is_forgetting_maze(snapshot)
                and not player.blind
                and not player.confused
            ):
                if search_ban.banned(snapshot):
                    # 99F/100F (search_ban): a door detection instead, never the search.
                    detected = search_ban.detect_key(self, snapshot)
                    if detected is not None:
                        return detected
                elif self._undersearched_walls(player.position):
                    self._record_wall_search(player.position)
                    self.last_reason = "return:search-upstairs"
                    return self._return_route_key(
                        SEARCH_KEY, step="return.search-wall",
                        work_id="return:wall-search",
                        expected_effect="wall-observation",
                    )
                self._claim_target_capture = []
                try:
                    step = self._secret_wall_search_step(snapshot)
                finally:
                    step_target = self._take_claim_target()
                if step is not None:
                    self.last_reason = "return:seek-secret-wall"
                    self._declare_reach(step_target)
                    return self._return_route_key(
                        self._step_toward(snapshot, step),
                        step="return.seek-secret-wall",
                        work_id="return:secret-wall-route",
                    )

            # No wall-search budget remains reachable. Release ownership so the
            # normal return rungs (including a currently valid stair path) can
            # make progress.
            self._escape_state.release()

        if upstairs_step is not None:
            self.last_reason = "return:seek-upstairs"
            if self._escape_state.owner != "disengage":
                self._escape_state.enter("return", self.last_reason)
            self._declare_reach(upstairs_step_target)
            return self._return_route_key(
                self._step_toward(snapshot, upstairs_step),
                step="return.seek-upstairs", work_id="return:upstairs-route",
            )

        if self._is_oscillating():
            # The ordinary exploration owner has an oscillation breakout below,
            # but a latched return exits through this method first. Give walking
            # returns the same unknown probe/search escape instead of repeating
            # a four-cell frontier cycle forever.
            step = self._probe_unknown_step(snapshot)
            if step is not None:
                self._clear_explore_path(ExplorationPathOutcome.PAUSE)
                self.last_reason = "return:probe"
                return self._return_route_key(
                    self._step_toward(snapshot, step),
                    step="return.probe-route", work_id="return:probe",
                )
            if (
                not self._is_forgetting_maze(snapshot)
                and not player.blind
                and not player.confused
                and self._undersearched_walls(player.position)
                and not search_ban.banned(snapshot)
            ):
                self._record_wall_search(player.position)
                self._clear_explore_path(ExplorationPathOutcome.PAUSE)
                self.last_reason = "return:search-upstairs"
                return self._return_route_key(
                    SEARCH_KEY, step="return.search-wall",
                    work_id="return:wall-search",
                    expected_effect="wall-observation",
                )
        step = self._explore_step(snapshot)
        if (
            step is not None
            # Exploring reveals cells only by light. With no light of its own
            # and nothing to refill or wield, each step into an unlit corridor
            # reveals nothing and the darkness owner above walks it back
            # (issue #81); on this readable cell the carried scroll ends the
            # walk instead.
            and snapshot.light_radius == 0
            and self._light_refill_item(snapshot) is None
            and self._darkness_torch(snapshot) is None
            and allow_recall
            and recall is not None
            and not player.blind
            and not player.confused
            and self._can_read_scrolls(snapshot)
            and self._owner_may_select(snapshot, "return:recall")
        ):
            self.last_reason = "return:recall"
            key = self._read_dungeon_recall_scroll_key(snapshot, recall)
            self._offer_execution(
                key, producer="departure", work_id="return:recall",
                next_step="recall.scroll.send",
                arguments=(recall.slot,),
                expected_effect="recall-activated",
                continuation="recall.observe-arrival",
            )
            return key
        if step is not None:
            if self._is_oscillating():
                # 通常の探索の抜け出し（breakout:seek-frontier）と同じく、
                # 経路が見つかったら振動の履歴を捨てる。残すと 8 回の壁の
                # 探索が履歴を数マスに留め、着いたマスごとにまた振動と判定され
                # 1 マス進むたびに探索を繰り返して見張りに止められる。
                self._recent.clear()
            self.last_reason = "return:explore"
            self._declare_explore_goal()
            return self._return_route_key(
                self._step_toward(snapshot, step),
                step="return.explore-for-exit",
                work_id="return:explore",
            )

        # Returning without a recall scroll requires an up-stair, which may be
        # hidden behind a secret door. This cannot use the ordinary secret-wall
        # sweep below: the return owner exits earlier, and that sweep is disabled
        # whenever any down-stair is known. Search likely wall exits after all
        # reachable floor/frontier exploration is exhausted; a carried digger
        # digs toward the way up instead (owner 2026-11-02, walkout_dig).
        dig = walkout_dig.key(self, snapshot)
        if dig is not None:
            return dig
        # The income run's floor exit asks the same ladder (_secret_wall_exit).
        wall_exit = self._secret_wall_exit(snapshot)
        if wall_exit is not None:
            kind, value, step_target = wall_exit
            if kind == SECRET_WALL_DETECT:
                return value
            if kind == SECRET_WALL_SEARCH:
                self.last_reason = "return:search-upstairs"
                return self._return_route_key(
                    value, step="return.search-wall",
                    work_id="return:wall-search",
                    expected_effect="wall-observation",
                )
            self.last_reason = "return:seek-secret-wall"
            self._declare_reach(step_target)
            if self._escape_state.owner != "disengage":
                self._escape_state.enter("return", self.last_reason)
            return self._return_route_key(
                self._step_toward(snapshot, value),
                step="return.seek-secret-wall",
                work_id="return:secret-wall-route",
            )
        # Every reachable wall searched: the navigation bound's escape, not a wander
        # (_searched_out_escape, n1-b life-433).
        searched_out = self._searched_out_escape(snapshot)
        if searched_out is not None:
            return searched_out

        step = self._least_visited_neighbor(snapshot)
        if step is not None:
            self.last_reason = "return:wander"
            return self._return_route_key(
                self._step_toward(snapshot, step),
                step="return.wander-for-exit", work_id="return:wander",
            )

        self.last_reason = "return:wait"
        self._offer_execution(
            WAIT_KEY, producer="departure", work_id="return:wait",
            next_step="return.wait-for-route",
            expected_effect="route-available",
        )
        return WAIT_KEY

    def _town_entrance_cells(self, snapshot: Snapshot) -> set[Position]:
        """Known modal store/building cells that routes should avoid crossing."""
        if not snapshot.in_town:
            return set()
        self._refresh_town_facts(snapshot)
        if self._town_entrance_cache is not None:
            return set(self._town_entrance_cache)
        # _town_emitted_entrances preserves a legacy ``store_number is not None``
        # predicate and therefore includes ordinary parsed grids whose sentinel
        # is -1.  The visit set uses the real modal-cell predicates and retains
        # observed entrances after they leave the emitted window.
        entrances = set(self._town_visit_entrances)
        if self._town_map_active(snapshot):
            entrances.update(self._town_map.stores.values())
            entrances.update(self._town_map.buildings.values())
            for positions in self._town_map.quest_buildings.values():
                entrances.update(positions)
            for positions in self._town_map.quest_entrances.values():
                entrances.update(positions)
        self._town_entrance_cache = frozenset(entrances)
        return set(self._town_entrance_cache)

    def _town_map_goal_step(
        self,
        snapshot: Snapshot,
        target: Position | None,
        *,
        blocked: set[Position] | None = None,
        allow_entrance_fallback: bool = True,
    ) -> Position | None:
        """BFS to a specific static-town-map tile (store or dungeon entrance).

        Unlike _nearest_goal_step, the goal is matched by POSITION rather than by
        an emitted grid flag, so it still works at night: an unlit store/entrance
        tile is absent from snapshot.grids, yet the town map remembers where it
        is and merged it into the walkable set. Returns the first step, or None if
        already there / unreachable across the remembered walkable tiles.
        """
        route = self._town_map_goal_route(
            snapshot, target, blocked=blocked,
            allow_entrance_fallback=allow_entrance_fallback,
        )
        return route.first_step if route is not None else None

    def _town_map_goal_route(
        self,
        snapshot: Snapshot,
        target: Position | None,
        *,
        blocked: set[Position] | None = None,
        allow_entrance_fallback: bool = True,
    ) -> TownMapRoute | None:
        """Return the selected target, first step and remaining BFS edges.

        The ping-pong guard's answer binds every town walk here (pingpong_guard
        ``town_route``): a goal it gave up on this visit has no route, and its
        left cells are kept off while a way avoids them.
        """
        if target is None:
            return None
        start = snapshot.player.position
        if start == target:
            return None
        blocked = blocked or set()
        left, given_up = pingpong_guard.town_route(self, snapshot, target)
        if given_up:
            return None
        route = None
        if left - {start, target} - blocked:
            # A way round the left cells that crosses no store door and no refused
            # pile; else the walk as before (the guard reads the round again).
            route = self._town_map_goal_route_memo(
                snapshot, target, blocked | (left - {start, target}), False,
                admit_piles=False)
        if route is None:
            route = self._town_map_goal_route_memo(
                snapshot, target, blocked, allow_entrance_fallback)
        pingpong_guard.note_route(self, snapshot, route)
        return route

    def _town_map_goal_route_memo(
        self, snapshot: Snapshot, target: Position, blocked: set[Position],
        allow_entrance_fallback: bool, *, admit_piles: bool = True,
    ) -> TownMapRoute | None:
        """``_town_map_goal_route``'s search, memoized for the decision board."""
        start = snapshot.player.position
        entrance_cells = self._town_entrance_cells(snapshot)
        entrance_cells.discard(start)
        entrance_cells.discard(target)
        routes = None
        decision_board = self._map_predicate_snapshot
        if decision_board is not None and decision_caches_enabled():
            entry = _town_route_memo.get(self)
            if entry is None or entry[0] is not decision_board:
                entry = (decision_board, {})
                _town_route_memo[self] = entry
            routes = entry[1]
            question = (id(snapshot), target, frozenset(blocked), allow_entrance_fallback,
                        frozenset(entrance_cells), explicit_pickup_cells_now(), admit_piles)
            hit = routes.get(question)
            if (hit is not None and hit[0] is snapshot and hit[1] is self._floor_t
                    and hit[2] is self._door_t and hit[3] == len(self._door_t)
                    and hit[4] is self._rubble_t):
                return hit[5]
        route = self._town_map_goal_route_search(
            snapshot, start, target, blocked, entrance_cells, allow_entrance_fallback,
            admit_piles=admit_piles)
        if routes is not None:
            routes[question] = (snapshot, self._floor_t, self._door_t, len(self._door_t),
                                self._rubble_t, route)
        return route

    def _town_map_goal_route_search(
        self, snapshot: Snapshot, start: Position, target: Position,
        blocked: set[Position], entrance_cells: set[Position],
        allow_entrance_fallback: bool, *, admit_piles: bool = True,
    ) -> TownMapRoute | None:
        """The BFS of ``_town_map_goal_route``; ``admit_piles`` False: no crossing of the
        refused piles either."""
        route_attempts = (blocked | entrance_cells, blocked)
        if not allow_entrance_fallback:
            route_attempts = route_attempts[:1]
        for route_blocked in route_attempts:
            seen = {start}
            queue: deque[tuple[Position, Position | None, int]] = deque(
                [(start, None, 0)]
            )
            while queue:
                pos, first_step, edges = queue.popleft()
                if pos == target:
                    assert first_step is not None
                    return TownMapRoute(target, first_step, edges)
                for neighbor in self._walkable_neighbors(snapshot, pos):
                    if neighbor in seen or neighbor in route_blocked:
                        continue
                    seen.add(neighbor)
                    queue.append(
                        (
                            neighbor,
                            neighbor if first_step is None else first_step,
                            edges + 1,
                        )
                    )
        # No way avoids the refused piles (shown or remembered): cross them
        # rather than leave the walk without a path (town_pack_budget
        # ``admit_route_piles``).
        refused = refused_piles(self, snapshot) - explicit_pickup_cells_now()
        if not refused or not admit_piles:
            return None
        with explicit_pickup_cells(explicit_pickup_cells_now() | refused):
            route = self._town_map_goal_route_search(
                snapshot, start, target, blocked, entrance_cells, allow_entrance_fallback)
        if route is not None:
            admit_route_piles(self, snapshot, {route.first_step} & refused)
        return route

    def _town_map_descent_entrance(self, snapshot: Snapshot) -> Position | None:
        """The town map's '>' entrance, but only when the bot would descend on
        foot: fundraising mines level 1, and a shallow run (deepest below the
        recall threshold) walks in. A deep run returns by Word of Recall from
        anywhere in town (see _town_special_key), so it needs no entrance route.
        """
        if not self._town_map_active(snapshot):
            return None
        if self._town_map.entrance is None:
            return None
        entrance = snapshot.grids.get(self._town_map.entrance)
        remembered_suppressed_entrance = (
            entrance is None
            and self._town_restock_suppressed
        )
        if not remembered_suppressed_entrance and (
            entrance is None or not self._is_active_dungeon_entrance(entrance)
        ):
            return None
        if self._town_restock_suppressed:
            # A deep character with no recall scroll loses its saved depth here,
            # but an L1 walk-in is the only remaining departure; do not turn it
            # into an unsupplied deep recall. This departure-only bypass also
            # skips _fundraising_departure_ready's kit/light/HP gate; light is
            # checked by _descent_is_blocked, and DESCEND_MIN_HP_RATIO remains
            # the final HP backstop before the entrance command is emitted.
            return self._town_map.entrance
        if (
            self._fundraising_mode in {"mine", "scavenge"}
            or self._deepest_level < RECALL_MIN_DEPTH
            or self._recall_cannot_reach(snapshot, self._active_dungeon_target())
        ):
            return self._town_map.entrance
        return None

    def _town_unseen_descent_wait_key(self, snapshot: Snapshot) -> str | None:
        """Wait out the unseen attack's quiet window that defers the town's walk-in.

        The descent step defers a stair in the area of an unseen attack that continues
        (``_in_unseen_attack_area``, n1-a life-508); in the dungeon the idle layer then
        wanders until the area lifts, but in town the idle layer is the town end, which
        judges the recall departure and stops by name.  n1-a life-530 (2026-11-17 17:38,
        the no-safe-destination mining set, run 2 of 2): an unseen attacker hit it at
        (31, 124) on the way to the Yeek entrance (31, 150); the retreat retired 163 game
        turns later with 37 of the 200-turn quiet window left, the entrance was still in
        the area, and the town end stopped as town:blocked:survival:depth_abilities (the
        Angband 50 landing, not the walk-in's).  The wait lasts only while the window of
        the last hit runs: an armed retreat past it falls through as before.
        """
        if not snapshot.in_town or self._descent_refusal_reason != "unseen-attack-area":
            return None
        last_hit_turn = getattr(self, "_unseen_last_hit_turn", None)
        if (last_hit_turn is None
                or not 0 <= snapshot.turn - last_hit_turn < UNSEEN_LOOT_QUIET_TURNS):
            return None
        entrance = self._town_map_descent_entrance(snapshot)
        if entrance is None or not self._in_unseen_attack_area(snapshot, entrance):
            return None
        self.last_reason = "town:unseen-attack-quiet-wait"
        return WAIT_KEY

    def _town_walk_in_entrance(self, snapshot: Snapshot) -> Position | None:
        """The dungeon entrance this town visit could walk into, if any.

        The two sources the descent router itself consults while in town
        (``_descent_step``): an emitted grid this dungeon target accepts as a
        walking route, and the static town map's own entrance tile.
        """
        for position, grid in snapshot.grids.items():
            if (
                self._is_descent_target(snapshot, grid)
                and not self._is_downstairs_expired(position)
            ):
                return position
        return self._town_map_descent_entrance(snapshot)

    def _effective_town_id(self, snapshot: Snapshot) -> int:
        """Recover a missing town id from exported, player-known landmarks."""
        if snapshot.town_id >= 0:
            return snapshot.town_id
        observed_buildings = {
            grid.building_type: grid.position
            for grid in snapshot.grids.values()
            if grid.known and grid.building_type >= 0
        }
        if not observed_buildings:
            # Preserve synthetic/legacy snapshots that predate town metadata.
            return 0 if 0 in self._town_maps else -1
        scored: list[tuple[int, int]] = []
        for town_id, town_map in self._town_maps.items():
            matches = sum(
                town_map.building_position(building_type) == position
                for building_type, position in observed_buildings.items()
            )
            if matches:
                scored.append((matches, town_id))
        if not scored:
            return 0 if 0 in self._town_maps else -1
        best_score = max(score for score, _town_id in scored)
        winners = [town_id for score, town_id in scored if score == best_score]
        return winners[0] if len(winners) == 1 else -1

    def _town_map_active(self, snapshot: Snapshot) -> bool:
        # The static Outpost layout is loaded AND matches this surface floor,
        # so the whole fixed town is effectively known (walls included).
        # Legacy/synthetic snapshots use -1 for an unknown town id; preserve
        # the historical single-map Outpost behavior for them.  Real new
        # snapshots select strictly by the emitter's town id.
        town_id = self._effective_town_id(snapshot)
        selected = self._town_maps.get(town_id)
        if selected is not None:
            self._town_map = selected
        return (
            selected is not None
            and snapshot.in_town
            and (snapshot.width or max((p.x for p in snapshot.grids), default=-1) + 1)
            == selected.width
            and (snapshot.height or max((p.y for p in snapshot.grids), default=-1) + 1)
            == selected.height
        )

    def _on_town_border(self, snapshot: Snapshot, pos: Position) -> bool:
        # A town is a fixed walled map; its passable border tiles are the roads
        # that lead OFF this tile into the adjacent open wilderness. Stepping onto
        # one leaves the safe town (a clvl-4 bot wandered out this way and a
        # Cyclops killed it), so town wandering must shun the outer ring.
        if not snapshot.in_town:
            return False
        if snapshot is self._map_predicate_snapshot:
            if pos in self._town_border_cache:
                return self._town_border_cache[pos]
        result = bool(
            snapshot.width > 0
            and snapshot.height > 0
            and (
            pos.y == 0
            or pos.x == 0
            or pos.y == snapshot.height - 1
            or pos.x == snapshot.width - 1
            )
        )
        if snapshot is self._map_predicate_snapshot:
            self._town_border_cache[pos] = result
        return result
