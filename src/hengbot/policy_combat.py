from __future__ import annotations
from hengbot import ability_sources
from hengbot.item_reservation import reserved_item_command
from hengbot.magic_eater_devices import PLAYER_CLASS_MAGIC_EATER
from hengbot.policy_constants import ESP_THREAT_HEAL_REASON, ESP_THREAT_LEAVE_PREFIX, ITEM_DESTROYING_BREEDER_STAIR_DISTANCE
from hengbot.summoner_wait import wait_expired
from hengbot import deep_fall_guard, drop_hunt, escape_count, finale_prep, fled_floor_stairs, healing_reserve, ongoing_damage, rest_disturbance, return_start
from hengbot import anaguma, attack_expectation, quest_summoner_light, me_ranged_first, blind_strike, damaging_ground, esp_tier_hold, glass_reach, breeder_area_attack, combat_answer, confuser_contact, breeder_floor_record, destruction_use, breeder_quest, breeder_stalemate, deep_teleport, haste_read, immobile_ranged_kill, immobile_threat_memory, line_of_fire, mining_loadout, once_quest_recall, paralyzer_contact, quest25_battle, quest_find_exit, quest_no_teleport, quest_room_sweep, quest_summon_answer, return_yield, sleeper_reach_memory, speed_dose, status_breeder_avoid, status_cure, summoner_loot, survival_preemption, teleport_follower, threat_projection, threat_tiers, town_last_stand, unseen_strike, worsens_kill
import sys
from collections import Counter, deque
from dataclasses import dataclass, replace
from heapq import heappop, heappush
from itertools import count
from math import ceil
from hengbot.town_arbiter import ClaimOwner, claims
from hengbot.loop_detection import LOOP_MAX_DISTINCT
from hengbot.monster_ranged_evaluator import (
    DIRECT_ONLY_ABILITIES,
    SpellSelectionContext,
    ability_cast_success,
    ability_selection_probabilities,
    cause_damage_percentile,
    evaluate_ability_effect,
    source_selection_probabilities,
    status_landing_probabilities,
    expected_ability_hp_damage,
    maximum_ability_hp_damage,
)
from hengbot.warrior_defense_evaluator import blow_scroll_lock_probability
from hengbot.monster_melee_evaluator import (
    add_earthquake_damage,
    melee_damage_percentile,
    reduced_dice_distribution,
)
from hengbot.policy_types import ChokeEngagementPlan
from hengbot.policy_constants import (
    SCROLL_LOCK_ESCAPE_PROBABILITY,
    DOWN_STAIRS_LAST_RESORT_REASON,
    UP_STAIRS_BACK_LAST_RESORT_REASON,
    COMBAT_OUTCOME_WINDOW,
    COMBAT_REASON_PREFIXES,
    CHOKE_ENGAGEMENT_MIN_DAMAGE_RATIO,
    EMERGENCY_RETURN_COUNT,
    ENGAGEMENT_AVOID_DAMAGE_RATIO,
    ESP_THREAT_POTION_RESERVE,
    ESP_THREAT_STRONG_RATIO,
    ESP_THREAT_WEAK_RATIO,
    STRONG_FIGHT_SPEED_HP_RATIO,
    FIRE_KEY,
    FIXED_QUEST_HEAL_HP_RATIO,
    FLEE_HP_RATIO,
    HEAL_HP_RATIO,
    HEAL_POTION_SVALS,
    HEALING_POTION_HP,
    HUNT_HP_RATIO,
    HUNT_MAX_HOSTILES,
    HUNT_RANGE,
    QUAFF_KEY,
    RANGED_SLEEPER_MAX_DISTANCE,
    RANGED_TARGET_FAILURE_LIMIT,
    SUMMONER_EXPOSED_NEIGHBORS,
    SUMMONER_RANGED_KILL_SHOTS,
    SPEED_POTION_BONUS,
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
    SV_SCROLL_TELEPORT_LEVEL,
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


# The 2026-10-06 incident recording reached four marked-in-view breeders while
# the player still had full HP and carried Teleport and Recall; the old policy
# kept fighting, and later rows reached 12-15 visible breeders.
ITEM_DESTROYING_BREEDER_LEAVE_THRESHOLD = 4
ITEM_DESTROYING_MELEE_EFFECTS = frozenset({"ACID", "COLD", "ELEC", "FIRE"})
from hengbot.policy import ExplorationGoalIdentity, ExplorationGoalKind
from hengbot.policy_constants import (
    BACKTRACK_PENALTY, DESCEND_MIN_HP_RATIO, DOOR_OPEN_LIMIT, EXTENDED_STUCK_WINDOW,
    MONSTER_SPELL_MAX_RANGE, NAV_ESCAPE_STEP_LIMIT, OPEN_KEY,
    PLAYER_ACTION_ENERGY_MAX,
    RUBBLE_REJECT_LIMIT, STAIR_OBSERVATION_WAIT_LIMIT, STUCK_WINDOW,
    VISIT_PENALTY, speed_energy,
)


IMMOBILE_SUMMONER_AVOID_REASON = "explore:avoid-immobile-summoner"


@dataclass(frozen=True)
class SummonerExits:
    """The immobile-summoner owner's floor exits on one board, in its order
    (owner 2026-11-02 「下り階段を先に使う」: a downstairs, then upstairs,
    Teleport Level, Recall)."""

    on_downstairs: bool
    down_route: object
    on_stairs: bool
    route: object
    teleport_level: object
    recall: object
    recalling: bool

    @property
    def retreat_possible(self) -> bool:
        return bool(self.on_downstairs or self.down_route is not None
                    or self.on_stairs or self.route is not None
                    or self.teleport_level is not None
                    or self.recall is not None or self.recalling)


def _activates_on_entry(grid) -> bool:
    """A town cell whose step opens a page (a store or a building), as the entrance step-off
    skips (policy_town ``_town_entrance_step_off_key``)."""
    return grid is not None and (grid.store_number >= 0 or grid.building_special >= 0)


class CombatMixin:
    def _teleport_level_item(self, snapshot: Snapshot):
        """The Teleport Level a floor-leaving rung reads: a carried scroll, else the caster's
        Teleport Level (realm_spells.teleport_level_means; the supervisor 2026-11-27, the third
        book).  The rungs keep their own gates (the read, the quest, the 50F+ fall guard)."""
        scroll = self._first_item(
            snapshot, lambda item: item.is_scroll and item.aware
            and item.sval == SV_SCROLL_TELEPORT_LEVEL)
        if scroll is not None:
            return scroll
        from hengbot import realm_spells
        return realm_spells.teleport_level_means(self, snapshot)

    def _teleport_level_read_key(self, snapshot: Snapshot, item) -> str | None:
        """The anti-teleport piece off first, then the scroll's read or the spell's cast
        (policy._read_key casts a realm_spells.SpellMeans with its confirmation)."""
        from hengbot import realm_spells
        if (takeoff := self._anti_teleport_takeoff_key(snapshot, item)) is not None:
            return takeoff
        if realm_spells.is_spell_means(item):
            return self._read_key(snapshot, item)
        return reserved_item_command(self, snapshot, "read", item)

    def _sleeper_not_to_wake(self, snapshot: Snapshot, monster: MonsterState) -> bool:
        """A sleeper the shot would wake into a fight the tiers cannot win: not shot.

        Owner 2026-11-09 C 「T1では撃たず離れる」 and 2026-11-07 「眠っている敵でも強い敵からは
        離れる」; owner 2026-11-01 「遠隔で倒せるなら離れて撃つのは可」 keeps a never-moving
        sleeper a target only while ranged attacks can win.  The engagement is judged with the
        monster awake (its reach over the unknown grids counts, ``threat_prediction``): the
        reading the board after the shot would give.  Outside quests where the tiers decide
        leaving (threat_tiers.leave_decided_here), T1 there (threat_tiers.cannot_win) leaves it
        asleep: the shot would only start a fight the tiers leave at once.  n1-a life-514
        (2026-11-12, Angband 49F): the sleeping あつくもえるてき (Lv59, NEVER_MOVE, BA_FIRE /
        BR_FIRE) was shot awake at distance 10 and its fire balls took 1168 -> 714 HP."""
        if not monster.asleep or snapshot.floor_key[2] != 0:
            return False
        # Supervisor 2026-12-07 (n1-d life-003): a sleeping faster confuser that would reach the
        # player at once is left asleep (confuser_contact.sleeper_not_to_wake).
        if confuser_contact.sleeper_not_to_wake(self, snapshot, monster):
            return True
        if not threat_tiers.leave_decided_here(self, snapshot):
            return False
        memo = getattr(self, "_sleeper_wake_memo", None)
        key = (id(snapshot), snapshot.turn, monster.index)
        if memo is None or memo[0] is not snapshot:
            memo = self._sleeper_wake_memo = (snapshot, {})
        if key not in memo[1]:
            woken = [replace(each, asleep=False) if each.index == monster.index else each
                     for each in threat_tiers.engagement(self, snapshot)]
            if not any(each.index == monster.index for each in woken):
                woken.append(replace(monster, asleep=False))
            # ``assess``, not ``tiered``: the decided side's hold remembers the sleeping
            # reading, which this counterfactual is not.
            memo[1][key] = threat_tiers.cannot_win(
                threat_tiers.assess(self, snapshot, woken), snapshot.player.hp)
        return memo[1][key]

    def _sleeper_beyond_ranged_reach(self, monster: MonsterState, distance: int) -> bool:
        """A sleeper too far to shoot: approach it quietly (the hunt path) instead.

        A monster that never moves (NEVER_MOVE) cannot close in when the
        shot wakes it, so it stays a target up to the ranged range (owner
        2026-11-01 「遠隔で倒せるなら離れて撃つのは可」; n1-c life-103 kept
        retreating from a sleeping シルバー・ゼリー seven cells away)."""
        return (monster.asleep and distance > RANGED_SLEEPER_MAX_DISTANCE
                and not immobile_threat_memory.never_moves(self, monster))

    def _summoner_never_approaches(
        self, snapshot: Snapshot, monster: MonsterState
    ) -> bool:
        """Use immobile race knowledge or evidence from our own choke wait."""
        if not monster.can_summon:
            return False
        knowledge = self._monrace_knowledge.get(monster.race_id)
        flags = knowledge.flags if knowledge is not None else frozenset()
        if "NEVER_MOVE" in flags:
            return True
        if {"PASS_WALL", "KILL_WALL"} & flags:
            return False
        return wait_expired(self, snapshot, monster)

    @claims(ClaimOwner.COMBAT, census_only=True)
    def _immobile_summoner_key(
        self, snapshot: Snapshot, hostiles: list[MonsterState]
    ) -> str | None:
        """Avoid stationary summoners; fight only when this floor has no exit.

        This runs after emergency HP handling and before all choke waits.
        Remember the threat after breaking sight so exploration cannot walk
        straight back into it. Confirmed empty cells and floor changes retire it.
        The cells in its line of fire are a routing veto for every owner; this
        owner itself acts only inside them (``_immobile_summoner_zone_key``),
        and leaves the floor once nothing outside is left to explore
        (``_immobile_summoner_exit_key``).
        """
        remembered_floor, remembered = getattr(
            self, "_immobile_summoner_memory", (None, {})
        )
        if remembered_floor != snapshot.floor_key:
            remembered = {}
        # Owner 2026-11-26 (QUEST_32, n1-a life-538): the never-moving summoner a plan walks to
        # is no summoner to keep away from (quest_summoner_light ``engaged``).
        perceived = [monster for monster in self._perceived_hostiles(snapshot)
                     if not quest_summoner_light.engaged(self, snapshot, monster)]
        remembered = {position: race_id for position, race_id in remembered.items()
                      if not quest_summoner_light.engaged_race(self, snapshot, race_id)}
        if (
            not remembered
            and not any(self._summoner_never_approaches(snapshot, m)
                        or status_breeder_avoid.kept_away(self, snapshot, m) for m in perceived)
            and not getattr(self, "_immobile_summoner_avoid_cells", set())
        ):
            return None
        for monster in perceived:
            # One killed safely from range is shot, not avoided (owner 11-02).  A never-moving
            # breeder that blinds and confuses the unresisting player is walked away from, not
            # shot (owner 2026-11-22 「撃たずに射線の外へ離れる」, status_breeder_avoid).
            if ((self._summoner_never_approaches(snapshot, monster)
                    and not immobile_ranged_kill.killable(self, snapshot, monster))
                    or status_breeder_avoid.kept_away(self, snapshot, monster)):
                remembered[monster.position] = monster.race_id
            else:
                remembered.pop(monster.position, None)
        perceived_positions = {monster.position for monster in perceived}
        for position, race_id in list(remembered.items()):
            grid = snapshot.grid_at(position)
            if (
                position not in perceived_positions
                and grid is not None
                and not grid.has_monster
                and self._player_can_see_empty_cell(snapshot, position, race_id=race_id)
            ):
                del remembered[position]
        self._immobile_summoner_memory = (snapshot.floor_key, remembered)

        # Withdraw only this owner's veto, just as paralyzer avoidance does.
        previous = getattr(self, "_immobile_summoner_avoid_cells", set())
        self._refresh_warning_avoidance(snapshot, released_cells=previous)
        if not remembered:
            self._immobile_summoner_avoid_cells = set()
            return None
        # The zone is the game's projectable() with the unknown grids open (owner 2026-11-08
        # 「未知のマスを壁と見ない」, the danger reading): n1-a life-547 (Angband 47F, 2026-12-15
        # 14:12, turn 5356903-5356913) explored from (5,33) to (3,31) while 忍耐強きもの
        # 『イブ=ツトゥル』 (NEVER_MOVE, BR_NUKE/BR_CHAO, known by telepathy at (9,41)) lay 11-13
        # grids east across unexplored grids; the straight line read them as walls, the zone held
        # neither cell, and the nuke and chaos breaths killed it there.
        cells = {
            position
            for position, grid in snapshot.grids.items()
            if grid.enterable and any(
                self._monster_cast_distance(source, position) <= MONSTER_SPELL_MAX_RANGE
                and line_of_fire.projectable(self, snapshot, source, position)
                for source in remembered
            )
        }
        self._immobile_summoner_avoid_cells = cells
        self._refresh_warning_avoidance(snapshot, added_cells=cells)

        if not self._immobile_summoner_exits(snapshot).retreat_possible:
            self._refresh_warning_avoidance(snapshot, released_cells=cells)
            self._immobile_summoner_avoid_cells = set()
            targets = [m for m in perceived if self._summoner_never_approaches(snapshot, m)]
            if not targets:
                return None
            adjacent = [m for m in hostiles if m.distance <= 1]
            visible_targets = [m for m in hostiles if self._summoner_never_approaches(snapshot, m)
                               and not quest_summoner_light.engaged(self, snapshot, m)]
            ranged = self._town_producer_entry(
                "_ranged_attack_key",
                lambda: self._ranged_attack_key(snapshot, visible_targets, adjacent),
            )
            if ranged is not None:
                return ranged
            answer = combat_answer.adjacent_attack(
                self, snapshot, adjacent, "melee",
                blow=lambda weakest: self._step_toward(snapshot, weakest.position))
            if answer is not None:
                return answer.key
            if not snapshot.player.afraid and self._can_fight_in_dungeon(snapshot.floor_key[0]):
                target = min(targets, key=lambda monster: monster.distance)
                step = self._nearest_goal_step(
                    snapshot, lambda grid: grid.position.distance_to(target.position) <= 1
                )
                if step is not None:
                    self.last_reason = "summoner:cornered-approach"
                    self._declare_monster((target.index, target.race_id))
                    return self._step_toward(snapshot, step)
            return None

        if return_yield.breeder_walkout_owns(self, snapshot):
            return None  # the breakthrough owner leaves the floor (D46)
        if snapshot.player.position not in cells:
            # Owner 2026-10-27 「近づかずに避ける」 is avoidance, not a
            # suspended floor: outside the line-of-fire zone every other
            # owner keeps its turn (ranged fire, flight, choke fights, loot,
            # rest, the return and its recall wait), and the zone stays a
            # routing veto for all of them.  Once nothing outside it is left
            # to explore, ``_immobile_summoner_exit_key`` leaves the floor
            # (n1-c life-103: the whole floor visit was taken here).
            # The latched return still goes first, even beside a hostile
            # (owner 10-31 「隣に敵がいても譲る」): the generic melee rung
            # would take that board ahead of the return rung.
            if return_yield.latched_return_owns(self, snapshot):
                return return_yield.latched_return_key(self, snapshot)
            return None
        return self._immobile_summoner_zone_key(snapshot, hostiles, cells)

    def _immobile_summoner_exits(self, snapshot: Snapshot) -> SummonerExits:
        """The floor exits the immobile-summoner owner uses, in its order.

        The existing stair routing and scroll order. An inaccessible stair
        behind the summoner is not an available retreat through safe terrain
        (the zone is vetoed for every route).  A downstairs is one the ordinary
        descent would take (``_is_descent_target``, ``_descent_is_blocked``)."""
        locked = self._floor_navigation_exit_locked(snapshot)
        here = snapshot.grid_at(snapshot.player.position)
        can_read = (
            not locked and not snapshot.player.blind
            and not snapshot.player.confused and self._can_read_scrolls(snapshot)
        )
        descend = not locked and not self._descent_is_blocked(snapshot)
        return SummonerExits(
            on_downstairs=(descend and here is not None and self._is_descent_target(snapshot, here)
                           and snapshot.player.hp_ratio >= DESCEND_MIN_HP_RATIO),
            down_route=(self._nearest_goal_route(
                snapshot, lambda grid: self._is_descent_target(snapshot, grid))
                if descend else None),
            on_stairs=not locked and here is not None and self._is_upstairs_target(snapshot, here),
            route=(self._nearest_goal_route(snapshot, self._upstairs_goal(snapshot))
                   if not locked else None),
            teleport_level=self._teleport_level_item(snapshot)
            if (can_read and not quest_no_teleport.forbids(self, snapshot)
                  and not self._relocation_refused(snapshot)
                  # Owner 2026-11-22: never down onto 50F+ unsanctioned (deep_fall_guard).
                  and not deep_fall_guard.teleport_level_refused(self, snapshot)) else None,
            recall=self._find_recall_scroll(snapshot) if can_read else None,
            recalling=snapshot.player.recalling,
        )

    def _immobile_summoner_zone_key(
        self, snapshot: Snapshot, hostiles: list[MonsterState], cells: set[Position]
    ) -> str | None:
        """Inside the summoner's line-of-fire zone: step out of it.

        The latched return and an adjacent attacker keep their priority; the
        step may cross the zone's own cells (the veto stays for every other
        walk).  With no way out, the owner's floor exits."""
        # This owner must never wait for an immobile trigger to walk to a choke.
        self._detected_threat_hold = None
        self._detected_threat_hold_position = None
        if self._choke_plan_active(snapshot):
            self._release_choke_plan("immobile-summoner")
        if return_yield.latched_return_owns(self, snapshot):
            # Even beside a hostile (owner 10-31, death 1, #47).
            return return_yield.latched_return_key(self, snapshot)
        other_hostiles = [m for m in hostiles if not self._summoner_never_approaches(snapshot, m)]
        adjacent = [m for m in other_hostiles if m.distance <= 1]
        answer = combat_answer.adjacent_attack(
            self, snapshot, adjacent, "melee",
            blow=lambda weakest: self._step_toward(snapshot, weakest.position))
        if answer is not None:
            return answer.key
        self._refresh_warning_avoidance(snapshot, released_cells=cells)
        _floor, sources = getattr(self, "_immobile_summoner_memory", (None, {}))
        here = snapshot.player.position
        reason = (status_breeder_avoid.STEP_OUT_REASON if any(
            status_breeder_avoid.race_kept_away(self, snapshot, race_id)
            and self._monster_cast_distance(source, here) <= MONSTER_SPELL_MAX_RANGE
            and line_of_fire.projectable(self, snapshot, source, here)
            for source, race_id in sources.items()) else IMMOBILE_SUMMONER_AVOID_REASON)
        try:
            step = immobile_threat_memory.step_out_of(self, snapshot, cells, reason)
        finally:
            self._refresh_warning_avoidance(snapshot, added_cells=cells)
        if step is not None:
            return step
        return self._immobile_summoner_exit_key(snapshot)

    @claims(ClaimOwner.COMBAT)
    def _immobile_summoner_exit_key(self, snapshot: Snapshot) -> str | None:
        """Leave the floor while an immobile summoner is avoided on it.

        ``_decide`` asks this once exploration outside the zone is spent, and
        the zone owner asks it when no step leaves the zone; until then every
        other owner plays on, the ordinary descent included (owner 2026-11-02:
        leave by the normal floor rules, not after exploring the whole floor).
        """
        if not getattr(self, "_immobile_summoner_avoid_cells", set()):
            return None
        exits = self._immobile_summoner_exits(snapshot)
        if exits.on_downstairs:
            # The up stair it lands on leads back to the summoner (fled_floor_stairs).
            fled_floor_stairs.note_flight(self, snapshot)
            self.last_reason = "summoner:stairs-down"
            return DOWN_STAIRS_KEY
        if exits.down_route is not None:
            self.last_reason = "summoner:seek-downstairs"
            self._declare_reach(exits.down_route.target)
            return self._step_toward(snapshot, exits.down_route.first_step)
        if exits.on_stairs:
            self._defer_descent(snapshot)
            self.last_reason = "summoner:stairs"
            return UP_STAIRS_KEY
        if exits.route is not None:
            self.last_reason = "summoner:seek-upstairs"
            self._declare_reach(exits.route.target)
            return self._step_toward(snapshot, exits.route.first_step)
        # Owner 2026-11-04 「巻物が無くても使う（ショート・テレポートと帰還より先）」 and
        # 2026-11-05 (動かない敵にも「今のまま全部に使う」): *Destruction* by its own gates before
        # the scrolls that leave the floor (owner 2026-11-13).
        if (used := destruction_use.key(self, snapshot, leaving=threat_tiers.engagement(
                self, snapshot))) is not None:
            return used
        if exits.teleport_level is not None and not exits.recalling:
            self.last_reason = "summoner:teleport-level"
            return self._teleport_level_read_key(snapshot, exits.teleport_level)
        if exits.recall is not None and not exits.recalling:
            self.last_reason = "summoner:recall"
            return self._read_dungeon_recall_scroll_key(snapshot, exits.recall)
        self.last_reason = "summoner:wait-recall"
        return WAIT_KEY

    @claims(ClaimOwner.ESCAPE)
    def _item_destroying_breeder_leave_key(
        self, snapshot: Snapshot
    ) -> str | None:
        """Leave once enough visible breeders can damage carried items."""
        dangerous_breeders = []
        for monster in snapshot.visible_monsters:
            if not monster.hostile or not monster.can_multiply:
                continue
            knowledge = self._monrace_knowledge.get(monster.race_id)
            if knowledge is None or not any(
                blow.effect in ITEM_DESTROYING_MELEE_EFFECTS
                for blow in knowledge.blows
            ):
                continue
            dangerous_breeders.append(monster)
        if len(dangerous_breeders) < ITEM_DESTROYING_BREEDER_LEAVE_THRESHOLD:
            return None

        # Stair travel is preferred only when the known upstairs is close
        # enough to reach before the group can continue multiplying.
        if not self._quest_floor_exit_locked(snapshot):
            here = snapshot.grid_at(snapshot.player.position)
            if here is not None and self._is_upstairs_target(snapshot, here):
                self._defer_descent(snapshot)
                self.last_reason = "breeder-item-damage:stairs"
                return UP_STAIRS_KEY
            upstairs = self._nearest_upstairs(snapshot)
            if (
                upstairs is not None
                and snapshot.player.position.distance_to(upstairs)
                <= ITEM_DESTROYING_BREEDER_STAIR_DISTANCE
            ):
                step = self._nearest_goal_step(snapshot, self._upstairs_goal(snapshot))
                if step is not None:
                    self._declare_reach(upstairs, family="escape")
                    self.last_reason = "breeder-item-damage:seek-stairs"
                    return self._step_toward(snapshot, step)

        # Owner 2026-11-05 (増殖する敵にも「今のまま全部に使う」): *Destruction* by its own gates
        # before the scrolls that leave the floor (owner 2026-11-13); a staff or the absorbed
        # power needs no reading.
        if (used := destruction_use.key(self, snapshot, leaving=threat_tiers.engagement(
                self, snapshot))) is not None:
            return used
        if not self._can_read_scrolls(snapshot):
            return None
        relocation_allowed = not (quest_no_teleport.forbids(self, snapshot)
                                  or self._relocation_refused(snapshot))
        teleport_level = (relocation_allowed
                          # Owner 2026-11-22: never down onto 50F+ unsanctioned (deep_fall_guard).
                          and not deep_fall_guard.teleport_level_refused(self, snapshot)
                          ) and self._teleport_level_item(snapshot)
        if teleport_level:
            self.last_reason = "breeder-item-damage:teleport-level"
            return self._teleport_level_read_key(snapshot, teleport_level)

        if not snapshot.player.recalling:
            recall = self._find_recall_scroll(snapshot)
            if recall is not None:
                self.last_reason = "breeder-item-damage:recall"
                return self._read_dungeon_recall_scroll_key(snapshot, recall)

        teleport = relocation_allowed and not deep_teleport.no_means(self, snapshot) and self._first_item(
            snapshot,
            lambda item: item.is_scroll and item.aware and item.sval == SV_SCROLL_TELEPORT,
        )
        if teleport:
            self.last_reason = "breeder-item-damage:teleport"
            return (deep_teleport.scroll_substitute(self, snapshot, teleport)
                    or self._anti_teleport_takeoff_key(snapshot, teleport)
                    or reserved_item_command(self, snapshot, "read", teleport))
        return None

    def _forbid_wait_on_town_entrance(
        self, snapshot: Snapshot, key: str
    ) -> str:
        """Step an idle owner off a building door before posting the stay key.

        In the original keyset ``5`` maps to the stay command.  Hengband runs
        store/building entry effects even when that command keeps the player's
        coordinates unchanged.  Idle owners and the equipment executor are
        therefore projected away from an entrance unless this is the explicitly
        owned store-entry command.  Named terminals remain unchanged because
        the CLI consumes them before posting a key.
        Only a disclosed, plain, safe floor cell is eligible.  If the emitter
        supplies no such exit, expose the CLI's named stop instead of guessing
        through an unknown, warning-refused, hazardous, occupied, or special
        grid.
        """
        reason = self.last_reason or ""
        guarded_wait_owner = (
            reason == 'rest' or reason == 'town:recover' or reason == 'opening-q34:wait' or reason.startswith('town:wait-restock:') or (reason in {'town:wait-recall', 'town:await-recall-confirmation', 'fundraise:wait-recall', 'return:wait-recall', 'return:await-recall-confirmation', 'breeder-breakthrough:wait-recall'}) or reason.startswith('town:blocked:') or (reason.startswith('equipment-transaction:') and reason not in EQUIPMENT_TRANSACTION_FINAL_STOP_REASONS)
        )
        if key != WAIT_KEY or snapshot.store is not None or not guarded_wait_owner:
            return key
        if not hasattr(snapshot, "grid_at") or not hasattr(snapshot, "player"):
            return key
        if self.last_reason in {"livelock:exhausted", "combat:fruitless"}:
            return key
        here = snapshot.grid_at(snapshot.player.position)
        if (
            self._store_entry_wait_owner is not None
            and here is not None
            and here.store_number == self._store_entry_wait_owner
        ):
            # This WAIT is the store-entry command itself.  Projecting it to a
            # movement direction is unsafe across the player-turn/store
            # transition: the direction can arrive after the store opens and
            # fall through the store dispatcher's default branch.  Keep the
            # command whose meaning at this entrance is precisely "enter".
            return key
        on_disclosed_entrance = here is not None and (
            here.store_number >= 0
            or here.building_special >= 0
            or here.has_quest_enter
            or here.has_quest_exit
        )
        # This visit-scoped memory is deliberately independent of the terrain
        # region key, whose width/height/town-id inputs can transiently flicker.
        on_remembered_entrance = (
            snapshot.player.position in self._town_visit_entrances
        )
        if not (on_disclosed_entrance or on_remembered_entrance):
            return key

        return self._town_entrance_step_off_key(snapshot, self.last_reason)
    @claims(ClaimOwner.DETECTORS)
    def _forbid_wait_while_damaged(self, snapshot: Snapshot, key: str) -> str:
        """Reject every bare no-op after an observed HP loss."""
        bare_no_op = key == WAIT_KEY or (
            snapshot.store is not None and key == "\r"
        )
        # arena.py's hold has no better answer: there is no way out of that floor.
        if not bare_no_op or snapshot.inside_arena:
            return key

        # The public choose_key return is the only enforcement point.  In-store
        # carriage return is the store-loop equivalent of WAIT; leave that
        # command language before selecting an ordinary survival action.
        if self._took_damage and snapshot.store is not None:
            self.last_reason = "no-wait:leave-store"
            return LEAVE_STORE_KEY

        reason = self.last_reason
        strategic_hostiles = (
            self._strategic_hostiles(snapshot)
            if hasattr(snapshot, "visible_monsters")
            else []
        )
        hostiles = (
            self._physical_hostiles(snapshot)
            if hasattr(snapshot, "visible_monsters")
            else []
        )
        choke_hold = (
            reason == "melee:choke-hold"
            and not self._took_damage
            and bool(strategic_hostiles)
            and all(
                monster.max_ranged_damage <= 0 and monster.distance > 1
                for monster in strategic_hostiles
            )
        )
        # Keep this aligned with reasons.STATIONARY_ROWS and the
        # stationary_by_design cases in _break_positional_oscillation. Importing
        # the CLI set here would introduce a policy/CLI cycle; these are the
        # bounded recall/confirmation waits and deliberate quest/rest holds.
        # A melee choke wait lets the queue approach without burning the escape
        # kit. The engagement-stall bound and the choke plan's sight-loss bound
        # limit an unproductive hold; damage, ranged fire, or adjacent contact
        # still enters the ladder below.
        sanctioned = (
            reason
            in {
                "return:wait-recall",
                "fundraise:wait-recall",
                "town:wait-recall",
                "town:wait-restock",
                "wilderness:wait-recall",
                "combat:disengage-wait-recall",
                "quest-strategy:hold",
                "quest:blocked:hold",
                # Final stop (never posted): the bee behind the locked glass
                # door is visible but cannot reach the player through it.
                "quest:blocked:q34-final-door-locked",
                "quest:blocked:q34-sequence-door-locked",
                "rest",
                "recover",
            }
            or (":await-" in reason and reason.endswith("-confirmation"))
            or reason.endswith(":hold")
            or reason.endswith(":recover")
            or choke_hold
        )
        if sanctioned and not self._took_damage:
            return key
        # Owner 2026-11-10 (G1) 「いなければ治るまで待つ」: the short light/darkness
        # blindness's wait stands under the breaths too (status_cure.short_blind_key).
        if reason == status_cure.SHORT_BLIND_WAIT_REASON and status_cure.short_blind_holds(
                self, snapshot):
            return key
        if (quest_find_exit.holds_choke(self, snapshot) or quest_room_sweep.holds(self, snapshot)
                or quest25_battle.holds(self, snapshot)):
            return key
        # The 99F/100F battle's wait (angband_finale_battle ``_wait_key``) answers survival itself
        # (its teleport below 800 after a hit, within distance 2, on a summon or a crowded line):
        # a hit does not turn it into a wander.  n1-c life-221 (Angband 100F, 2026-11-24 07:18):
        # struck by the rock of the Serpent's fight with Yog-Sothoth, the hold became
        # no-wait:least-visited and the generic rungs alternated with the battle.
        from hengbot import angband_finale_battle  # import cycle
        if reason == angband_finale_battle.HOLD_REASON and angband_finale_battle.applies(
                self, snapshot):
            return key
        # The melee battle's covered wait (melee_finale_battle ``_cover_key``, supervisor
        # 2026-12-05): its own bound hands over to *Destruction*, the detection or a teleport.
        from hengbot import melee_finale_battle  # import cycle
        if reason == melee_finale_battle.COVER_WAIT_REASON and melee_finale_battle.applies(
                self, snapshot):
            return key

        under_fire = self._took_damage or any(
            line_of_fire.fire_reaches(self, snapshot, monster, snapshot.player.position)
            for monster in hostiles
        )
        if not under_fire:
            return key

        # Every visible hostile here deals less than the user's weak-breeder
        # ignore threshold, so spending an escape scroll or fleeing would
        # contradict that rule.  Dangerous unseen attackers are handled by
        # the earlier danger and emergency paths; this function only rewrites
        # an already-selected unsanctioned WAIT.
        only_suppressed_weak_breeders = bool(hostiles) and not strategic_hostiles
        material_threat = self._unseen_loss_is_material(
            snapshot.player,
            max(
                self._attributable_observed_loss(snapshot),
                self._predicted_damage(snapshot, hostiles, turns=3),
            ),
        )
        strategic_adjacent = [
            monster
            for monster in strategic_hostiles
            if snapshot.player.position.distance_to(monster.position) <= 1
        ]
        # Owner 2026-11-10 穴熊: on the dug pocket a loss below the material line is the pack's
        # fight the pocket is for; the only step out leads into the pack (anaguma.holds).
        in_pocket = anaguma.holds(self, snapshot)
        if in_pocket and not material_threat:
            return key
        # A low-damage town contact should reach the existing melee action,
        # rather than making the town's persistent pursuer chase the player
        # around indefinitely. Keep observed-damage and material-threat
        # handling on the normal escape path, including its low-HP behavior.
        if (
            snapshot.in_town
            and not self._took_damage
            and strategic_adjacent
            and not snapshot.player.afraid
            and self._can_fight_in_dungeon(snapshot.floor_key[0])
            and not material_threat
        ):
            return combat_answer.strike_key(
                self, snapshot, self._weakest(strategic_adjacent), "no-wait:melee")
        if not only_suppressed_weak_breeders:
            # Rejecting an idle turn is not permission to spend a teleport.
            # The same material-loss / low-HP rule as unseen fire applies;
            # below it, use the movement/attack alternatives in this ladder.
            if material_threat and (used := destruction_use.key(self, snapshot)) is not None:
                return used
            scroll = self._escape_scroll(snapshot) if material_threat else None
            if scroll is not None:
                self.last_reason = "no-wait:escape-scroll"
                return self._read_key(snapshot, scroll)

            step = None if in_pocket else self._flee_step(snapshot, hostiles)
            if step is not None and not (
                self._escape_state.owner in {"disengage", "emergency"}
                and self._is_oscillating()
                and step in set(self._recent)
            ):
                self.last_reason = "no-wait:flee"
                # The flee neighbours include orthogonal rubble, which the
                # game refuses as a plain step; the router tunnels it.
                return self._step_toward(snapshot, step)

        # An unseen attacker's blow is answered in place, not by a walk.
        if (strike := unseen_strike.key(self, snapshot, hostiles)) is not None:
            return strike
        if (supply := status_cure.blind_missile_supply_key(self, snapshot, hostiles)) is not None:
            return supply
        step = self._least_visited_neighbor(snapshot)
        if step is not None:
            self.last_reason = "no-wait:least-visited"
            # The walkable neighbours include orthogonal rubble, which the
            # game refuses as a plain step; the router tunnels it.
            return self._step_toward(snapshot, step)

        adjacent = [
            monster
            for monster in hostiles
            if snapshot.player.position.distance_to(monster.position) <= 1
        ]
        if (answer := combat_answer.adjacent_attack(self, snapshot, adjacent, "no-wait:melee")) is not None:
            return answer.key

        # A completely boxed player has no legal movement alternative.  Keep
        # the invariant explicit even there: attack the nearest observed threat
        # instead of spending another turn on a bare no-op.
        if self._took_damage and hostiles and not snapshot.player.afraid and self._can_fight_in_dungeon(snapshot.floor_key[0]):
            target = min(hostiles, key=lambda monster: monster.distance)
            return combat_answer.armed_blow_key(self, snapshot, target, "no-wait:attack")
        # Owner 2026-11-07: the down staircase underfoot before the WAIT.
        if (down := self._down_stairs_underfoot_key(
                snapshot, DOWN_STAIRS_LAST_RESORT_REASON)) is not None:
            return down

        return key
    @claims(ClaimOwner.ESCAPE)
    def _flee_sustain_key(self, snapshot: Snapshot, key: str) -> str:
        """Spend healing/haste to keep a live escape episode moving."""
        if not hasattr(snapshot, "visible_monsters"):
            return key
        if snapshot.in_town or snapshot.store is not None:
            self._escape_sustain_active = False
            return key
        hostiles = self._physical_hostiles(snapshot)
        escaping = self._escape_action_selected()
        if not escaping:
            if self._escape_sustain_active:
                self._escape_sustain_non_escape_decisions += 1
                if self._escape_sustain_non_escape_decisions <= 1:
                    return key
            self._escape_sustain_active = False
            self._escape_sustain_non_escape_decisions = 0
            self._escape_speed_baseline = None
            self._escape_speed_attempted = False
            self._escape_haste_seen = False
            self._escape_start_on_threat = False
            return key

        instant_escape = self.last_reason.startswith(
            (
                "emergency:teleport",
                "emergency:phase",
                "emergency:destruction",
                "emergency:stairs",
                "emergency:cure",
                # Owner 2026-11-09 D: the Speed dose on a confusion relapse is the board's own
                # answer (status_cure.speed_first_key), not a dose this rule may turn into a heal.
                status_cure.RELAPSE_SPEED_REASON,
                # Teleport Other at a follower or a faster blinder is the board's own answer.
                teleport_follower.AWAY_REASON,
                teleport_follower.BLINDER_REASON,
                teleport_follower.FLEE_AWAY_REASON,
                "flee:scroll",
                "flee:stairs",
            )
        )
        if instant_escape:
            return key
        # Owner 2026-11-14 「敵への対処以前に手段が尽きた時点で帰還させる。」: the 50F+ Recall
        # without the *Destruction* means is read before any answer to the enemies, and starts
        # no escape episode; owner 2026-11-16 「回復だけは帰還より先に」: the heal below alone
        # still comes before it.
        means_spent_read = destruction_use.means_spent_read_selected(self)
        if not means_spent_read:
            episode_start = not self._escape_sustain_active
            if episode_start:
                self._escape_sustain_active = True
                self._escape_start_on_threat = not hostiles
            # An episode begun with no hostile in view or sensed (a Recall countdown's wait
            # on an empty board) starts, for the haste, on its first board with one.  n1-a
            # life-530 (2026-11-18 12:50, Castle 51F): the episode began at the enemy-free
            # ``return:wait-recall``; when the dragon came it was neither the start nor a haste
            # run out, and the Speed dose was never asked (owner 2026-11-10 「接敵してしまったら
            # まず加速」).
            elif hostiles and self._escape_start_on_threat:
                episode_start = True
                self._escape_start_on_threat = False
            if episode_start:
                self._escape_speed_baseline = snapshot.player.speed
                self._escape_speed_attempted = False
                self._escape_haste_seen = False
            self._escape_sustain_non_escape_decisions = 0
        if not hostiles:
            return key
        reserve = max(
            1, ceil(snapshot.player.max_hp * UNIQUE_COMBAT_HP_RESERVE_RATIO)
        )
        predicted = self._predicted_damage(snapshot, hostiles, turns=2)
        missing_hp = snapshot.player.max_hp - snapshot.player.hp
        if snapshot.player.hp - predicted <= reserve and missing_hp > reserve:
            potion = self._find_heal_potion(
                snapshot,
                expected_damage=min(predicted, missing_hp),
            )
            if potion is None and missing_hp > 0:
                potion = max(
                    (
                        item
                        for item in snapshot.inventory
                        if item.slot
                        and item.is_potion
                        and item.aware
                        and item.sval in HEAL_POTION_SVALS
                        and self._healing_potion_effective_hp(snapshot, item) > 0
                    ),
                    key=lambda item: (
                        self._healing_potion_effective_hp(snapshot, item),
                        item.slot,
                    ),
                    default=None,
                )
            if potion is not None:
                if means_spent_read:
                    destruction_use.note_unsafe(self, snapshot, destruction_use.UNSAFE_HEAL_FIRST)
                self.last_reason = "emergency:heal"
                return reserved_item_command(self, snapshot, "quaff", potion)
        if means_spent_read:
            return key

        # The step away from a sleeping confuser left asleep (supervisor 2026-12-07,
        # confuser_contact.sleeper_not_to_wake) drinks no Speed dose for it: it is no contact
        # while it sleeps (monster-processor.cpp: a sleeping monster's turn ends at awake_monster).
        faster_melee = any(
            not confuser_contact.sleeper_not_to_wake(self, snapshot, monster)
            and monster.max_melee_damage > 0
            and monster.speed >= snapshot.player.speed
            for monster in hostiles
        )
        # The haste already on when the episode starts counts too: the baseline is
        # read on this very board, so on the episode's first board it can never
        # show a dose an earlier scene drank.  n1-a life-509 (2026-11-11 11:03,
        # Q18): 加速(+10) from the plan's dose 56 game turns before, HP 136/510,
        # and the escape's first board drank the last Speed potion (+5 turns,
        # quaff-effects.cpp) instead of reading the Recall the ladder chose.
        haste_active = self._player_hasted(snapshot) or (
            self._escape_speed_baseline is not None
            and snapshot.player.speed > self._escape_speed_baseline
        )
        # The haste of this episode (its own dose or one already on at its start) ran out
        # while the escape goes on: the 09-18 condition is asked again, as on the first
        # board, against the speed read now.  n1-a life-525 (2026-11-15 21:05, 49F): the
        # haste on at the episode's start ended at decision 24016 (turn 12041302), and the
        # last six 即死 boards stood at +0 beside +10..+30 enemies with 9 Potions of Speed
        # carried (owner 2026-11-10 「接敵してしまったらまず加速」).
        if haste_active:
            self._escape_haste_seen = True
            self._escape_speed_attempted = False
        haste_ran_out = self._escape_haste_seen and not haste_active
        if haste_ran_out:
            self._escape_speed_baseline = snapshot.player.speed
        if (
            (episode_start or haste_ran_out)
            and faster_melee
            and not haste_active
            and not self._escape_speed_attempted
        ):
            speed = speed_dose.key(self, snapshot, "emergency:quaff-speed",
                                   rearm=("_escape_speed_attempted", False))
            if speed is not None:
                self._escape_speed_attempted = True
                self._escape_haste_seen = False
                return speed
        return key
    def _strategic_hostiles(self, snapshot: Snapshot) -> list[MonsterState]:
        return self._strategic_subset(snapshot, snapshot.visible_monsters)

    def _strategic_subset(
        self, snapshot: Snapshot, monsters: list[MonsterState]
    ) -> list[MonsterState]:
        """Hostiles not set aside by an existing floor-level breeder decision."""
        giveup_plan = self._choke_engagement_plan
        ignoring_immobile_breeders = (
            giveup_plan is not None
            and giveup_plan.floor == snapshot.floor_key
            and giveup_plan.release_cause in {
                "immobile-breeder-growth",
                "breeder-outcome-bound",
            }
        )
        return [
            monster
            for monster in monsters
            if (
                monster.hostile
                and not (ignoring_immobile_breeders and monster.can_multiply)
                and not (
                    breeder_stalemate.unfinishable(self, snapshot)
                    and self._is_weak_breeder(snapshot, monster)
                    # A floor being abandoned offers no walk past them: until
                    # the leave happens its quest logic still fights them.
                    and not breeder_quest.abandons_floor(self, snapshot)
                    # Survival first: a weak breeder biting us is fought.
                    and not survival_preemption.strikes_from_adjacent(
                        self, snapshot, monster
                    )
                )
                and not self._avoided_immobile_summoner(snapshot, monster)
            )
        ]

    def _avoided_immobile_summoner(self, snapshot: Snapshot, monster: MonsterState) -> bool:
        """A never-approaching summoner the immobile-summoner owner avoids.

        No other owner targets, hunts or weighs it while the floor can be
        left (owner 2026-10-27 「近づかずに避ける」); on a floor whose exit is
        locked that owner fights it, and one striking from beside the player
        is fought (survival first)."""
        return (
            monster.can_summon
            and self._summoner_never_approaches(snapshot, monster)
            and not self._floor_navigation_exit_locked(snapshot)
            and not survival_preemption.strikes_from_adjacent(self, snapshot, monster)
        )

    # ------------------------------------------------- detected-threat rest
    # User-confirmed specification 2026-09-21/22 (topic esp-threat-rest,
    # final answer 「この仕様で発注」).  Awake monsters known only through
    # telepathy/detection that can end a rest (rest_disturbance, 2026-12-10)
    # interrupt it; tier them instead of resting.

    def _esp_threat_assess(
        self, snapshot: Snapshot
    ) -> tuple[dict | None, list[MonsterState]]:
        """Tier the awake detection-only hostiles for the rest decision."""
        # Floor-level breeder decisions (break-through, choke give-up) keep
        # their exclusions, exactly as for the visible strategic list.
        awake = [
            monster
            for monster in self._strategic_subset(
                snapshot, snapshot.detected_monsters
            )
            if not monster.asleep
        ]
        # Paralysers keep their existing handling (「既存の決定を優先」): they are
        # not tiered, and only while the existing classifier treats them so (no
        # Free Action held).  Summoners are tiered like any other (coordinator
        # 2026-12-26): their rungs (``summoner:*``) need them in view, so a sensed
        # one closing in had no owner and the rest was asked beside it (n1-e
        # life-028, Angband 79F: eleven rests while a Great Wyrm came from 15
        # cells to 3).  The stationary ones stay out (``_strategic_subset``).
        paralyser_indices = {
            monster.index
            for monster in self._paralyzing_monsters(snapshot, awake)
        }
        special = [
            monster
            for monster in awake
            if monster.index in paralyser_indices
        ]
        # Only a monster that can end the rest is tiered (rest_disturbance ``ends_rest``: the game's
        # disturbance rule): a known race below the player's level, out of the player's line,
        # moves without interrupting it, so the rest is taken (coordinator 2026-12-10, n1-b
        # life-444's esp-threat Recalls).  Breeders are still hunted (「放置すると増える」).
        tiered = [
            monster
            for monster in awake
            if monster not in special
            and (monster.can_multiply or rest_disturbance.ends_rest(self, snapshot, monster))
        ]
        if not tiered:
            return None, []
        # melee-threat-p95-adjacency (user 2026-09-22 「検知敵の段階にも適用
        # する」): the strength is ONE player turn of the revised model -- the
        # p95 melee / aggregate-p95 ranged operational total over a one-turn
        # horizon, every tiered monster evaluated from contact (adjacent, clear
        # line of fire) and melee capped by the K slots around the player.
        prediction = self._esp_threat_prediction(
            snapshot, tiered, snapshot.player.speed
        )
        strength = prediction["operational_total"]
        hp = snapshot.player.hp
        ratio = strength / max(1, hp)
        tier = (
            "weak"
            if ratio < ESP_THREAT_WEAK_RATIO
            else "medium"
            if ratio < ESP_THREAT_STRONG_RATIO
            else "strong"
        )
        assessment: dict = {
            "tier": tier,
            "strength": strength,
            "hp": hp,
            "ratio": ratio,
            "monsters": [
                (
                    monster.index,
                    monster.race_id,
                    row["operational_contribution"],
                )
                for monster, row in zip(tiered, prediction["monsters"])
            ],
            "melee_slots": prediction["melee_slots"],
            "in_melee_slot": [
                monster.index
                for monster, row in zip(tiered, prediction["monsters"])
                if row["melee_slot"]
            ],
            "special": [monster.index for monster in special],
            "breeders": [
                monster.index for monster in tiered if monster.can_multiply
            ],
        }
        if tier == "strong":
            assessment["feasibility"] = self._esp_threat_kill_feasibility(
                snapshot, tiered
            )
        return assessment, tiered

    def _esp_threat_kill_feasibility(
        self,
        snapshot: Snapshot,
        monsters: list[MonsterState],
        *,
        floor_hp: float | None = None,
        speed_available: bool = True,
    ) -> dict:
        """Whether the permitted supplies kill the group before it takes half HP.

        ``floor_hp`` is the HP the fight must never go below: half of the HP
        at commitment (the default, current HP / 2), kept fixed while a
        committed hunt re-estimates the remaining fight.

        Modelling (declared in the esp-threat-rest fix event):
        - player damage per player turn is the existing main-hand (plus a
          melee sub-hand) DPS, or the existing per-shot launcher estimate while
          matching ammunition lasts, whichever kills each monster sooner;
          attack wands/rods add nothing because the policy has no attack-device
          damage model and never aims one;
        - monsters are fought one after another from contact (no approach
          time), and every monster keeps acting until the whole group is dead;
        - every turn deals one player turn of the whole group's operational
          damage (_esp_threat_prediction: the p95/adjacency threat model over
          a one-turn horizon, from contact), the same number the committed
          hunt uses before each turn;
        - the fight is simulated turn by turn with the committed hunt's own
          drink rule: before a turn, if HP minus one turn of maximum damage
          would fall below ``floor_hp``, drink a Potion of Healing above the
          two-potion reserve (HEALING_POTION_HP, capped at max HP; a dose is
          usable only if it outheals one turn, the unique fight projection's
          rule), otherwise attack (or drink the planned Speed dose first);
          no spare dose when one is needed means infeasible;
        - one Speed dose above the two-potion reserve is tried as an option
          (without first): it costs a turn at the current speed and then adds
          SPEED_POTION_BONUS for the rest of the fight (duration not modelled).
          Departure-reserved items (Word of Recall, Teleportation, Cure
          Critical Wounds, ...) are never counted.
        """
        player = snapshot.player
        weapon = next(
            (
                item for item in snapshot.equipment
                if item.slot == "main_hand"
                and (item.is_melee_weapon or item.is_digging_tool)
            ),
            None,
        )
        melee = (
            self._main_hand_dps(snapshot, weapon)
            if weapon is not None and player.main_hand_blows > 0
            else 0.0
        )
        sub_weapon = next(
            (
                item for item in snapshot.equipment
                if item.slot == "sub_hand" and item.is_melee_weapon
            ),
            None,
        )
        if sub_weapon is not None and player.sub_hand_blows > 0:
            melee += self._sub_hand_dps(snapshot, sub_weapon)
        ranged = self._estimated_ranged_damage_per_shot(snapshot)
        launcher = self._equipped_launcher(snapshot)
        ammo = (
            sum(
                item.count
                for item in snapshot.inventory
                if item.tval == launcher.ammo_tval
            )
            if launcher is not None and ranged > 0
            else 0
        )
        speed_spare = (
            speed_dose.spare(self, snapshot, ESP_THREAT_POTION_RESERVE)
            if speed_available
            else 0
        )
        if floor_hp is None:
            floor_hp = player.hp / 2
        healing_spare = max(
            0,
            self._exact_potion_count(snapshot, SV_POTION_HEALING)
            - ESP_THREAT_POTION_RESERVE,
        )
        result: dict = {
            "melee_per_turn": melee,
            "ranged_per_shot": ranged,
            "ammo": ammo,
            "speed_spare": speed_spare,
            "healing_spare": healing_spare,
            "floor_hp": floor_hp,
            "feasible": False,
        }
        attack_turns = 0
        shots_left = ammo
        for monster in sorted(monsters, key=lambda m: (m.distance, m.index)):
            # RES_ALL read by the common reader (owner 2026-11-18: such a monster cannot be killed).
            against = attack_expectation.legacy_melee(self, snapshot, monster, melee)
            shot = attack_expectation.legacy_shot(self, snapshot, monster, ranged)
            melee_turns = ceil(monster.hp / against) if against > 0 else None
            shots = ceil(monster.hp / shot) if shot > 0 else None
            if (
                shots is not None
                and shots <= shots_left
                and (melee_turns is None or shots < melee_turns)
            ):
                attack_turns += max(1, shots)
                shots_left -= shots
            elif melee_turns is not None:
                attack_turns += max(1, melee_turns)
            else:
                result["attack_turns"] = None
                return result
        result["attack_turns"] = attack_turns
        # As in the unique fight projection, a Speed dose is one option, not
        # a forced cost: try the fight without and (if spare) with it.
        for speed_uses in ((0, 1) if speed_spare > 0 else (0,)):
            quaff_turn = self._esp_threat_turn_damage(
                snapshot, monsters, player.speed
            )
            per_turn = self._esp_threat_turn_damage(
                snapshot, monsters, player.speed + speed_uses * SPEED_POTION_BONUS
            )
            hp = player.hp
            spare = healing_spare
            remaining = attack_turns
            pending_speed = speed_uses
            healing_uses = 0
            turns = 0
            feasible = True
            while remaining > 0:
                damage = quaff_turn if pending_speed else per_turn
                if hp - damage < floor_hp:
                    if spare <= 0 or HEALING_POTION_HP < damage:
                        feasible = False
                        break
                    hp = min(player.max_hp, hp + HEALING_POTION_HP)
                    spare -= 1
                    healing_uses += 1
                elif pending_speed:
                    pending_speed = 0
                else:
                    remaining -= 1
                hp -= damage
                turns += 1
            result.update(
                turns=turns,
                per_turn=per_turn,
                speed_uses=speed_uses,
                healing_uses=healing_uses,
                end_hp=hp,
            )
            if feasible:
                result["feasible"] = True
                return result
        return result

    def _esp_threat_prediction(
        self,
        snapshot: Snapshot,
        monsters: list[MonsterState],
        player_speed: int,
    ) -> dict:
        """One player turn of the revised threat model, every monster at contact."""
        return self.threat_prediction(
            snapshot, monsters, 1, contact=True, player_speed=player_speed
        )

    def _esp_threat_turn_damage(
        self,
        snapshot: Snapshot,
        monsters: list[MonsterState],
        player_speed: int,
    ) -> int:
        """One player turn of the group's operational damage (estimate = trigger)."""
        return self._esp_threat_prediction(snapshot, monsters, player_speed)[
            "operational_total"
        ]

    @claims(ClaimOwner.ESP_THREAT)
    def _esp_threat_hunt_key(
        self, snapshot: Snapshot, strategic_hostiles: list[MonsterState]
    ) -> str | None:
        """Own the fight of a committed STRONG-tier hunt (esp-threat-rest).

        User decision 2026-09-22 (「回復薬を実際に飲む経路」): the fight that the
        feasibility estimate declared winnable is executed with the estimate's
        own rules, ahead of the emergency/flee ladder which was not designed
        for it.  Per decision, in order:
        - ends ``cleared`` (hunt released, ordinary ladder) when no committed
          monster is perceived (killed or lost), on a floor change, or when a
          summoner/paralyser becomes visible (existing decisions take over);
        - drink: HP minus one turn of the group's maximum damage below the
          commitment floor (half the HP at commitment) -> quaff Healing if one
          above the two-potion reserve is carried and outheals a turn,
          otherwise the hunt ends ``reserve`` -> the existing leave path;
        - the remaining fight is re-estimated against the same floor; an
          infeasible estimate ends the hunt ``infeasible`` -> leave path;
        - the planned Speed dose is drunk once a committed monster is seen;
        - attack: melee an adjacent group member, else the existing ranged
          attack, else step toward a committed monster; no step ends the hunt
          ``unreachable`` -> leave path.
        """
        hunt = getattr(self, "_esp_threat_hunt", None)
        if hunt is None:
            return None
        if snapshot.in_town or snapshot.floor_key != hunt["floor"]:
            return self._esp_threat_end_hunt("cleared")
        perceived = {
            monster.index: monster
            for monster in (*snapshot.detected_monsters, *snapshot.visible_monsters)
            if monster.hostile
        }
        committed = [
            perceived[index] for index in hunt["indices"] if index in perceived
        ]
        if not committed:
            return self._esp_threat_end_hunt("cleared")
        visible_special = [
            monster
            for monster in strategic_hostiles
            if monster.can_summon
        ] + self._paralyzing_monsters(snapshot, strategic_hostiles)
        if visible_special:
            return self._esp_threat_end_hunt("cleared")
        group = committed + [
            monster
            for monster in strategic_hostiles
            if monster.index not in hunt["indices"] and not monster.asleep
        ]
        player = snapshot.player
        turn_damage = self._esp_threat_turn_damage(snapshot, group, player.speed)
        hunt["turn_damage"] = turn_damage
        if player.hp - turn_damage < hunt["floor_hp"]:
            healing = self._find_exact_potion(snapshot, SV_POTION_HEALING)
            if (
                healing is not None
                and self._exact_potion_count(snapshot, SV_POTION_HEALING)
                > ESP_THREAT_POTION_RESERVE
                and HEALING_POTION_HP >= turn_damage
            ):
                self.last_reason = "esp-threat:hunt-heal"
                return reserved_item_command(self, snapshot, "quaff", healing)
            return self._esp_threat_end_hunt("reserve", snapshot, strategic_hostiles)
        estimate = self._esp_threat_kill_feasibility(
            snapshot,
            group,
            floor_hp=hunt["floor_hp"],
            speed_available=not hunt["speed_drunk"],
        )
        hunt["estimate"] = estimate
        if not estimate["feasible"]:
            return self._esp_threat_end_hunt(
                "infeasible", snapshot, strategic_hostiles
            )
        visible_committed = [
            monster for monster in snapshot.visible_monsters
            if monster.index in hunt["indices"]
        ]
        if (
            hunt["speed_planned"]
            and not hunt["speed_drunk"]
            and visible_committed
        ):
            speed = speed_dose.key(
                self, snapshot, "esp-threat:hunt-speed",
                rearm=("_esp_threat_hunt", "speed_drunk", False),
                potion_reserve=ESP_THREAT_POTION_RESERVE)
            if speed is not None:
                hunt["speed_drunk"] = True
                return speed
        adjacent = [
            monster for monster in strategic_hostiles
            if monster.distance <= 1
        ]
        if adjacent and not player.afraid and self._can_fight_in_dungeon(snapshot.floor_key[0]):
            return combat_answer.strike_key(
                self, snapshot, self._weakest(adjacent), "melee:esp-threat-hunt")
        ranged = self._ranged_attack_key(
            snapshot, visible_committed or strategic_hostiles, adjacent
        )
        if ranged is not None:
            return ranged
        self._claim_target_capture = []
        try:
            step = self._nearest_goal_step(
                snapshot,
                lambda grid: any(
                    grid.position.distance_to(monster.position) <= 1
                    for monster in committed
                ),
            )
        finally:
            step_target = self._take_claim_target()
        if step is None or step in self._engagement_avoid_cells:
            return self._esp_threat_end_hunt(
                "unreachable", snapshot, strategic_hostiles
            )
        self.last_reason = "esp-threat:hunt-strong"
        self._declare_reach(step_target)
        self._declare_triggers(committed)
        return self._step_toward(snapshot, step)

    def _esp_threat_end_hunt(
        self,
        cause: str,
        snapshot: Snapshot | None = None,
        strategic_hostiles: list[MonsterState] | None = None,
    ) -> str | None:
        """Release the committed hunt; non-cleared ends take the leave path."""
        self._esp_threat_hunt = None
        self._esp_threat_hunt_end = cause
        if cause == "cleared" or snapshot is None:
            return None
        return self._esp_threat_leave_key(snapshot, strategic_hostiles or [])

    def _esp_threat_leave_key(
        self, snapshot: Snapshot, strategic_hostiles: list[MonsterState]
    ) -> str | None:
        """Leave through the existing return machinery (esp-threat:leave-X)."""
        if self._escape_state.owner not in {None, "return"}:
            return None
        # Up-stairs underfoot first, Word of Recall deeper than the walk-out
        # depth, else walk to the nearest known up-stairs.
        return_start.start(self, "esp-threat")
        key = self._return_to_town_key(snapshot, strategic_hostiles)
        if key is None:
            return None
        if self.last_reason.startswith("return:"):
            self.last_reason = (
                ESP_THREAT_LEAVE_PREFIX + self.last_reason[len("return:"):]
            )
        self._escape_state.enter("return", self.last_reason)
        return key

    @claims(ClaimOwner.ESP_THREAT)
    def _esp_threat_rest_key(
        self, snapshot: Snapshot, strategic_hostiles: list[MonsterState]
    ) -> tuple[bool, str | None]:
        """Replace a rest that awake detection-only hostiles would interrupt.

        Called only where the ordinary rest rule would rest.  Returns
        ``(suppress_rest, key)``; ``(False, None)`` keeps the existing rest.
        A suppressed rest with no key falls through to exploration.
        """
        assessment, tiered = self._esp_threat_assess(snapshot)
        self._esp_threat_assessment = assessment
        if assessment is None:
            return False, None
        # WEAK / MEDIUM keep the side decided first on this floor (esp_tier_hold).
        tier = esp_tier_hold.held(self, snapshot, assessment["tier"], tiered)
        if tier != assessment["tier"]:
            assessment["raw_tier"], assessment["tier"] = assessment["tier"], tier
        # Coordinator 2026-12-26: a sensed summoner on its way in that the bot would not simply
        # fight is destroyed while the use reaches it; else the tier answers as for any other.
        used = threat_tiers.closing_summoner_destruction_key(
            self, snapshot, [monster for monster in tiered if monster.can_summon])
        if used is not None:
            assessment["action"] = "destruction"
            return True, used
        breeders = [monster for monster in tiered if monster.can_multiply]
        if tier == "strong":
            feasible = assessment["feasibility"]["feasible"]
            if feasible and finale_prep.forbids_hunting(self, snapshot) and finale_prep.uniques(
                    self, tiered):
                # Owner 2026-11-26 「守護者は追わない」: no strong unique is sought out while the
                # finale is prepared; the group is answered as one the estimate cannot win.
                assessment["finale_prep"] = "no-unique-hunt"
                feasible = False
            action = "hunt" if feasible else "leave"
            targets = tiered
            if action == "leave" and threat_tiers.approach_pending(self, snapshot):
                # A sensed T1 the approach owns is gone to and destroyed, not left (owner
                # 2026-11-10 「積極的に*破壊*で消しにいく」): without a known way yet the rungs
                # below explore toward it (threat_tiers ``approach_pending``).  n1-b life-413
                # (Angband 80F, 2026-11-22 02:56:03): 『サウロンの口』 sensed 28 off, the
                # approach with no known way, and this leave read Recall at 480/748 HP.
                action = "approach-pending"
        elif tier == "weak" or breeders:
            # Breeders are hunted like the WEAK tier (「放置すると増える」).
            action = "hunt"
            targets = breeders or tiered
        else:
            action = "explore"
            targets = []
        assessment["action"] = action
        if action == "hunt" and tier == "strong":
            feasibility = assessment["feasibility"]
            self._esp_threat_hunt = {
                "floor": snapshot.floor_key,
                "indices": frozenset(monster.index for monster in tiered),
                "floor_hp": feasibility["floor_hp"],
                "speed_planned": feasibility["speed_uses"] > 0,
                "speed_drunk": False,
            }
            self._esp_threat_hunt_end = None
            key = self._esp_threat_hunt_key(snapshot, strategic_hostiles)
            if key is None:
                assessment["action"] = "hunt-ended:" + str(
                    self._esp_threat_hunt_end
                )
            return True, key
        if action == "hunt":
            self._claim_target_capture = []
            try:
                # The fight stands where the walk ends: never on ground that hurts
                # (owner 2026-11-04 「先に出る」, esp_tier_hold).
                step = self._nearest_goal_step(
                    snapshot,
                    lambda grid: any(
                        grid.position.distance_to(target.position) <= 1
                        for target in targets
                    ) and not damaging_ground.hurts_at(self, snapshot, grid.position),
                )
            finally:
                step_target = self._take_claim_target()
            if step is None or step in self._engagement_avoid_cells:
                assessment["action"] = "hunt-unreachable"
                return True, None
            self.last_reason = f"esp-threat:hunt-{tier}"
            self._declare_reach(step_target)
            self._declare_triggers(targets)
            return True, self._step_toward(snapshot, step)
        if action in ("leave", "approach-pending"):
            # Owner 2026-11-22 (verbatim) 「休息が難しいときに取り込んだ回復の力を使うことは許可
            # する」: the rest cannot be taken here; the absorbed powers that restore HP up to the
            # rest's target do it in its place (status_cure ``absorbed_heal_key``), else the
            # leave answers as before.
            heal = status_cure.absorbed_heal_key(self, snapshot, ESP_THREAT_HEAL_REASON)
            if heal is not None:
                assessment["action"] = action + ":heal"
                return True, heal
        if action == "leave":
            key = self._esp_threat_leave_key(snapshot, strategic_hostiles)
            if key is None:
                assessment["action"] = "leave-unavailable"
            return True, key
        return True, None

    def _perceived_hostiles(self, snapshot: Snapshot) -> list[MonsterState]:
        """Return de-duplicated sight and detection records for anticipation."""
        return [
            monster
            for monster in self._sighted_or_detected_hostiles(snapshot)
            if not (
                breeder_stalemate.unfinishable(self, snapshot)
                and self._is_weak_breeder(snapshot, monster)
            )
        ]

    def _sighted_or_detected_hostiles(
        self, snapshot: Snapshot
    ) -> list[MonsterState]:
        """Every hostile in sight or detection, one record per monster."""
        perceived: dict[int, MonsterState] = {
            monster.index: monster
            for monster in snapshot.detected_monsters
            if monster.hostile
        }
        perceived.update(
            {
                monster.index: monster
                for monster in snapshot.visible_monsters
                if monster.hostile
            }
        )
        return list(perceived.values())
    def _engagement_breeder_population(
        self, snapshot: Snapshot
    ) -> list[MonsterState]:
        """Return the perceived breeder population used for engagement judgement.

        Detection may inform counting, release decisions, and threat modelling,
        but this perceived channel must never be passed to melee, ranged,
        line-of-fire, or blocker-clearing target selection.
        """
        return [
            monster
            for monster in self._perceived_hostiles(snapshot)
            if monster.can_multiply
        ]
    def _ranged_target(
        self, snapshot: Snapshot, hostiles: list[MonsterState]
    ) -> MonsterState | None:
        """Nearest hostile the bot can hit with a plain direction-key shot.

        Requirements, all verifiable from the emitted (player-visible) state:
        ray-aligned on one of the 8 directions, within RANGED_MAX_DISTANCE,
        every intermediate ray tile KNOWN and passable (a shot flies over
        floor; walls/doors/rubble and unknown tiles abort), and no other
        monster earlier on the ray (the projectile hits the first body)."""
        player = snapshot.player
        occupied = {
            monster.position
            for monster in snapshot.visible_monsters
            if monster.position != player.position
        }
        best: MonsterState | None = None
        best_distance = RANGED_MAX_DISTANCE + 1
        for monster in hostiles:
            dy = monster.position.y - player.position.y
            dx = monster.position.x - player.position.x
            if dy == 0 and dx == 0:
                continue
            if not (dy == 0 or dx == 0 or abs(dy) == abs(dx)):
                continue
            distance = max(abs(dy), abs(dx))
            if distance < 2 or distance > RANGED_MAX_DISTANCE:
                continue
            if self._sleeper_beyond_ranged_reach(monster, distance):
                continue
            step_y = (dy > 0) - (dy < 0)
            step_x = (dx > 0) - (dx < 0)
            clear = True
            for i in range(1, distance):
                tile = Position(
                    player.position.y + step_y * i,
                    player.position.x + step_x * i,
                )
                grid = snapshot.grids.get(tile)
                if grid is None or not grid.passable or tile in occupied:
                    clear = False
                    break
            if clear and distance < best_distance:
                best = monster
                best_distance = distance
        return best

    def _opening_q1_torches_reserved(self, snapshot: Snapshot) -> bool:
        """Every carried torch is Q1's throwing reserve: Q1 is still to be done
        (``_opening_q1_pending``), whether or not the opening route still owns the town.

        Supervisor 2026-12-11 (n1-b life-450, 22:17:44-22:20): the route released the
        Mindflayer Magic-Eater short of Q1's HP floor and the ordinary ranged rung threw the
        twenty Q1 torches at ordinary monsters (20 -> 0 by CL10), which its 100.0 lb weight
        limit then never let it buy back."""
        if not self._opening_q1_pending(snapshot):
            return False
        required = self._opening_q1_requirements(snapshot)[0][1]
        return self._count_throwing_torches(snapshot) <= required

    def _ranged_projectile(
        self, snapshot: Snapshot
    ) -> tuple[str, InventoryItem, str] | None:
        """(command, item, reason) of the bow or throw the ranged rung uses, else None."""
        ammo = self._matching_ammo(snapshot)
        if ammo is not None:
            return "fire", ammo, "ranged:fire"
        if snapshot.inside_arena:
            return None  # throw-execution.cpp: the arena refuses a throw without a turn
        torch = self._first_item(
            snapshot, lambda it: it.is_torch and it.fuel > 0
        )
        if self._opening_q1_torches_reserved(snapshot):
            torch = None
        if (
            torch is not None
            and 1 <= snapshot.dungeon_level <= TORCH_THROW_MAX_DEPTH
        ):
            # Early floors: spam thrown torches (user directive) — ~1g each
            # and half of them survive on the floor for pickup.
            return "throw", torch, "ranged:throw-torch"
        # Deeper with no ammo: throw a spare flask of oil while keeping
        # the lantern-fuel reserve intact. Potions are NEVER thrown.
        flask = self._first_item(snapshot, lambda it: it.is_oil)
        if flask is None or self._supply_ledger(snapshot, snapshot.dungeon_level)["oil"].count <= OIL_TARGET:
            return None
        return "throw", flask, "ranged:throw-oil"

    def _adjacent_ranged_key(
        self, snapshot: Snapshot, adjacent: list[MonsterState]
    ) -> str | None:
        """While melee is refused: the bow or throw at the weakest adjacent hostile.

        Owner 2026-11-01 21h (answer 2, 「近接できない時だけ使う」): fear and a
        NO_MELEE dungeon refuse melee only (attack_expectation.melee_refused);
        a shot or a throw in the target's direction hits the first monster on
        its path, the adjacent one (cmd-shoot.cpp and throw-execution.cpp
        check neither).  An adjacent fight the game allows is
        weighed elsewhere: the blow or the shot (me_ranged_first.adjacent_shot)."""
        player = snapshot.player
        if (not adjacent or player.confused or player.blind
                or not attack_expectation.melee_answers_none_of(self, snapshot, adjacent)):
            return None
        chosen = self._ranged_projectile(snapshot)
        if chosen is None:
            return None
        kind, projectile, reason = chosen
        target = self._weakest(adjacent)
        key = reserved_item_command(self, snapshot, kind, projectile,
                                    suffix=self._direction_key(player.position, target.position))
        if key is not None:
            self.last_reason = reason
        return key

    @claims(ClaimOwner.COMBAT)
    def _ranged_attack_key(
        self,
        snapshot: Snapshot,
        hostiles: list[MonsterState],
        adjacent: list[MonsterState],
    ) -> str | None:
        """Fire at (or throw oil at) a hostile before it closes.

        Adjacency is melee's job unless melee is refused
        (``_adjacent_ranged_key``); confusion randomizes the aim direction and
        blindness hides the ray, so both bail. Fear deliberately does NOT
        bail — do_cmd_fire works while afraid, which turns the old
        flee-while-shot-to-death pattern into an exchange."""
        visible_indices = {monster.index for monster in hostiles}
        for index in self._ranged_target_signatures.keys() - visible_indices:
            self._ranged_target_signatures.pop(index, None)
            self._ranged_target_attempts.pop(index, None)
        if not hostiles:
            return None
        # Owner 2026-11-01: against breeders, the group's damage decides.
        if (group := breeder_area_attack.key(self, snapshot, hostiles)) is not None:
            return group
        if adjacent:
            return self._adjacent_ranged_key(snapshot, adjacent)
        player = snapshot.player
        if player.confused or player.blind:
            return None
        chosen = self._ranged_projectile(snapshot)
        # The Magic-Eater's absorbed attack powers need no rounds (owner 2026-11-12
        # 「射撃と取り込んだ魔法道具は常に威力比較して期待値の高い方を使用する」): with nothing to
        # fire or throw it still weighs them (me_ranged_first.stronger_than_launcher_key), and so
        # does a caster its attack spells (owner 2026-12-28, realm_attack_spells).
        devices = me_ranged_first.weighs_powers(self, snapshot)
        if chosen is None and not devices:
            return None
        kind, projectile, reason = chosen if chosen is not None else (None, None, None)
        ammo = projectile if kind == "fire" else None
        thrown = projectile if kind == "throw" else None
        # A sleeper not to wake is no target, and while one is within the range the game's
        # nearest-target cursor (`*t` below) is not used: it could pick that sleeper.
        unwoken = [monster for monster in hostiles if monster.asleep
                   and player.position.distance_to(monster.position) <= RANGED_MAX_DISTANCE
                   and self._sleeper_not_to_wake(snapshot, monster)]
        if unwoken:
            hostiles = [monster for monster in hostiles if monster not in unwoken]
            if not hostiles:
                return None

        if self._ranged_target_macro_signature is not None:
            (
                previous_floor,
                previous_position,
                previous_tval,
                previous_sval,
                previous_count,
            ) = self._ranged_target_macro_signature
            if (
                ammo is not None
                and previous_floor == snapshot.floor_key
                and previous_position == player.position
                and previous_tval == ammo.tval
                and previous_sval == ammo.sval
                and ammo.count >= previous_count
            ):
                self._ranged_target_macro_failures += 1
            else:
                self._ranged_target_macro_failures = 0
            self._ranged_target_macro_signature = None

        target = self._ranged_target(snapshot, hostiles)
        if projectile is None:
            target = None  # nothing to fire or throw: the victim's device answer below
        if target is not None:
            # Owner 2026-11-12: the Magic-Eater's absorbed power or carried wand, or the caster's
            # attack spell, when its expected damage per action beats the shot (me_ranged_first).
            device = me_ranged_first.stronger_than_launcher_key(self, snapshot, target, ammo, thrown)
            if device is not None:
                return device
            self._ranged_target_macro_failures = 0
            self.last_reason = reason
            # No leading ESC: at 00:31:55 it produced a same-turn pre-action
            # snapshot that the posting contract consumed as post-action.
            return reserved_item_command(self, snapshot, kind, projectile,
                                          suffix=self._direction_key(player.position, target.position))

        eligible = [
            monster
            for monster in hostiles
            if 2 <= player.position.distance_to(monster.position) <= RANGED_MAX_DISTANCE
            and not self._sleeper_beyond_ranged_reach(
                monster, player.position.distance_to(monster.position))
        ]
        if not eligible or (ammo is None and not devices):
            return None
        victim = min(
            eligible,
            key=lambda monster: self._target_cursor_sort_key(player.position, monster),
        )
        device = me_ranged_first.stronger_than_launcher_key(self, snapshot, victim, ammo, thrown)
        if device is not None or ammo is None:
            return device

        if self._ranged_target_guard_position != player.position:
            self._ranged_target_guard_position = player.position
            self._ranged_target_attempts.clear()
            self._ranged_target_signatures.clear()
            self._ranged_target_macro_signature = None
            self._ranged_target_macro_failures = 0
        previous_hp = self._ranged_target_signatures.get(victim.index)
        if previous_hp is not None:
            if victim.hp < previous_hp:
                self._ranged_target_attempts[victim.index] = 0
            else:
                self._ranged_target_attempts[victim.index] = (
                    self._ranged_target_attempts.get(victim.index, 0) + 1
                )
        if self._ranged_target_attempts.get(victim.index, 0) >= RANGED_TARGET_FAILURE_LIMIT:
            return None
        if self._ranged_target_macro_failures >= RANGED_TARGET_FAILURE_LIMIT:
            return None

        # The `*t` below accepts the game's nearest target, which is not a victim
        # named past a nearer hostile (the summoner rule's): such a shot aims at
        # the victim's own cell, or is not taken when another body stands on the
        # bolt path.  n1-a life-475 (2026-11-04 02:25, 城49階): 25 boards of
        # summoner:ranged-kill shot the ghouls and ants beside the player and
        # never the <ナーグル>の疫病人間 they named.
        named_past_nearer = self._hostile_nearer_than(snapshot, victim)
        aim = self._offset_fire_aim(
            snapshot, victim, allow_direct_cursor=named_past_nearer
        )
        if aim is None and named_past_nearer:
            return None
        if aim is not None:
            keys = self._cursor_delta_keys(player.position, aim)
            self._ranged_target_signatures[victim.index] = victim.hp
            if ammo is not None:
                self._ranged_target_macro_signature = (
                    snapshot.floor_key,
                    player.position,
                    ammo.tval,
                    ammo.sval,
                    ammo.count,
                )
            # 'p' resets both interest and free-grid targeting modes to the
            # player, giving the cursor movement a deterministic origin.
            self.last_reason = "ranged:fire-offset"
            # No leading ESC: at 00:31:55 its same-turn pre-action snapshot was
            # consumed as the post-action observation.
            return reserved_item_command(self, snapshot, "fire", ammo, suffix='*p' + keys + 't5\x1b')

        # Hengband's TARGET_KILL list is stably distance-sorted, so `*` initially
        # offers its nearest visible projectable non-pet monster; `t` accepts it.
        # `5` fires at the accepted target after returning to the direction
        # prompt.  The trailing Escape safely cancels fire if targeting failed.
        # Keep throwables on the bot-verified V1 direction path.
        # `*` lists only target_able monsters, which needs projectable()
        # (target-preparation.cpp:54-57): with none, it falls to the free
        # cursor on the player's grid and the shot is spent.  n1-a life-519
        # (2026-11-13, 23F): a novice warrior in a wall niche, in sight and
        # never projectable, drew this macro for 1.5 hours.
        targetable_hostile = any(
            2 <= (distance := max(
                abs(monster.position.y - player.position.y),
                abs(monster.position.x - player.position.x),
            )) <= RANGED_MAX_DISTANCE
            and not self._sleeper_beyond_ranged_reach(monster, distance)
            and line_of_fire.player_projectable(self, snapshot, player.position, monster.position)
            for monster in hostiles
        )
        if not targetable_hostile or unwoken:
            return None
        self._ranged_target_signatures[victim.index] = victim.hp
        if ammo is not None:
            self._ranged_target_macro_signature = (
                snapshot.floor_key,
                player.position,
                ammo.tval,
                ammo.sval,
                ammo.count,
            )
        self.last_reason = "ranged:fire-target"
        # No leading ESC: at 00:31:55 its same-turn pre-action snapshot was
        # consumed as the post-action observation.
        return reserved_item_command(self, snapshot, "fire", ammo, suffix='*t5\x1b')
    def _hostile_nearer_than(self, snapshot: Snapshot, victim: MonsterState) -> bool:
        """Whether a visible hostile sorts before ``victim`` in the game's target list."""
        here = snapshot.player.position
        rank = self._target_cursor_sort_key(here, victim)
        return any(
            monster.hostile and monster.index != victim.index
            and self._target_cursor_sort_key(here, monster) < rank
            for monster in snapshot.visible_monsters
        )

    def _offset_fire_aim(
        self,
        snapshot: Snapshot,
        victim: MonsterState,
        *,
        allow_direct_cursor: bool = False,
    ) -> Position | None:
        """Find an aim grid strictly beyond ``victim`` on a clear shot path.

        The path is the arrow's (line_of_fire ``player_path``): glass stops it though the
        player sees through it.  Unknown grids are deliberately optimistic: a wasted arrow
        is cheaper than abandoning a potentially valid offset shot."""
        origin = snapshot.player.position
        occupied = {monster.position for monster in snapshot.visible_monsters}
        shot_path = lambda aim: line_of_fire.player_path(  # noqa: E731
            self, snapshot, origin, aim, RANGED_MAX_DISTANCE)

        def victim_precedes_aim(aim: Position) -> bool:
            path = shot_path(aim)
            try:
                victim_index = path.index(victim.position)
                aim_index = path.index(aim)
            except ValueError:
                return False
            return victim_index < aim_index and not any(
                pos in occupied for pos in path[:victim_index]
            )

        # A direct target remains on the established *t5<esc> path.
        direct_path = shot_path(victim.position)
        if victim.position in direct_path and not any(
            pos in occupied for pos in direct_path[: direct_path.index(victim.position)]
        ):
            return victim.position if allow_direct_cursor else None

        delta_y = victim.position.y - origin.y
        delta_x = victim.position.x - origin.x
        victim_dot = delta_y * delta_y + delta_x * delta_x
        candidates = []
        for y in range(1, snapshot.height - 1):
            for x in range(1, snapshot.width - 1):
                candidate = Position(y, x)
                candidate_y = y - origin.y
                candidate_x = x - origin.x
                if candidate_y * delta_y + candidate_x * delta_x > victim_dot:
                    candidates.append(candidate)
        candidates.sort(
            key=lambda pos: (
                len(self._cursor_delta_keys(origin, pos)),
                pos.y,
                pos.x,
            )
        )
        for candidate in candidates:
            if (
                candidate == origin
                or not (1 <= candidate.y < snapshot.height - 1)
                or not (1 <= candidate.x < snapshot.width - 1)
            ):
                continue
            if victim_precedes_aim(candidate):
                return candidate
        return None
    def _engagement_is_winnable(
        self, snapshot: Snapshot, hostiles: list[MonsterState],
        damage_against=None,
    ) -> bool:
        """Whether the visible engagement can be cleared before HP runs out.

        ``damage_against`` (monster -> expected damage per action) adds an
        attack the caller would use beside that monster (me_powers'
        Teleport Away trigger passes me_ranged_first.best_expected)."""
        weapon = next(
            (
                item for item in snapshot.equipment
                if item.slot == "main_hand"
                and (item.is_melee_weapon or item.is_digging_tool)
            ),
            None,
        )
        melee_damage = (
            self._main_hand_dps(snapshot, weapon)
            if weapon is not None and snapshot.player.main_hand_blows > 0
            else 0.0
        )
        ranged_damage = self._estimated_ranged_damage_per_shot(snapshot)
        turns_to_clear = 0
        for monster in hostiles:
            # RES_ALL read by the common reader (owner 2026-11-18 「はぐれメタルには事実上ダメージを
            # 与える方法がなく、倒せないのでT1扱い。」).
            damage = attack_expectation.legacy_melee(self, snapshot, monster, melee_damage)
            if self._summoner_ranged_attack_available(snapshot, monster):
                damage = max(damage, attack_expectation.legacy_shot(
                    self, snapshot, monster, ranged_damage))
            if damage_against is not None:
                damage = max(damage, damage_against(monster))
            if damage <= 0:
                return False
            turns_to_clear += max(1, ceil(monster.hp / damage))
        incoming = self.threat_prediction(
            snapshot, hostiles, turns=turns_to_clear
        )["operational_total"]
        return incoming < snapshot.player.hp
    def _guarded_paralyzers(
        self, snapshot: Snapshot, hostiles: list[MonsterState]
    ) -> list[MonsterState]:
        return [
            monster for monster in hostiles
            if (
                (knowledge := self._monrace_knowledge.get(monster.race_id)) is not None
                and "NEVER_MOVE" in knowledge.flags
                and any(blow.effect == "PARALYZE" for blow in knowledge.blows)
                and any(
                    loot.distance_to(monster.position) <= 1
                    for loot in self._known_loot
                )
                and not self._nav_ledger.is_expired(
                    "paralyzer-guard", monster.position
                )
            )
        ]
    @claims(ClaimOwner.ESCAPE)
    def _update_combat_outcome(self, snapshot: Snapshot) -> None:
        """Mark a combat streak fruitless when its full window has no outcome."""
        if self._breeder_engagement_floor != snapshot.floor_key:
            self._breeder_engagement_floor = snapshot.floor_key
            self._breeder_engagement_score = 0
            breeder_stalemate.forget(self)
        perceived_breeders = self._engagement_breeder_population(snapshot)
        if breeder_stalemate.flee_due(self, snapshot, perceived_breeders):
            self._breeder_breakthrough_floor = snapshot.floor_key
        breeder_floor_record.record(self, snapshot)
        breeders = (
            perceived_breeders
            if not breeder_stalemate.unfinishable(self, snapshot)
            else []
        )
        productive_choke = self._productive_choke_hold(snapshot)
        plan = self._choke_engagement_plan
        if (
            not productive_choke
            and plan is not None
            and self._choke_plan_active(snapshot)
            and (
                snapshot.player.exp > plan.start_exp
                or snapshot.player.gold > plan.start_gold
            )
        ):
            # Breeder handling clears the general combat-outcome window below,
            # so reward progress owned by an active choke plan must be read from
            # that plan or a real kill would look like an unproductive hold.
            productive_choke = True
        if breeders and not productive_choke:
            self._breeder_engagement_score += 1
        else:
            # Brief line-of-sight breaks must not erase a nearly overrun fight,
            # while a genuinely cleared encounter should age out promptly.
            self._breeder_engagement_score = max(
                0, self._breeder_engagement_score - 4
            )
        if not self._fruitless_disengage_spent_this_decision:
            self._fruitless_disengage_decisions = max(
                0, self._fruitless_disengage_decisions - 4
            )
        if breeders:
            self._combat_outcomes.clear()
            self._combat_fruitful = True
            return
        reason = self.last_reason
        combat = reason == "melee" or reason.startswith(COMBAT_REASON_PREFIXES)
        combat_adjacent = reason in {
            "fundraise:eliminate-multiplier",
            "fundraise:clear-hostile",
        } or reason == "pickup" or reason.endswith(":pickup")
        if (
            combat_adjacent
            and self._combat_outcomes
            and not snapshot.in_town
            and snapshot.floor_key == self._combat_outcome_floor
        ):
            return
        if not combat or snapshot.in_town or snapshot.floor_key != self._combat_outcome_floor:
            self._combat_outcomes.clear()
            self._combat_fruitful = True
            self._combat_outcome_floor = snapshot.floor_key
            if not combat or snapshot.in_town:
                return

        hostiles = [monster for monster in snapshot.visible_monsters if monster.hostile]
        hp_by_index = {monster.index: monster.hp for monster in hostiles}
        self._combat_outcomes.append(
            (
                snapshot.player.exp,
                snapshot.player.gold,
                len(hostiles),
                hp_by_index,
            )
        )
        if len(self._combat_outcomes) <= COMBAT_OUTCOME_WINDOW:
            self._combat_fruitful = True
            return

        first = self._combat_outcomes[0]
        last = self._combat_outcomes[-1]
        quarter = max(1, len(self._combat_outcomes) // 4)
        outcomes = list(self._combat_outcomes)
        # Breeders make the visible count bob up and down.  Treat only a clean,
        # sustained shift between the opening and closing quarters as kills;
        # an endpoint dip inside the same 54--64 swarm is not an outcome.
        hostile_count_progress = max(
            outcome[2] for outcome in outcomes[-quarter:]
        ) < min(outcome[2] for outcome in outcomes[:quarter])
        single_target_index = next(iter(first[3])) if first[2] == 1 else None
        single_target_progress = (
            single_target_index is not None
            and all(outcome[2] == 1 for outcome in outcomes)
            and all(single_target_index in outcome[3] for outcome in outcomes)
            and last[3][single_target_index] < first[3][single_target_index]
        )
        self._combat_fruitful = bool(
            last[0] > first[0]
            or last[1] > first[1]
            or hostile_count_progress
            or single_target_progress
        )
        if (
            not self._combat_fruitful
            and self._fruitless_disengage_floor != snapshot.floor_key
        ):
            self._fruitless_disengage_floor = snapshot.floor_key
            self._fruitless_disengage_decisions = self._escape_state.budgets[
                "fruitless-disengage"
            ]
            # The observer runs after the decision: ``last_reason`` names the producer of the key
            # already chosen, and the executor answers that key's prompts by it (n1-d life-027
            # 2026-12-27: the Powerful Activation confirm, unowned, stopped the bot).  The arming
            # is recorded as the trigger of the return it starts, never as the decision's reason.
            return_start.start(self)
            if self._last_return_trigger is None:
                return_start.set_trigger(self, "combat:disengage-armed")
            print(f"<fruitless-combat> disengage armed: turn={snapshot.turn} floor={snapshot.floor_key} "
                  f"after={reason}", file=sys.stderr, flush=True)
    def _fruitless_fight_is_winnable(
        self, snapshot: Snapshot, hostiles: list[MonsterState]
    ) -> bool:
        """Whether ordinary combat can finish the nearest threat survivably."""
        if not hostiles or any(monster.can_multiply for monster in hostiles):
            return False

        target = min(hostiles, key=lambda monster: (monster.distance, monster.hp))
        knowledge = self._monrace_knowledge.get(target.race_id)
        if knowledge is not None and "UNIQUE" in knowledge.flags:
            # Unprofitable uniques have their own bounded attack-budget policy.
            # Do not let a harmless high-HP unique undo that disengage decision.
            return False
        damage = 0.0
        if target.distance <= 1:
            weapon = next(
                (
                    item
                    for item in snapshot.equipment
                    if item.slot == "main_hand"
                    and (item.is_melee_weapon or item.is_digging_tool)
                ),
                None,
            )
            if weapon is not None:
                # RES_ALL read by the common reader (owner 2026-11-18).
                damage = attack_expectation.legacy_melee(
                    self, snapshot, target, self._main_hand_dps(snapshot, weapon))
        elif self._summoner_ranged_attack_available(snapshot, target):
            damage = attack_expectation.legacy_shot(
                self, snapshot, target, self._estimated_ranged_damage_per_shot(snapshot))
        if damage <= 0:
            return False

        turns_to_kill = max(1, ceil(target.hp / damage))
        incoming = self.threat_prediction(
            snapshot, hostiles, turns=turns_to_kill
        )["operational_total"]
        return incoming < snapshot.player.hp
    def _emergency_item(
        self, snapshot: Snapshot, hostiles: list[MonsterState], *,
        instant_death: bool = False,
    ) -> str | None:
        """The emergency ladder.  ``instant_death``: a quest plan's 即死 rung asks for the
        escape (threat_tiers.instant_death_key, answer 11); on the shared ladder the 1-turn
        test is read here (step 5).  While it holds ``lethal`` holds whatever else would
        exempt the board, and no supplied unique fight is drunk for first."""
        player = snapshot.player

        issue_watch = self._emergency_consumable_issue_watch
        if issue_watch is not None:
            (
                issue_floor,
                issue_turn,
                issue_position,
                item_signature,
                pre_use_count,
                item_kind,
            ) = issue_watch
            current_count = sum(
                item.count
                for item in snapshot.inventory
                if self._item_signature(item) == item_signature
            )
            if snapshot.floor_key != issue_floor:
                self._emergency_consumable_issue_watch = None
            elif current_count < pre_use_count:
                accepted = (
                    item_kind == "recall" and player.recalling
                ) or (
                    item_kind in {"teleport", "phase"}
                    and player.position != issue_position
                )
                if not accepted:
                    owner = "emergency:await-consumable-confirmation"
                    if self._owner_expectations.is_pending(owner) and self._owner_may_select(
                        snapshot, owner
                    ):
                        self._emergency_consumable_issue_watch = None
                    else:
                        self.last_reason = owner
                        if not self._owner_expectations.is_pending(owner):
                            self._post_owner_expectation(
                                snapshot, owner, "position", "recalling", "inventory", "hp"
                            )
                        return WAIT_KEY
                else:
                    self._emergency_consumable_issue_watch = None
            elif snapshot.turn <= issue_turn:
                # Exact/interleaved redraw of the command state: never spend a
                # second scroll.  A queued wait is harmless after a successful
                # relocation and advances the board after a genuine rejection.
                owner = "emergency:await-consumable-confirmation"
                if self._owner_may_select(snapshot, owner):
                    self.last_reason = owner
                    self._post_owner_expectation(
                        snapshot, owner, "position", "recalling", "inventory"
                    )
                    return WAIT_KEY
                self._emergency_consumable_issue_watch = None
            else:
                # The turn advanced with the same stack and no relocation: the
                # original read was rejected, so one ordinary retry is safe.
                self._emergency_consumable_issue_watch = None

        if (
            not player.blind
            and any(
                item.is_teleport_scroll
                or (item.tval == TVAL_SCROLL and item.sval == SV_SCROLL_PHASE_DOOR)
                or item.is_recall_scroll
                for item in snapshot.inventory
            )
        ):
            darkness_recovery = self._darkness_recovery_key(snapshot)
            if darkness_recovery is not None:
                return darkness_recovery

        # Recall takes many game turns.  A monster outside the exported field of
        # view can keep damaging us throughout that countdown, so
        # return:wait-recall is not safe after an observed HP drop.  Relocate to
        # break its firing lane while preserving the active recall; if that is
        # impossible, spend recovery or keep moving toward an immediate exit.
        # This must run before threat projection because an unseen attacker is
        # absent from ``hostiles`` and therefore projects as zero damage.
        if (
            player.recalling
            and self._took_damage
            and self._unseen_attack_evidence is not None
            and not self._took_curse_damage
            and not self._took_trap_or_terrain_damage
            and not hostiles
            and not snapshot.in_town
        ):
            self._emergency_return_active = True
            self._unseen_recall_damage_streak += 1
            return_start.start(self, "unseen-attacker")
            here = snapshot.grid_at(player.position)
            if (
                here is not None
                and self._is_upstairs_target(snapshot, here)
                and not self._quest_floor_exit_locked(snapshot)
            ):
                self.last_reason = "emergency:stairs"
                return UP_STAIRS_KEY
            if (cure := status_cure.status_cure_key(self, snapshot, blind_only=True)) is not None:
                return cure  # blind is no unseen-attacker evidence (death 1, #47)
            urgent_relocation = (
                self._unseen_recall_damage_streak >= 2
                or player.hp_ratio < 0.55
                or self._last_damage_amount >= player.max_hp * 0.10
            )
            # USER DECISION 2026-10-03 06:0x (heal-vs-teleport): below the
            # low-HP threshold, heal before relocating unless the next turn
            # (here the observed hit) outdamages the potion.
            if (
                (urgent_relocation or player.hp_ratio < HEAL_HP_RATIO)
                and player.hp < self._low_hp_walk_threshold(player.max_hp)
            ):
                potion = self._low_hp_heal_first_potion(snapshot, hostiles)
                if potion is not None:
                    self.last_reason = "unseen-recall:heal"
                    return reserved_item_command(self, snapshot, "quaff", potion)
            if urgent_relocation and not player.blind and not player.confused:
                scroll = self._escape_scroll(snapshot)
                if scroll is not None:
                    reason = (
                        "emergency:teleport"
                        if scroll.is_teleport_scroll
                        else "emergency:phase"
                    )
                    return self._issue_emergency_consumable(
                        snapshot, scroll, reason
                    )
            if player.hp_ratio < HEAL_HP_RATIO:
                potion = self._find_heal_potion(snapshot, expected_damage=1)
                if potion is not None:
                    self.last_reason = "unseen-recall:heal"
                    return reserved_item_command(self, snapshot, "quaff", potion)
            if player.blind:
                # No cure: strike the unseen attacker instead of walking blind.
                return blind_strike.key(self, snapshot)
            if (strike := unseen_strike.key(
                    self, snapshot, hostiles, unseen_strike.RECALL_REASON)) is not None:
                return strike  # a melee blow (owner 2026-11-01, unseen_strike)
            step = self._nearest_goal_step(snapshot, self._upstairs_goal(snapshot))
            if step is not None and (
                self._is_oscillating() and step in set(self._recent)
            ):
                step = None
            if step is None:
                step = self._least_visited_neighbor(snapshot)
            if step is not None:
                self.last_reason = "unseen-recall:move"
                return self._step_toward(snapshot, step)
        else:
            # Require consecutive observed hits for the persistence trigger.
            # A quiet decision means movement successfully broke contact.
            self._unseen_recall_damage_streak = 0

        predicted = self._predicted_damage(snapshot, hostiles, turns=3)
        # Threat tiers step 5 (OQ-2, 「作戦中と物資を使って倒しに行くときは次の1手のみ。それ以外は
        # 3ターン基準も使う」): the 1-turn 即死 (threat_tiers.instant_death, the next action's p95
        # at the monsters' adjusted speed plus the observed unseen loss) joins ``lethal`` here,
        # beside the 3-turn ``predicted >= hp`` and the other conditions, which stay.  Like the
        # plans' rung it holds whatever exempts the board (a Q31 hold, a committed unique fight).
        # Its hostiles are threat_tiers.engagement, the set the plans' rung and the telemetry
        # read (see there why it may differ from ``hostiles``), asked even when ``hostiles`` is
        # empty: the awake detected monsters are in the engagement only.  n1-b life-391
        # (Angband 80F, 2026-11-13 18:54:35): 竜の『ファフナー』 and 黄金竜『スマウグ』, known by
        # telepathy alone, read next-action p95 537 (two fire breaths through the player's
        # fire resistance) against HP 533, and the board explored on because no hostile was
        # in view; the two breaths killed it before the next board.
        if not instant_death:
            instant_death = threat_tiers.instant_death(self, snapshot).next_action
        unseen_spell_hit = (
            self._unseen_attack_evidence is not None
            and self._is_unseen_spell_message(self._unseen_attack_evidence)
        )
        unseen_lethal = (
            self._took_damage
            and (
                self._unseen_attack_evidence is not None
                or getattr(self, "_unexplained_damage_streak", 0) >= 2
            )
            and not self._took_curse_damage
            and not self._took_trap_or_terrain_damage
            and not hostiles
            and not snapshot.visible_monsters
            and not snapshot.in_town
            # A poisoned player's loss counts when an attack evidences it (status_cure
            # loss_is_an_attack, 2026-11-26: the Zombie was never poisoned).
            and (unseen_spell_hit or status_cure.loss_is_an_attack(self, snapshot))
            and (
                self._last_damage_amount >= player.hp
                # USER DECISION 2026-10-03 (unseen spell, nothing in view):
                # 「1回で最大HPの1割以上削られた時か、HPが低HPの閾値（最大HP×
                # 50%と最大HP−300の大きい方）未満の時だけ読む。…かすり傷では
                # 読まず潜行を続ける。」 -- the bounds of unseen_caster_in_combat.
                or (
                    unseen_spell_hit
                    and self._unseen_loss_is_material(
                        player, self._last_damage_amount
                    )
                )
                or player.hp_ratio < HEAL_HP_RATIO
                # USER DECISION 2026-10-03 (two scratches in a row): 「連続の
                # 規則にも同じ基準を付ける。2回続いても、合計で最大HPの1割以上
                # か低HP閾値未満でなければ読まず潜行を続ける。」
                or (
                    getattr(self, "_unexplained_damage_streak", 0) >= 2
                    and self._unseen_loss_is_material(
                        player,
                        getattr(self, "_unexplained_damage_streak_loss", 0),
                    )
                )
                or self._last_damage_amount >= player.max_hp * HEAL_HP_RATIO
            )
        )
        # The projection only weighs visible/detected hostiles: an unseen
        # caster contributes nothing to ``predicted`` however hard it hits.
        # Observed HP loss is the fair-play correction (Forest 2026-10-03
        # 05:33, シェロブ out of sight: 12-29 visible hostiles projected
        # 127-230 against HP 600-731 while one move cost 101, then 290).
        attributable_loss = (
            self._took_damage
            and not self._took_curse_damage
            and not self._took_trap_or_terrain_damage
            and not snapshot.in_town
        )
        unseen_caster_hit = attributable_loss and unseen_strike.hit_by_spell(self, snapshot)
        # (1) An unseen spell/breath/curse that drew HP while visible hostiles
        # engage us: the caster cannot be meleed or bounded, so it is a lethal
        # candidate once the hit is material (10% of max HP, the unseen-recall
        # relocation bound) or HP is under the user's low-HP threshold.  A
        # 3-HP gas breath from a hound pack member just out of view at 99% HP
        # (overweight-home capture, index 1611) is not.
        unseen_caster_in_combat = (
            unseen_caster_hit
            and bool(hostiles or snapshot.visible_monsters)
            and (
                self._last_damage_amount >= player.max_hp * 0.10
                or player.hp < self._low_hp_walk_threshold(player.max_hp)
            )
        )
        # (2) One observed move that would kill us in three repeats.  At or above the low-HP
        # line a hit the hostiles in view dealt counts only when their projection did not
        # explain it (threat_tiers.visible_loss_missed): inside the projection the 3-turn test
        # below (``predicted >= player.hp``) and the 即死 test already weigh it (n1-b life-426,
        # 44F: one mana bolt of 113 at HP 290/403, line 201, against a projection of 136 read
        # the teleport that landed among unknown dragons).  Below the line it counts as before
        # (n1-a life-514: the heals at HP 521 and 431/1168, line 868).
        observed_loss_lethal = (
            attributable_loss
            and bool(hostiles)
            and (unseen_caster_hit
                 or (status_cure.loss_is_an_attack(self, snapshot)
                     and (player.hp < self._low_hp_walk_threshold(player.max_hp)
                          or threat_tiers.visible_loss_missed(self, snapshot, hostiles))))
            and self._last_damage_amount * 3 >= player.hp
        )
        # The next-turn evidence of the heal-vs-teleport decision, read before
        # (3) consumes the carry.
        observed_loss = self._attributable_observed_loss(snapshot)
        # (3) A lethal escape pre-empted by the blindness/confusion cure stays
        # owed on the next readable board unless HP now survives the same
        # observed-loss test.  Only the board right after the cure owes it:
        # past the cure's deadline turn another decision has acted already.
        carried = getattr(self, "_blind_cure_escape_carry", None)
        carried_escape = False
        if carried is not None:
            carried_floor, carried_loss, carried_deadline = carried
            if (
                carried_floor != snapshot.floor_key
                or snapshot.turn > carried_deadline
            ):
                self._blind_cure_escape_carry = None
            elif not player.blind and not player.confused:
                self._blind_cure_escape_carry = None
                carried_escape = carried_loss * 3 >= player.hp
        ranged_scroll_lock = self._ranged_scroll_lock_escape_needed(
            snapshot, hostiles, predicted=predicted
        )
        profile = self.approved_quest_strategy(snapshot.floor_key[2])
        immediate_races = {
            int(race_id)
            for race_id in (
                profile.engagement_plan.get("immediate_priority_targets", ())
                if profile is not None else ()
            )
        }
        summoners = [monster for monster in hostiles if monster.can_summon]
        committed_summoner_engagement = (
            bool(summoners)
            and all(monster.race_id in immediate_races for monster in summoners)
            and len(hostiles) < SWARM_COUNT
        )
        # USER DECISION 2026-10-03 06:1x: 「届かず、というのが「次のターン召喚を
        # 受ける可能性がない」という意味であれば1」 -- a summoner that cannot
        # summon at the player before the player's next action is no reason
        # to read (nor a dive emergency); the ranged-kill / retreat rules
        # below and elsewhere are unchanged.
        # Not in town: the summoner escape leaves the floor (stairs, Teleportation, Recall), and the
        # town has no stairs; its own rungs (town_kill_mob, town_last_stand) answer a town monster,
        # and a lethal board still escapes below.  n1-b life-411 (Morivant, 2026-11-21 16:28-16:31,
        # HP 1153/1153): a sleeping Mindcrafter (race 1055, Lv22, S_MONSTER) 9-12 cells away latched
        # the summoner escape; phase door, the walk toward no stair, then emergency:wait until the
        # loop detector stopped the bot.
        summoner_open = (
            not snapshot.in_town
            and any(
                self._summoner_may_summon_next_turn(snapshot, monster)
                for monster in summoners
            )
            and not committed_summoner_engagement
            and self._open_neighbor_count(snapshot, player.position)
            >= SUMMONER_EXPOSED_NEIGHBORS
            # Below the low-HP line the cover must also put the player out of
            # the summoners' reach (owner 2026-11-06, n1-b life-325); above it
            # the wall beside the step stays the cover the summon answers of
            # 2026-11-04/05 (counter shots, the plan floor's leave) build on.
            and not self._summoner_cover_in_one_step(snapshot, [
                monster for monster in summoners
                if self._summoner_may_summon_next_turn(snapshot, monster)
            ] if player.hp < self._low_hp_walk_threshold(player.max_hp) else ())
            and not any(
                (shots := self._summoner_shots_to_kill(snapshot, monster))
                is not None and shots <= SUMMONER_RANGED_KILL_SHOTS
                and self._summoner_ranged_attack_available(snapshot, monster)
                for monster in summoners
            )
            # Design 4.4 / 2.3 (plan step 11): above the low-HP line a summoner that dies
            # 被害無く is killed (worsens_kill), not escaped from (OQ-10).
            and not worsens_kill.kill_first(self, snapshot, summoners)
            # Supervisor 2026-11-28: the summoners due are all hunt targets (drop_hunt).
            and not drop_hunt.covers(self, snapshot, [
                monster for monster in summoners
                if self._summoner_may_summon_next_turn(snapshot, monster)])
        )
        guardian_reposition = (
            summoner_open
            and predicted < player.hp
            and self._viable_target_guardian_visible(snapshot, hostiles)
        )
        q22_opening = self._q22_opening_consumable_before_escape(
            snapshot, profile
        )
        if q22_opening is not None:
            return q22_opening
        q22_reposition_active = self._q22_reposition_active(profile)
        q22_healing = self._q22_reposition_recovery_before_escape(
            snapshot, profile, hostiles
        )
        if q22_healing is not None:
            self.last_reason = "quest-strategy:q22-reposition-heal"
            return reserved_item_command(self, snapshot, "quaff", q22_healing)
        if not summoner_open and not q22_reposition_active and not instant_death:
            unique_consumable = self._unique_combat_consumable(snapshot, hostiles)
            if unique_consumable is not None:
                return unique_consumable
        q31_opening_controlled = self._q31_opening_hold_is_controlled(
            snapshot, profile, hostiles
        )
        if q31_opening_controlled and not self._fixed_quest_speed_attempted:
            threshold = float(
                profile.consumable_plan.get("speed_potion_use_when", {}).get(
                    "expected_damage_hp_ratio_min", 1.0
                )
            )
            projected = self.threat_prediction(snapshot, hostiles, turns=3)[
                "operational_total"
            ]
            if projected >= threshold * snapshot.player.hp:
                speed = speed_dose.key(self, snapshot, "quest-strategy:quaff-speed",
                                       rearm=("_fixed_quest_speed_attempted", False),
                                       renew=True)
                if speed is not None:
                    self._fixed_quest_speed_attempted = True
                    return speed
        q31_healing = self._q31_opening_heal_before_escape(
            snapshot, profile, hostiles
        )
        if q31_healing is not None:
            self.last_reason = "quest-strategy:opening-heal"
            return reserved_item_command(self, snapshot, "quaff", q31_healing)
        protected_q31_hold = self._q31_opening_hold_absorbs_threat(
            snapshot, profile, hostiles
        )
        protected_q31_stationary_engagement = (
            self._q31_stationary_engagement_absorbs_threat(
                snapshot, profile, hostiles
            )
        )
        heal_ratio = (
            float(
                profile.consumable_plan.get(
                    "heal_threshold_ratio", FIXED_QUEST_HEAL_HP_RATIO
                )
            )
            if profile is not None
            else FIXED_QUEST_HEAL_HP_RATIO
            if self._active_fixed_quest_id(snapshot) is not None
            or self._active_kill_quest_id(snapshot) is not None
            else HEAL_HP_RATIO
        )
        # Owner 2026-11-04 「命に関わる扱いにする」: hallucination hides every race,
        # so ``predicted`` is 0 whatever stands there (n1-c life-123: fired at HP
        # 49/487 beside a hostile with 12 Teleport scrolls).
        hidden_threat_lethal = (
            player.hallucinated
            and player.hp < self._low_hp_walk_threshold(player.max_hp)
            and return_yield.awake_visible_hostile_projectable(self, snapshot)
        )
        lethal = (
            instant_death
            or unseen_lethal
            or (
                (
                    unseen_caster_in_combat
                    or observed_loss_lethal
                    or hidden_threat_lethal
                    or (
                        carried_escape
                        and bool(hostiles or snapshot.visible_monsters)
                    )
                )
                and not protected_q31_hold
                and not protected_q31_stationary_engagement
            )
            or (
                bool(hostiles)
                and (predicted >= player.hp or ranged_scroll_lock)
                and not protected_q31_hold
                and not protected_q31_stationary_engagement
                and not self._committed_unique_fight_viable(snapshot, hostiles)
            )
        )
        # Owner 2026-11-10 (P6) 「ドロップに価値がないなら*破壊*、価値があるT3なら穴熊を試みて
        # 地形が悪ければやはり*破壊*する。」: an open summoner alone on a T3 board at full HP
        # whose *Destruction* would delete a valuable drop is fought from the pocket instead,
        # before this board latches an escape (summoner_loot).
        if (summoner_open and not lethal and not instant_death and not guardian_reposition
                and (pocket := summoner_loot.pocket_key(self, snapshot, hostiles)) is not None):
            return pocket
        if lethal or summoner_open:
            self._emergency_escape_pending = True
            self._emergency_return_active = True
            # Owner 2026-11-14 「テレポートを使い逃げにカウントするのは射線が通っている場合のみ
            # にしたい。」: the line of fire of this board's causes is noted for a relocating
            # escape the ladder may take (line_of_fire); the damage that reached the player (an
            # unseen attacker's loss, the observed or carried loss) stands for one, as the
            # owner's 「数える」 of the same day.  With it the return latches here, before the rung
            # is known, as the second escape; the ladder's own reads (the registry's EMERGENCY
            # rows) join the count whenever sent and latch it themselves
            # (_latch_repeat_emergency_return, escape_count.joins; coordinator 2026-12-04).
            in_fire = line_of_fire.note(
                self, snapshot, line_of_fire.ladder_causes(self, snapshot, hostiles, [
                    monster for monster in summoners
                    if summoner_open and self._summoner_may_summon_next_turn(snapshot, monster)]),
                proof=(unseen_lethal or unseen_caster_in_combat or observed_loss_lethal
                       or carried_escape
                       or threat_projection.unseen_correction(
                           self, snapshot, threat_tiers.engagement(self, snapshot)) > 0))
            emergency_trigger = (
                "guardian-reposition"
                if guardian_reposition
                else "emergency-summoner"
                if summoner_open
                else "emergency-ranged-status-lock"
                if ranged_scroll_lock
                else "emergency-lethal-swarm"
            )
            if (
                not guardian_reposition
                and in_fire
                and self._dive_emergencies + 1 >= EMERGENCY_RETURN_COUNT
                # Owner 2026-11-22: no count's return on a climb floor (escape_count.returns_on).
                and escape_count.returns_on(self, snapshot, snapshot.floor_key)
            ):
                # guardian_reposition is False here, so the trigger is the emergency's own.
                return_start.start(self, emergency_trigger)
            else:
                return_start.set_trigger(self, emergency_trigger)

        if self._emergency_escape_pending:
            stairs = self._escape_by_stairs(snapshot)
            if stairs is not None:
                self.last_reason = (
                    "emergency:stairs-quest-fail"
                    if self._quest_exit_would_fail(snapshot)
                    else "emergency:stairs"
                )
                # The second escape of the floor latches the return as the ladder's reads do
                # (escape_count.joins; coordinator 2026-12-04, n1-c life-230).
                self._latch_repeat_emergency_return(snapshot, self.last_reason)
                return stairs

            # A blind player whose escape needs no scroll (blind_teleport_key) escapes
            # before the cure; cure-then-escape is for a scroll as the only escape.
            # Owner 2026-11-08 「盲目でも使う」: *Destruction* by its own rules is
            # such an escape too.
            # Owner 2026-11-09 「*破壊*>テレポートアウェイ>戦闘」: beside a monster that follows
            # the teleport (teleport_follower) no teleport is an escape; *Destruction*, then
            # Teleport Other at it (a wand or rod zaps blind), then the fight.
            followers = (teleport_follower.followers(self, snapshot)
                         if (lethal or summoner_open) and not guardian_reposition else [])
            # Owner 2026-11-12 「テレポート追尾が3体以上で致死的なときは破壊の次にテレポートを優先して
            # 試す」: a pack of followers on a lethal board is teleported from after *Destruction*
            # (each adjacent one follows with its level in percent; teleport_follower.pack).
            pack_teleport = bool(
                followers and lethal and teleport_follower.pack_due(self, snapshot)
                and teleport_follower.pack_teleport_means(self, snapshot) is not None)
            # Owner 2026-11-14 「付いてくる敵だけで死なないなら読む」: on the 即死 board with fewer
            # followers, the same teleport when the followers alone cannot kill (their own
            # next-action p95 below the HP; teleport_follower.survivable_due), after *Destruction*
            # and before Teleport Other (n1-a life-522: マレキス beside, 14 Teleportation unread).
            survivable_teleport = bool(
                followers and instant_death and not pack_teleport
                and teleport_follower.survivable_due(self, snapshot)
                and teleport_follower.pack_teleport_means(self, snapshot) is not None)
            # Blind beside a faster monster whose blows blind, the cure is undone before the
            # next action (status_cure.outpacing_blinders): an escape usable blind goes first,
            # and Teleport Other at that monster is one (a wand or rod zaps blind).
            blinders = (status_cure.outpacing_blinders(self, snapshot)
                        if (lethal or summoner_open) and not guardian_reposition else [])
            # Owner 2026-11-13: the threats *Destruction* removes are the engagement's (seen or
            # detected, awake or asleep; destruction_use.key leaving) on every board of this
            # ladder; on the 即死 board only a readable Teleportation scroll goes first
            # (``scroll_first`` below), so blind or without that scroll the sensed threats count.
            engagement = (threat_tiers.engagement(self, snapshot)
                          if (lethal or summoner_open) and not guardian_reposition else [])
            blind_escape = bool(
                (lethal or summoner_open) and not guardian_reposition
                and player.blind and not player.confused
                and (threat_tiers.blind_teleport_means(self, snapshot) is not None
                     or destruction_use.usable(self, snapshot, leaving=engagement)
                     or ((followers or blinders)
                         and teleport_follower.away_usable(self, snapshot))
                     or pack_teleport or survivable_teleport)
            )
            # Owner 2026-11-13 「成功率が足りれば *破壊* を先」: stunned (not blind), when the
            # stun-adjusted *Destruction* is reliable and would be the escape, it goes before the
            # cure (a cut's); short of the bar the cure keeps its place.  Not on the 即死 board
            # with a readable Teleportation scroll, which is read first (``scroll_first``).
            stunned_destruction = bool(
                player.stunned and not player.blind and not player.confused
                and (lethal or summoner_open) and not guardian_reposition
                and not (instant_death and (
                    readable := self._escape_scroll(snapshot)) is not None
                    and readable.is_teleport_scroll)
                and destruction_use.usable(self, snapshot, leaving=engagement))
            # Supervisor 2026-11-29 (owner 「危険なモンスターを事前に破壊で排除できなかったことに問題が
            # あると思う。」): on the 即死 board a cut alone takes no cure before the escape -- it
            # neither stops a read nor a cast, and the next action's p95 outruns its bleeding.
            # n1-a life-545 (Angband 90F, 2026-11-28 22:51:45): HP 365 after a rocket of 500 from
            # せっかくだから『コンバット越前』 (a deep gash), the 即死 sum 1000; Cure Critical Wounds was
            # drunk, the next rocket killed it with Teleportation scrolls carried.
            # Supervisor 2026-12-08 (n1-e life-004): a stun alone is the same -- it stops neither a
            # read nor a quaff -- so on the 即死 board the escape goes first and the stun's cure
            # (status_cure.stun_cure_due) waits for the board after it.
            cut_alone = bool(instant_death and (player.cut or player.stunned)
                             and not player.blind and not player.confused)
            if (not blind_escape and not stunned_destruction and not cut_alone
                    and status_cure.treats(self, snapshot)):
                # Owner 2026-11-09 D: confused again right after a cure on the 即死 board, the
                # Speed dose first and the HP recovery potion when HP is down (status_cure).
                if (speed := status_cure.speed_first_key(
                        self, snapshot, instant_death=instant_death)) is not None:
                    return speed  # the cure, and the escape it owes, on the next board
                potion = status_cure.low_hp_heal(self, snapshot, hostiles,
                                                 observed_loss=observed_loss)
                # Supervisor 2026-12-07 (n1-d life-003): a cure undone twice by a faster confuser
                # beside the player is not drunk again; that confuser is fought (status_cure).
                if potion is None and (strike := status_cure.confusion_fight_key(
                        self, snapshot, instant_death=instant_death)) is not None:
                    return strike
                # Owner 2026-11-07: the absorbed Cure Light Wounds before the
                # cheap cure potion (status_cure.absorbed_cure_key).
                cast = None if potion is not None else status_cure.absorbed_cure_key(
                    self, snapshot, status_cure.EMERGENCY_ABSORBED_CURE_REASON)
                if potion is None and cast is None:
                    potion = status_cure.cure_potion(self, snapshot, instant_death=instant_death)
                if potion is None and cast is None:
                    # No potion and no absorbed cure: a carried curing mushroom (n1-a life-533)
                    # before the blind strike and the wait below; the next board's escape follows.
                    cast = status_cure.cure_mushroom_key(
                        self, snapshot, status_cure.EMERGENCY_CURE_MUSHROOM_REASON)
                if potion is not None or cast is not None:
                    if potion is not None:
                        self.last_reason = (
                            "emergency:cure-critical"
                            if potion.sval == SV_POTION_CURE_CRITICAL
                            else "emergency:cure-status-healing"
                        )
                    if lethal and (player.blind or player.confused):
                        # The scroll could not be read; the escape is still
                        # owed (death 2026-10-03: the cured board 06036437 at
                        # HP 337 dropped it and meleed 21 visible hostiles).
                        previous = getattr(self, "_blind_cure_escape_carry", None)
                        loss = self._last_damage_amount
                        if previous is not None and previous[0] == snapshot.floor_key:
                            loss = max(loss, previous[1])
                        # The quaff costs one action: the next player board
                        # comes within the action's largest energy need at
                        # this speed (6036428 -> 6036437 took 9 game turns
                        # at speed +0, 10 energy a turn; the bound is 25).
                        deadline = snapshot.turn + ceil(
                            PLAYER_ACTION_ENERGY_MAX / speed_energy(player.speed)
                        )
                        self._blind_cure_escape_carry = (
                            snapshot.floor_key, loss, deadline,
                        )
                    status_cure.note_cure(self, snapshot)
                    return cast or reserved_item_command(self, snapshot, "quaff", potion)

            if lethal or summoner_open:
                # USER DECISION 2026-10-03 06:0x (heal-vs-teleport): below the
                # low-HP threshold the escape waits for a heal unless the next
                # turn's predicted damage exceeds the potion's heal.
                if player.hp < self._low_hp_walk_threshold(player.max_hp):
                    potion = self._low_hp_heal_first_potion(
                        snapshot, hostiles, observed_loss=observed_loss
                    )
                    # Supervisor 2026-12-03 (healing_reserve): without the instant death the
                    # absorbed Healing heals first; a reserve's potion is not drunk, the escape
                    # below answering (the 10-03 rule's other branch).
                    cast, potion = healing_reserve.answer(self, snapshot, potion)
                    if cast is not None:
                        return cast
                    if potion is not None:
                        # Not an escape action: the 09-18 escape-speed rule
                        # (_flee_sustain_key) judges escapes, and none is
                        # taken on this board.
                        self.last_reason = "item:heal"
                        return reserved_item_command(self, snapshot, "quaff", potion)
                # The guardian reposition needs a real teleport: owner
                # 2026-11-02 「そもそもショートテレポートでは十分な距離が
                # 稼げないため代替にならない。」 Without one it falls through
                # to the rungs below unchanged.
                scroll = self._escape_scroll(
                    snapshot, teleport_only=guardian_reposition
                )  # None while blind or confused
                # Owner 2026-11-08 「即死の危険があるときは成功率の高いものを使う
                # べきなので巻物によるテレポートを優先」: on the 即死 board (the
                # next action's p95 reaches the HP, threat tiers 3.1) the
                # Teleportation scroll is read before *Destruction*.
                # *Destruction* is used blind too (owner 2026-11-08 「盲目でも使う」).
                scroll_first = bool(
                    instant_death and scroll is not None and scroll.is_teleport_scroll
                )
                # Owner 2026-11-13 「成功率の高い方を先に」: blind on the 即死 board (no scroll
                # can be read), the absorbed or staff Teleportation goes before *Destruction*
                # when its success is higher; on a tie *Destruction* first.
                blind_teleport_first = False
                if instant_death and player.blind and blind_escape and not followers:
                    teleport_success = threat_tiers.blind_teleport_success(self, snapshot)
                    destruction_success = destruction_use.success(self, snapshot)
                    blind_teleport_first = (teleport_success is not None
                                            and destruction_success is not None
                                            and teleport_success > destruction_success)
                # Owner 2026-11-09 B 「即死はテレポートで逃げる。射線が通っていないなど即死では
                # ない場合は破壊による排除を優先する。」: off the 即死 board the threat need not
                # be awake in view (destruction_use.key leaving: seen or detected, awake or asleep).
                # Owner 2026-11-13: on the 即死 board with no Teleportation scroll to read (none
                # carried, or blind) the same set counts (n1-b life-391: Fafnir and Smaug only
                # sensed at 12 and 15 cells, the absorbed *Destruction* at 87%).
                # Beside a follower (no teleport is an escape, owner 2026-11-09 「*破壊*>テレポート
                # アウェイ>戦闘」) a failed cast is asked again here (destruction_use ``retry_key``,
                # n1-e life-002); else its fallback is the teleport below as before (11-04).
                if not guardian_reposition and not scroll_first and not blind_teleport_first and (
                        used := destruction_use.key(self, snapshot, leaving=engagement)
                        or (destruction_use.retry_key(self, snapshot, leaving=engagement)
                            if followers else None)
                ) is not None:
                    return used
                if (pack_teleport or survivable_teleport) and (
                        teleported := teleport_follower.pack_teleport_key(
                            self, snapshot,
                            teleport_follower.PACK_REASON if pack_teleport
                            else teleport_follower.SURVIVABLE_REASON)) is not None:
                    if self._fundraising_mode in {"mine", "scavenge"}:
                        return_start.relatch(self)
                    return teleported
                if followers and (
                        away := teleport_follower.away_key(self, snapshot, followers)) is not None:
                    return away
                if blind_escape and (
                        blind := self._blind_teleport_escape(snapshot)) is not None:
                    if self._fundraising_mode in {"mine", "scavenge"}:
                        return_start.relatch(self)
                    return blind
                if blind_escape and blinders and (away := teleport_follower.away_key(
                        self, snapshot, blinders, teleport_follower.BLINDER_REASON)) is not None:
                    return away
                if not player.blind and not player.confused:
                    if scroll is not None:
                        if guardian_reposition:
                            self.last_reason = "guardian:teleport-to-cover"
                        else:
                            if self._fundraising_mode in {"mine", "scavenge"}:
                                return_start.relatch(self)
                            self.last_reason = (
                                "emergency:teleport"
                                if scroll.is_teleport_scroll
                                else "emergency:phase"
                            )
                        return self._issue_emergency_consumable(
                            snapshot, scroll, self.last_reason
                        )
                    # Teleport/phase scrolls exhausted: escape the FLOOR by
                    # Word of Recall rather than be trapped. A dl11 swarm
                    # drained the teleports, after which seek-upstairs/wait had
                    # no exit and the bot waited and died. Reading recall now
                    # starts the countdown home; subsequent turns flee to
                    # survive it. (Teleport relocates on-floor; recall leaves
                    # the floor entirely, so it is the escape of last resort.)
                    # Beside a follower the answer left is the fight (owner 2026-11-09).
                    # A room sweep's floor with its Healing and teleports spent is given up by its
                    # own leave (quest_supply_leave), which the ONCE floor's hold does not keep back
                    # (n1-c life-241, Q33 2026-12-17: one Recall carried, 30 boards of this rung).
                    from hengbot import quest_supply_leave  # import cycle
                    recall_read = None if followers else (
                        quest_supply_leave.leave_key(self, snapshot)
                        or once_quest_recall.read_key(
                            self, snapshot,
                            "emergency:recall-quest-fail"
                            if self._quest_exit_would_fail(snapshot)
                            else "emergency:recall",
                        ))
                    if recall_read is not None:
                        return recall_read
                    # No self-teleport offered (none carried, or held back: recall_wait_teleport,
                    # deep_teleport ``no_means``) and no Recall left to read: Teleport Other at what
                    # cannot be beaten in view (me_powers ``threat_key``, the THREAT occasion's one
                    # answer: owner 2026-11-01 「勝てない敵が射程内にいればいつでも使って良い」, its
                    # *Destruction* first, 11-16/11-17) goes before the walk to the up stair and the
                    # wait, which leave the player in its fire.  Not on the guardian reposition (a
                    # move, not an escape), nor beside a follower (its own Teleport Other above).
                    # n1-b life-454 (Mountain 30F, 2026-12-13 13:10): Recall counting down and 3
                    # Teleportation scrolls (recall_wait_teleport ``FEW_SCROLLS``: only on 即死),
                    # 腐敗ビホルダー (T1, 2700 HP, BO_MANA) 3-5 cells off; the ladder walked toward
                    # the up stair (emergency:seek-upstairs) at HP 314 and 301 and died.
                    from hengbot import me_powers  # import cycle
                    if (not guardian_reposition and not followers
                            and (away := me_powers.threat_key(self, snapshot)) is not None):
                        return away
                if player.hp_ratio < heal_ratio:
                    expected = self._predicted_damage(
                        snapshot, hostiles, turns=1, expected=True
                    )
                    potion = self._find_heal_potion(
                        snapshot, expected_damage=expected
                    )
                    if potion is not None:
                        self.last_reason = "emergency:heal"
                        return reserved_item_command(self, snapshot, "quaff", potion)
                if followers and (answer := combat_answer.adjacent_attack(
                        self, snapshot, followers, "emergency:cornered-attack")) is not None:
                    return answer.key
                # Owner 2026-11-03 「階段が隣などとても近くにある場合を除き徒歩での逃走は
                # 絶対に間に合わない。」: blind and hit in melee by an unseen attacker on this
                # board, the walks below (to an up-stair, the flee step) are taken only onto
                # the up-stair itself; else the strikes below answer it.  The low-HP walk
                # gate held this only below its line; n1-a life-504 (2026-11-10, 鉄獄24階)
                # walked toward an up-stair 11 cells away at HP 488-429, bitten blind.
                blind_biter = player.blind and unseen_strike.hit_in_melee(self, snapshot)
                # Owner 2026-11-19 「階段へ逃げず戦い続ける」: on Quest 33 no walk to the up stair nor
                # away from the fight (quest_summon_answer.fights_on); the strikes below answer.
                fight_on = quest_summon_answer.fights_on(self, snapshot)
                self._claim_target_capture = []
                try:
                    route_step = None if fight_on else self._nearest_goal_step(
                        snapshot, self._upstairs_goal(snapshot)
                    )
                finally:
                    route_step_target = self._take_claim_target()
                if route_step is None and not fight_on:
                    blocker = self._blocking_escape_melee_key(
                        snapshot, hostiles, self._upstairs_goal(snapshot),
                        "emergency:clear-escape-path",
                    )
                    if blocker is not None:
                        return blocker
                if route_step is not None and blind_biter and not self._blind_biter_stair_step(
                        snapshot, route_step):
                    route_step = None
                if route_step is not None:
                    self.last_reason = "emergency:seek-upstairs"
                    self._declare_reach(route_step_target)
                    return self._step_toward(snapshot, route_step)
                if (stand := town_last_stand.key(self, snapshot, hostiles, "emergency:cornered-attack")) is not None:
                    return stand
                flee_step = None if fight_on else self._flee_step(snapshot, hostiles)
                if flee_step is not None and blind_biter and not self._blind_biter_stair_step(
                        snapshot, flee_step):
                    flee_step = None
                if flee_step is not None and not (
                    self._is_oscillating() and flee_step in set(self._recent)
                ):
                    self.last_reason = "emergency:seek-upstairs"
                    self._declare_reach(flee_step)
                    return self._step_toward(snapshot, flee_step)
                adjacent = [
                    monster for monster in hostiles if monster.distance <= 1
                ]
                # No stair, relocation, recall, or open retreat cell remains.
                # Waiting donates every turn to the surrounding monsters;
                # attack the weakest adjacent blocker to create an exit.
                answer = combat_answer.adjacent_attack(self, snapshot, adjacent, "emergency:cornered-attack")
                if answer is not None:
                    return answer.key
                # Owner 2026-11-03: Speed before the strike; the rung's last
                # answer is the strike at an unseen attacker that hit in melee.
                strike = combat_answer.unseen_attacker_key(
                    self, snapshot, unseen_strike.low_hp_speed_key,
                    lambda: unseen_strike.key(self, snapshot, hostiles, unseen_strike.EMERGENCY_REASON))
                if strike is not None:
                    return strike
                if (down := self._down_stairs_underfoot_key(
                        snapshot, DOWN_STAIRS_LAST_RESORT_REASON)) is not None:
                    return down
                if fight_on:
                    # Nothing beside him: the plan's fight (its shot, summoners first) in the wait's place.
                    return None
                # A loss that goes on and would kill: the heal before the idle turn (ongoing_damage).
                if (heal := ongoing_damage.heal_key(self, snapshot)) is not None:
                    return heal
                # Every rung above refuses the up stair back to a floor an escape left
                # (``_is_upstairs_target``, fled_floor_stairs): the pack it fled is there.  With
                # the teleport, Recall, Teleport Other, the heal, the walks, the strikes and the
                # down stair all spent, it is still better than the idle turn in this fight
                # (named permission ``back_to_fled_floor``, upstairs-one-answer-1218).
                here = snapshot.grid_at(player.position)
                if (here is not None and not self._quest_floor_exit_locked(snapshot)
                        and self._is_upstairs_target(snapshot, here, back_to_fled_floor=True)):
                    self._defer_descent(snapshot)
                    self.last_reason = UP_STAIRS_BACK_LAST_RESORT_REASON
                    return UP_STAIRS_KEY
                self.last_reason = "emergency:wait"
                return WAIT_KEY

            # A teleport landed safely. One relocation is not enough reason to
            # abandon an otherwise healthy dive; reassess the landing and only
            # keep returning when recovery is unsafe or escapes are repeating.
            self._emergency_escape_pending = False
            return_trigger = self._post_emergency_return_trigger(snapshot, hostiles)
            if return_trigger is not None:
                return_start.start(self, return_trigger)
            elif not guardian_reposition:
                self._returning_to_town = False
                self._note_return_end()
                self._last_return_trigger = None

        if (cure := status_cure.status_cure_key(self, snapshot)) is not None:
            return cure
        if (strike := status_cure.fight_through_key(self, snapshot)) is not None:
            return strike  # blinded again right after a cure (owner 2026-11-01)
        # Owner 2026-11-10 (G1): a light/darkness blindness at high HP is not cured;
        # the adjacent hostile is struck, else the player waits for sight.
        if (short := status_cure.short_blind_key(self, snapshot, hostiles)) is not None:
            return short
        # Quaff a healing potion when badly hurt IN A FIGHT. When no enemy is
        # around, resting heals for free, so we don't waste a limited potion.
        if (
            hostiles
            and not q22_reposition_active
            and player.hp_ratio < heal_ratio
        ):
            # USER DECISION 2026-10-03 06:0x (heal-vs-teleport): below the
            # low-HP threshold heal first unless the next turn's predicted
            # damage exceeds the potion's heal; then teleport/recall first.
            # (Death 2026-10-03, 06036472: HP 182, 29 hostiles, a heal drunk
            # with a teleport carried.)
            # Supervisor 2026-12-03 (healing_reserve): the absorbed Healing heals before a Healing
            # potion, and a potion a gate ahead counts is not drunk in an ordinary fight (the
            # fight goes on as without a potion; the emergency ladder above drinks it on the
            # instant death).
            reserve_held = False
            if player.hp < self._low_hp_walk_threshold(player.max_hp):
                chosen = self._low_hp_heal_first_potion(
                    snapshot, hostiles, observed_loss=observed_loss
                )
                cast, potion = healing_reserve.answer(self, snapshot, chosen)
                if cast is not None:
                    return cast
                if chosen is not None and potion is None:
                    reserve_held = True
                elif potion is not None:
                    self.last_reason = "item:heal"
                    return reserved_item_command(self, snapshot, "quaff", potion)
                # Carried potions all heal less than the next turn takes
                # (with none carried the decision does not arise).
                elif self._find_heal_potion(snapshot, expected_damage=1) is not None:
                    escape = self._low_hp_escape_read(snapshot)
                    if escape is not None:
                        return escape
            expected_damage = self._predicted_damage(
                snapshot, hostiles, turns=1, expected=True
            )
            potion = None if reserve_held else self._find_heal_potion(
                snapshot, expected_damage=expected_damage
            )
            cast, potion = healing_reserve.answer(self, snapshot, potion)
            if cast is not None:
                return cast
            if potion is not None:
                self.last_reason = "item:heal"
                return reserved_item_command(self, snapshot, "quaff", potion)
        # Eat before we faint from hunger.
        if player.fainting:
            food = self._find_edible(snapshot)
            if food is not None:
                self.last_reason = "item:eat"
                return reserved_item_command(self, snapshot, "eat", food)
        return None
    def _blind_biter_stair_step(self, snapshot: Snapshot, step: Position) -> bool:
        """The step lands on an up-stair the board shows or the player remembers: the
        only walk a blind player bitten by an unseen attacker takes (owner 2026-11-03)."""
        return (unseen_strike.up_stair_step(self, snapshot, step)
                or step in self._remembered_upstairs)

    def _has_state_based_free_action(self, snapshot: Snapshot) -> bool:
        """Trust only an explicitly active per-source free-action grant."""
        return bool(ability_sources.ability_source_map(snapshot.player).get("free_action", ()))
    def _paralyzing_monsters(
        self, snapshot: Snapshot, hostiles: list[MonsterState]
    ) -> list[MonsterState]:
        if self._has_state_based_free_action(snapshot):
            return []
        # Owner 2026-11-09 E: a HOLD / BRAIN_SMASH caster is a paralyser too
        # (paralyzer_contact.paralyses_by_spell).
        return [
            monster
            for monster in hostiles
            if (
                (knowledge := self._monrace_knowledge.get(monster.race_id))
                is not None
                and (any(blow.effect == "PARALYZE" for blow in knowledge.blows)
                     or paralyzer_contact.paralyses_by_spell(knowledge))
            )
        ]
    def _refresh_paralyzer_avoidance(
        self, snapshot: Snapshot, hostiles: list[MonsterState]
    ) -> list[MonsterState]:
        """Put remembered paralyzer melee rings in the shared route veto."""
        previous_cells = getattr(self, "_paralyzer_avoid_cells", set())
        self._engagement_avoid_cells -= (
            previous_cells
            - self._engagement_owned_avoid_cells
            - self._warning_refused_cells
        )
        # Sleeping paralyzers do not actively trigger prevention, but their
        # adjacency ring still has to veto a hunt step that would wake them in
        # melee range.  The active list below deliberately excludes sleepers.
        ring_threats = (
            []
            if self._has_state_based_free_action(snapshot)
            else [
                monster
                for monster in hostiles
                if (
                    (knowledge := self._monrace_knowledge.get(monster.race_id))
                    is not None
                    and any(
                        blow.effect == "PARALYZE" for blow in knowledge.blows
                    )
                )
            ]
        )
        threats = self._paralyzing_monsters(snapshot, hostiles)
        if not hasattr(self, "_remembered_paralyzers"):
            self._remembered_paralyzers = {}
        visible_positions = {monster.position for monster in hostiles}
        for monster in ring_threats:
            knowledge = self._monrace_knowledge.get(monster.race_id)
            self._remembered_paralyzers[monster.position] = (
                bool(knowledge is not None and "NEVER_MOVE" in knowledge.flags),
                monster.race_id,
            )
        for position in list(self._remembered_paralyzers):
            observed = snapshot.grids.get(position)
            remembered = self._remembered_paralyzers[position]
            race_id = remembered[1] if isinstance(remembered, tuple) else None
            remembered_race = (
                self._monrace_knowledge.get(race_id)
                if race_id is not None
                else None
            )
            if (
                position not in visible_positions
                and observed is not None
                and observed.currently_observed
                and not (
                    remembered_race is not None
                    and "INVISIBLE" in remembered_race.flags
                )
                and (
                    (
                        observed.in_view
                        and (
                            observed.lit
                            or snapshot.player.position.distance_to(position) <= 1
                        )
                    )
                    or (
                        isinstance(remembered, tuple)
                        and self._player_can_see_empty_cell(
                            snapshot, position, race_id=race_id
                        )
                    )
                )
                and not observed.has_monster
            ):
                self._remembered_paralyzers.pop(position, None)
                cleared = {
                    Position(position.y + dy, position.x + dx)
                    for dy, dx in NEIGHBOR_OFFSETS + ((0, 0),)
                }
                released = self._deferred_loot & cleared
                self._deferred_loot -= released
                if released and self._loot_defer_blocker == "paralyzer-ring":
                    self._loot_defer_blocker = None
        cells = {
            position
            for threat_position in self._remembered_paralyzers
            for dy, dx in NEIGHBOR_OFFSETS + ((0, 0),)
            if (position := Position(threat_position.y + dy, threat_position.x + dx))
            in snapshot.grids
        }
        self._paralyzer_avoid_cells = cells
        self._engagement_avoid_cells |= cells
        if any(step in cells for step in self._explore_path):
            self._clear_explore_path(ExplorationPathOutcome.INVALIDATE)
        return threats
    def _paralyzer_prevention_key(
        self,
        snapshot: Snapshot,
        threats: list[MonsterState],
        physical_adjacent: list[MonsterState],
    ) -> str | None:
        """Refuse melee and walk away whenever a paralyzer is in contact (D55).
        A spell paralyser is in contact once it has the player in sight (owner
        2026-11-09 E 「視線が通れば 09-18 の決まりで離れる」, paralyzer_contact.spell_contact).
        Above the Free Action depth requirement, outside quests, any paralyser in view is left
        by the up stairs underfoot or a Teleportation scroll (owner 2026-11-09 「浅い階層で
        見かけたら逃げる」, paralyzer_contact.shallow_sighted); with neither, the contact rule
        stands."""
        adjacent = [
            monster
            for monster in threats
            if (
                paralyzer_contact.in_contact(self, snapshot, monster)
                and (
                    monster.asleep
                    or "NEVER_MOVE"
                    not in self._monrace_knowledge[monster.race_id].flags
                )
            )
            or paralyzer_contact.spell_contact(self, snapshot, monster)
        ]
        # Owner 2026-11-09 (n1-a life-501) 「浅い階層で見かけたら逃げる」: above the Free Action
        # depth requirement a paralyser in view is left at sight, by the up stairs underfoot or
        # a Teleportation scroll (paralyzer_contact.shallow_sighted).  A paralyser already in
        # contact keeps the 09-18 answer below unchanged.
        sighted = (
            [] if adjacent else paralyzer_contact.shallow_sighted(self, snapshot, threats)
        )
        if sighted:
            stairs = self._escape_by_stairs(snapshot)
            if stairs is not None:
                self.last_reason = paralyzer_contact.SHALLOW_SIGHT_REASON_PREFIX + "stairs"
                self._declare_triggers(sighted)
                return stairs
        if paralyzer_contact.sensed_only(snapshot, sighted):
            # Owner 2026-11-16 「見かけたと同じに扱い階を離れる」: only sensed, the floor is left by
            # Word of Recall; a Teleportation stays on its floor (n1-c life-215 landed beside it).
            read = once_quest_recall.read_key(
                self, snapshot, paralyzer_contact.SHALLOW_SENSED_RECALL_REASON)
            if read is not None:
                return_start.start(self, paralyzer_contact.SHALLOW_SENSED_RETURN_TRIGGER)
                self._declare_triggers(sighted)
            return read
        if not adjacent and not sighted:
            return None
        if (
            any(not monster.asleep for monster in adjacent)
            and not snapshot.player.confused
        ):
            # *Destruction* is used blind too (owner 2026-11-08 「盲目でも使う」); the scroll needs sight.
            if (used := destruction_use.key(self, snapshot)) is not None:
                sleeper_reach_memory.note_paralyser_left(self, snapshot, adjacent)
                return used
            scroll = None if snapshot.player.blind else self._escape_scroll(snapshot)
            if scroll is not None:
                sleeper_reach_memory.note_paralyser_left(self, snapshot, adjacent)
                self.last_reason = "status-threat:scroll"
                return self._read_key(snapshot, scroll)
        if sighted:
            # A Phase Door is no substitute for a teleport (owner 2026-11-02).
            scroll = self._escape_scroll(snapshot, teleport_only=True)
            if scroll is not None:
                self.last_reason = paralyzer_contact.SHALLOW_SIGHT_REASON_PREFIX + "scroll"
                self._declare_triggers(sighted)
                return self._read_key(snapshot, scroll)
        if not adjacent:
            # No way off the floor: the contact rule above and the rungs below answer.
            return None
        shared_avoid = self._engagement_avoid_cells
        self._engagement_avoid_cells = shared_avoid - self._paralyzer_avoid_cells
        try:
            step = self._flee_step(snapshot, physical_adjacent)
        finally:
            self._engagement_avoid_cells = shared_avoid
        if step is None:
            return None
        # Owner 2026-11-09 「最後の位置の周りを避ける」: once left, its last cell stays
        # avoided by the walks out of sight (sleeper_reach_memory.avoided_out_of_sight).
        sleeper_reach_memory.note_paralyser_left(self, snapshot, adjacent)
        self._clear_explore_path(ExplorationPathOutcome.INVALIDATE)
        self.last_reason = "threat:paralyzer-avoid"
        self._declare_reach(step)
        self._declare_triggers(adjacent)
        return self._step_toward(
            snapshot, step, allow_paralyzer_ring_escape=True
        )
    def _ranged_scroll_lock_threats(
        self,
        snapshot: Snapshot,
        hostiles: list[MonsterState],
    ) -> list[tuple[MonsterState, float]]:
        """Visible monsters that can disable escape-scroll reading, each with
        the probability that it blinds or confuses the player before the
        player's next turn -- by a spell over a line of fire, or, adjacent,
        by a blow (owner 2026-11-10: the probability of being blinded or
        confused before the next turn, blows included).

        Blindness and confusion are qualitatively different from ordinary HP
        damage: after either lands, a warrior carrying scrolls must first spend
        a turn curing the status.  Use the shared ranged-effect evaluator so
        direct status spells and elemental side effects (notably BA_LITE) obey
        the same resistance and saving-throw model as equipment evaluation.

        Per monster move (monster-processor.cpp:224-225 -> cast_spell 549-575):
        it tries a spell on randint1(100) <= freq_spell (:553); the ability is
        chosen as source_selection_probabilities models it: no_inate =
        !evaluate_percent(freq_spell * 2) (mspell-attack-util.cpp:16) removes
        only the innate abilities (mspell-attack.cpp:45-52,
        race-ability-mask.cpp:108-111), then the selector picks one, so a
        spell-only caster casts on every attempt (the older
        ability_selection_probabilities, which the damage readings were
        tuned on, drops that branch and halves such a caster); a non-innate spell then
        fails on 25 - (rlev + 3) / 4 percent, or one_in_(2) while stunned
        (mspell-attack.cpp:187-192, ability_cast_success); and the landing
        probability of blind/confused is status_landing_probabilities:
          BLIND / CONF: resist_blind / resist_conf, else saved on
            randint0(100 + rlev / 2) < skill_sav (mspell-status.cpp:316-326,
            and the same lines of spell_RF5_CONF below it);
          MIND_BLAST / BRAIN_SMASH: saved on randint0(100 + rlev / 2) <
            max(5, skill_sav), then resist_conf / resist_blind
            (effect-player-spirit.cpp:71-133);
          LITE: resist_lite or resist_blind (effect-player-resist-hurt.cpp:411);
          DARK: resist_blind, resist_dark or immune_dark (:447-453);
          WATER: resist_conf or resist_water (:224-226);
          CHAOS: resist_conf or resist_chaos (:249-251);
          CONFUSION: resist_conf (:319-321);
          ABYSS: not already blind, resist_conf (:672-683).
        spell = freq_spell/100 * sum(selection * cast success * landing).
        A move spent on a spell attempt (cast, fumbled or not) is not a melee
        move (monster-processor.cpp:224-226 returns before moving); the
        attempt share is freq_spell/100 * sum(selection).  An awake adjacent
        monster without NEVER_BLOW (monster-attack-player.cpp:125) otherwise
        swings every blow (process_monster_blows, :140-170):
        melee = 1 - prod(1 - blow_scroll_lock_probability) over its blows.
        p_move = spell + (1 - attempt) * melee; the monster gets
        _monster_actions(speed, player speed, 1) moves before the player's
        next turn, so p = 1 - (1 - p_move) ** moves.  Fear and confusion of
        the monster (which can keep it from swinging) are not modelled."""
        if snapshot.player.blind or snapshot.player.confused:
            return []

        flags = ability_sources.held_ability_flags(snapshot.player)
        threats: list[tuple[MonsterState, float]] = []
        for monster in hostiles:
            if monster.asleep:
                continue
            knowledge = self._monrace_knowledge.get(monster.race_id)
            if knowledge is None:
                continue
            spell_lock = 0.0
            spell_attempt = 0.0
            if (
                knowledge.spell_frequency > 0
                and knowledge.abilities
                # The caster's line of fire, the unknown grids open (``danger``, owner
                # 2026-11-08 「未知のマスを壁と見ない」; los-readers-1215).
                and line_of_fire.danger(self, snapshot, monster)
            ):
                selection = source_selection_probabilities(
                    knowledge,
                    SpellSelectionContext(distance=max(1, monster.distance)),
                )
                attempt = knowledge.spell_frequency / 100.0
                spell_attempt = min(1.0, attempt * sum(selection.values()))
                per_cast = 0.0
                for ability, probability in selection.items():
                    if probability <= 0:
                        continue
                    landing = status_landing_probabilities(
                        ability,
                        knowledge,
                        flags=flags,
                        saving_skill=snapshot.player.saving_skill,
                    )
                    lock = max(
                        landing.get("blind", 0.0), landing.get("confused", 0.0)
                    )
                    if lock <= 0:
                        continue
                    per_cast += (
                        probability
                        * ability_cast_success(
                            ability, knowledge, stunned=monster.stunned
                        )
                        * lock
                    )
                spell_lock = attempt * per_cast
            melee_lock = 0.0
            if (
                monster.distance <= 1
                and knowledge.blows
                and "NEVER_BLOW" not in knowledge.flags
            ):
                untouched = 1.0
                for blow in knowledge.blows:
                    untouched *= 1.0 - blow_scroll_lock_probability(
                        blow,
                        monster_level=knowledge.level,
                        armor_class=snapshot.player.ac,
                        flags=flags,
                        stunned=monster.stunned,
                    )
                melee_lock = 1.0 - untouched
            per_move = min(
                1.0, spell_lock + (1.0 - spell_attempt) * melee_lock
            )
            if per_move <= 0:
                continue
            moves = self._monster_actions(
                monster.speed, snapshot.player.speed, 1
            )
            threats.append((monster, 1.0 - (1.0 - per_move) ** moves))
        return threats

    def _ranged_scroll_lock_probability(
        self,
        snapshot: Snapshot,
        hostiles: list[MonsterState],
    ) -> float:
        """Chance that some caster blinds or confuses the player before the
        player's next turn: 1 - prod(1 - p_i) over _ranged_scroll_lock_threats."""
        survive = 1.0
        for _monster, probability in self._ranged_scroll_lock_threats(
            snapshot, hostiles
        ):
            survive *= 1.0 - probability
        return 1.0 - survive

    def _ranged_scroll_lock_escape_needed(
        self,
        snapshot: Snapshot,
        hostiles: list[MonsterState],
        *,
        predicted: int,
    ) -> bool:
        """Escape before a ranged status forces a lethal cure turn.

        The ordinary predictor budgets three monster turns against actions the
        player can choose.  A scroll-locking hit instead forces the next action
        to be a status cure.  Charge one additional operational turn for that
        lost action, but only while a readable escape scroll exists now.

        USER DECISION 2026-11-10 (n1-a life-506, 「確率が一定以上の時だけ」):
        「次の手番までに盲目・混乱を受ける確率（魔法防御・耐性を入れて計算）が
        10%以上の時だけ、1ターン失う分を被害に足して逃げを考える。今回なら
        戦い続ける。」 The lost turn is charged only while
        _ranged_scroll_lock_probability >= SCROLL_LOCK_ESCAPE_PROBABILITY."""
        if self._escape_scroll(snapshot) is None:
            return False
        if (
            self._ranged_scroll_lock_probability(snapshot, hostiles)
            < SCROLL_LOCK_ESCAPE_PROBABILITY
        ):
            return False
        forced_cure_turn = self._predicted_damage(snapshot, hostiles, turns=1)
        return predicted + forced_cure_turn >= snapshot.player.hp
    def _predicted_damage(
        self,
        snapshot: Snapshot,
        hostiles: list[MonsterState],
        turns: int,
        *,
        expected: bool = False,
    ) -> int:
        prediction = self.threat_prediction(snapshot, hostiles, turns)
        return prediction["expected_total" if expected else "operational_total"]

    def _is_material_threat(
        self, snapshot: Snapshot, hostiles: list[MonsterState]
    ) -> bool:
        """Hostiles worth half the current HP over three turns: the ladder's
        material-threat gate (threat:reposition) and the flee rung's avoided cell."""
        return self._predicted_damage(
            snapshot, hostiles, turns=3
        ) >= snapshot.player.hp * ENGAGEMENT_AVOID_DAMAGE_RATIO

    def _player_hasted(self, snapshot: Snapshot) -> bool:
        """The haste is on (haste_read)."""
        return haste_read.hasted(self, snapshot)

    @claims(ClaimOwner.SURVIVAL)
    def _strong_fight_speed_filter(self, snapshot: Snapshot, key):
        """USER DECISION 2026-10-03 06:2x, applied to the decided action.

        Speed is quaffed only in place of a fighting action (melee, ranged
        fire, the summoner ranged kill, a hunt): every escape, relocation,
        heal, cure or other producer that took the board keeps it, whichever
        rung of the ladder it sits on (paralyzer prevention, status-threat
        scroll/retreat, summoner retreat, threat reposition, the emergency
        ladder) -- 「逃走時の判定はそのまま」.  The run is still tracked on
        every dungeon board, so a board that is not strong ends it."""
        if (
            key is None
            or not hasattr(snapshot, "visible_monsters")
            or snapshot.in_town
            or snapshot.store is not None
        ):
            return key
        reason = self.last_reason or ""
        fighting = (
            reason == "melee"
            or reason.startswith(("melee:", "ranged:", "hunt"))
            or reason == "summoner:ranged-kill"
        )
        speed = self._strong_fight_speed_key(
            snapshot,
            self._strategic_hostiles(snapshot),
            self._attributable_observed_loss(snapshot),
            fighting=fighting,
        )
        return key if speed is None else speed

    @claims(ClaimOwner.SURVIVAL)
    def _strong_fight_speed_key(
        self,
        snapshot: Snapshot,
        hostiles: list[MonsterState],
        observed_loss: int,
        *,
        fighting: bool = True,
    ) -> str | None:
        """USER DECISION 2026-10-03 06:2x: 「強敵との戦闘開始時に飲む」 --
        「予測被害が HP の一定割合を超える戦闘に入った時点で飲む。消費は増えるが
        被害は減る。」 with the ratio 「HP の5割 (Recommended)」.

        A fight (a hostile in view, or a hit from a monster out of sight) is
        strong while its 3-turn predicted damage -- the operational
        projection, at least three repeats of the observed one-move loss --
        is at least half the current HP.  While poisoned or cut the loss
        counts only with an unseen attacker's message (the lethal ladder's
        observed-loss test): a poison or bleeding tick is no fight.  Entering
        a strong fight is the first board of a run of strong boards on one
        floor that the bot does not flee (on a fleeing board the 09-18 escape
        rule alone judges Speed, 「逃走時の判定はそのまま」): then, unless the
        speed field already shows haste, quaff a Speed potion once.  The run
        ends on the first board that is not strong."""
        player = snapshot.player
        fight_loss = (
            observed_loss
            if (
                self._unseen_attack_evidence is not None
                # A poisoned player's loss beyond the ticks too (2026-11-26).
                or status_cure.loss_is_an_attack(self, snapshot)
            )
            else 0
        )
        strong = (
            not snapshot.in_town
            and (bool(hostiles) or fight_loss > 0)
            and self._corrected_predicted_damage(
                snapshot, hostiles, 3, observed_loss=fight_loss
            )
            >= player.hp * STRONG_FIGHT_SPEED_HP_RATIO
        )
        if not strong:
            self._strong_fight_speed_floor = None
            return None
        if getattr(self, "_strong_fight_speed_floor", None) == snapshot.floor_key:
            return None
        # The fight starts on the first strong board the bot fights.
        if not fighting:
            return None
        # 「逃走時の判定はそのまま」: on a board the bot flees, the 09-18
        # escape rule (_flee_sustain_key: only when nothing else breaks
        # contact) alone judges Speed; the fight starts when it fights.
        if self._should_flee(
            snapshot, hostiles, [m for m in hostiles if m.distance <= 1]
        ):
            return None
        # Threat tiers plan step 8 (owner OQ-5, C-5): no Potion of Speed in a fight the free
        # attacks win (T3); the Magic-Eater's absorbed haste of 11-04 (me_powers FIGHT) is
        # its own rung and still fires there.
        if threat_tiers.tier_of(self, snapshot, hostiles) == threat_tiers.T3:
            return None
        self._strong_fight_speed_floor = snapshot.floor_key
        if self._player_hasted(snapshot):
            return None
        return speed_dose.key(self, snapshot, "item:strong-fight-speed",
                              rearm=("_strong_fight_speed_floor", None))

    def _unseen_loss_is_material(self, player, loss: int) -> bool:
        """USER DECISIONS 2026-10-03 (an unseen hit with nothing in view, and
        two in a row): read only when the loss -- one move's, or the
        streak's total -- is at least a tenth of max HP, or HP is below the
        low-HP threshold max(max HP x 0.5, max HP - 300)."""
        return (
            loss >= player.max_hp * 0.10
            or player.hp < self._low_hp_walk_threshold(player.max_hp)
        )

    def _attributable_observed_loss(self, snapshot: Snapshot) -> int:
        """HP one move just cost when a monster plausibly caused it.

        The projection weighs visible/detected hostiles only; the observed
        loss is the fair-play correction for what it cannot weigh, such as
        an unseen caster (death fix 2026-10-03).  A lethal escape the
        blindness/confusion cure pre-empted on this floor carries its loss
        until the cure's deadline turn."""
        loss = (
            self._last_damage_amount
            if (
                self._took_damage
                and not self._took_curse_damage
                and not self._took_trap_or_terrain_damage
                and not snapshot.in_town
            )
            else 0
        )
        carried = getattr(self, "_blind_cure_escape_carry", None)
        if (
            carried is not None
            and carried[0] == snapshot.floor_key
            and snapshot.turn <= carried[2]
        ):
            loss = max(loss, carried[1])
        return loss

    def _corrected_predicted_damage(
        self,
        snapshot: Snapshot,
        hostiles: list[MonsterState],
        turns: int,
        *,
        observed_loss: int | None = None,
    ) -> int:
        """The ``turns``-turn operational (p95) projection, at least
        ``turns`` repeats of the observed one-move loss."""
        if observed_loss is None:
            observed_loss = self._attributable_observed_loss(snapshot)
        return max(
            self._predicted_damage(snapshot, hostiles, turns=turns),
            turns * observed_loss,
        )

    def _low_hp_heal_first_potion(
        self,
        snapshot: Snapshot,
        hostiles: list[MonsterState],
        *,
        observed_loss: int | None = None,
    ) -> InventoryItem | None:
        """The potion to quaff BEFORE any teleport/recall below the low-HP
        threshold, or None when teleport goes first.

        USER DECISION 2026-10-03 06:0x (verbatim): 「次に受けるダメージ予測で
        判断する。基本的には回復を優先するが、回復量を上回るならテレポートを
        優先する。回復しても状況が悪化するだけだからである。」
        Clarified 2026-10-03 08:5x, 「1ターン分の95%値 (Recommended)」: 「見える
        敵の1ターン分の運用値（95%）と、直近1手の実被害の大きい方を使う。」

        The next turn is the operational (p95) projection with a one-turn
        horizon -- threat_prediction(turns=1)["operational_total"], the value
        _ranged_scroll_lock_escape_needed charges for its forced cure turn.
        It is not the 3-turn value divided by three: the predictor takes the
        95th percentile of the damage summed over the monster actions that
        fit the horizon (_monster_actions(speed, player speed, turns);
        melee_damage_percentile over that many attacks, the aggregate ranged
        percentile over that many actions), so one turn is its own p95.  The
        monsters are the hostiles in view plus the detected ones on the map
        (ESP/detection, shown on screen; the two lists are disjoint,
        bot-json-output.cpp:480 and 509-511).  At least the observed one-move
        loss counts (a blindness-cure carry included).  The heal amount is
        the potion's expected heal capped by the missing HP
        (_healing_potion_effective_hp: Healing 300,
        *Healing* 1200, Life to full -- quaff-effects.cpp:124-133).  Heal
        first with the smallest potion whose heal is at least that damage;
        none -> teleport first."""
        if self._find_heal_potion(snapshot, expected_damage=1) is None:
            return None
        if self._teleport_before_heal(snapshot, hostiles):
            return None
        next_turn = self._low_hp_next_turn_damage(
            snapshot, hostiles, observed_loss=observed_loss
        )
        return self._find_heal_potion(snapshot, expected_damage=next_turn)

    def _teleport_before_heal(
        self, snapshot: Snapshot, hostiles: list[MonsterState]
    ) -> bool:
        """USER DECISION 2026-10-03 (verbatim): 「耐性のない麻痺攻撃の敵が隣に
        いる時と、巻物を読めなくする攻撃（盲目・混乱）を避けるための緊急脱出の
        時は、回復量に関係なくテレポートを先に読む。それ以外は決定1どおり被害の
        量で決める。」

        True while a teleport/phase scroll can be read now and either an
        awake adjacent monster has an unresisted paralysing or confusing blow
        (_unresisted_melee_status_threats: no Free Action / no resist_conf,
        the same blows the status-threat rung reads the scroll for), or the
        ranged blind/confuse escape holds (_ranged_scroll_lock_escape_needed,
        the lethal ladder's scroll-lock trigger).

        Blind already, the same rule's escape is the teleport that works blind
        (threat_tiers.blind_teleport_means: the absorbed Teleportation, the
        ``m`` command refusing only confusion, cmd-magiceat.cpp:463; a carried
        Staff of Teleportation) when an unseen attacker's hit landed on this
        board: the heal (a Healing potion also cures the blindness) leaves the
        player where the attacker that blinds it keeps hitting.  n1-b life-421
        (Angband 49F, 2026-11-28 23:26:06): blind at HP 181 after two unseen
        darkness storms of 132 (『影のジャック』, speed +40, 1_IN_3: 3.2 actions
        a player turn at +3, speed-table.cpp), the observed loss 264 under the
        Healing's 300 drank the potion; the next two storms killed it."""
        player = snapshot.player
        if (
            player.blind
            and not player.confused
            and self._took_damage
            and self._unseen_attack_evidence is not None
            and threat_tiers.blind_teleport_means(self, snapshot) is not None
        ):
            return True
        if (
            player.blind
            or player.confused
            or self._escape_scroll(snapshot) is None
        ):
            return False
        if any(
            monster.distance <= 1
            for monster in self._unresisted_melee_status_threats(
                snapshot, hostiles, turns=1
            )
        ):
            return True
        return self._ranged_scroll_lock_escape_needed(
            snapshot,
            hostiles,
            predicted=self._predicted_damage(snapshot, hostiles, turns=3),
        )

    def _low_hp_next_turn_damage(
        self,
        snapshot: Snapshot,
        hostiles: list[MonsterState],
        *,
        observed_loss: int | None = None,
    ) -> int:
        """The heal-vs-teleport decision's next-turn damage: the one-turn
        operational (p95) projection of the visible and detected hostiles,
        at least the observed one-move loss."""
        perceived = list(hostiles) + [
            monster
            for monster in self._strategic_subset(
                snapshot, snapshot.detected_monsters
            )
            if monster not in hostiles
        ]
        return self._corrected_predicted_damage(
            snapshot, perceived, 1, observed_loss=observed_loss
        )

    def _blind_teleport_escape(self, snapshot: Snapshot) -> str | None:
        """The blind teleport (threat_tiers.blind_teleport_key) as the
        ladder's emergency escape: it counts as the scroll's read does
        (EMERGENCY_ESCAPE_REASONS, _latch_repeat_emergency_return)."""
        key = threat_tiers.blind_teleport_key(self, snapshot, "emergency:teleport")
        if key is None:
            return None
        self._emergency_return_active = True
        self._latch_repeat_emergency_return(snapshot, self.last_reason)
        return key

    def _low_hp_escape_read(self, snapshot: Snapshot) -> str | None:
        """Teleport (or phase), else Word of Recall: the low-HP ladder's
        second rung.  Blind, the teleport no scroll gives comes first."""
        player = snapshot.player
        # *Destruction* is used blind too (owner 2026-11-08 「盲目でも使う」).
        if (used := destruction_use.key(self, snapshot)) is not None:
            return used
        if (blind := self._blind_teleport_escape(snapshot)) is not None:
            return blind
        if not player.blind and not player.confused:
            scroll = self._escape_scroll(snapshot)
            if scroll is not None:
                return self._issue_emergency_consumable(
                    snapshot, scroll,
                    "emergency:teleport" if scroll.is_teleport_scroll
                    else "emergency:phase",
                )
        return once_quest_recall.read_key(self, snapshot)
    def threat_prediction(
        self,
        snapshot: Snapshot,
        hostiles: list[MonsterState],
        turns: int = 3,
        *,
        contact: bool = False,
        player_speed: int | None = None,
        melee_slots: tuple[int, int] | None = None,
    ) -> dict:
        """Damage prediction over ``turns`` player turns.

        ``total`` is the theoretical maximum (every blow hits at maximum dice).
        ``operational_total`` / ``expected_total`` follow the user-confirmed
        melee-threat-p95-adjacency specification (2026-09-22): per monster the
        melee side is the exact 95th percentile (expected: hit probability x
        the average reduced die) and only the monsters holding one of the K
        melee slots around the player contribute melee; every other monster
        contributes its ranged part only.

        ``contact`` evaluates every monster as already adjacent with a clear
        line of fire (the detected-threat tiers fight "from contact");
        ``player_speed`` overrides the player's speed for the action count;
        ``melee_slots`` overrides the (floor, wall) slots counted at the
        player's cell (the choke checks count them at the plan's origin).
        """
        # The aggregate-p95 convolution below costs hundreds of milliseconds per
        # deep-floor caster, and one decision asks for the same prediction up to
        # six times (emergency/return gates plus the decision-log telemetry).
        # Key the memo on OBJECT IDENTITY plus turn/turns — and store the
        # snapshot and hostiles in the entry: their strong references keep all
        # keyed ids from being recycled.  A fixed-quest budget creates fresh
        # modeled monsters against one snapshot; without retaining the old
        # monsters, a later one's recycled id can return the wrong prediction.
        # _observe also clears the memo every decision.
        memo_key = (
            id(snapshot),
            snapshot.turn,
            turns,
            tuple(id(monster) for monster in hostiles),
            contact,
            player_speed,
            melee_slots,
        )
        cached = self._threat_prediction_memo.get(memo_key)
        if (cached is not None and len(cached) == 3 and cached[0] is snapshot
                and len(cached[1]) == len(hostiles)
                and all(old is new for old, new in zip(cached[1], hostiles))):
            return cached[2]
        total = 0
        speed = snapshot.player.speed if player_speed is None else player_speed
        rows = []
        for monster in hostiles:
            actions = self._monster_actions(monster.speed, speed, turns)
            melee = 0
            operational_melee = 0
            expected_melee = 0.0
            melee_attacks = 0
            melee_percentile = None
            distance = 1 if contact else monster.distance
            path_distance = (
                1
                if contact
                else self._monster_path_distance(snapshot, monster.position)
            )
            in_line_of_fire = contact or line_of_fire.danger(self, snapshot, monster)
            knowledge = self._monrace_knowledge.get(monster.race_id)
            never_moves = bool(
                knowledge is not None and "NEVER_MOVE" in knowledge.flags
            )
            cannot_approach = not self._monster_can_approach(snapshot, monster)
            # Beyond get_max_range() (cdis over 18) a monster casts nothing,
            # not even a blink, unless it holds a counter-attack target
            # (mspell-attack.cpp:318-321).  A NEVER_MOVE monster cannot close
            # that distance by walking, so in this window it neither teleports
            # the player to it nor reaches the player with a spell.
            direct_reach = in_line_of_fire and not (
                not contact
                and never_moves
                and self._monster_cast_distance(
                    monster.position, snapshot.player.position
                ) > MONSTER_SPELL_MAX_RANGE
                and (snapshot.floor_key, monster.index) not in getattr(
                    self, "_summoner_counter_targets", frozenset()
                )
            )
            # Without that line an awake caster still reaches the player: at a projectable
            # grid beside it (its balls and breaths), or once a fast one has moved
            # (``_offset_spell_reach``).  n1-b life-377 (80F): 混沌の王族 (speed +20) read 0
            # on every board while its chaos balls and light swords reached the player.
            offset_reach = (
                None
                if direct_reach or contact or monster.asleep or monster.max_ranged_damage <= 0
                else self._offset_spell_reach(snapshot, monster)
            )
            # Across glass only light and disintegration still reach it (glass_reach).
            across_glass = (
                frozenset()
                if direct_reach or offset_reach is not None or contact or monster.asleep
                or monster.max_ranged_damage <= 0
                else glass_reach.passing_abilities(
                    self, snapshot, monster, knowledge, snapshot.player.position)
            )
            spell_reach = direct_reach or offset_reach is not None or bool(across_glass)
            ranged_actions = (
                actions if offset_reach is None else max(0, actions - offset_reach[0])
            )
            offset_target = offset_reach is not None and not offset_reach[1]
            can_teleport_player_to = bool(
                knowledge is not None
                and "TELE_TO" in knowledge.abilities
                and direct_reach
            )
            teleport_to_probability = 0.0
            if can_teleport_player_to and knowledge is not None:
                teleport_selection = ability_selection_probabilities(
                    knowledge,
                    SpellSelectionContext(distance=max(1, distance)),
                )
                teleport_to_probability = (
                    knowledge.spell_frequency
                    / 100.0
                    * teleport_selection.get("TELE_TO", 0.0)
                    * ability_cast_success("TELE_TO", knowledge)
                )
            self_destructs_on_melee = bool(
                knowledge is not None
                and any(blow.method == "EXPLODE" for blow in knowledge.blows)
            )
            if path_distance is not None and monster.max_melee_damage > 0:
                movement_attacks = (
                    actions
                    if path_distance <= 1
                    else 0
                    if never_moves or cannot_approach
                    else max(0, actions - (path_distance - 1))
                )
                teleport_to_attacks = (
                    max(0, actions - 1)
                    if path_distance > 1 and can_teleport_player_to
                    else 0
                )
                attacks = max(movement_attacks, teleport_to_attacks)
                expected_teleport_to_attacks = sum(
                    (1.0 - teleport_to_probability) ** (action - 1)
                    * teleport_to_probability
                    * (actions - action)
                    for action in range(1, actions + 1)
                )
                expected_attacks = max(
                    float(movement_attacks), expected_teleport_to_attacks
                )
                if self_destructs_on_melee:
                    attacks = min(attacks, 1)
                    expected_attacks = min(expected_attacks, 1.0)
                melee_attacks = attacks
                if knowledge is not None and knowledge.blows:
                    blow_distributions = self._melee_blow_distributions(
                        snapshot, knowledge, monster.stunned
                    )
                    # Each blow's largest reduced value: the maximum dice roll
                    # through the same reduction, plus the earthquake of an
                    # exploding SHATTER blow.
                    melee_per_action = sum(
                        max(damage for damage, _ in distribution)
                        for _, distribution in blow_distributions
                    )
                    melee = attacks * melee_per_action
                    melee_percentile = melee_damage_percentile(
                        blow_distributions,
                        attacks,
                    )
                    operational_melee = melee_percentile.total_damage
                    expected_melee = (
                        expected_attacks * melee_percentile.expected_per_action
                    )
                else:
                    # No blow dice without race knowledge: the emitted
                    # per-action maximum stays the only available value.
                    melee = attacks * monster.max_melee_damage
                    operational_melee = melee
                    expected_melee = expected_attacks * monster.max_melee_damage
            ranged = 0
            operational_ranged = 0
            expected_ranged = 0.0
            cause_predictions = []
            aggregate_ranged = None
            if monster.max_ranged_damage > 0 and spell_reach:
                if knowledge is not None and knowledge.abilities:
                    flags = ability_sources.held_ability_flags(snapshot.player)
                    maximum_by_ability = {
                        ability: damage
                        for ability in knowledge.abilities
                        if not (offset_target and ability in DIRECT_ONLY_ABILITIES)
                        and (not across_glass or ability in across_glass)
                        and (
                            damage := maximum_ability_hp_damage(
                                ability,
                                knowledge,
                                flags=flags,
                                player_hp=snapshot.player.hp,
                                blind=snapshot.player.blind,
                                monster_hp=monster.hp,
                            )
                        ) is not None
                    }
                    ranged = ranged_actions * max(maximum_by_ability.values(), default=0)
                    selection_context = SpellSelectionContext(
                        distance=max(1, distance), offset_target=offset_target,
                        forced=across_glass,
                    )
                    selection = ability_selection_probabilities(
                        knowledge, selection_context
                    )
                    for ability, maximum in maximum_by_ability.items():
                        if ability.startswith("CAUSE_"):
                            cause = cause_damage_percentile(
                                ability,
                                knowledge,
                                actions=ranged_actions,
                                selection_probability=selection.get(ability, 0.0),
                                saving_skill=snapshot.player.saving_skill,
                            )
                            cause_predictions.append(
                                {
                                    "ability": cause.ability,
                                    "per_action_probability": cause.per_action_probability,
                                    "successful_casts_p95": cause.successful_casts,
                                    "damage_per_cast_p95": cause.damage_per_cast,
                                    "damage_p95": cause.total_damage,
                                }
                            )
                    aggregate_ranged = self._aggregate_ranged_percentile(
                        knowledge,
                        actions=ranged_actions,
                        selection_context=selection_context,
                        selection_probabilities=selection,
                        flags=flags,
                        player_hp=snapshot.player.hp,
                        blind=snapshot.player.blind,
                        saving_skill=snapshot.player.saving_skill,
                        monster_hp=monster.hp,
                    )
                    operational_ranged = aggregate_ranged.total_damage
                    expected_per_spell = sum(
                        probability
                        * ability_cast_success(ability, knowledge)
                        * (
                            expected_ability_hp_damage(
                                ability,
                                knowledge,
                                flags=flags,
                                player_hp=snapshot.player.hp,
                                blind=snapshot.player.blind,
                                saving_skill=snapshot.player.saving_skill,
                                monster_hp=monster.hp,
                            )
                            or 0.0
                        )
                        for ability, probability in selection.items()
                    )
                    expected_ranged = (
                        ranged_actions * knowledge.spell_frequency / 100.0 * expected_per_spell
                    )
                else:
                    ranged = ranged_actions * monster.max_ranged_damage
                    operational_ranged = ranged
                    expected_ranged = float(ranged)
            contribution = max(melee, ranged)
            total += contribution
            rows.append(
                {
                    "name": monster.name,
                    "race_id": monster.race_id,
                    "position": {"y": monster.position.y, "x": monster.position.x},
                    "distance": monster.distance,
                    "path_distance": path_distance,
                    "speed": monster.speed,
                    "asleep": monster.asleep,
                    "stunned": monster.stunned,
                    "confused": monster.confused,
                    "fearful": monster.fearful,
                    "can_summon": monster.can_summon,
                    "can_multiply": monster.can_multiply,
                    "never_moves": never_moves,
                    "can_teleport_player_to": can_teleport_player_to,
                    "teleport_to_probability_per_action": teleport_to_probability,
                    "self_destructs_on_melee": self_destructs_on_melee,
                    "actions": actions,
                    "max_melee_damage": monster.max_melee_damage,
                    "max_ranged_damage": monster.max_ranged_damage,
                    "melee_prediction": melee,
                    "ranged_prediction": ranged,
                    "contribution": contribution,
                    "operational_ranged_prediction": operational_ranged,
                    "operational_ranged_probability_any_damage": (
                        aggregate_ranged.probability_any_damage
                        if aggregate_ranged is not None
                        else 0.0
                    ),
                    "operational_ranged_floor_applied": (
                        aggregate_ranged.floor_applied
                        if aggregate_ranged is not None
                        else False
                    ),
                    "cause_predictions": cause_predictions,
                    "operational_melee_prediction": operational_melee,
                    "operational_melee_probability_any_damage": (
                        melee_percentile.probability_any_damage
                        if melee_percentile is not None
                        else 0.0
                    ),
                    "operational_melee_floor_applied": (
                        melee_percentile.floor_applied
                        if melee_percentile is not None
                        else False
                    ),
                    "expected_melee_prediction": expected_melee,
                    "expected_ranged_prediction": expected_ranged,
                    "melee_attacks": melee_attacks,
                    "wall_passer": bool(
                        knowledge is not None
                        and (
                            "PASS_WALL" in knowledge.flags
                            or "KILL_WALL" in knowledge.flags
                        )
                    ),
                }
            )
        # Adjacency cap (spec 2): only K monsters can stand next to the player.
        # Among the monsters able to become adjacent within the horizon (a
        # positive melee attack count), the K with the largest operational
        # melee take the slots, largest first; a wall-passer takes a wall
        # slot when one is left, otherwise a floor slot.  With two slot kinds
        # (floor: anyone; wall: wall-passers only) this greedy order is an
        # optimal assignment.  Monsters without a slot contribute ranged only.
        if melee_slots is None:
            melee_slots = self._melee_adjacency_slots(snapshot)
        floor_slots, wall_slots = melee_slots
        for row in rows:
            row["melee_slot"] = False
        for row in sorted(
            (row for row in rows if row["melee_attacks"] > 0),
            key=lambda row: -row["operational_melee_prediction"],
        ):
            if row["wall_passer"] and wall_slots > 0:
                wall_slots -= 1
            elif floor_slots > 0:
                floor_slots -= 1
            else:
                continue
            row["melee_slot"] = True
        operational_total = 0
        expected_total = 0.0
        for row in rows:
            if row["melee_slot"]:
                row["operational_contribution"] = max(
                    row["operational_melee_prediction"],
                    row["operational_ranged_prediction"],
                )
                row["expected_contribution"] = max(
                    row["expected_melee_prediction"],
                    row["expected_ranged_prediction"],
                )
            else:
                row["operational_contribution"] = row[
                    "operational_ranged_prediction"
                ]
                row["expected_contribution"] = row["expected_ranged_prediction"]
            operational_total += row["operational_contribution"]
            expected_total += row["expected_contribution"]
        result = {
            "turns": turns,
            "total": total,
            "operational_total": operational_total,
            "expected_total": ceil(expected_total),
            "melee_slots": melee_slots,
            "monsters": rows,
        }
        if len(self._threat_prediction_memo) >= THREAT_PREDICTION_MEMO_LIMIT:
            self._threat_prediction_memo.clear()
        self._threat_prediction_memo[memo_key] = (snapshot, tuple(hostiles), result)
        return result
    def _melee_blow_distributions(
        self, snapshot: Snapshot, knowledge, stunned: bool
    ) -> tuple:
        """Per blow: (hit probability, reduced damage distribution on a hit).

        The rolled dice value goes through the same per-blow reduction the
        theoretical maximum uses (_maximum_melee_blow_damage: AC for HURT /
        SHATTER / SUPERHURT, elemental and poison resistances).

        An exploding SHATTER blow also quakes the dungeon around the player
        (the earthquake is a no-op above ground); the player's empty
        neighbours are the dodge cells that decide whether a collapse is the
        direct hit.
        """
        origin = snapshot.player.position
        dodge_cells = sum(
            1
            for dy, dx in NEIGHBOR_OFFSETS
            if (
                grid := snapshot.grid_at(
                    Position(origin.y + dy, origin.x + dx)
                )
            )
            is not None
            and grid.passable
            and not grid.has_monster
        )
        return tuple(
            (
                self._melee_hit_probability(
                    blow.effect, knowledge.level, snapshot.player.ac, stunned
                ),
                add_earthquake_damage(distribution, dodge_cells)
                if blow.method == "EXPLODE"
                and blow.effect == "SHATTER"
                and snapshot.dungeon_level > 0
                else distribution,
            )
            for blow in knowledge.blows
            for distribution in (
                reduced_dice_distribution(
                    blow.dice_num,
                    blow.dice_sides,
                    lambda roll, effect=blow.effect: (
                        self._maximum_melee_blow_damage(snapshot, effect, roll)
                    ),
                ),
            )
        )

    def _melee_adjacency_slots(
        self, snapshot: Snapshot, position: Position | None = None
    ) -> tuple[int, int]:
        """(floor slots, extra wall slots) among the 8 cells around ``position``
        (default: the player's cell).

        A floor slot is a cell any monster could stand on: an enterable cell
        (floor, open or closed door -- the monster path model's own rule) or a
        cell the player has not seen (unknown terrain is not assumed to be
        wall).  A wall slot is a known non-permanent wall cell; only a
        PASS_WALL / KILL_WALL monster can stand there.
        """
        floor = 0
        wall = 0
        origin = snapshot.player.position if position is None else position
        for dy, dx in NEIGHBOR_OFFSETS:
            grid = snapshot.grid_at(Position(origin.y + dy, origin.x + dx))
            if grid is None or not grid.known or grid.enterable:
                floor += 1
            elif grid.wall and not grid.permanent:
                wall += 1
        return floor, wall

    @staticmethod
    def _melee_hit_probability(
        effect: str, monster_level: int, player_ac: int, stunned: bool
    ) -> float:
        effect_power = {
            "NONE": 0,
            "HURT": 60,
            "POISON": 5,
            "UN_BONUS": 20,
            "UN_POWER": 15,
            "EAT_GOLD": 5,
            "EAT_ITEM": 5,
            "EAT_FOOD": 5,
            "EAT_LITE": 5,
            "ACID": 0,
            "ELEC": 10,
            "FIRE": 10,
            "COLD": 10,
            "BLIND": 2,
            "CONFUSE": 10,
            "TERRIFY": 10,
            "PARALYZE": 2,
            "LOSE_ALL": 2,
            "SHATTER": 60,
            "DISEASE": 5,
            "TIME": 5,
            "EXP_VAMP": 5,
            "DR_MANA": 5,
            "SUPERHURT": 60,
        }.get(effect, 0)
        accuracy = max(1, effect_power + monster_level * 3)
        if stunned:
            accuracy //= 2
        threshold = player_ac * 3 // 4
        normal_hit = max(0.0, (accuracy - threshold) / accuracy)
        return 0.05 + 0.90 * normal_hit
    @claims(ClaimOwner.POSITIONING)
    def _melee_swarm_combat_key(
        self,
        snapshot: Snapshot,
        hostiles: list[MonsterState],
        adjacent: list[MonsterState],
    ) -> str | None:
        """Order ranged repelling, re-arming, and choke combat for melee swarms."""
        converging = [
            monster
            for monster in hostiles
            if not monster.asleep
            and self._monster_can_approach(snapshot, monster)
            and (
                monster.distance <= 1
                or (
                    monster.can_multiply
                    and monster.distance <= SWARM_LOOKAHEAD
                )
                or (
                    (previous := self._swarm_previous_distances.get(monster.index))
                    is not None
                    and previous[1].distance_to(snapshot.player.position)
                    > monster.position.distance_to(snapshot.player.position)
                )
            )
        ]
        melee_hostiles = [
            monster for monster in converging if monster.max_ranged_damage <= 0
        ]
        swarm = len(melee_hostiles) >= 2
        mining = (
            self._fundraising_mode in {"mine", "scavenge"}
            and snapshot.floor_key[0] == DUNGEON_YEEK_CAVE
            and snapshot.dungeon_level == 1
            and self._equipped_digging_tool(snapshot) is not None
        )
        if not swarm and not (mining and converging):
            return None
        # Approved and runtime quest targeting has its own reviewed positioning
        # and race-priority semantics; do not steal those engagements.
        if (
            self._active_fixed_quest_id(snapshot) is not None
            or self._active_kill_quest_id(snapshot) is not None
        ):
            return None
        # A ranged member can attack through the queue, so preserve the old
        # flee/disengage behavior rather than treating this as a safe choke.
        if swarm and any(monster.max_ranged_damage > 0 for monster in converging):
            return None

        if not adjacent:
            ranged = self._ranged_attack_key(snapshot, converging, adjacent)
            if ranged is not None:
                return ranged
        if (
            self._mining_combat_contact_streak >= MINING_COMBAT_CONTACT_LIMIT
            and self._equipped_digging_tool(snapshot) is not None
        ):
            restore = self._restore_mining_combat_hand_key(
                snapshot, "melee:restore-weapon", goal=mining_loadout.ROLLBACK_GOAL
            )
            if restore is not None:
                return restore

        if not swarm:
            return None
        from hengbot import deep_t1_verdict  # import cycle

        # 50F+: no choke for a pack the walk meets (deep_t1_verdict ``walk_on``, the one answer).
        if deep_t1_verdict.walk_on(self, snapshot, hostiles):
            return None
        predicted_damage = self._choke_predicted_damage(snapshot, hostiles)
        if predicted_damage < (
            snapshot.player.hp * CHOKE_ENGAGEMENT_MIN_DAMAGE_RATIO
        ):
            return None
        if predicted_damage >= (
            snapshot.player.hp * ENGAGEMENT_AVOID_DAMAGE_RATIO
        ):
            return None
        if self._should_flee(snapshot, hostiles, adjacent):
            # The ordinary flee branch now prefers narrow cells, preserving the
            # covered retreat line instead of stepping back into the room.
            return None
        openness = self._open_neighbor_count(snapshot, snapshot.player.position)
        if openness > SUMMONER_CHOKE_NEIGHBORS - 1:
            route = self._validated_choke_route(snapshot, melee_hostiles)
            if route is not None:
                if (
                    self._breeder_choke_attempt_ended_floor == snapshot.floor_key
                    and self._engagement_breeder_population(snapshot)
                ):
                    return_start.start(self, "breeder-choke-attempt-ended")
                    exit_key = self._return_to_town_key(
                        snapshot,
                        hostiles,
                        allow_recall=self._fundraising_mode != "mine",
                    )
                    if exit_key is not None:
                        return exit_key
                    return None
                if self._choke_stall_released_for(snapshot, melee_hostiles):
                    return None
                destination, step = route
                self._choke_engagement_plan = ChokeEngagementPlan(
                    floor=snapshot.floor_key,
                    phase="reposition",
                    destination=destination,
                    covered_retreat_direction=(
                        step.y - snapshot.player.position.y,
                        step.x - snapshot.player.position.x,
                    ),
                    trigger_last_seen={
                        monster.index: monster.position for monster in melee_hostiles
                    },
                    start_exp=snapshot.player.exp,
                    start_gold=snapshot.player.gold,
                    start_breeder_count=len(
                        self._engagement_breeder_population(snapshot)
                    ),
                    last_player_hp=snapshot.player.hp,
                    closest_destination_distance=(
                        snapshot.player.position.distance_to(destination)
                    ),
                    last_movement=(snapshot.player.position, step),
                    origin=snapshot.player.position,
                )
                self._inherit_choke_outcome_budget(
                    snapshot, self._choke_engagement_plan
                )
                self.last_reason = "melee:choke"
                return self._step_toward(snapshot, step)

        if openness <= SUMMONER_CHOKE_NEIGHBORS - 1:
            if not self._choke_plan_active(snapshot):
                if (
                    self._breeder_choke_attempt_ended_floor == snapshot.floor_key
                    and self._engagement_breeder_population(snapshot)
                ):
                    return_start.start(self, "breeder-choke-attempt-ended")
                    exit_key = self._return_to_town_key(
                        snapshot,
                        hostiles,
                        allow_recall=self._fundraising_mode != "mine",
                    )
                    if exit_key is not None:
                        return exit_key
                    return None
                if self._choke_stall_released_for(snapshot, melee_hostiles):
                    return None
                self._choke_engagement_plan = ChokeEngagementPlan(
                    floor=snapshot.floor_key,
                    phase="hold",
                    destination=snapshot.player.position,
                    covered_retreat_direction=(0, 0),
                    trigger_last_seen={
                        monster.index: monster.position for monster in melee_hostiles
                    },
                    start_exp=snapshot.player.exp,
                    start_gold=snapshot.player.gold,
                    start_breeder_count=len(
                        self._engagement_breeder_population(snapshot)
                    ),
                    last_player_hp=snapshot.player.hp,
                    closest_destination_distance=0,
                    # Started at the choke itself: no open-ground origin cell
                    # -> the plan's checks use K = 8.
                    origin=None,
                )
                self._inherit_choke_outcome_budget(
                    snapshot, self._choke_engagement_plan
                )
            if (answer := combat_answer.adjacent_attack(self, snapshot, adjacent, "melee:choke")) is not None:
                return answer.key
            if attack_expectation.only_unhurtable_beside(self, snapshot, adjacent):
                return None
            self.last_reason = "melee:choke-hold"
            return WAIT_KEY
        return None
    def _choke_stall_released_for(
        self, snapshot: Snapshot, melee_hostiles: list[MonsterState]
    ) -> bool:
        """Whether the stall bound already released a choke for this pack.

        The released plan proved the pack will not come to the choke (pack
        animals keep out of a corridor-like cell while the player's HP is
        high: HidingMoveGridDecider, monster-sweep-grid.cpp:190-230, 479-483).
        Re-planning for any of its triggers on the same floor only walks the
        player off its attackers again; the ordinary ladder fights them.
        """
        released = getattr(self, "_choke_stall_released", None)
        return (
            released is not None
            and released[0] == snapshot.floor_key
            and any(monster.index in released[1] for monster in melee_hostiles)
        )
    def _choke_predicted_damage(
        self, snapshot: Snapshot, hostiles: list[MonsterState]
    ) -> int:
        """Operational 3-turn damage for the choke's own 10%/50% checks.

        User decision 2026-09-22 「構えない場合（開けた場所）の予測で判定（推奨）」:
        the choke is judged by the damage taken WITHOUT it.  Melee adjacency
        is capped at the active plan's origin (the cell where it was decided;
        unknown origin -> K = 8), so the choke's own K = 2 cap can never
        release it.  With no active plan (entry) and for a plan started while
        already standing at the choke (no origin recorded) K = 8.
        Emergency/flee decisions keep the current-cell prediction.
        """
        return self.threat_prediction(
            snapshot, hostiles, 3, melee_slots=self._choke_melee_slots(snapshot)
        )["operational_total"]

    def _choke_melee_slots(self, snapshot: Snapshot) -> tuple[int, int]:
        """The (floor, wall) melee slots the choke's checks count: the active plan's origin
        (unknown origin -> K = 8); with no active plan, open ground (K = 8)."""
        plan = self._choke_engagement_plan
        if plan is not None and self._choke_plan_active(snapshot):
            origin = getattr(plan, "origin", None)
            return (
                self._melee_adjacency_slots(snapshot, origin)
                if origin is not None
                else (len(NEIGHBOR_OFFSETS), 0)
            )
        # No active plan: judge entry by open ground (K = 8), never by
        # the cell the player happens to stand on.
        return (len(NEIGHBOR_OFFSETS), 0)

    def _choke_plan_active(self, snapshot: Snapshot) -> bool:
        plan = self._choke_engagement_plan
        return bool(
            plan is not None
            and plan.floor == snapshot.floor_key
            and plan.phase in {"reposition", "validate", "hold"}
        )
    def _choke_outcome_key(self, plan: ChokeEngagementPlan) -> Position:
        """Identify the tactical engagement independently of monster churn."""
        return plan.destination
    def _choke_outcome_marker(
        self, snapshot: Snapshot, trigger_count: int, breeder_count: int
    ) -> tuple[int, ...]:
        """Return monotone, observable benefits of continuing this engagement."""
        return (
            snapshot.player.exp,
            snapshot.player.gold,
            -trigger_count,
            -breeder_count,
            len(self._remembered_marked_t),
            snapshot.player.hp,
        )
    @claims(ClaimOwner.POSITIONING)
    def _choke_engagement_key(
        self,
        snapshot: Snapshot,
        hostiles: list[MonsterState],
        adjacent: list[MonsterState],
    ) -> str | None:
        plan = self._choke_engagement_plan
        if not self._choke_plan_active(snapshot) or plan is None:
            return None
        plan.decisions_consumed += 1
        visible_triggers = [
            monster for monster in hostiles if monster.index in plan.trigger_last_seen
        ]
        for monster in visible_triggers:
            plan.trigger_last_seen[monster.index] = monster.position
        if visible_triggers:
            plan.sight_loss_decisions = 0
        else:
            plan.sight_loss_decisions += 1
        if any(monster.max_ranged_damage > 0 for monster in visible_triggers):
            self._release_choke_plan("ranged-threat")
            return None
        from hengbot import deep_t1_verdict  # import cycle

        # 50F+: a held choke is given up once the one answer says walk on (``walk_on``).
        if deep_t1_verdict.walk_on(self, snapshot, hostiles):
            self._release_choke_plan("deep-walk-on")
            return None
        breeder_population = self._engagement_breeder_population(snapshot)
        self._spend_choke_outcome_budget(
            snapshot, plan, len(visible_triggers), len(breeder_population)
        )
        if plan.release_cause is not None:
            return None
        if len(breeder_population) > plan.start_breeder_count:
            immobile_multipliers = bool(breeder_population) and all(
                monster.can_multiply
                and (knowledge := self._monrace_knowledge.get(monster.race_id))
                is not None
                and "NEVER_MOVE" in knowledge.flags
                for monster in breeder_population
            )
            self._release_choke_plan(
                "immobile-breeder-growth"
                if immobile_multipliers
                else "swarm-growth"
            )
            return None
        predicted_damage = self._choke_predicted_damage(snapshot, hostiles)
        if (
            snapshot.player.hp_ratio < FLEE_HP_RATIO
            or predicted_damage >= snapshot.player.hp * ENGAGEMENT_AVOID_DAMAGE_RATIO
            # Threat tiers (inventory 2.7): the tiers judged at the choke's origin.
            or self._should_flee(snapshot, hostiles, adjacent,
                                 melee_slots=self._choke_melee_slots(snapshot))
        ):
            self._release_choke_plan("hp-authority")
            return None
        if (
            (
                snapshot.player.exp > plan.start_exp
                or snapshot.player.gold > plan.start_gold
            )
            and len(visible_triggers) < len(plan.trigger_last_seen)
        ):
            self._release_choke_plan("kill-progress")
            return None
        # Holding blind is dead time in which an unseen swarm can multiply;
        # the choke strategy promises only a bounded hold.
        if plan.sight_loss_decisions > EXTENDED_STUCK_WINDOW:
            self._release_choke_plan("sight-loss-bound")
            return None
        # The lower bound judges an observed threat.  While every trigger is
        # out of sight there is nothing to judge, and the blind hold keeps its
        # own bound above (sight-loss-bound); releasing here would end a
        # breeder choke attempt on the first unseen decision.
        if visible_triggers and predicted_damage < (
            snapshot.player.hp * CHOKE_ENGAGEMENT_MIN_DAMAGE_RATIO
        ):
            self._release_choke_plan("low-threat")
            return None
        if snapshot.player.position != plan.destination:
            plan.phase = "reposition"
            destination_distance = snapshot.player.position.distance_to(
                plan.destination
            )
            if destination_distance < plan.closest_destination_distance:
                plan.closest_destination_distance = destination_distance
                plan.no_progress_decisions = 0
            else:
                plan.no_progress_decisions += 1
            if plan.decisions_consumed >= EXTENDED_STUCK_WINDOW:
                self._release_choke_plan("engagement-stall-bound")
                return None
            step = self._nearest_goal_step(
                snapshot, lambda grid: grid.position == plan.destination
            )
            if step is None:
                self._release_choke_plan("destination-unreachable")
                return None
            plan.last_movement = (snapshot.player.position, step)
            self.last_reason = "melee:choke-reposition"
            self._declare_reach(plan.destination)
            # the plan's own trigger set, by index; its race from the board
            self._declare_triggers(
                monster
                for monster in (
                    *snapshot.visible_monsters, *snapshot.detected_monsters
                )
                if monster.index in plan.trigger_last_seen
            )
            return self._step_toward(snapshot, step)
        plan.phase = "validate"
        here = snapshot.grid_at(plan.destination)
        if (
            here is None
            or not here.currently_observed
            or self._open_neighbor_count(snapshot, plan.destination)
            > SUMMONER_CHOKE_NEIGHBORS - 1
        ):
            self._release_choke_plan("destination-invalid")
            return None
        plan.phase = "hold"
        plan.last_player_hp = snapshot.player.hp
        if plan.no_progress_decisions >= COMBAT_OUTCOME_WINDOW:
            self._release_choke_plan(
                "breeder-outcome-bound"
                if breeder_population
                else "engagement-stall-bound"
            )
            return None
        if not adjacent:
            ranged = self._ranged_attack_key(snapshot, visible_triggers, adjacent)
            if ranged is not None:
                return ranged
        if (
            self._mining_combat_contact_streak >= MINING_COMBAT_CONTACT_LIMIT
            and self._equipped_digging_tool(snapshot) is not None
        ):
            restore = self._restore_mining_combat_hand_key(
                snapshot, "melee:restore-weapon", goal=mining_loadout.ROLLBACK_GOAL
            )
            if restore is not None:
                return restore
        if (answer := combat_answer.adjacent_attack(self, snapshot, adjacent, "melee:choke")) is not None:
            return answer.key
        if attack_expectation.only_unhurtable_beside(self, snapshot, adjacent):
            return None
        self.last_reason = "melee:choke-hold"
        return WAIT_KEY
    @claims(ClaimOwner.ESCAPE)
    def _breeder_breakthrough_key(
        self, snapshot: Snapshot, hostiles: list[MonsterState]
    ) -> str | None:
        """Leave upward once extermination on this floor proved impossible.

        The strong/weak breeder distinction governs whether the latch is SET
        (in _update_combat_outcome), not whether the escape executes: the
        latch means "this population cannot be exterminated, leave", and a
        weak-breeder stalemate arms it too.  Refusing to act without a strong
        breeder left the bot oscillating in a monster-sealed pocket until the
        loop guard stopped it (Forest 20F, 2026-08-03 16:16), so once the
        latch names this floor the breakthrough owns the decision.
        """
        if not breeder_stalemate.unfinishable(self, snapshot):
            return None
        # Owner 2026-11-02: the floor's quest type decides between leaving
        # (kill-all) and pursuing the target clear of the swarm (breeder_quest).
        breeder_quest.refresh_avoidance(self, snapshot)
        abandon = breeder_quest.abandons_floor(self, snapshot)
        # The latch is the owner's give-up (2026-11-02 「20ターンで数が減らせない
        # なら逃走を選択する」, the window 100 since 11-09): it reads Recall even
        # when an emergency escape fired earlier on this floor.  That flag
        # (_emergency_return_active) only shuts the routine return looting out
        # for the floor visit; vetoing this exit with it left the up-stairs walk
        # through the swarm, whose route cell the breeders refill forever: n1-a
        # life-538 (2026-11-26 07:18, Lv30 Warrior, dungeon 12 29F) teleported
        # away at turn 1334738, rested and explored, latched on グレムリン at
        # 1339309 and killed one at (24,59) every action with six Recall
        # scrolls carried until the loop detector stopped it.
        # A kill-quest floor asks the quest exit lock, as the stair exits
        # below and the town return do: once the lock released (a runtime
        # RANDOM quest's stall boundary, the teleport reserve, ...) Recall is
        # the exit.  Refusing it there left only the up-stairs walk, whose
        # first step resets the stall streak and re-locks the floor (#47 D60,
        # n1-c life-098, 鉄獄12階 random quest 43, 2026-11-01 20:01: one step
        # every 61 decisions until livelock-exhausted).
        # A mining floor walks to its up-stairs without spending Recall while a
        # remembered route reaches one (the breakthrough route, the swarm's cells
        # walkable to clear).  With none the walk-out is discovery through the
        # swarm, and a corridor the breeders refill is no way out: n1-a life-525
        # (2026-11-15 16:54, Lv37 Warrior, Yeek cave 1F) killed a 巨大ハツカネズミ
        # nearly every action at (5,34) toward a frontier while the up-stairs at
        # (60,57) had no remembered route, until the loop detector stopped it with
        # ten Recall scrolls carried.  Such a floor leaves by Recall like any other.
        here = snapshot.grid_at(snapshot.player.position)
        mining_walks_to_stairs = (
            self._fundraising_mode == "mine"
            and (
                (here is not None and self._is_upstairs_target(snapshot, here))
                or self._breeder_breakthrough_step(snapshot) is not None
            )
        )
        if (
            not mining_walks_to_stairs
            and (
                abandon
                or self._active_fixed_quest_id(snapshot) is None
                and not self._return_exit_locked(snapshot)
            )
            and not snapshot.player.blind
            and not snapshot.player.confused
        ):
            pending_recall = self._dungeon_recall_confirmation_key(snapshot)
            if pending_recall is not None:
                return pending_recall
            if snapshot.player.recalling:
                self.last_reason = "breeder-breakthrough:wait-recall"
                return WAIT_KEY
            recall = self._find_recall_scroll(snapshot)
            if recall is not None and self._can_read_scrolls(snapshot):
                return_start.start(self)
                self.last_reason = "breeder-breakthrough:recall"
                return self._read_dungeon_recall_scroll_key(snapshot, recall)
        teleport = breeder_quest.teleport_key(self, snapshot)
        if teleport is not None:
            return teleport
        if self._fundraising_mode in {"mine", "scavenge"} and not any(
            monster.can_multiply
            and not self._is_weak_breeder(snapshot, monster)
            for monster in hostiles
        ):
            # The latched fundraising floor-exit later in _decide runs its
            # combat re-equip first (the digger re-arm a breakthrough claim
            # here would strip), then _finish_mining_floor.  That exit is not
            # total: its terminal is an absorbing WAIT, so the _decide site
            # backstops it with _breeder_breakthrough_escape_key before the
            # WAIT can be posted.  Every other fundraising decision stays
            # byte-for-byte.
            return None
        return self._breeder_breakthrough_escape_key(snapshot)
    def _breeder_walkout_active(self, snapshot: Snapshot) -> bool:
        fled = self._breeder_fled_floor
        return (
            fled is not None
            and not snapshot.in_town
            and snapshot.floor_key[0] == fled[0]
            and snapshot.dungeon_level < fled[1]
        )
    @claims(ClaimOwner.ESCAPE)
    def _breeder_breakthrough_escape_key(self, snapshot: Snapshot) -> str | None:
        """The breakthrough's own exits: ascend, route upstairs, or discover.

        Returns None only when neither an up-stairs nor any live frontier is
        remembered: the floor is exhausted, and the ordinary navigation
        ladder already owns that state (probe, secret-wall search, stuck
        stair-seeking, nav-exhausted floor departure) — never an unbounded
        WAIT here.
        """
        # Every exit below ends in '<'.  On a locked quest floor that stair
        # asks 「本当にこの階を去りますか？」 and answering it forfeits the quest,
        # which the user allows only on the progress-based give-up
        # (_quest_floor_exit_locked; Angband 24F random quest 41, 2026-10-02
        # 18:28/18:29: '<' posted into that unowned confirm and the bot
        # stopped).  The latch proves the breeders cannot be exterminated,
        # not that the quest is lost, so while the lock holds the ordinary
        # ladder (fight, teleport) owns the decision, exactly like the
        # flee/emergency stair escapes (_escape_by_stairs).
        if self._quest_floor_exit_locked(snapshot):
            return None
        here = snapshot.grid_at(snapshot.player.position)
        if here is not None and self._is_upstairs_target(snapshot, here):
            if self._active_quest_id(snapshot) is None:
                self._breeder_fled_floor = snapshot.floor_key
                return_start.start(self)
            self._defer_descent(snapshot)
            self.last_reason = "breeder-breakthrough:ascend"
            return UP_STAIRS_KEY
        # The latch says the BREEDERS cannot be exterminated; it says nothing
        # about another hostile standing next to the player.  Walking past it
        # leaves it free to strike every turn and the frontier route then
        # wanders in front of it (Castle 20F, 2026-10-02 13:12: a ブルー・ホラー
        # adjacent through 5678-5698 while seek-frontier alternated '6'/'4').
        # Yield the decision to the ordinary combat ladder below (its survival
        # rules may still flee); the breakthrough resumes once no such hostile
        # is adjacent.  Afraid players cannot melee, so they keep moving.
        if not snapshot.player.afraid and any(
            not monster.can_multiply
            for monster in self._strategic_adjacent_hostiles(snapshot)
        ):
            return None
        step = self._breeder_breakthrough_step(snapshot)
        seek_reason = "breeder-breakthrough:seek-upstairs"
        if step is None:
            # No remembered route reaches a known up-stairs (or none is known
            # yet).  The exit is discovery: route through the swarm to the
            # nearest remembered tile touching unknown terrain.  Liveness is
            # monotone: an arrival either reveals tiles (the remembered map
            # grows, bounded by the floor) or retires that frontier from the
            # candidate set (which strictly shrinks, emptying into the
            # exhausted-floor handoff below).
            step = self._breeder_breakthrough_frontier_step(snapshot)
            seek_reason = "breeder-breakthrough:seek-frontier"
        if step is not None:
            grid = snapshot.grid_at(step)
            if (
                grid is not None
                and grid.has_monster
                and not self._can_fight_in_dungeon(snapshot.floor_key[0])
            ):
                return None  # the step is an attack the dungeon refuses
            self.last_reason = (
                "breeder-breakthrough:clear-escape-path"
                if grid is not None and grid.has_monster
                else seek_reason
            )
            return self._step_toward(snapshot, step)
        return None
    def _breeder_route_traversable(
        self, snapshot: Snapshot, neighbor: Position, dy: int, dx: int
    ) -> bool:
        """Remembered-terrain traversability for breakthrough routing.

        A monster standing on a known enterable cell counts: on a latched
        floor it is an escape-route blocker to clear by attacking, not a
        wall.  Ordinary routing deliberately excludes occupied cells, which
        is exactly what blinds it when the swarm seals the pocket.
        """
        if self._warning_step_refused(snapshot, neighbor):
            # A grid the weapon warning refused is not a route cell.
            return False
        grid = snapshot.grid_at(neighbor)
        key = (neighbor.y, neighbor.x)
        return (
            key in self._remembered_floor_t
            or key in self._remembered_door_t
            or (
                (dy == 0 or dx == 0)
                and key in self._remembered_rubble_t
            )
            or (
                grid is not None
                and grid.known
                and grid.has_monster
                and grid.enterable
            )
        )
    def _breeder_breakthrough_step(
        self, snapshot: Snapshot
    ) -> Position | None:
        """Route upstairs on remembered terrain, preferring no retreat.

        The nearest remembered up-stairs that the route reaches, nearest by
        distance first: a nearer one that remembered terrain does not connect
        is no exit.  Asking only the nearest sent the walk to a frontier away
        from the reachable stairs the fundraising exit walked to, and the two
        alternated beside the swarm (n1-c life-106, Yeek cave 1F, 2026-11-02).
        """
        start = snapshot.player.position
        for goal in self._upstairs_by_distance(snapshot):
            step = self._breeder_route_step(snapshot, start, goal)
            if step is not None:
                return step
        return None

    def _breeder_route_step(
        self, snapshot: Snapshot, start: Position, goal: Position
    ) -> Position | None:
        """First step of a remembered-terrain route to ``goal``, preferring no retreat."""

        def route(monotone: bool) -> Position | None:
            seen = {start}
            queue: deque[tuple[Position, Position | None]] = deque([(start, None)])
            while queue:
                position, first_step = queue.popleft()
                if position == goal:
                    return first_step
                for dy, dx in NEIGHBOR_OFFSETS:
                    neighbor = Position(position.y + dy, position.x + dx)
                    if neighbor in seen or (
                        monotone
                        and neighbor.distance_to(goal) > position.distance_to(goal)
                    ):
                        continue
                    if not self._breeder_route_traversable(
                        snapshot, neighbor, dy, dx
                    ):
                        continue
                    seen.add(neighbor)
                    queue.append(
                        (neighbor, neighbor if first_step is None else first_step)
                    )
            return None

        return route(monotone=True) or route(monotone=False)
    def _breeder_breakthrough_frontier_step(
        self, snapshot: Snapshot
    ) -> Position | None:
        """Route through the swarm to the nearest remembered frontier tile.

        Same traversability as the up-stairs route — monsters on the way are
        escape-route blockers, not walls — because the very swarm that armed
        the latch is what seals the pocket; ordinary exploration refuses to
        path through occupied cells and goes blind exactly here.

        Liveness rests on the emitter contract, not on handler bookkeeping.
        A CAPABLE arrival — player not blind (bot-json-output.cpp:118 emits
        every non-REMEMBER grid unknown while blind), own square carrying
        the emitted `lite` flag, which is grid.is_lite() = CAVE_LITE only
        (bot-json-output.cpp:191), i.e. light radius >= 1 — reveals every
        adjacent in-bounds grid in that same snapshot: update_lite lights
        all eight neighbours unconditionally (specific-object/torch.cpp:
        159-175), the emitter iterates the whole floor with perceivability
        as its only filter (make_nearby_grids_json), and a wall beside the
        player's floor square always passes is_revealed_wall
        (display-map.cpp:92 — it has a non-wall neighbour).  So a capable
        arrival makes the goal simply stop being a frontier: the remembered
        map grew and the tile drops out of the candidate set by itself.  An
        INCAPABLE arrival (blind, or lampless — including squares visible
        only through transient CAVE_MNLT monster light, which never sets
        the lite flag, floor-info.cpp:690-719) legitimately reveals
        nothing, and the frontier must survive for a later capable visit;
        the repair is a real action owned by rungs above this handler in
        _decide (_emergency_item's status-cure quaff for blindness,
        _darkness_recovery_key's refuel/wield for light), and while
        neither has materials the pre-existing FRONTIER_EXHAUST_VISITS
        bookkeeping inside _is_remembered_frontier bounds repeated visits,
        so the candidate set still empties into the exhausted-floor
        handoff.  A capable arrival that still leaves a neighbour unknown
        (one the emitter does not send from there) writes the explore's goal
        off at once (unrevealed_frontier, 2026-12-11); an incapable one
        writes nothing, as above.
        """
        start = snapshot.player.position
        # Restored checkpoints predate these fields (landmine 09-20/21).
        for name, default in (('_breeder_breakthrough_frontier_floor', None),
                              ('_breeder_breakthrough_frontier_goal', None),
                              ('_breeder_breakthrough_frontier_origin', None)):
            self.__dict__.setdefault(name, default)
        self.__dict__.setdefault('_breeder_breakthrough_frontier_retired', set())
        if self._breeder_breakthrough_frontier_floor != snapshot.floor_key:
            self._breeder_breakthrough_frontier_floor = snapshot.floor_key
            self._breeder_breakthrough_frontier_goal = None
            self._breeder_breakthrough_frontier_origin = None
            self._breeder_breakthrough_frontier_retired.clear()

        goal = self._breeder_breakthrough_frontier_goal
        if goal == start:
            # Reaching a committed frontier is progress. Retire the tile we
            # left as well: it was the previous position that the old
            # nearest-frontier search immediately selected again, undoing the
            # route (recorded item-thief loop, 2026-10-06 21:52).
            origin = self._breeder_breakthrough_frontier_origin
            if origin is not None:
                self._breeder_breakthrough_frontier_retired.add(origin)
            self._breeder_breakthrough_frontier_goal = None
            self._breeder_breakthrough_frontier_origin = None
            goal = None
        if goal is not None and not self._is_remembered_frontier(snapshot, goal):
            self._breeder_breakthrough_frontier_goal = None
            self._breeder_breakthrough_frontier_origin = None
            goal = None

        def route_to(target: Position) -> Position | None:
            seen = {start}
            queue: deque[tuple[Position, Position | None]] = deque([(start, None)])
            while queue:
                position, first_step = queue.popleft()
                if position == target:
                    return first_step
                for dy, dx in NEIGHBOR_OFFSETS:
                    neighbor = Position(position.y + dy, position.x + dx)
                    if neighbor in seen or not self._breeder_route_traversable(
                        snapshot, neighbor, dy, dx
                    ):
                        continue
                    seen.add(neighbor)
                    queue.append(
                        (neighbor, neighbor if first_step is None else first_step)
                    )
            return None

        if goal is not None:
            step = route_to(goal)
            if step is not None:
                return step
            self._breeder_breakthrough_frontier_goal = None
            self._breeder_breakthrough_frontier_origin = None

        seen = {start}
        queue: deque[tuple[Position, Position | None]] = deque([(start, None)])
        while queue:
            position, first_step = queue.popleft()
            if (
                position != start
                and first_step is not None
                and self._is_remembered_frontier(snapshot, position)
                and position not in self._breeder_breakthrough_frontier_retired
            ):
                self._breeder_breakthrough_frontier_goal = position
                self._breeder_breakthrough_frontier_origin = start
                return first_step
            for dy, dx in NEIGHBOR_OFFSETS:
                neighbor = Position(position.y + dy, position.x + dx)
                if neighbor in seen:
                    continue
                if not self._breeder_route_traversable(
                    snapshot, neighbor, dy, dx
                ):
                    continue
                seen.add(neighbor)
                queue.append(
                    (neighbor, neighbor if first_step is None else first_step)
                )
        return None
    def _remember_swarm_distances(self, snapshot: Snapshot) -> None:
        """Retain one observation so awake monsters moving closer can converge."""
        floor_key = getattr(snapshot, "floor_key", None)
        visible_monsters = getattr(snapshot, "visible_monsters", ())
        if self._swarm_distance_floor != floor_key:
            self._swarm_distance_floor = floor_key
            self._swarm_previous_distances.clear()
        self._swarm_previous_distances = {
            monster.index: (monster.distance, monster.position)
            for monster in visible_monsters
            if monster.hostile and not monster.asleep
        }
    # -- summoner reach (USER DECISION 2026-10-03 06:1x) -----------------------
    @staticmethod
    def _monster_cast_distance(origin: Position, target: Position) -> int:
        """The monster's ``cdis`` (monster-update.cpp:196-198)."""
        dy, dx = abs(origin.y - target.y), abs(origin.x - target.x)
        return dy + (dx >> 1) if dy > dx else dx + (dy >> 1)

    def _may_block_projection(self, snapshot: Snapshot, position: Position, *,
                              across_glass: bool = False) -> bool:
        """Only a known grid without PROJECTION can stop a bolt.  The board
        carries LOS and MOVE; the only PROJECTION terrain without LOS is the
        closed curtain, which has MOVE (TerrainDefinitions.jsonc), and LOS
        without PROJECTION is glass (glass_reach.stops), which stops it
        (projection-path-calculator.cpp:94); ``across_glass`` reads the line
        of sight through it (glass_reach.passing_abilities)."""
        grid = snapshot.grid_at(position)
        return (
            grid is not None
            and grid.known
            and not (grid.allows_los or grid.passable)
        ) or (not across_glass and glass_reach.stops(self, grid))

    def _stops_player_projection(self, snapshot: Snapshot, position: Position) -> bool:
        """A known grid that stops the player's own bolt, beam or shot: no PROJECTION,
        glass included (``_may_block_projection``).  n1-c life-205 (2026-11-13, ガラスの城
        60F): three ノーム・メイジ in a pocket walled with glass were judged killable from
        a shooting cell across the glass (the immobile summoner zone withdrawn there and
        laid again one step on) and a Teleport Away was aimed through the glass until the
        loop detector.

        A tree stops it too: walked through (MOVE), so ``_may_block_projection`` reads it open,
        but it has no PROJECTION (TerrainDefinitions.jsonc TREE; terrain_knowledge
        ``load_walkable_unprojectable_terrain_ids``).  n1-b life-423 (Angband 29F, 2026-11-29)
        aimed fifteen Stone to Mud uses at granite behind a row of trees; each stopped on a tree."""
        if self._may_block_projection(snapshot, position):
            return True
        grid = snapshot.grid_at(position)
        return (grid is not None and grid.known
                and grid.terrain_id in getattr(self, "_walkable_unprojectable_terrain_ids", ()))

    def _offset_spell_reach(
        self, snapshot: Snapshot, monster: MonsterState
    ) -> tuple[int, bool] | None:
        """(moves, direct) of the first cast an awake monster without a projectable line
        to the player can aim at it within the player's next turn, else None.

        The game, as the summoner reach below (``_summoner_may_summon_at``): within cast
        range (cdis at most get_max_range(), mspell-attack.cpp:318-321) a monster casts at
        the player's grid when it is projectable, else at a grid next to the player that
        has PROJECTION and is projectable from it (decide_lite_projection and
        adjacent_grid_check, mspell-lite.cpp:38-88 and 208-230), where its balls and
        breaths still reach the player and the spells check_thrown_mspell drops do not
        (``direct`` False: monster_ranged_evaluator.DIRECT_ONLY_ABILITIES).  A monster with
        more than one action per player turn may first walk (unknown grids and doors open;
        PASS_WALL / KILL_WALL through anything; NEVER_MOVE not at all): ``moves`` actions
        spent walking are not casts.  A counter-attack target is the summoner reach's own
        rule and is not read here."""
        player = snapshot.player.position
        neighbours = [
            cell
            for dy, dx in NEIGHBOR_OFFSETS
            if not self._may_block_projection(
                snapshot, cell := Position(player.y + dy, player.x + dx)
            )
        ]
        knowledge = self._monrace_knowledge.get(monster.race_id)
        flags = knowledge.flags if knowledge is not None else frozenset()
        steps = (
            0
            if "NEVER_MOVE" in flags
            else self._monster_actions(monster.speed, snapshot.player.speed, 1) - 1
        )
        through_walls = bool({"PASS_WALL", "KILL_WALL"} & set(flags))
        frontier = [monster.position]
        seen = {monster.position}
        for depth in range(steps + 1):
            offset = False
            for origin in frontier:
                if self._monster_cast_distance(origin, player) > MONSTER_SPELL_MAX_RANGE:
                    continue
                if depth > 0 and line_of_fire.projectable(self, snapshot, origin, player):
                    return depth, True
                offset = offset or any(
                    line_of_fire.projectable(self, snapshot, origin, cell) for cell in neighbours)
            if offset:
                return depth, False
            if depth == steps:
                break
            following = []
            for origin in frontier:
                for dy, dx in NEIGHBOR_OFFSETS:
                    cell = Position(origin.y + dy, origin.x + dx)
                    if cell in seen or cell == player:
                        continue
                    grid = snapshot.grid_at(cell)
                    if (
                        through_walls
                        or grid is None
                        or not grid.known
                        or grid.crossable
                        or grid.is_door
                    ):
                        seen.add(cell)
                        following.append(cell)
            frontier = following
        return None

    def _summoner_may_summon_next_turn(
        self, snapshot: Snapshot, monster: MonsterState
    ) -> bool:
        """Whether ``monster`` may cast a summon at the player before the
        player's next action (USER DECISION 2026-10-03 06:1x).

        Game rules, read with the player's information only:
        - a counter-attack target -- the player's grid when the player's shot
          or projection damaged it (shoot.cpp:846, effect-monster.cpp:644) --
          lets it cast the indirect spells, summons included, at that grid
          from any range without projection (mspell-attack.cpp:318-321,
          mspell-lite.cpp:176-186, race-ability-mask.cpp:101-105) until its
          next spell attempt, which the player cannot see: a summoner fired
          at on this floor stays able to summon;
        - otherwise beyond get_max_range() (cdis, monster-update.cpp:196-198,
          over 18) it does not cast (mspell-attack.cpp:318-321);
        - it casts at the player when the player's grid, or a grid next to
          it that has PROJECTION (adjacent_grid_check), is projectable from
          it (decide_lite_projection and adjacent_grid_check,
          mspell-lite.cpp:38-88 and 208-230); summons are
          not among the spells refused at such an offset grid
          (check_thrown_mspell, mspell-attack.cpp:211-262);
        - asleep is no bar: a sleeping monster near or in view of the player
          can wake during the player's turn (monster-status.cpp:116-170) and
          act on its next move;
        - before its cast it may move: within one player turn it takes up to
          _monster_actions(speed, player speed, 1) actions, all but the last
          spent walking (unknown grids and doors open; PASS_WALL / KILL_WALL
          through anything; NEVER_MOVE not at all).
        """
        return self._summoner_may_summon_at(
            snapshot, monster, snapshot.player.position
        )

    def _summoner_may_summon_at(
        self, snapshot: Snapshot, monster: MonsterState, player: Position
    ) -> bool:
        """``_summoner_may_summon_next_turn`` with the player standing on
        ``player``: the cell one step away is judged by the same rules."""
        if (snapshot.floor_key, monster.index) in getattr(
            self, "_summoner_counter_targets", frozenset()
        ):
            return True
        targets = [player] + [
            cell
            for dy, dx in NEIGHBOR_OFFSETS
            if not self._may_block_projection(
                snapshot, cell := Position(player.y + dy, player.x + dx)
            )
        ]
        knowledge = self._monrace_knowledge.get(monster.race_id)
        flags = knowledge.flags if knowledge is not None else frozenset()
        steps = (
            0
            if "NEVER_MOVE" in flags
            else self._monster_actions(monster.speed, snapshot.player.speed, 1) - 1
        )
        through_walls = bool({"PASS_WALL", "KILL_WALL"} & set(flags))
        frontier = [monster.position]
        seen = {monster.position}
        for depth in range(steps + 1):
            for origin in frontier:
                if self._monster_cast_distance(
                    origin, player
                ) <= MONSTER_SPELL_MAX_RANGE and any(
                    line_of_fire.projectable(self, snapshot, origin, target)
                    for target in targets
                ):
                    return True
            if depth == steps:
                break
            following = []
            for origin in frontier:
                for dy, dx in NEIGHBOR_OFFSETS:
                    cell = Position(origin.y + dy, origin.x + dx)
                    if cell in seen or cell == player:
                        continue
                    grid = snapshot.grid_at(cell)
                    if (
                        through_walls
                        or grid is None
                        or not grid.known
                        or grid.crossable
                        or grid.is_door
                    ):
                        seen.add(cell)
                        following.append(cell)
            frontier = following
        return False

    def _note_summoner_counter_targets(
        self, snapshot: Snapshot, key: object
    ) -> None:
        """A posted shot or throw may damage any summoner in its line: each
        may hold a counter-attack target from then on (see above)."""
        if not str(key or "").startswith((FIRE_KEY, THROW_KEY)):
            return
        player = snapshot.player.position
        noted = {
            entry
            for entry in getattr(self, "_summoner_counter_targets", frozenset())
            if entry[0] == snapshot.floor_key
        }
        noted.update(
            (snapshot.floor_key, monster.index)
            for monster in snapshot.visible_monsters
            if monster.hostile
            and monster.can_summon
            and line_of_fire.projectable(self, snapshot, player, monster.position)
        )
        self._summoner_counter_targets = frozenset(noted)
    @claims(ClaimOwner.ESCAPE)
    def _flee_step(self, snapshot: Snapshot, hostiles: list[MonsterState]) -> Position | None:
        # Material-engagement retreat records each abandoned square so later
        # navigation cannot walk straight back into the same threat.  Retreat
        # itself must honor that veto too: otherwise the locally farthest
        # neighbor can be the square just abandoned, producing a small cycle at
        # the edge of a faster monster's visibility (live Angband 30F incident,
        # 2026-07-23).
        if not hostiles:
            return None
        walkable = self._walkable_neighbors(snapshot, snapshot.player.position)
        if snapshot.in_town:
            # A step onto a store or building cell enters it (the game opens the page at once),
            # which is no retreat: the store visit leaves at once and the walk back onto the
            # entrance repeats.  n1-a life-547 2026-12-14 19:48 (Chaos Warrior Lv2, HP 67): a
            # sleeping 戦傷兵士 two cells from the Alchemist's entrance; the step off the entrance
            # and this retreat back onto it alternated with the store's observe-and-leave until
            # every exit was a retreat's vetoed cell and the step-off posted nothing
            # (town:entrance-wait-refused:livelock:exhausted).
            walkable = [candidate for candidate in walkable
                        if not _activates_on_entry(snapshot.grids.get(candidate))]
        candidates = [
            candidate
            for candidate in walkable
            if candidate not in self._engagement_avoid_cells
        ]
        if not candidates:
            # Fully boxed in by our own accumulated avoid-cells (a stationary
            # status monster in a narrow passage rings every neighbour). Waiting
            # here forever until the loop guard stops the bot is worse than
            # stepping onto a previously-vetoed square, so relax the veto to the
            # least-bad walkable neighbour and keep the retreat moving -- but
            # never onto a grid the weapon warning refused.
            candidates = [
                candidate
                for candidate in walkable
                if not self._warning_step_refused(snapshot, candidate)
            ]
        if not candidates:
            return None

        origin_distance = min(
            snapshot.player.position.distance_to(monster.position)
            for monster in hostiles
        )
        candidates = [
            candidate
            for candidate in candidates
            if min(candidate.distance_to(monster.position) for monster in hostiles)
            > origin_distance
        ]
        if not candidates:
            return None

        def score(pos: Position) -> tuple[int, int, int, int, int]:
            nearest = min(pos.distance_to(m.position) for m in hostiles)
            grid = snapshot.grids.get(pos)
            unsafe = 1 if (grid and grid.unsafe) else 0
            # Known traps are excluded from the routing index before this score;
            # retain the ordering defensively for alternate GridState sources.
            trap = 1 if (grid and grid.trap) else 0
            return (
                nearest,
                -trap,
                -unsafe,
                -self._open_neighbor_count(snapshot, pos),
                -self._visit_counts[pos],
            )

        return max(candidates, key=score)
    @claims(ClaimOwner.HUNT)
    def _hunt_would_close(self, snapshot: Snapshot, m: MonsterState) -> bool:
        """The hunt rung closes with this monster once it is within HUNT_RANGE."""
        player = snapshot.player
        if attack_expectation.blows_cannot_hurt(self, snapshot, m):
            return False
        # Do not deliberately close with a sleeper that the material-threat
        # gate will immediately flee from after one step.  That disagreement
        # produced a two-cell hunt/reposition loop on Yeek Cave 5F.  Judge
        # the intended engagement at melee range, where every remaining
        # monster action can become an attack, instead of only at its current
        # (temporarily safe) distance.
        if self._material_melee_fight(snapshot, m):
            return False
        if m.asleep or m.fearful:
            return True
        # Avoid poking things that clearly outclass us.
        if m.max_hp > player.max_hp and m.speed > player.speed + 10:
            return False
        return m.max_hp <= max(player.max_hp, 1)

    def _hunt_step(
        self,
        snapshot: Snapshot,
        hostiles: list[MonsterState],
        *,
        allow_cooling: bool = True,
    ) -> Position | None:
        player = snapshot.player
        if self._hunt_progress_floor != snapshot.floor_key:
            self._hunt_progress_floor = snapshot.floor_key
            self._hunt_progress.clear()
            self._hunt_target_identities.clear()
            self._hunt_cooled_targets.clear()
            self._hunt_cooling_exempt_targets.clear()
        if player.hp_ratio < HUNT_HP_RATIO or not hostiles:
            return None
        if (
            len(hostiles) > HUNT_MAX_HOSTILES
            and self._predicted_damage(snapshot, hostiles, 3)
            >= snapshot.player.hp * ENGAGEMENT_AVOID_DAMAGE_RATIO
        ):
            return None

        def easy(m: MonsterState) -> bool:
            return m.distance <= HUNT_RANGE and self._hunt_would_close(snapshot, m)

        identities: dict[int, tuple[int, int, Position]] = {}
        for monster in hostiles:
            identity = self._hunt_target_identities.get(monster.index)
            if identity is None or identity[1] != monster.race_id:
                identity = (monster.index, monster.race_id, monster.position)
                self._hunt_target_identities[monster.index] = identity
            identities[monster.index] = identity
        if not allow_cooling:
            self._hunt_cooling_exempt_targets.update(identities.values())

        targets = [
            m for m in hostiles
            if easy(m) and identities[m.index] not in self._hunt_cooled_targets
        ]
        if not targets:
            return None
        cooled_now = False
        for monster in targets:
            identity = identities[monster.index]
            progress = self._hunt_progress.get(identity)
            if progress is None:
                progress = {
                    "steps": 0,
                    "best_distance": monster.distance,
                    "exp": player.exp,
                    "hp": monster.hp,
                    "decision": self._decision_sequence,
                }
                self._hunt_progress[identity] = progress
            elif progress["decision"] != self._decision_sequence:
                made_progress = (
                    monster.hp < progress["hp"]
                    or player.exp > progress["exp"]
                    or monster.distance < progress["best_distance"]
                )
                progress["steps"] = 0 if made_progress else progress["steps"] + 1
                progress["best_distance"] = min(
                    progress["best_distance"], monster.distance
                )
                progress["exp"] = player.exp
                progress["hp"] = monster.hp
                progress["decision"] = self._decision_sequence
            if (
                allow_cooling
                and identity not in self._hunt_cooling_exempt_targets
                and progress["steps"] >= HUNT_RANGE
            ):
                self._hunt_cooled_targets.add(identity)
                self._hunt_progress.pop(identity, None)
                cooled_now = True
        if cooled_now:
            self._pending_hunt_report = "hunt:abandoned-no-damage-no-closure"
            targets = [
                monster for monster in targets
                if identities[monster.index] not in self._hunt_cooled_targets
            ]
            if not targets:
                return None
        target = min(targets, key=lambda m: m.distance)
        step = self._nearest_goal_step(
            snapshot, lambda g: g.position.distance_to(target.position) <= 1
        )
        if step in self._engagement_avoid_cells:
            return None
        # For the town hold (S2a.1): the hostile this step closes on; the caller
        # that turns the step into its key names it as the decision's goal.
        self._hunt_step_target = (target.index, target.race_id)
        return step
