from __future__ import annotations

from collections import Counter, deque
from heapq import heappop, heappush
from itertools import count
from hengbot import deep_detection_rod, deep_fall_guard, deep_turnback, destruction_means, loot_memory, finale_descent, means_spent_loop, mining_loadout, return_start, ring_band
from hengbot import departure_leaf_classes, destroyed_ground, dive_haul, unrevealed_frontier
from hengbot import recall_stairs
from hengbot import area_mapping, cross_rules, damaging_ground, dive_floor, door_detect_cover, walk_vetoes, dungeon_shop, combat_answer, dark_recall, deep_teleport, fled_floor_stairs, immobile_threat_memory, left_cells, locked_doors, loot_frontier, mapped_area, me_powers, quest_find_exit, sealed_pocket, trap_warning, tunnel_feasibility, unseen_strike
from hengbot.town_hold import (
    ENTRANCE_OWNERS as CLAIM_ENTRANCE_OWNERS,
    EXPLORE_GOAL_OWNERS as CLAIM_EXPLORE_GOAL_OWNERS,
    LOOT_OWNERS as CLAIM_LOOT_OWNERS,
)
from hengbot.town_hold import claim_family_of as town_claim_family_of
from hengbot.town_arbiter import ClaimOwner, claims
from hengbot.loop_detection import LOOP_MAX_DISTINCT
from hengbot.policy_constants import (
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
    EQUIPMENT_TRANSACTION_CONFIRMATION_LIMIT,
    EQUIPMENT_TRANSACTION_FINAL_STOP_REASONS,
    EAT_KEY,
    ExplorationPathOutcome,
    FOOD_MIN_SVAL,
    FOOD_TYPE_MANA,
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
    PROBE_LIMIT,
    RANGED_MAX_DISTANCE,
    READ_KEY,
    RECALL_MIN_DEPTH,
    REFILL_KEY,
    SEARCH_KEY,
    secret_search_limit,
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
    TUNNEL_KEY,
    UP_STAIRS_KEY,
    USE_STAFF_KEY,
    WAIT_KEY,
    ZAP_ROD_KEY,
)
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
from hengbot.policy import ExplorationGoalIdentity, ExplorationGoalKind
from hengbot.town_hold import standing_claim
from hengbot.item_reservation import decision_caches_enabled
from weakref import WeakKeyDictionary

# Maintainability review 2026-11-23 (a)-6: a decision built the grid index of one board twice
# (the town entry and the main _decide), and its first pass over every cell is the cost.
# policy -> (board, inputs, monster cells): the pass of the last build.  The pass only adds the
# board's own cells to the remembered sets, so on the same board with the same ``inputs``
# (_grid_index_pass_inputs: every policy collection the pass reads or writes, as the last pass
# left it) it would change nothing; the rest of the build always runs.  Off under
# decision_caches_disabled.  Not policy state.
_grid_index_pass_memo: WeakKeyDictionary = WeakKeyDictionary()
from hengbot.policy_constants import (
    BACKTRACK_PENALTY, DOOR_OPEN_LIMIT, EXTENDED_STUCK_WINDOW,
    NAV_ESCAPE_STEP_LIMIT, OPEN_KEY, RUBBLE_REJECT_LIMIT,
    STAIR_OBSERVATION_WAIT_LIMIT, STUCK_WINDOW, VISIT_PENALTY,
)


class NavigationMixin:

    @claims(ClaimOwner.DEPARTURE)
    def _suppress_pending_stair_command(self, snapshot: Snapshot, key: str) -> str:
        """Post at most one floor-changing command per observation."""
        if (
            self._pending_stair_command is not None
            and key
            and key[0] in {UP_STAIRS_KEY, DOWN_STAIRS_KEY}
        ):
            # The sender can refuse a floor key after policy selection (for
            # example when its prompt owner no longer matches).  That refusal
            # releases the ordinary observation expectation: there is then no
            # posted effect for this older watch to await.  Enforce the same
            # ownership here, at the suppressor, so the stale watch cannot
            # turn every recovery re-post into an unbounded empty command.
            if self._owner_may_select(snapshot, "stair-command"):
                self._pending_stair_command = None
                self._stair_observation_waits = 0
                return key
            self._stair_observation_waits += 1
            if self._stair_observation_waits >= STAIR_OBSERVATION_WAIT_LIMIT:
                # A message-bearing acknowledgement followed by quiet copies
                # of the same board is not conclusive rejection, but it also
                # cannot own the executor forever.  Cross the same visible,
                # identity-breaking observation barrier used after a sender
                # refusal, then let routing either repost or abandon the stair.
                self._pending_stair_command = None
                self._stair_observation_waits = 0
                self._owner_expectations.release("stair-command")
                probe = self._look_probe_key(snapshot)
                self.last_reason = "stair:observation-timeout-probe"
                self._offer_execution(
                    probe, producer="departure",
                    work_id="stair:observation-timeout",
                    next_step="stair.probe-after-timeout",
                    expected_effect="stair-observation-refreshed",
                )
                return probe
            self.last_reason = "stair:await-observation"
            current = standing_claim(self)
            declaration = None if current is None else current.execution
            if (declaration is None or declaration.state != "awaiting"
                    or not declaration.work_id.startswith("stair:")):
                direction = self._pending_stair_command[0]
                position = self._pending_stair_command[2]
                self._offer_execution(
                    "", producer="departure",
                    work_id=(f"stair:{direction}:{snapshot.floor_key}:"
                             f"{position.y},{position.x}"),
                    next_step="stair.post",
                    arguments=(direction, snapshot.floor_key,
                               (position.y, position.x)),
                    expected_effect="floor-change",
                    continuation="stair.observe-arrival",
                    budget_ref="stair-observation",
                )
            return ""
        return key

    def _remember_stair_command(
        self, snapshot: Snapshot, key: str, *, observation: Snapshot | None = None
    ) -> None:
        """Retain a stair command until its result snapshot can verify it."""
        if not key or key[0] not in {UP_STAIRS_KEY, DOWN_STAIRS_KEY}:
            return
        direction = key[0]
        position = snapshot.player.position
        self._pending_stair_command = (
            direction,
            snapshot.floor_key,
            position,
            snapshot.turn,
            snapshot if observation is None else observation,
        )
        self._stair_observation_waits = 0
        self._post_owner_expectation(
            snapshot, "stair-command", "turn", "floor", "position"
        )
        self._offer_execution(
            key, producer=town_claim_family_of(self, self.last_reason),
            work_id=(f"stair:{direction}:{snapshot.floor_key}:"
                     f"{position.y},{position.x}"),
            next_step="stair.post",
            arguments=(direction, snapshot.floor_key, (position.y, position.x)),
            expected_effect="floor-change",
            continuation="stair.observe-arrival",
            budget_ref="stair-observation",
        )

    def _cell_readable_if_stood(
        self, snapshot: Snapshot, position: Position
    ) -> bool | None:
        """Return the emitter visibility predicate, or unknown for old palettes."""
        grid = snapshot.grid_at(position)
        if (
            grid is None
            or not grid.currently_observed
            or not grid.visibility_flags_present
        ):
            return None
        return grid.lit or grid.mnlt or (
            grid.in_view and grid.glow and not grid.mndk and grid.allows_los
        )

    @claims(ClaimOwner.DETECTORS)
    def _dark_locomotion_key(self, snapshot: Snapshot) -> str | None:
        """Move without light, then expose exhaustion as a visible stop."""
        if (
            snapshot.in_town
            or not self._is_dark(snapshot)
            # A present own cell is normal in darkness; grids_observed already
            # makes the removed legacy clause impossible.
            or self._light_refill_item(snapshot) is not None
            or self._darkness_torch(snapshot) is not None
            # The released one-shot quest is left by the return, which walks
            # the dark itself once latched (#47).
            or (
                not self._returning_to_town
                and self._light_releases_quest_exit(snapshot)
            )
        ):
            return None
        lit_grid_step = dark_recall.lit_grid_step_key(self, snapshot)
        if lit_grid_step is not None:
            return lit_grid_step  # Recall is read there (#47, owner 10-31)
    
        position = snapshot.player.position
        if (
            position in self._remembered_upstairs
            or (
                position in self._remembered_downstairs
                and not self._returning_to_town
            )
        ):
            self._clear_dark_route()
            return None
        # A melee blow of an unseen attacker is struck back before a dark step
        # (owner 2026-11-01 21h, answer 3; unseen_strike).
        if (strike := unseen_strike.key(self, snapshot, self._physical_hostiles(snapshot),
                                        unseen_strike.DARK_REASON)) is not None:
            return strike
        self._blocked_unknown.difference_update(
            (visited.y, visited.x)
            for visited, count in self._visit_counts.items()
            if count > 0
        )
        if self._dark_route_expected is not None:
            if position != self._dark_route_expected:
                expected_grid = snapshot.grid_at(self._dark_route_expected)
                obstacle_attempt = expected_grid is not None and (
                    expected_grid.is_closed_door or expected_grid.is_rubble
                )
                if self._dark_route_goal is not None and not obstacle_attempt:
                    goal = self._dark_route_goal
                    self._dark_goal_counts[(goal.y, goal.x)] += 1
                self._clear_dark_route()
            else:
                self._dark_route.pop(0)
                self._dark_route_expected = None
                if not self._dark_route:
                    if self._dark_route_goal is not None:
                        goal = self._dark_route_goal
                        self._dark_goal_counts[(goal.y, goal.x)] += 1
                        self._complete_claim_goal("dark-route-arrived", goal, owners=("detectors",))
                    self._clear_dark_route()
    
        if not self._dark_route:
            route = self._dark_route_to_frontier(snapshot)
            if route is not None:
                goal, path = route
                self._dark_route_goal = goal
                self._dark_route = path
        if self._dark_route:
            step = self._dark_route[0]
            self._dark_route_expected = step
            key = self._step_toward(snapshot, step)
            self.last_reason = "dark:backtrack"
            self._declare_reach(self._dark_route_goal)
            return key
    
        step = self._probe_unknown_step(snapshot)
        if step is not None:
            self._clear_explore_path(ExplorationPathOutcome.PAUSE)
            key = self._step_toward(snapshot, step)
            self.last_reason = "dark:probe"
            return key
    
        self.last_reason = "dark:locomotion-exhausted"
        return WAIT_KEY

    def _dark_walkable_neighbors(
        self, snapshot: Snapshot, position: Position
    ) -> list[Position]:
        """Walk remembered terrain plus cells physically occupied this floor."""
        trail = {
            visited
            for visited, count in self._visit_counts.items()
            if count > 0
        }
        trail.add(snapshot.player.position)
        neighbors = self._walkable_neighbors(snapshot, position)
        for dy, dx in NEIGHBOR_OFFSETS:
            neighbor = Position(position.y + dy, position.x + dx)
            if (
                neighbor in trail
                and neighbor not in neighbors
                and snapshot.in_bounds(neighbor)
            ):
                neighbors.append(neighbor)
        return neighbors

    def _dark_route_to_frontier(
        self, snapshot: Snapshot
    ) -> tuple[Position, list[Position]] | None:
        """Route across remembered floor and the bot's own dark walking trail."""
        # Every walker's one veto (policy _walk_veto, owner 2026-11-09 「退却・逃げ・狩り以外を揃える」).
        walk_veto = self._walk_veto(snapshot)
        start = snapshot.player.position
        queue: deque[tuple[Position, list[Position]]] = deque([(start, [])])
        seen = {start}
        candidates: list[tuple[tuple[int, int, int, int], Position, list[Position]]] = []
        while queue:
            position, path = queue.popleft()
            if position != start and path:
                yx = (position.y, position.x)
                remembered = yx in self._remembered_floor_t
                upstairs = position in self._remembered_upstairs
                downstairs = position in self._remembered_downstairs
                grid = snapshot.grid_at(position)
                frontier = grid is not None and self._is_frontier(snapshot, grid)
                if (
                    (remembered or upstairs or downstairs or frontier)
                    and self._dark_goal_counts[yx] < PROBE_LIMIT
                ):
                    kind = 0 if upstairs else 1 if downstairs else 2
                    readable = self._cell_readable_if_stood(snapshot, position)
                    readability_rank = 0 if readable else 1
                    walked_rank = 1
                    if snapshot.unsafe_rows is not None:
                        walked_rank = (
                            1 if snapshot.unsafe_rows[position.y][position.x] else 0
                        )
                    candidates.append(
                        (
                            (
                                kind, readability_rank, walked_rank,
                                len(path), position.y, position.x,
                            ),
                            position,
                            path,
                        )
                    )
            for neighbor in self._dark_walkable_neighbors(snapshot, position):
                if (
                    neighbor in seen
                    or neighbor in walk_veto
                ):
                    continue
                seen.add(neighbor)
                queue.append((neighbor, [*path, neighbor]))
        if not candidates:
            return None
        _score, goal, path = min(candidates, key=lambda candidate: candidate[0])
        return goal, path

    def _dark_without_recovery(self, snapshot: Snapshot) -> bool:
        equipped = next(
            (
                item
                for item in getattr(snapshot, "equipment", ())
                if item.is_light
            ),
            None,
        )
        return (
            equipped is not None
            and equipped.is_lantern
            and not equipped.known
            and self._is_dark(snapshot)
            and self._light_refill_item(snapshot) is None
            and self._darkness_torch(snapshot) is None
            and self._light_to_wield(snapshot) is None
        )

    def _dungeon_entry_allowed(
        self,
        snapshot: Snapshot,
        *,
        via_recall: bool,
        destination_depth: int,
        minimum: bool = False,
    ) -> bool:
        """Enforce every invariant at the final town-to-dungeon boundary."""
        if (
            self._morivant_full_identify is not None
            and self._morivant_full_identify.temporary_deposits
        ):
            return False
        # This is an additional boundary invariant, including for the absolute
        # recall-stock mining walk-in exemption below.  A queued Home take owns
        # both native entrance travel and the final entry command until it is
        # confirmed or visibly released to the standing shop fallback.
        # A departure the town end committed was decided without the take
        # (digger_withdrawal_resolved is OPTIONAL: departure_leaf_classes
        # ``boundary_holds``).  n1-c life-233 2026-12-08 17:07: Home settled
        # for the visit with the second digger queued, the town end waived the
        # leaf and committed the mining walk-in, and this refusal of it on the
        # entrance stopped the bot under town:blocked:repetition.
        if (
            self._home_digger_withdraw_pending
            and not self._digger_fallback_bought_this_visit
            and departure_leaf_classes.boundary_holds(self, "digger_withdrawal_resolved")
        ):
            self._town_blocked_reason = "home-digger-withdraw-pending"
            return False
        mining_walk_in = (
            not via_recall
            and destination_depth == 1
            and self._active_dungeon_target() == DUNGEON_YEEK_CAVE
            and self._fundraising_mode in {"mine", "scavenge"}
        )
        if mining_walk_in:
            return True
        # n1-a life-530's two-hour loop: two dives in a row spent at once on the means-spent
        # Recall (means_spent_loop) stop the next 50F+ departure under a named stop, before any
        # other refusal of it.
        if means_spent_loop.looping(self, destination_depth):
            self.last_reason = means_spent_loop.STOP_REASON
            return False
        if not self._destination_depth_allowed(snapshot, destination_depth):
            return False
        # Owner 2026-11-18 「破壊を持っていないのに50F以降にいるのが不具合」: in town the depth
        # gate counts a Home staff (the departure takes it); what lands at 50F+ is what is
        # carried.  Every town-to-dungeon arrival (the recall reads, the entrance walk-in and its
        # travel, the direct descent, the forced departure's minimum) passes here.
        if not destruction_means.departure_carried(self, snapshot, destination_depth):
            self.last_reason = (
                f"depth-gate:destination-{destination_depth}:destruction-not-carried")
            return False
        # Recall, direct entrance confirmation, native entrance travel, and
        # fixed-quest entry share this boundary. Mining is the sole absolute
        # exception. Open wilderness is explicitly outside the town gate.
        if (
            snapshot.dungeon_level == 0
            and snapshot.in_town
            and not minimum
            and not self._equipment_departure_ready(
                snapshot, destination_depth=destination_depth)
        ):
            self._departure_block = self._departure_block_state(snapshot)
            self._departure_block_sequence = self._decision_sequence
            if not self._departure_block.get("failed"):
                self._departure_block["failed"] = ["equipment_departure_ready"]
            if self._town_blocked_reason is None:
                self._town_blocked_reason = "equipment-departure-incomplete"
            return False
        recall = self._supply_ledger(snapshot, destination_depth)["recall"]
        # The ledger counts a carried Rod of Recall as the departure's read
        # (_recall_supply_units); the dungeon reads scrolls, so one is carried, or the
        # caster's held Word of Recall (_dungeon_recall_units).
        # The committed departure (``minimum``) leaves short of the stock target at the dive's
        # own line, the line its town end waived the top-up at (policy ``_recall_adequate``,
        # departure_leaf_classes TOP_UP, restock_wait): one line, not a second, higher one here.
        # n1-b life-427 2026-12-03 22:34:13 (turn 10755913): 9 scrolls, the stock target 10 at
        # 90F, the Temple and the Alchemist sold out; the town end committed the departure
        # (top-up-adequate) and this boundary refused its recall read under
        # town:blocked:repetition, a wait that halted the bot.  Below that line too when this visit
        # departs without the leaf (departure_leaf_classes ``boundary_holds``: the refused 1F
        # adoption's waiver, read as met by the minimum the departure was committed on; n1-a
        # life-550 2026-12-20 15:20:03, 2 scrolls and the rod against the line 4).
        stocked = recall.count >= max(1, recall.required_return) or (
            minimum and (self._recall_adequate(snapshot, destination_depth)
                         or not departure_leaf_classes.boundary_holds(
                             self, "recall_departure_ready")))
        return stocked and self._dungeon_recall_units(snapshot) >= 1

    def _dungeon_entry_depth(
        self, snapshot: Snapshot, dungeon_id: int, *, via_recall: bool
    ) -> int:
        dungeon = self._dungeon_knowledge.get(dungeon_id)
        if not via_recall:
            return max(1, dungeon.min_depth if dungeon is not None else 1)
        depth = snapshot.dungeon_recall_depths.get(dungeon_id, 0)
        if snapshot.recall_dungeon_id == dungeon_id:
            depth = max(depth, snapshot.recall_depth)
        if depth <= 0 and dungeon is not None:
            depth = dungeon.min_depth
        return max(1, depth)

    @claims(ClaimOwner.DETECTORS)
    def _break_positional_oscillation(
        self, snapshot: Snapshot, key: str
    ) -> str:
        """Break a combat-interspersed small-cell navigation oscillation."""
        if self._breeder_breakthrough_floor == snapshot.floor_key:
            self._oscillation_outcome_marker = None
            self._osc_positions.clear()
            return key
        if snapshot.in_town or snapshot.store is not None:
            self._oscillation_outcome_marker = None
            return key
        self._osc_positions.append(snapshot.player.position)
    
        hostile_hp = {
            monster.index: monster.hp
            for monster in snapshot.visible_monsters
            if monster.hostile
        }
        quest_kills = tuple(
            sorted(
                (quest_id, quest.cur_num)
                for quest_id, quest in snapshot.quests.items()
            )
        )
        carried = tuple(
            sorted(
                (item.slot, item.name, item.count, item.charges)
                for item in (*snapshot.inventory, *snapshot.equipment)
            )
        )
        marker = (
            snapshot.player.gold,
            snapshot.player.exp,
            carried,
            hostile_hp,
            quest_kills,
        )
        previous = self._oscillation_outcome_marker
        self._oscillation_outcome_marker = marker
        hp_progress = bool(
            previous is not None
            and any(
                index in previous[3] and hp < previous[3][index]
                for index, hp in hostile_hp.items()
            )
        )
        kill_progress = bool(
            previous is not None
            and (
                snapshot.player.exp > previous[1]
                or any(
                    cur_num is not None
                    and (
                        previous_cur := dict(previous[4]).get(quest_id)
                    ) is not None
                    and cur_num > previous_cur
                    for quest_id, cur_num in quest_kills
                )
            )
        )
        inventory_progress = bool(
            previous is not None
            and (snapshot.player.gold != previous[0] or carried != previous[2])
        )
        fresh_cell = (
            self._position_changed
            and self._visit_counts[snapshot.player.position] <= 1
        )
        stationary_by_design = (
            self.last_reason == "fundraise:dig-to-treasure"
            or self.last_reason.startswith("fundraise:sweep-")
            or self.last_reason in {
                "quest-strategy:hold",
                "quest:blocked:hold",
                "rest",
                "recover",
            }
            or self.last_reason.endswith(":hold")
            or self.last_reason.endswith(":recover")
        )
        if (
            previous is None
            or fresh_cell
            or inventory_progress
            or hp_progress
            or kill_progress
            or stationary_by_design
        ):
            self._osc_positions.clear()
            return key
    
        recent = list(self._osc_positions)
        if len(recent) < EXTENDED_STUCK_WINDOW:
            return key
        confined = set(recent[-EXTENDED_STUCK_WINDOW:])
        position_changes = sum(
            first != second
            for first, second in zip(
                recent[-EXTENDED_STUCK_WINDOW:],
                recent[-EXTENDED_STUCK_WINDOW + 1 :],
            )
        )
        if (
            len(confined) > LOOP_MAX_DISTINCT
            or position_changes < STUCK_WINDOW
        ):
            return key
    
        self._release_claim_goal("loot-refused-with-evidence", self._loot_target, owners=CLAIM_LOOT_OWNERS)
        self._loot_target = None
        self._close_store_visit("refused-with-evidence")
        self._descent_target_goal = None
        self._nav_ledger.clear_descent_route()
        self._clear_explore_path(ExplorationPathOutcome.ABANDON)
        origin = snapshot.player.position
        candidates = []
        # The walks' one veto, as the explore (owner 2026-11-15, maintainability review Q3
        # 「全部読ませる」: the break stepped into a cell an owner had just left).
        walk_veto = self._walk_veto(snapshot)
        for dy, dx in NEIGHBOR_OFFSETS:
            neighbor = Position(origin.y + dy, origin.x + dx)
            grid = snapshot.grid_at(neighbor)
            if (
                neighbor not in confined
                and neighbor not in walk_veto
                and grid is not None
                and grid.passable
                and not dungeon_shop.entrance(snapshot, grid)
                and not grid.is_door
                and not grid.has_monster
                and not self._warning_step_refused(snapshot, neighbor)
            ):
                candidates.append(neighbor)
        self._osc_positions.clear()
        # 50F+ with a verdict on a known T1 (deep_t1_verdict): the committed walk, or the leave's
        # stuck escape, answers instead of a third direction (coordinator 2026-12-01, n1-b life-424
        # 66F 7611809: the break stepped '7' between the approach and the stuck walk).
        from hengbot import deep_t1_verdict  # import cycle
        committed = deep_t1_verdict.oscillation_key(self, snapshot)
        if committed is not None:
            return committed
        if candidates:
            step = min(
                candidates,
                key=lambda candidate: (
                    self._visit_counts[candidate],
                    candidate.y,
                    candidate.x,
                ),
            )
            self.last_reason = "nav:break-oscillation"
            return self._step_toward(snapshot, step)
    
        # Let the existing bounded recall/upstairs/visible-stop escape own the
        # no-neighbor case on the immediately following livelock pass.
        self._nav_exhausted = True
        return key

    @claims(ClaimOwner.DETECTORS)
    def _navigation_livelock_key(self, snapshot: Snapshot) -> str | None:
        """Leave (or visibly stop on) a floor where navigation is exhausted (R1).
    
        Fires only after NAV_NO_PROGRESS_LIMIT consecutive dungeon decisions
        with no new coverage, no target-distance improvement, no combat and no
        gold/pack/equipment change — the mode-independent definition of a
        livelock. The escape itself is bounded by NAV_ESCAPE_STEP_LIMIT; past
        that (or when quest locks forbid leaving) the policy reports
        livelock:exhausted, which the CLI treats as a visible stop.
        """
        if not self._nav_exhausted or snapshot.in_town:
            return None
        if self._window_edge_fallback_pending:
            self._window_edge_fallback_pending = False
            edge_path = self._window_edge_relocation_path(snapshot)
            if edge_path:
                self._window_edge_goals.add(edge_path[-1])
                self._explore_path = edge_path[1:]
                self._record_explore_goal(
                    snapshot,
                    ExplorationGoalKind.WINDOW_EDGE,
                    edge_path[-1],
                )
                self._nav_stall_count = 0
                self._nav_exhausted = False
                self._nav_escape_steps = 0
                self.last_reason = "livelock:seek-window-edge"
                self._declare_reach(edge_path[-1])
                return self._step_toward(snapshot, edge_path[0])
        player = snapshot.player
        if player.recalling:
            # The countdown will end the floor by itself; stand down.
            self._nav_exhausted = False
            self._nav_stall_count = 0
            return None
        melt = sealed_pocket.key(self, snapshot)
        if melt is not None:
            return melt
        quest_locked = (
            self._quest_floor_exit_locked(snapshot)
            or snapshot.floor_key[2] != 0
        )
        # After the player's own *Destruction* on this floor, Teleportation before
        # Recall (sealed_pocket.destroyed_leave_key, owner 2026-11-04).
        destroyed = sealed_pocket.destroyed_leave_key(self, snapshot)
        if destroyed is not None:
            return destroyed
        # On a floor the 99F/100F battle holds, its own way out of a sealed pocket (2026-12-27).
        from hengbot import angband_finale_battle  # import cycle
        pocket = angband_finale_battle.pocket_key(self, snapshot, melts_answer=False)
        if pocket is not None:
            return pocket
        if not quest_locked and self._nav_escape_steps < NAV_ESCAPE_STEP_LIMIT:
            self._nav_escape_steps += 1
            if deep_teleport.movement_refused(self, snapshot):
                # 50F+ off the 即死 board: the stuck escape's one answer (walk to a known
                # stair, Stone to Mud, Recall last) before the Recall below; it hands over
                # once per floor visit and within this escape's steps (deep_teleport
                # ``livelock_key``).
                deep = deep_teleport.livelock_key(
                    self, snapshot, last=self._nav_escape_steps >= NAV_ESCAPE_STEP_LIMIT)
                if deep is not None:
                    return deep
                if not self._nav_exhausted:
                    return None  # on its goal: the floor's own ladder goes on
            if (
                not player.blind
                and not player.confused
                and self._can_read_scrolls(snapshot)
            ):
                recall = self._find_recall_scroll(snapshot)
                if recall is not None:
                    return_start.start(self)
                    self.last_reason = "livelock:recall-escape"
                    return self._read_dungeon_recall_scroll_key(snapshot, recall)
            here = snapshot.grid_at(player.position)
            if here is not None and self._is_upstairs_target(snapshot, here):
                self._defer_descent(snapshot)
                self.last_reason = "livelock:ascend"
                return UP_STAIRS_KEY
            self._claim_target_capture = []
            try:
                step = self._nearest_goal_step(snapshot, self._upstairs_goal(snapshot))
            finally:
                step_target = self._take_claim_target()
            if step is not None:
                self.last_reason = "livelock:seek-upstairs"
                self._declare_reach(step_target)
                return self._step_toward(snapshot, step)
        if deep_teleport.movement_refused(self, snapshot):
            # 50F+ off the 即死 board no teleport relocates (owner 2026-11-14):
            # Stone to Mud toward a goal, else Recall (owner 2026-11-15
            # 「岩石溶解で掘る・だめなら帰還」, deep_teleport.stuck_key).
            deep = deep_teleport.stuck_key(self, snapshot)
            if deep is not None:
                return deep
        elif (
            not player.blind
            and not player.confused
            and self._can_read_scrolls(snapshot)
            and (teleport := self._find_teleport_scroll(snapshot)) is not None
            and teleport.count > 1
        ):
            # Nothing above left this remembered region, whether a return found
            # no route to an up-stair or a quest floor must not be left. Teleport
            # stays on the floor, so the quest lock does not hold it (n1-c
            # life-140: a two-cell pocket of rock left by *Destruction* on random
            # quest 40, 9 scrolls in the pack). Relocate once, preserving one
            # emergency scroll, then let normal exploration rebuild its progress
            # budget.
            self._nav_exhausted = False
            self._nav_stall_count = 0
            self.last_reason = "livelock:teleport-explore"
            return self._read_key(snapshot, teleport)
        self.last_reason = "livelock:exhausted"
        return WAIT_KEY

    def _window_edge_relocation_path(
        self, snapshot: Snapshot
    ) -> list[Position]:
        """BFS to one untried walkable boundary cell of the current emission."""
        # Every walker's one veto (policy _walk_veto, owner 2026-11-09 「退却・逃げ・狩り以外を揃える」).
        walk_veto = self._walk_veto(snapshot)
        if not self._emitted_t:
            return []
        min_y = min(y for y, _ in self._emitted_t)
        max_y = max(y for y, _ in self._emitted_t)
        min_x = min(x for _, x in self._emitted_t)
        max_x = max(x for _, x in self._emitted_t)
        extents = {
            (-1, 0): min_y,
            (1, 0): max(0, snapshot.height - 1 - max_y),
            (0, -1): min_x,
            (0, 1): max(0, snapshot.width - 1 - max_x),
        }
        start = snapshot.player.position
        queue: deque[Position] = deque([start])
        parent: dict[Position, Position | None] = {start: None}
        distance = {start: 0}
        while queue:
            position = queue.popleft()
            for neighbor in self._walkable_neighbors(
                snapshot, position, allow_damaging=False
            ):
                if (
                    neighbor in parent
                    or neighbor in walk_veto
                ):
                    continue
                parent[neighbor] = position
                distance[neighbor] = distance[position] + 1
                queue.append(neighbor)
    
        ranked: list[tuple[tuple[int, int, int, int, int], Position]] = []
        for y, x in self._emitted_t:
            goal = Position(y, x)
            if (
                goal == start
                or goal not in parent
                or goal in self._window_edge_goals
                or (y, x) not in self._floor_t
            ):
                continue
            outward = [
                (dy, dx)
                for dy, dx in extents
                if snapshot.in_bounds(Position(y + dy, x + dx))
                and (y + dy, x + dx) not in self._emitted_t
            ]
            if not outward:
                continue
            direction = max(
                outward,
                key=lambda offset: (
                    extents[offset],
                    (y - start.y) * offset[0]
                    + (x - start.x) * offset[1],
                ),
            )
            displacement = (
                (y - start.y) * direction[0]
                + (x - start.x) * direction[1]
            )
            score = (
                extents[direction],
                displacement,
                -distance[goal],
                -y,
                -x,
            )
            ranked.append((score, goal))
        if not ranked:
            return []
        goal = max(ranked)[1]
        path: list[Position] = []
        node: Position | None = goal
        while node is not None and node != start:
            path.append(node)
            node = parent[node]
        path.reverse()
        return path

    @claims(ClaimOwner.ESCAPE)
    def _disengage_move_or_escalate(
        self,
        snapshot: Snapshot,
        threats: list[MonsterState],
        hostiles: list[MonsterState],
    ) -> str | None:
        """One deterministic disengage move.
    
        Retreat only when it makes progress: a retreat step that re-enters a
        recently occupied cell is corner ping-pong, not an escape, so escalate
        to stairs, then to cutting a path through a survivable swarm toward open
        floor, instead of oscillating in a dead end until the loop guard stops
        the bot. Returns None only when genuinely stuck (caller bounded-waits).
        """
        # Leaving the floor beats relocating within it: read a carried Word of
        # Recall (then hold for the countdown) to escape directly. This does NOT
        # depend on the _returning_to_town latch, which a swarm's fruitless-combat
        # state can leave unset so _return_to_town_key never issues the scroll
        # (live: Yeek Cave worm mass, 5 recall scrolls carried yet never read).
        player = snapshot.player
        if (
            snapshot.floor_key[2] == 0
            and not self._floor_navigation_exit_locked(snapshot)
            and not player.recalling
            and not player.blind
            and not player.confused
            and self._can_read_scrolls(snapshot)
        ):
            recall = self._find_recall_scroll(snapshot)
            if recall is not None:
                return_start.start(self)
                self.last_reason = "combat:disengage-recall"
                return self._read_key(snapshot, recall)
        step = self._summoner_retreat_step(snapshot, threats, hostiles)
        if step is not None and not (
            self._is_oscillating() and step in set(self._recent)
        ):
            self.last_reason = "combat:disengage-step"
            return self._step_toward(snapshot, step)
        stairs = self._escape_by_stairs(snapshot)
        if stairs is not None:
            self.last_reason = "combat:disengage-stairs"
            return stairs
        # No stairs underfoot: route toward the nearest known up-stairs to leave
        # the floor entirely. The player outruns a speed-100 breeder swarm, so
        # reaching the stairs breaks contact where circling the same room never
        # can — the decisive escape when there is no recall or teleport left.
        self._claim_target_capture = []
        try:
            to_stairs = self._nearest_goal_step(snapshot, self._upstairs_goal(snapshot))
        finally:
            to_stairs_target = self._take_claim_target()
        if to_stairs is not None:
            self.last_reason = "combat:disengage-seek-upstairs"
            self._declare_reach(to_stairs_target)
            return self._step_toward(snapshot, to_stairs)
        # A known exit behind a survivable single-file blocker chain remains
        # available when neither a retreat nor a route step exists.
        blocker = self._blocking_escape_melee_key(
            snapshot, hostiles, self._upstairs_goal(snapshot)
        )
        if blocker is not None:
            # The bump's reason ("combat:disengage-clear-path", or the re-arm's) is the blow exit's.
            return blocker
        if hostiles:
            # Cornered with no retreat or stairs. If the swarm's three-turn
            # projected damage is well under current HP it cannot kill us while
            # we leave, so head for open floor (attacking any breeder blocking
            # that direction) rather than flee deeper into the dead end. The
            # explore step targets a frontier, so the move makes real positional
            # progress instead of ping-ponging.
            threat = self.threat_prediction(
                snapshot, hostiles, 3
            )["operational_total"]
            if threat * 2 < snapshot.player.hp:
                target = self._explore_step(snapshot)
                if target is not None and target != snapshot.player.position:
                    self.last_reason = "combat:disengage-cut-through"
                    return self._step_toward(snapshot, target)
        adjacent = self._physical_adjacent_hostiles(snapshot)
        # Fear refuses the blow: the ranged answer, else the caller's bounded wait.
        answer = combat_answer.adjacent_attack(self, snapshot, adjacent, "combat:disengage-melee")
        return None if answer is None else answer.key

    def _descent_is_blocked(self, snapshot: Snapshot) -> bool:
        self._descent_refusal_reason = None
        # Owner 2026-11-24 「決戦装備にしたら速やかに最下層まで降りること。寄り道は不要。」: on the
        # finale expedition's way down a full pack and the next depth's supply ledger refuse no
        # stair; the finale's own recall line is the return (finale_descent).
        finale_way_down = finale_descent.applies(self, snapshot)
        # The full pack refuses the stairs when this dive filled it (dive_haul ``filled_pack``, the
        # dive's pack-full return): a pack the town sent out full goes on down (n1-a life-546
        # 2026-12-09).
        if self._returning_to_town or (
                dive_haul.filled_pack(self, snapshot) and not finale_way_down):
            self._descent_refusal_reason = (
                "returning-to-town" if self._returning_to_town else "pack-full"
            )
            return True
        mining_walk_in = lambda: (
            snapshot.in_town
            and self._fundraising_mode in {"mine", "scavenge"}
            and self._active_dungeon_target() == DUNGEON_YEEK_CAVE
            and self._dungeon_entry_depth(
                snapshot, DUNGEON_YEEK_CAVE, via_recall=False
            ) == 1
            and getattr(snapshot, "grids", None) is not None
            and self._town_walk_in_entrance(snapshot) is not None
        )
        if (
            snapshot.in_town
            and self._dungeon_recall_units(snapshot) == 0
            and not mining_walk_in()
        ):
            # The first-run food waiver never waives the return ticket.
            # The existing Yeek Cave L1 mining walk-in is the sole exception:
            # it enters by the approved walk-in route and still passes the
            # fundraising food, light, and health gates below.
            self._descent_refusal_reason = "recall-departure-shortage"
            return True
        if (
            snapshot.in_town
            and
            # A departure the town end committed asks its own minimum below
            # (``_departure_refusals``: the recall at the line, or the waiver, it was
            # committed on), not the stock target a second time.  n1-b life-470 2026-12-23
            # 18:32:40 (2 of 3 scrolls, Yeek Cave 1F): this clause refused the committed
            # walk-in and the visit stopped under town:blocked:repetition.
            not self._visit_departure_committed
            and self._recall_departure_shortage(snapshot)
            and not self._recall_shortage_opening_exempt(snapshot)
            and self._fundraising_mode not in {"mine", "scavenge"}
        ):
            self._descent_refusal_reason = "recall-departure-shortage"
            return True
        if not finale_way_down and self._next_depth_supply_shortage(snapshot):
            # Defence in depth: the return policy should already be taking us
            # upward, but the descent command itself must never permit depth 2+
            # without the agreed supplies even if return state is lost/reset.
            self._descent_refusal_reason = "next-depth-supply-shortage"
            return True
        if snapshot.in_town:
            if (not self._departure_food_ready(snapshot)
                    and not self._food_waived_for_departure(snapshot)):
                self._descent_refusal_reason = "food-departure-shortage"
                return True
            if self._fundraising_mode in {"mine", "scavenge"}:
                if (getattr(self, "_crossarea_fundraising_enforced", False)
                        and not self._fundraising_departure_ready(snapshot)):
                    self._descent_refusal_reason = "fundraising-departure-not-ready"
                    return True
                if (
                    not self._town_restock_suppressed
                    and not self._fundraising_departure_ready(snapshot)
                ):
                    self._descent_refusal_reason = "fundraising-departure-not-ready"
                    return True
            else:
                # An ordinary walk-in with the mining run's digger still in hand: the lending
                # ends and the town re-arm wears the weapon first (mining_loadout.hands_lent).
                if mining_loadout.departure_asks_weapon(self, snapshot):
                    self._descent_refusal_reason = "hands-lent-to-mining"
                    return True
                # A departure-only visit may waive preferred procurement, but
                # never expose the dungeon entrance when it would be dark.
                if (
                    self._town_restock_suppressed
                    and not self._fundraising_light_ready(snapshot)
                ):
                    self._descent_refusal_reason = "fundraising-light-shortage"
                    return True
                if self._visit_departure_committed and self._departure_refusals(
                        snapshot, self._dungeon_entry_depth(snapshot,
                            self._active_dungeon_target(), via_recall=False)):
                    self._descent_refusal_reason = "town-departure-not-ready"
                    return True
                if not self._town_restock_suppressed and not self._visit_departure_committed:
                    if self._rumor_unlock_pending:
                        self._descent_refusal_reason = "rumor-unlock-pending"
                        return True
                    if not self._town_departure_ready(snapshot):
                        self._descent_refusal_reason = "town-departure-not-ready"
                        departure_conjuncts = self._town_departure_conjuncts(snapshot)
                        self._departure_block = self._departure_block_state(
                            snapshot, departure_conjuncts
                        )
                        self._departure_block_sequence = self._decision_sequence
                        return True
            if self._fundraising_mode in {"mine", "scavenge"}:
                # A threat ascent from Yeek 1F defers deeper movement on that
                # dungeon visit.  Back in town, the next fundraising walk-in
                # generates a fresh level 1; carrying the 200-decision cooldown
                # across that boundary only hides the entrance and hands town
                # to stuck:wander after the mining kit is ready.
                return False
        if not self._descent_blocked:
            return False
        if self._descent_block_countdown <= 0:
            self._descent_blocked = False
            return False
        if ring_band.cooldown_lifted(self, snapshot):
            # Below the Ring of Speed hunt's band the way on is down (supervisor 2026-12-03,
            # ring_band); the fled floor's own stair stays refused (fled_floor_stairs).
            return False
        self._descent_refusal_reason = "descent-cooldown"
        return True

    def _open_neighbor_count(self, snapshot: Snapshot, position: Position) -> int:
        # Geometry must not change when a room fills with monsters.  The normal
        # routing index deliberately removes occupied cells, but choke scoring
        # is terrain-only.
        count = 0
        for dy, dx in NEIGHBOR_OFFSETS:
            grid = snapshot.grid_at(Position(position.y + dy, position.x + dx))
            if grid is not None and grid.known and (
                grid.passable or grid.is_closed_door
            ):
                count += 1
        return count

    def _scope_terrain_to_town(self, snapshot: Snapshot) -> None:
        """Key the routing terrain on the last known town it was learned in.

        Arriving in a different known town -- by an Inn teleport, over the
        wilderness, or past boards whose town id is unknown -- forgets the
        terrain of the town left behind, and its loot memory (loot_memory): a floor-key change resets them in
        _observe, a change of town under the same floor key does not.  Boards
        with no known town (the wilderness, flickering metadata) neither
        clear nor re-key it, so re-entering the same town keeps its memory.
        Restored checkpoints predate the attribute (``getattr``).
        """
        if not snapshot.in_town or snapshot.town_id < 0:
            return
        learned_in = getattr(self, "_terrain_town_id", None)
        if learned_in is not None and learned_in != snapshot.town_id:
            self._forget_left_town_terrain()
            # The left town's piles are not on this map either (loot_memory, n1-b life-419).
            loot_memory.forget(self, "loot-town-changed")
        self._terrain_town_id = snapshot.town_id

    def _forget_left_town_terrain(self) -> None:
        """Drop the routing terrain of a town the player has left.

        Every town shares floor_key (0, 0, 0) with the other surface maps, so
        the per-floor reset never runs between them.  The terrain the router
        remembers is map coordinates: kept
        across an Inn teleport from the Outpost to Morivant, the Outpost's
        walls stayed walls in Morivant's graph (the static Morivant layout
        fills only cells not already known), and the return walk to
        Morivant's Inn routed around them, away from the Inn (2026-09-25
        20:41).  The terrain seen on the new map is learned again from its
        boards; a fixed town's static layout fills the rest.
        """
        self._remembered_floor_t.clear()
        self._remembered_door_t.clear()
        self._remembered_rubble_t.clear()
        self._remembered_wall_t.clear()
        self._remembered_known_t.clear()
        self._remembered_marked_t.clear()
        self._remembered_downstairs.clear()
        self._remembered_upstairs.clear()
        self._remembered_entrances.clear()
        self._door_attempts.clear()
        self._blocked_doors.clear()
        self._blocked_rubble.clear()
        self._town_visit_entrances.clear()
        self._town_entrance_cache = None

    def _grid_index_pass_inputs(self) -> tuple:
        """What the grid index's per-cell pass reads and writes besides the board.

        The six remembered terrain sets change elsewhere only by removal (a floor reset,
        *Destruction*'s forgetting), so the object and its size show any change (the object is
        held, so its identity is not reused); the others are compared whole.
        """
        sized = (
            self._remembered_floor_t, self._remembered_door_t, self._remembered_rubble_t,
            self._remembered_wall_t, self._remembered_known_t, self._remembered_marked_t,
        )
        return (
            tuple((each, len(each)) for each in sized),
            frozenset(self._blocked_unknown),
            frozenset(self._probe_counts),
            frozenset(self._remembered_downstairs),
            frozenset(self._remembered_upstairs),
            frozenset(self._remembered_entrances),
            self._nav_ledger,
            self._nav_ledger.expired_state(),
            frozenset(self._unverified_stairs),
        )

    def _build_grid_index(self, snapshot: Snapshot) -> None:
        memo = _grid_index_pass_memo.get(self) if decision_caches_enabled() else None
        if memo is not None and memo[0] is snapshot and memo[1] == self._grid_index_pass_inputs():
            monster_keys = memo[2]
        else:
            monster_keys = self._grid_index_cell_pass(snapshot)
            if decision_caches_enabled():
                _grid_index_pass_memo[self] = (
                    snapshot, self._grid_index_pass_inputs(), monster_keys)
            else:
                _grid_index_pass_memo.pop(self, None)
        self._build_grid_index_sets(snapshot, monster_keys)

    def _grid_index_cell_pass(self, snapshot: Snapshot) -> list[tuple[int, int]]:
        """Add the board's cells to the remembered sets; return its monster cells."""
        remembered_floor = self._remembered_floor_t
        remembered_door = self._remembered_door_t
        remembered_rubble = self._remembered_rubble_t
        remembered_wall = self._remembered_wall_t
        remembered_known = self._remembered_known_t
        remembered_marked = self._remembered_marked_t
        player = snapshot.player.position
        light_radius = snapshot.light_radius
        shop_floor = dungeon_shop.board_has_entrances(snapshot)
        player_y, player_x = player.y, player.x
        monster_keys = []
        for pos, grid in snapshot.grids.items():
            key = (pos.y, pos.x)
            if grid.has_monster:
                monster_keys.append(key)
            if not grid.known:
                continue
            if grid.has_down_stairs and not self._is_downstairs_expired(pos):
                self._remembered_downstairs.add(pos)
            if grid.has_up_stairs and not self._nav_ledger.is_expired("ascend", pos):
                self._remembered_upstairs.add(pos)
            if grid.has_entrance:
                self._remembered_entrances.add(pos)
            remembered_known.add(key)
            # Owner 2026-10-23 (#101): a cell shown while inside the player's
            # own light (update_lite, torch.cpp; distance as Grid::calc_distance)
            # has been seen and stays explored after the light moves on and the
            # game stops drawing it -- dark-room floor is never CAVE_MARK.
            # The light's square bounds the distance (it is never below either axis'), so a
            # cell outside it is not asked.
            if grid.marked or (
                light_radius is not None
                and abs(pos.y - player_y) <= light_radius
                and abs(pos.x - player_x) <= light_radius
                and self._monster_cast_distance(player, pos) <= light_radius
            ):
                remembered_marked.add(key)
            remembered_floor.discard(key)
            remembered_door.discard(key)
            remembered_rubble.discard(key)
            remembered_wall.discard(key)
            if grid.is_closed_door:
                self._blocked_unknown.discard(key)
                self._probe_counts.pop(key, None)
                # Closed doors remain actionable frontiers until opened or
                # abandoned. Open doors are ordinary passable floor; retaining
                # them here makes exploration bounce forever between old doors.
                remembered_door.add(key)
            elif grid.is_rubble:
                self._blocked_unknown.discard(key)
                self._probe_counts.pop(key, None)
                # Rubble is passed by tunnelling ('T'+dir) — treat it like a door
                # the pathfinder may route through, until we give up on it.
                remembered_rubble.add(key)
            elif shop_floor and grid.is_store:
                pass  # dungeon_shop.entrance: no route, exploration or flight crosses it
            elif grid.passable:
                remembered_floor.add(key)
            elif grid.wall:
                remembered_wall.add(key)
        return monster_keys

    def _build_grid_index_sets(
        self, snapshot: Snapshot, monster_keys: list[tuple[int, int]]
    ) -> None:
        """The routing sets of the board from the remembered ones (every build)."""
        remembered_floor = self._remembered_floor_t
        remembered_door = self._remembered_door_t
        remembered_rubble = self._remembered_rubble_t
        remembered_known = self._remembered_known_t
        remembered_marked = self._remembered_marked_t
        blocked_doors = self._blocked_doors
        blocked_rubble = self._blocked_rubble
        player = snapshot.player.position
        floor = set(remembered_floor)
        door = remembered_door - blocked_doors
        rubble = remembered_rubble - blocked_rubble
        known = set(remembered_known)
        marked = set(remembered_marked)
        # Owner 2026-11-01 「部屋だけ見て回る」: the blank corridor of a magic
        # mapping is walkable and explored, and so is every grid of the
        # mapped area already seen; an unseen room stays unexplored.
        area = mapped_area.refresh(self, snapshot, remembered_known, remembered_floor)
        if area is not None:
            floor |= area.walkable(remembered_known, self._blocked_unknown)
            marked |= area.explored(remembered_known)
        # The ground the player's own *Destruction* destroyed is explored: a frontier is one for
        # ground outside it only (destroyed_ground, owner 2026-12-11/12-14 「無駄な移動を省き」).
        marked |= destroyed_ground.cells(self, snapshot)
        for key in monster_keys:
            floor.discard(key)
            door.discard(key)
            rubble.discard(key)
        # A monster shown only by telepathy or detection (out of view) keeps its
        # cell in the route unless it stands beside the player: ESP reaches
        # MAX_PLAYER_SIGHT (monster-update.cpp), so at that edge one step showed
        # and hid a far monster, its cell dropped out of the floor and back, and
        # loot and explore flipped their shortest routes on every board (n1-a
        # life-492 2026-11-07 06:06, seek-loot '4'/'6' between (27,113) and
        # (27,112) while a 洞窟オーク 18-20 away came and went; n1-b life-335
        # 06:51, Labyrinth 18F).  A walk that reaches it meets it in view.
        for monster in snapshot.detected_monsters:
            if player.distance_to(monster.position) > 1:
                continue
            key = (monster.position.y, monster.position.x)
            floor.discard(key)
            door.discard(key)
            rubble.discard(key)
        # Owner 2026-11-01 「その階の間覚えて隣を避ける」 (#47 D57).
        for cell in immobile_threat_memory.route_cells(self):
            key = (cell.y, cell.x)
            floor.discard(key)
            door.discard(key)
            rubble.discard(key)
        # In the Outpost — a fixed, fully-remembered town — supplement the emitted
        # map with the static layout the bot loaded from lib/edit/towns: add
        # walkable tiles the snapshot does not currently show (unlit at night) so
        # the pathfinder can still route across town to a store. Emitted tiles
        # always win (live monsters / walls), so only genuinely-absent tiles are
        # filled — this reveals nothing to the bot that a returning player would
        # not already remember about a static town.
        if self._town_map_active(snapshot):
            for pos in self._town_map.walkable:
                key = (pos.y, pos.x)
                if key not in known:
                    floor.add(key)
                    known.add(key)
                    marked.add(key)
        self._floor_t = floor
        self._door_t = door
        self._rubble_t = rubble
        self._marked_t = marked

    def _known_downstairs_reachable(self, snapshot: Snapshot) -> bool:
        """A known downstairs is under the player or has a walking route.

        A magic mapping (map_area) shows stairs beyond a secret door, which
        maps as granite (spells-floor.cpp), so a known downstairs is not
        proof that the floor has a known way down.  Exploration that ran
        dry asks this before giving up on secret exits for the stairs.
        """
        here = snapshot.grid_at(snapshot.player.position)
        if here is not None and here.has_down_stairs:
            return True
        if not any(grid.has_down_stairs for grid in snapshot.grids.values()):
            return False
        return self._nearest_goal_and_step(
            snapshot, lambda grid: grid.has_down_stairs
        ) is not None

    def _usable_downstairs(self, snapshot: Snapshot) -> set[Position]:
        """Downstairs the descent owner may still route to on this floor visit.

        Eligible visible stairs and the remembered ones the board no longer
        shows, minus every stair the navigation ledger expired.  Empty means
        descent refuses (``expired-or-ineligible-downstairs`` or
        ``no-known-downstairs``) and exploration must find another stair.
        Empty while Recall counts down on a dungeon floor (recall_stairs ``refuses``).
        """
        if recall_stairs.refuses(self, snapshot):
            return set()
        expired = self._nav_ledger.expired_targets("descend")
        visible_descent_positions = {
            g.position
            for g in snapshot.grids.values()
            if g.is_descent
        }
        targets = {
            g.position
            for g in snapshot.grids.values()
            if self._is_descent_target(snapshot, g)
            and not self._is_downstairs_expired(g.position)
        }
        if (
            snapshot.dungeon_level > 0
            and self._fundraising_mode not in {"mine", "scavenge"}
            and not self._missing_required_abilities(
                snapshot, snapshot.dungeon_level + 1
            )
            # The floor above a guardian floor the kit cannot pass is explored, and a
            # remembered stair off the board leads onto that guardian floor (C2).
            and not self._guardian_floor_blocked(
                snapshot, snapshot.floor_key[0], snapshot.dungeon_level + 1
            )
            # A dive to the fallback floor stops at its target (dive_floor, owner 2026-11-15).
            and not dive_floor.capped(self, snapshot, snapshot.dungeon_level + 1)
        ):
            targets.update(
                position
                for position in self._remembered_downstairs - visible_descent_positions - expired
                # The stair back to a fled saved floor (fled_floor_stairs).
                if not fled_floor_stairs.leads_back(self, snapshot, position)
            )
        return targets

    @claims(ClaimOwner.DEPARTURE)
    def _descent_step(self, snapshot: Snapshot) -> Position | None:
        """Follow the ledger-owned route to one committed descent target.
    
        Target selection happens only when no commitment is live.  A blocked
        step or an interrupt that moved the player off-route re-paths to the
        same stair; rejection, expiry, arrival, and floor change invalidate it.
        """
        self._descent_target_goal = None
        if self._descent_is_blocked(snapshot):
            return None
        # R1: a descent target whose approach stalled past the ledger budget is
        # expired for this floor visit — for EVERY mode at once. Without this,
        # seek/approach/breakout handed the same unreachable remembered stair
        # to each other forever (the 2026-07-17 starvation incident).
        expired = self._nav_ledger.expired_targets("descend")
        targets = self._usable_downstairs(snapshot)
        origin = snapshot.player.position
        # Reaching a route target ends that commitment.  If descent handling
        # deliberately falls through to routing while standing on a stair,
        # choose another stair rather than path away and then back to this one.
        targets.discard(origin)
        # A stair in the area of an unseen attack that continues is not approached again
        # while it continues (user 2026-10-06 「後ずさりは今のまま・拾いを諦める」, as an item or a
        # frontier there: _in_unseen_attack_area).  n1-a life-508 (Mountain 43F, 2026-11-11
        # 08:45): both down stairs lay past the cell where a hidden caster's Magic Missiles
        # landed, and seek-downstairs walked back onto it after every unseen:reverse-choke
        # until the loop detector stopped the bot three times.  The area lifts (the attack
        # ends, the quiet window passes) and the stair is a target again; nothing expires.
        unseen_deferred = {
            stair for stair in targets if self._in_unseen_attack_area(snapshot, stair)}
        if unseen_deferred and unseen_deferred == targets:
            self._nav_ledger.clear_descent_route()
            self._descent_refusal_reason = "unseen-attack-area"
            return None
        targets -= unseen_deferred
        if self._nav_ledger.descent_target == origin:
            # Standing on the committed stair: the walk arrived.
            self._complete_claim_goal("descent-arrived", origin, owners=("departure",))
            self._nav_ledger.clear_descent_route()
        if not targets:
            # Night in a static town: the '>' entrance is unlit and absent from
            # the emitted grids, so the emitted-target scan above finds nothing.
            # Commit to the town map's remembered entrance instead (only while
            # we would actually walk in — a deep run recalls).
            entrance = self._town_map_descent_entrance(snapshot)
            if entrance is not None and entrance not in expired:
                targets.add(entrance)
            else:
                self._nav_ledger.clear_descent_route()
                self._descent_refusal_reason = (
                    "expired-or-ineligible-downstairs"
                    if self._remembered_downstairs
                    else "no-known-downstairs"
                )
                return None
        committed = self._nav_ledger.descent_target
        if committed is not None and committed not in targets:
            self._nav_ledger.clear_descent_route()
            committed = None
        if committed is None:
            # Distance chooses the useful stair; coordinates make every tie
            # deterministic instead of inheriting set/BFS iteration order.
            target = min(targets, key=lambda t: (origin.distance_to(t), t.y, t.x))
            self._nav_ledger.commit_descent_route(target, ())
        else:
            target = committed
        self._descent_target_goal = target
        avoided_store_cells = self._town_entrance_cells(snapshot)
        avoided_store_cells.discard(origin)
        avoided_store_cells.discard(target)
        if self._town_map_goal_step(
            snapshot, target, allow_entrance_fallback=False
        ) is None:
            avoided_store_cells.clear()
        if origin == target:
            self._complete_claim_goal("descent-arrived", target, owners=("departure",))
            self._nav_ledger.clear_descent_route()
            self._descent_refusal_reason = "standing-on-target"
            return None
    
        # The engagement retreat's cells are a navigation veto for the floor
        # visit (_claim_engagement_avoid_cells), as in every other routing
        # BFS: a descent route back onto one walks into the engagement the
        # retreat just left and alternates with it (n1c-5f-loop-1102).  The
        # area the retreat would fire in again is routed around as well
        # (_engagement_danger_cells, shoot-immobile-sleeper-1102).
        vetoed = walk_vetoes.retreat_left_route(self, snapshot)
        self._nav_ledger.advance_descent_route(origin)
        route = self._nav_ledger.descent_path
        if route:
            nxt = route[0]
            if (
                origin.distance_to(nxt) == 1
                and nxt not in avoided_store_cells
                and nxt not in vetoed
                and not self._in_unseen_attack_area(snapshot, nxt)
                and self._is_step_open(snapshot, origin, nxt)
                and not self._warning_step_refused(snapshot, nxt)
            ):
                # Both metrics bottom out at one before arrival: committed paths
                # use remaining length, while fresh BFS uses distance from origin.
                self._nav_ledger.observe("descend", target, len(route))
                if self._nav_ledger.is_expired("descend", target):
                    self._release_claim_goal("descent-expired", target, owners=("departure",))
                    self._descent_target_goal = None
                    self._descent_refusal_reason = "expired-target"
                    return None
                self.last_reason = (
                    "seek-downstairs"
                    if route[-1] == target
                    else "approach-descent"
                )
                self._declare_reach(target)
                return nxt
            # A wall/monster or an off-path survival/combat move invalidates
            # only the path.  The target remains owned by the ledger.
            self._nav_ledger.replace_descent_path(())
    
        seen = {origin}
        queue: deque[tuple[Position, Position | None, int]] = deque([(origin, None, 0)])
        parent: dict[Position, Position | None] = {origin: None}
        best_first: Position | None = None
        best_frontier: Position | None = None
        best_score: tuple[int, int, int] | None = None
        unseen_cut = False
        while queue:
            pos, first, path_distance = queue.popleft()
            if pos != origin and pos == target:
                # Reachable target: record true path length. It shrinks every
                # real step, so a legitimate walk never expires — only a step
                # the game keeps rejecting accumulates stall here.
                self._nav_ledger.observe("descend", pos, path_distance)
                if self._nav_ledger.is_expired("descend", pos):
                    self._release_claim_goal("descent-expired", pos, owners=("departure",))
                    self._descent_target_goal = None
                    self._descent_refusal_reason = "expired-target"
                    return None
                path: list[Position] = []
                cursor: Position | None = pos
                while cursor is not None and cursor != origin:
                    path.append(cursor)
                    cursor = parent[cursor]
                path.reverse()
                self._nav_ledger.commit_descent_route(target, path)
                self.last_reason = "seek-downstairs"
                self._declare_reach(target)
                return first
            # A magic mapping's blank corridor is not on the board: the
            # remembered test reads it (and is the board test elsewhere).
            if pos != origin:
                if self._is_remembered_frontier(snapshot, pos):
                    visits = self._visit_counts[pos]
                    target_distance = pos.distance_to(target)
                    score = (
                        target_distance + path_distance + VISIT_PENALTY * visits,
                        visits,
                        target_distance,
                    )
                    if best_score is None or score < best_score:
                        best_score = score
                        best_first = first
                        best_frontier = pos
            for neighbor in self._walkable_neighbors(snapshot, pos):
                if (
                    neighbor in seen
                    or neighbor in avoided_store_cells
                    or neighbor in vetoed
                ):
                    continue
                if self._warning_step_refused(snapshot, neighbor):
                    # A grid the weapon warning refused is not a route cell.
                    continue
                if self._in_unseen_attack_area(snapshot, neighbor):
                    # The unseen attack's area (above) lifts: a route it cuts writes
                    # the stair off neither by a frontier walk nor by expiry.
                    unseen_cut = True
                    continue
                seen.add(neighbor)
                parent[neighbor] = pos
                queue.append(
                    (
                        neighbor,
                        neighbor if first is None else first,
                        path_distance + 1,
                    )
                )
    
        if unseen_cut:
            self._nav_ledger.replace_descent_path(())
            self._descent_refusal_reason = "unseen-attack-area"
            return None
        if best_first is not None and best_score is not None:
            # Unreachable target, frontier approach: no known path exists, so
            # progress is how close the best reachable FRONTIER has gotten to
            # the target — circumnavigating a vault keeps revealing frontiers
            # nearer the stair (improvement), while the doomed flicker pocket's
            # frontiers never get any closer. Spending the whole ledger budget
            # without the frontier line advancing means the floor will not
            # yield this stair — expire it.
            self._nav_ledger.observe("descend", target, best_score[2])
            if self._nav_ledger.is_expired("descend", target):
                self._release_claim_goal("descent-expired", target, owners=("departure",))
                self._descent_target_goal = None
                return None
            path = []
            cursor = best_frontier
            while cursor is not None and cursor != origin:
                path.append(cursor)
                cursor = parent[cursor]
            path.reverse()
            self._nav_ledger.commit_descent_route(target, path)
            self.last_reason = "approach-descent"
            self._declare_reach(target)
        else:
            # No path and no frontier can make progress toward this commitment.
            # Expire it now so deterministic selection cannot choose it again.
            self._nav_ledger.expire("descend", target)
            self._release_claim_goal("descent-no-route", target, owners=("departure",))
            self._descent_target_goal = None
        return best_first

    @claims(ClaimOwner.EXPLORE)
    def _explore_step(self, snapshot: Snapshot) -> Position | None:
        # A fully-known static town needs no exploration sweep: every walkable
        # tile is preloaded from the town map, so both the "visit each passable
        # tile once" and frontier goals in _plan_explore_path would otherwise
        # send us wandering the town at night (dark walls read as unknown).
        if self._town_map_active(snapshot):
            self._clear_explore_path(ExplorationPathOutcome.ABANDON)
            return None
        start = snapshot.player.position
        self._engagement_avoid_cells |= self._warning_refused_cells
        avoided = walk_vetoes.explore(self, snapshot)
        oscillating = self._is_oscillating()
        identity = self._explore_goal_identity
        if identity is not None:
            if identity.position in avoided:
                self._retire_explore_goal(identity)
                identity = None
            elif self._explore_goal_is_complete(snapshot, identity):
                self._complete_claim_goal(
                    "explore-goal-complete", identity.position, owners=CLAIM_EXPLORE_GOAL_OWNERS
                )
                self._explore_path_outcome = ExplorationPathOutcome.SUCCESS
                self._explore_goal_identity = None
                self._explore_path = []
                identity = None
            elif not self._explore_goal_evidence_matches(snapshot, identity):
                self._retire_explore_goal(identity)
                identity = None
            elif (identity.kind == ExplorationGoalKind.FRONTIER
                  and unrevealed_frontier.note_arrival(self, snapshot, identity.position)):
                # Stood on and its unknown neighbours did not show: written off now, not
                # after FRONTIER_EXHAUST_VISITS more walks to it (unrevealed_frontier).
                self._retire_explore_goal(identity)
                identity = None
        if identity is not None and (oscillating or not self._explore_path):
            self._clear_explore_path(ExplorationPathOutcome.PAUSE)
            route = self._route_to_explore_goal(
                snapshot,
                identity.position,
                avoid=avoided | (set(self._recent) if oscillating else set()),
            )
            if not route and oscillating:
                # Confinement is routing evidence, not proof that the goal is
                # structurally unreachable.  Confirm against the remembered
                # map with only the durable engagement vetoes applied.
                route = self._route_to_explore_goal(
                    snapshot, identity.position, avoid=avoided
                )
            if route:
                self._explore_path = route[1:]
                if not self._explore_path:
                    self._explore_path_outcome = ExplorationPathOutcome.PAUSE
                    self._remember_one_step_explore(
                        snapshot, start, route[0]
                    )
                return route[0]
            self._retire_explore_goal(identity)
            identity = None
    
        if oscillating and identity is None:
            global_path = self._global_frontier_path(snapshot)
            if global_path:
                self._explore_path = global_path[1:]
                self._record_explore_goal(
                    snapshot,
                    ExplorationGoalKind.FRONTIER,
                    global_path[-1],
                )
                return global_path[0]
        # Follow the committed route while it stays valid, so open areas are
        # swept in straight lines instead of oscillating between two tiles.
        while self._explore_path:
            nxt = self._explore_path[0]
            if (
                nxt not in avoided
                and start.distance_to(nxt) == 1
                and self._is_step_open(snapshot, start, nxt)
            ):
                self._explore_path.pop(0)
                if not self._explore_path:
                    self._explore_path_outcome = ExplorationPathOutcome.PAUSE
                    self._remember_one_step_explore(snapshot, start, nxt)
                return nxt
            self._clear_explore_path(ExplorationPathOutcome.INVALIDATE)
            identity = self._explore_goal_identity
            if identity is not None:
                route = self._route_to_explore_goal(
                    snapshot, identity.position, avoid=avoided
                )
                if route:
                    self._explore_path = route[1:]
                    if not self._explore_path:
                        self._explore_path_outcome = (
                            ExplorationPathOutcome.PAUSE
                        )
                        self._remember_one_step_explore(
                            snapshot, start, route[0]
                        )
                    return route[0]
                self._retire_explore_goal(identity)
    
        # Owner 2026-11-13 「その品の方へ探索を寄せる」: seen loot with no known way to it
        # steers the new goal (loot_frontier).
        path = (loot_frontier.explore_path(self, snapshot, avoided)
                or self._plan_explore_path(snapshot) or self._plan_explore_path_pass(
                    snapshot, allow_damaging=True, through=self._explore_past_monster_cells(snapshot)))
        # Hazard ground given up on this floor that alone shuts the player in is walked again.
        if not path and damaging_ground.reopen(self, snapshot):
            path = self._plan_explore_path(snapshot)
        if not path:
            return None
        self._explore_path = path[1:]
        goal = path[-1]
        # The planner's own answer: a goal it reached as a frontier is a
        # frontier goal even when never stepped on.
        kind = (
            ExplorationGoalKind.VISIT
            if self._explore_visit_owed(goal)
            else ExplorationGoalKind.FRONTIER
        )
        self._record_explore_goal(snapshot, kind, goal)
        if not self._explore_path:
            self._explore_path_outcome = ExplorationPathOutcome.PAUSE
            self._remember_one_step_explore(snapshot, start, path[0])
        return path[0]

    def _explore_past_monster_cells(self, snapshot: Snapshot) -> frozenset[tuple[int, int]]:
        """The cells of hostiles in view that a walk may meet and fight on the way.

        ``_build_grid_index`` drops a monster's cell from the floor index only
        while it is in view (or, detected, beside the player).  A corridor it stands in then ends every frontier
        beyond it on this board and on no board out of its sight, so the two
        answers took turns stepping in and out of view (n1-c life-128 2026-11-04,
        18F: two 日光猿 19 squares along).  A hostile the engagement retreat would
        leave stays out of the route: it answers the same on every board that
        remembers its area, and this walk is not the way to it.  So does every
        hostile on a floor being disengaged from: stepping through an inert unique
        the disengage just gave up on would strike it again.
        """
        if snapshot.in_town or self._fruitless_disengage_floor == snapshot.floor_key:
            return frozenset()
        return frozenset(
            (monster.position.y, monster.position.x)
            for monster in self._strategic_hostiles(snapshot)
            if not self._material_melee_damage(snapshot, monster)
            and (monster.position.y, monster.position.x) in self._remembered_floor_t
        )

    def _explore_goal_evidence_matches(
        self,
        snapshot: Snapshot,
        identity: ExplorationGoalIdentity,
    ) -> bool:
        grid = snapshot.grid_at(identity.position)
        if grid is None:
            # An off-screen remembered goal has supplied no new evidence.
            return True
        current = self._explore_goal_signature(grid)
        # Monster occupancy is deliberately excluded: it pauses a commitment
        # but cannot turn the underlying terrain/information goal into another
        # identity.
        return current[:-1] == identity.evidence_signature[:-1]

    def _explore_goal_is_complete(
        self,
        snapshot: Snapshot,
        identity: ExplorationGoalIdentity,
    ) -> bool:
        if identity.kind == ExplorationGoalKind.VISIT:
            # A visit goal seen inside the player's own light on the way is
            # explored (#101), as _plan_explore_path_pass no longer owes it.
            return (
                snapshot.player.position == identity.position
                or not self._explore_visit_owed(identity.position)
            )
        if identity.kind == ExplorationGoalKind.FRONTIER:
            return not (self._is_remembered_frontier(snapshot, identity.position)
                        or destroyed_ground.edge(self, snapshot, identity.position))
        return snapshot.player.position == identity.position

    @staticmethod
    def _explore_goal_signature(
        grid: GridState | None,
    ) -> tuple[int, bool, bool, bool, int]:
        if grid is None:
            return (-1, False, False, False, 0)
        return (
            grid.terrain_id,
            grid.marked,
            grid.passable,
            grid.is_closed_door,
            grid.monster_index if grid.has_monster else 0,
        )

    def _plan_explore_path(self, snapshot: Snapshot) -> list[Position]:
        """Dijkstra to the nearest (visit-penalised) frontier, returning the full
        step path so we can commit to it."""
        # A normal floor keeps the established nearest-frontier ordering.  Only
        # a confirmed positional oscillation asks whether that hazard-free
        # reachable region can still add coverage.
        # A frontier beyond the player's own destroyed ground is planned through its unknown
        # grids (destroyed_ground ``crossing``): its frontiers are no goal any more.
        crossing = destroyed_ground.crossing(self, snapshot)
        path = self._plan_explore_path_pass(snapshot, allow_damaging=False, through=crossing)
        if not path:
            return self._plan_explore_path_pass(snapshot, allow_damaging=True, through=crossing)
        if not self._is_oscillating() or self._visit_counts[path[-1]] == 0:
            return path

        safe_new_path = self._plan_explore_path_pass(
            snapshot, allow_damaging=False, new_information_only=True
        )
        if safe_new_path:
            # Preserve the existing safe frontier choice.  The separate search
            # proves that this region still has reachable new coverage, so a
            # damaging route is not justified merely because it is shorter.
            return path
        damaging_new_path = self._plan_explore_path_pass(
            snapshot, allow_damaging=True, new_information_only=True
        )
        return damaging_new_path or path

    def _global_frontier_path(self, snapshot: Snapshot) -> list[Position]:
        """Route to the most promising frontier anywhere on the remembered map."""
        candidates = {
            Position(y, x)
            for y, x in self._remembered_floor_t
            if Position(y, x) not in self._probed_frontiers
            and Position(y, x) not in self._unenterable_explore_goals
            and self._is_remembered_frontier(snapshot, Position(y, x))
            and not self._in_unseen_attack_area(snapshot, Position(y, x))
        }
        candidates.discard(snapshot.player.position)
        if not candidates:
            return []
        visited_weight = sum(self._visit_counts.values())
        if visited_weight:
            centroid_y = sum(
                position.y * visits
                for position, visits in self._visit_counts.items()
            ) / visited_weight
            centroid_x = sum(
                position.x * visits
                for position, visits in self._visit_counts.items()
            ) / visited_weight
        else:
            centroid_y = snapshot.player.position.y
            centroid_x = snapshot.player.position.x
    
        def frontier_score(position: Position) -> tuple[int, float, int, int]:
            unknown = sum(
                (position.y + dy, position.x + dx) not in self._marked_t
                and (position.y + dy, position.x + dx)
                not in self._blocked_unknown
                and snapshot.in_bounds(
                    Position(position.y + dy, position.x + dx)
                )
                for dy, dx in NEIGHBOR_OFFSETS
            )
            # Immediate unknown exposure estimates region size; distance from
            # the over-visited centroid breaks ties toward genuinely new areas.
            centroid_distance = abs(position.y - centroid_y) + abs(
                position.x - centroid_x
            )
            return (unknown, centroid_distance, -position.y, -position.x)
    
        goal = max(candidates, key=frontier_score)
        start = snapshot.player.position
        # A corridor trap is crossed when nothing else leads there, as
        # _plan_explore_path does.
        unseen_veto = False
        for allow_damaging in (None, True):
            parent, vetoed = self._global_frontier_search(
                snapshot, start, goal, allow_damaging)
            unseen_veto = unseen_veto or vetoed
            if goal in parent:
                break
        else:
            # The area of a continuing unseen attack lifts when the attack
            # ends: a route it cuts is no proof.  Writing the goal off here
            # left a maze's one open corridor unexplored for the rest of the
            # floor (n1-b life-306).
            if not unseen_veto:
                self._write_off_frontier(snapshot, goal, "no-route")
            return []
        path: list[Position] = []
        node: Position | None = goal
        while node is not None and node != start:
            path.append(node)
            node = parent[node]
        path.reverse()
        # The search's second pass is for a corridor trap.  Damaging ground is
        # crossed only when no hazard-free frontier is left, and that is
        # _plan_explore_path's question: this goal's route committed a walk
        # through deep acid past a safe frontier nine steps away (n1-a life-478,
        # Angband 19F, 2026-11-04 10:45, died standing on it).
        if any(self._is_damaging_grid(snapshot.grids.get(cell)) for cell in path):
            self._write_off_frontier(snapshot, goal, "route-over-damaging")
            return []
        return path

    def _global_frontier_search(
        self,
        snapshot: Snapshot,
        start: Position,
        goal: Position,
        allow_damaging: bool | None,
    ) -> tuple[dict[Position, Position | None], bool]:
        """BFS toward ``goal``: (parents, whether an unseen attack area cut it)."""
        # Every walker's one veto (policy _walk_veto, owner 2026-11-09 「退却・逃げ・狩り以外を揃える」).
        walk_veto = self._walk_veto(snapshot)
        digger = self._equipped_digging_tool(snapshot) is not None
        queue: deque[Position] = deque([start])
        parent: dict[Position, Position | None] = {start: None}
        unseen_veto = False
        # The area the engagement retreat would fire in again (as
        # _plan_explore_path_pass), with a kept-away disenchanter out of sight.
        danger = self._engagement_route_veto(snapshot)
        while queue:
            position = queue.popleft()
            if position == goal:
                break
            walkable_here = self._walkable_neighbors(
                snapshot, position, allow_damaging=allow_damaging
            )
            for dy, dx in NEIGHBOR_OFFSETS:
                neighbor = Position(position.y + dy, position.x + dx)
                if neighbor in parent:
                    continue
                grid = snapshot.grids.get(neighbor)
                walkable = neighbor in walkable_here
                diggable = (
                    digger
                    and grid is not None
                    and grid.known
                    and grid.can_dig
                    and not grid.permanent
                    and neighbor not in self._mining_unmarkable_grids
                )
                if not walkable and not diggable:
                    continue
                if self._in_unseen_attack_area(snapshot, neighbor) or neighbor in danger:
                    # Both areas lift (the attack ends, the window passes, the
                    # monster leaves or is killed): a route they cut writes no goal off.
                    # Asked before the walk veto, which holds the unseen area too while the
                    # player is outside it (``_unseen_attack_area_veto``): read there first, the
                    # cut wrote one frontier off "no-route" a board (n1-c life-227, Castle 29F,
                    # 2026-11-30: (27,20), (29,17), (26,21), (28,20), (27,21) past a tunnel's mouth).
                    unseen_veto = True
                    continue
                if neighbor in walk_veto:
                    continue
                parent[neighbor] = position
                queue.append(neighbor)
        return parent, unseen_veto

    def _explore_visit_owed(self, pos: Position) -> bool:
        """Whether exploration still owes ``pos`` a visit: the one answer for the
        planner, the goal's kind and a visit goal's completion.

        A never-visited remembered floor cell, unless it is already explored:
        seen inside the player's own light (``_marked_t``, owner 2026-10-23 #101),
        inside a magic mapping, or refused as unenterable.  The goal's kind used
        to ask only "never stepped on": a frontier seen in the own light became a
        visit goal that was complete on the next board, so every step planned
        afresh and the visit penalty flipped the nearest goal back and forth
        (n1-b life-323 2026-11-06, Orc cave 23F, (22,92)/(23,92)).
        """
        return (
            self._visit_counts[pos] == 0
            and (pos.y, pos.x) in self._floor_t
            and (pos.y, pos.x) not in self._marked_t
            and pos not in self._unenterable_explore_goals
            and not mapped_area.covers(self, (pos.y, pos.x))
        )

    def _plan_explore_path_pass(
        self,
        snapshot: Snapshot,
        *,
        allow_damaging: bool,
        new_information_only: bool = False,
        through: frozenset[tuple[int, int]] = frozenset(),
    ) -> list[Position]:
        # Every walker's one veto (policy _walk_veto, owner 2026-11-09 「退却・逃げ・狩り以外を揃える」).
        walk_veto = self._walk_veto(snapshot)
        start = snapshot.player.position
        previous = self._recent[-2] if len(self._recent) >= 2 else None
        sequence = count()
        queue: list[tuple[int, int, Position]] = [(0, next(sequence), start)]
        best_cost = {start: 0}
        parent: dict[Position, Position | None] = {start: None}
        goal: Position | None = None
        # The area the engagement retreat would fire in again, as the committed
        # route honours it (_explore_step's ``avoided``): planned through, the
        # next step's route check dropped the plan and the retreat stepped
        # back out (n1-b life-341 Angband 49F, a sleeping 混沌の落とし子).  A
        # kept-away disenchanter out of sight keeps its area too
        # (disenchant_avoid.remembered_cells), also while the danger cells are
        # empty inside an awake one's area.
        danger = self._engagement_route_veto(snapshot)

        while queue:
            cost, _, pos = heappop(queue)
            if cost != best_cost.get(pos):
                continue
            if pos != start:
                # Lighting a tile only reveals it from the current viewpoint;
                # walking onto it can expose corners and terrain beyond the
                # light boundary. Sweep every remembered passable tile at least
                # once before declaring that only frontier/secret-door work is
                # left.
                # Inside a magic mapping every walkable grid is either mapped
                # corridor or already seen: none is owed a visit.  Neither is
                # floor already explored (_marked_t): owner 2026-10-23 (#101)
                # 「探索済みとする」 -- floor seen inside the player's own light
                # is explored, and the unknown ground beyond it is reached as a
                # frontier.  Stepping on every such cell swept a dark cave floor
                # cell by cell for half an hour (hourly-1900-1102).
                if self._explore_visit_owed(pos):
                    goal = pos
                    break
                if (
                    pos not in self._unenterable_explore_goals
                    and (
                        not new_information_only
                        or self._visit_counts[pos] == 0
                    )
                    and (self._is_remembered_frontier(snapshot, pos)
                         or (through and destroyed_ground.edge(self, snapshot, pos, through)))
                ):
                    goal = pos
                    break
            for neighbor in self._walkable_neighbors(
                snapshot, pos, allow_damaging=allow_damaging, through=through
            ):
                if (
                    neighbor in walk_veto
                    or neighbor in danger
                    or self._in_unseen_attack_area(snapshot, neighbor)
                ):
                    continue
                penalty = VISIT_PENALTY * self._visit_counts[neighbor]
                if neighbor == previous:
                    penalty += BACKTRACK_PENALTY
                next_cost = cost + 1 + penalty
                if next_cost >= best_cost.get(neighbor, next_cost + 1):
                    continue
                best_cost[neighbor] = next_cost
                parent[neighbor] = pos
                heappush(queue, (next_cost, next(sequence), neighbor))
    
        if goal is None:
            return []
        path: list[Position] = []
        node: Position | None = goal
        while node is not None and node != start:
            path.append(node)
            node = parent[node]
        path.reverse()
        return path

    def _is_oscillating(self) -> bool:
        # Tight 2-4 tile cycles are actionable quickly.  The longer secondary
        # window catches the live six-cell random-quest frontier loop without
        # classifying one normal traversal of a small room as oscillation.
        recent = list(self._recent)
        if (
            len(recent) >= STUCK_WINDOW
            and len(set(recent[-STUCK_WINDOW:])) <= 4
        ):
            return True
        return (
            len(recent) >= EXTENDED_STUCK_WINDOW
            and len(set(recent[-EXTENDED_STUCK_WINDOW:])) <= 6
        )

    def _secret_search_limit(self) -> int:
        """The search rounds a spot and a wall get on this board (secret_search_limit of its skill)."""
        board = getattr(self, "_map_predicate_snapshot", None)
        return secret_search_limit(None if board is None else board.player.search_skill)

    def _undersearched_walls(self, position: Position) -> list[tuple[int, int]]:
        limit = self._secret_search_limit()
        if self._search_counts[(position.y, position.x)] >= limit:
            return []
        return [
            key
            for dy, dx in NEIGHBOR_OFFSETS
            if (key := (position.y + dy, position.x + dx))
            in self._remembered_wall_t
            and self._wall_search_counts[key] < limit
            # No secret door is left in the player's own *Destruction* (area_mapping.wrecked).
            and not area_mapping.wrecked(self, key)
            # Nor within a door detection of this floor visit: it showed every secret door
            # there (door_detect_cover, owner 2026-11-25 「感知が届いた壁はサーチせず溶かして出る」).
            and not door_detect_cover.covered(self, key)
        ]

    def _warning_step_refused(self, snapshot: Snapshot, cell: Position) -> bool:
        """Whether _step_toward's warning gate would refuse a step onto ``cell``.

        One answer to "may the bot step onto this cell now?" for the warning
        latch: a grid whose TR_WARNING prompt was refused is not a step while
        a movement supply remains (or while the engagement owner also claims
        it); only the all-supplies-exhausted forced walk may take it.  A step
        producer asks this while choosing, so a refused grid is never its
        answer and the decision falls through to another candidate or the
        next producer instead of the gate's WAIT."""
        return cell in self._warning_refused_cells and (
            not self._warning_supplies_exhausted(snapshot)
            or cell in self._engagement_owned_avoid_cells
        )

    def _step_raises_unintended_confirm(
        self,
        snapshot: Snapshot,
        cell: Position,
        owner_reason: str | None = None,
    ) -> bool:
        """Would stepping onto ``cell`` raise a confirm its owner did not intend?

        Game source: a move onto a QUEST_ENTER grid queues SPECIAL_KEY_QUEST
        (player-move.cpp:252-255), and do_cmd_quest asks "クエストに入りますか？"
        (quest.cpp:336); '>' on the same grid asks too (cmd-move.cpp:217).
        QUEST_ENTER also carries DOWN_STAIRS (TerrainDefinitions id 8), so a
        quest entrance looks like a downstairs to every other walker.  Only the
        entering owners answer the question: ``owner_reason`` is the step's
        owner as the CLI binds the 'y' continuation to it
        (cli._quest_entry_continuations: quest:enter, quest:enter:approach,
        fixedquest:enter).
        The other entry confirm on a step, the Pattern start
        (pattern-walk.cpp:196), is a dungeon special level the grid export
        does not flag, so it has no observable cell here.  An unemitted town
        cell (night) falls back to the static town map's quest entrances.
        """
        if owner_reason in {"quest:enter", "quest:enter:approach", "fixedquest:enter"}:
            return False
        grid = snapshot.grids.get(cell)
        if grid is not None and grid.known:
            return grid.has_quest_enter
        if not snapshot.in_town or not self._town_map_active(snapshot):
            return False
        return any(
            cell in positions
            for positions in self._town_map.quest_entrances.values()
        )

    def _step_toward(
        self,
        snapshot: Snapshot,
        step: Position,
        *,
        tail: str = "",
        allow_paralyzer_ring_escape: bool = False,
        trap_last_way: bool = False,
    ) -> str:
        """Direction key toward an adjacent tile, but if it is a CLOSED door,
        open it (``o`` + direction) instead of walking — a closed door is a
        frontier the pathfinder heads for, yet walking into it may not open it.
        Doors that refuse to open (jammed / hard lock) are abandoned.
    
        SUFFIX OWNERSHIP INVARIANT: this method is the single owner of the
        final composed walk macro.  Callers that need follow-up keys for the
        screen the walk opens (quest-entry confirm, building command chains)
        pass them as ``tail`` — never by concatenating onto the returned key.
        input_check consumes queued keys (y/n answer it, Escape refuses it,
        anything else rings the bell and the prompt keeps waiting), so any
        queued suffix can decide a TR_WARNING entry prompt the caller never
        anticipated.  Owning the tail here lets the warning gate rule on the
        complete key: a latched grid is never entered while movement supplies
        remain regardless of what a caller wanted to append, and the walk's
        pending record notes whether the crossing was the sanctioned
        forced-walk so an unsanctioned tail-answered crossing is detected and
        latched by _warning_prompt_response_key instead of passing silently.
        A structural test pins that no other call site concatenates onto
        _step_toward's result."""
        if step == snapshot.player.position:
            self.last_reason = "nav:step-self"
            here = snapshot.grid_at(snapshot.player.position)
            if (
                here is not None
                and (
                    here.store_number >= 0
                    or here.building_special >= 0
                )
            ):
                # A route whose destination is the entrance underfoot is an
                # activation, not an idle WAIT.  Preserve the producer's byte
                # through the final entrance-WAIT safety envelope.
                self._intentional_entrance_activation = True
            return WAIT_KEY + tail
        if snapshot.dungeon_level > 0:
            # Record only: a dungeon walk's step, for the left-cells rule (cross_rules).
            cross_rules.produce(self, cross_rules.LEFT_CELLS)
        if quest_find_exit.pull_step_refused(self, snapshot, step):
            self.last_reason = quest_find_exit.PULL_REFUSED_REASON
            return WAIT_KEY
        from hengbot.town_pack_budget import floor_step_fits
        if not floor_step_fits(self, snapshot, step):
            self.last_reason = "warning:blocked-step"
            return WAIT_KEY
        if self._step_raises_unintended_confirm(
            snapshot, step, self.last_reason
        ):
            # #102: a step that does not intend to enter this quest must not
            # land on its entrance (player-move.cpp:252 queues
            # SPECIAL_KEY_QUEST; quest.cpp:336 then asks input_check, which
            # only the entering owner answers).  The callers' routers avoid
            # these cells; reaching here means no route around was chosen, so
            # the caller's existing no-step handling applies.
            self.last_reason = "nav:confirm-cell-avoided"
            return WAIT_KEY
        if step in self._paralyzer_avoid_cells:
            walkable = self._walkable_neighbors(
                snapshot, snapshot.player.position
            )
            fully_ringed = bool(walkable) and all(
                candidate in self._paralyzer_avoid_cells
                for candidate in walkable
            )
            if not (allow_paralyzer_ring_escape and fully_ringed):
                self.last_reason = "threat:paralyzer-avoid:blocked-step"
                return WAIT_KEY
        key = self._direction_key(snapshot.player.position, step)
        grid = snapshot.grids.get(step)
        # Owner 2026-11-22 「そもそも50Fに降りない方をしっかり作ること」: no step onto a known
        # trap where a trap door would land on 50F+ unsanctioned, a disarm included (deep_fall_guard).
        if deep_fall_guard.step_refused(self, snapshot, grid):
            return WAIT_KEY
        # 50F+: no step out of the trap-detected area while a detection can be used now, whichever
        # rung walks (deep_detection_rod.step_key; n1-c life-227's LEAVE walk onto a curse trap).
        detection = deep_detection_rod.step_key(self, snapshot, step)
        if detection is not None:
            return detection
        # 50F+: no second turn back between two movers while nothing changes (deep_turnback; the
        # n1-b life-424 loop-detected stops of 2026-12-01).
        turnback = deep_turnback.step_key(self, snapshot, step)
        if turnback is not None:
            return turnback
        if grid is not None and grid.trap:
            # Class 16 aims an absorbed disarming power at the trap (me_powers).
            power = me_powers.power_key(self, snapshot, me_powers.TRAP, step)
            if power is not None:
                return power
            yx = (step.y, step.x)
            if self._floor_trap_disarm_attempts[yx] < CHEST_DISARM_BUDGET:
                self._floor_trap_disarm_attempts[yx] += 1
                return CHEST_DISARM_KEY + key + tail
        elif grid is not None:
            self._floor_trap_disarm_attempts.pop((step.y, step.x), None)
        if grid is not None and grid.is_closed_door:
            yx = (step.y, step.x)
            if self._door_attempts[yx]:
                # The board answers the previous 'o' on this door: "appears to
                # be stuck" (routers that keep retrying locked doors past
                # DOOR_OPEN_LIMIT, the mining sweep, must not retry it) or
                # "failed to pick the lock" (a lock, locked_doors).
                locked_doors.note_answer(self, snapshot, yx)
            self._door_attempts[yx] += 1
            if self._door_attempts[yx] >= DOOR_OPEN_LIMIT:
                self._blocked_doors.add(yx)
            return OPEN_KEY + key + tail
        if grid is not None and grid.is_rubble:
            # Dig through the rubble; it clears to floor after a few turns, then
            # the next step walks in. Give up (route around) once the game keeps
            # refusing the dig without a turn, or once the dig predicate gives the
            # pile up (tunnel_feasibility.not_dug: the tries counted from the game
            # turns, owner 2026-11-06 「見込み100回を超えたら掘らない」).  A count of
            # decisions gave up a pile still being dug: one try a decision while a
            # monster disturbs the repeat (n1-c life-225, 2026-11-29, Angband 69F).
            yx = (step.y, step.x)
            signature = (yx, snapshot.turn)
            if signature == self._last_dig_signature:
                self._rejected_dig_attempts += 1
            else:
                self._last_dig_signature = signature
                self._rejected_dig_attempts = 0
            if (
                tunnel_feasibility.not_dug(self, snapshot, grid)
                or self._rejected_dig_attempts >= RUBBLE_REJECT_LIMIT
            ):
                self._blocked_rubble.add(yx)
            return TUNNEL_KEY + key + tail
        if (
            grid is not None
            and grid.can_dig
            and not grid.enterable
            and self._equipped_digging_tool(snapshot) is not None
        ):
            tunnel = self._mining_tunnel_key(snapshot, step)
            return (tunnel if tunnel is not None else key) + tail
        if self._warning_step_refused(snapshot, step) and not trap_last_way:
            # The gate on the COMPLETE composed key: a latched warning
            # grid is never entered while a movement scroll remains (or
            # while the engagement owner independently requires the cell
            # avoided) — not even by a caller whose tail would have
            # answered the re-raised prompt.  A bare walk is not a safer
            # fallback: warning.cpp:501's old_damage suppression lets a
            # repeated attempt enter silently.
            #
            # Dungeon step producers leave a refused grid out while
            # choosing (the avoid set the latch fills, or
            # _warning_step_refused).  One that misses it reaches this
            # WAIT on every board (n1-e life-014, 2026-12-17): the
            # decision then falls through to the idle layer
            # (refused_step, at choose_key), not this WAIT.  The town
            # keeps the WAIT: the user ruled the town case out
            # (2026-08-03: 町で警告ブロックが発生することはほぼなく、
            # 固定クエスト入口が封鎖されることは考えなくて良い).
            self.last_reason = "warning:blocked-step"
            return WAIT_KEY
        searched = trap_warning.search_key(self, snapshot, step, last_way=trap_last_way)
        if searched is not None:
            return searched
        if step in self._warning_refused_cells or trap_warning.walk_across(self, snapshot, step):
            # 物資が全て尽きている場合のみ徒歩強行を許す (a monster's warning),
            # and a trap's after its search and disarm: the forced walk
            # carries its deliberate 'y' with the movement key, so the
            # re-raised input_check is answered inline; the caller's tail
            # then feeds the screen the crossing opens.  When warning.cpp:501
            # suppresses the re-check, the move executes and the stray 'y'
            # falls into the original-keyset illegal-command default (no
            # keymap for 'y' outside roguelike mode) — bounded, non-acting.
            self._warning_step_pending = (
                self._decision_sequence,
                snapshot.floor_key,
                snapshot.player.position,
                step,
                True,
            )
            return key + "y" + tail
        # A plain walk may meet a first-encounter TR_WARNING entry prompt;
        # remember which grid this decision entered — and that the crossing
        # was NOT the sanctioned forced walk — so the next snapshot's prompt
        # message is attributed to it (see _warning_prompt_response_key).
        self._warning_step_pending = (
            self._decision_sequence,
            snapshot.floor_key,
            snapshot.player.position,
            step,
            False,
        )
        command = key + tail
        if (
            snapshot.store is None
            and grid is not None
            and grid.store_number >= 0
        ):
            # A direction onto a disclosed shop entrance can open the store as
            # its movement side effect.  Own the resulting observation just as
            # a deliberate entrance WAIT does, so no surface decision can be
            # posted into the newly-open store.
            self._store_entry_wait_owner = grid.store_number
            self._store_entry_wait_key = command
            self._store_entry_wait_turn = None
        return command
