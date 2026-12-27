from __future__ import annotations
from hengbot.class_roles import plays_as_warrior
from hengbot import best_case_gear, equipment_target
from hengbot.item_identity import same_memory
from hengbot.item_reservation import reserved_item_command
from hengbot.town_pack_budget import incoming_slots, permits, pile_fits

from collections import deque
import json
from pathlib import Path

from hengbot.town_hold import (
    ENTRANCE_OWNERS as CLAIM_ENTRANCE_OWNERS,
    EXPLORE_GOAL_OWNERS as CLAIM_EXPLORE_GOAL_OWNERS,
    LOOT_OWNERS as CLAIM_LOOT_OWNERS,
)
from hengbot.town_arbiter import ClaimOwner, claims
from hengbot import finale_descent, home_full_dive, realm_spells, search_ban
from hengbot import full_pack_exchange, left_cells, loot_frontier, loot_walk, me_powers, sleeper_loot_block, sleeper_reach_memory, summoner_far_loot, walk_vetoes
from hengbot.baseitem_knowledge import item_base_cost
from hengbot.model import (
    PLAYER_CLASS_WARRIOR,
    STORE_ALCHEMIST,
    SV_ROD_IDENTIFY,
    SV_SCROLL_IDENTIFY,
    SV_SCROLL_STAR_IDENTIFY,
    SV_STAFF_IDENTIFY,
    TVAL_CHEST,
    TVAL_ROD,
    TVAL_SCROLL,
    TVAL_STAFF,
    InventoryItem,
    MonsterState,
    Position,
    Snapshot,
    StoreItem,
    item_requires_full_identification,
)
from hengbot.equipment_optimizer import average_hides_modifiers, awaits_identification
from hengbot.policy_constants import (
    CARDINAL_OFFSETS,
    CHEST_COLLECT_BUDGET,
    CHEST_DISARM_BUDGET,
    CHEST_DISARM_KEY,
    CHEST_DROP_KEY,
    CHEST_OPEN_BUDGET,
    CHEST_OPEN_KEY,
    CHEST_OPEN_MIN_HP_RATIO,
    CHEST_SEARCH_KEY,
    FULL_IDENTIFY_DISMISS_SUFFIX,
    FUNDRAISING_GOLD_TARGET,
    IDENTIFY_FAIL_LIMIT,
    IDENTIFY_PRESSURE_FREE_SLOTS,
    LOOT_DEFER_BLOCKERS,
    LOOT_THREAT_DAMAGE_RATIO,
    NEIGHBOR_OFFSETS,
    PACK_CAPACITY,
    PROBE_LIMIT,
    RANGED_MAX_DISTANCE,
    READ_KEY,
    REST_MACRO,
    STAFF_IDENTIFY_MIN_SUCCESS,
    STORE_RESTOCK_WAIT_TURNS,
    USE_STAFF_KEY,
    WAIT_KEY,
    ZAP_ROD_KEY,
    chest_search_presses,
)

# Game turns without a new unseen hit before retreat-side loot is eligible
# again. The 2026-10-06 23F capture had unseen hits 8-110 game turns apart,
# so the quiet window must exceed that gap or loot returns between hits.
UNSEEN_LOOT_QUIET_TURNS = 200
# Drops of a carried chest that never reached the game (the chest still carried
# after game time passed) before the chest is left in the pack on this floor.
CHEST_DROP_UNCONFIRMED_LIMIT = 3
# Waits ('5') for a known monster to leave the chest's square before the chest is
# abandoned like an exhausted budget.  cmd-open-close.cpp do_cmd_open/do_cmd_disarm
# turn a monster on the square into do_cmd_attack, which asks 「本当に攻撃しますか？」
# of a visible non-hostile one (n1-c life-216, Castle 64F, 2026-11-17 00:41).
CHEST_OCCUPANT_WAIT_LIMIT = 10
# What a chest press tells of its trap (owner 2026-11-26 「探す回数を増やし、外せない罠は開け
# ない」; src/player/player-move.cpp discover_hidden_things, src/action/open-close-execution.cpp
# exe_disarm_chest, src/effect/effect-item.cpp KILL_TRAP).  The disarm command is the one probe
# whose answer always names the state; the chest's phase counts keep what was read.
CHEST_TRAP_FOUND_TEXTS = (
    "箱に仕掛けられたトラップを発見した", "You have discovered a trap on the chest",
)
# The trap is gone or there never was one, the chest known: opening fires nothing.
CHEST_TRAP_CLEAR_TEXTS = (
    "箱に仕掛けられていたトラップを解除した", "You have disarmed the chest",
    "箱にはトラップが仕掛けられていない", "The chest is not trapped",
)
# The chest is not known (no trap found yet, or none to find): 「トラップが見あたらない。」.
CHEST_TRAP_UNSEEN_TEXTS = ("トラップが見あたらない", "I don't see any traps")


def _chest_message_seen(snapshot: Snapshot, texts: tuple[str, ...]) -> bool:
    return any(text in message for message in snapshot.messages for text in texts)


def _chest_search_presses(snapshot: Snapshot) -> int:
    """Searches of a chest from the board's skill_srh (search(): a tenth while hallucinating
    or unlit; the pipeline does not run blind or confused)."""
    skill = snapshot.player.search_skill
    if skill is not None and (snapshot.player.hallucinated or snapshot.light_radius == 0):
        skill //= 10
    return chest_search_presses(skill)


SOURCE_PROMPT = {
    USE_STAFF_KEY: ("どの杖を使いますか? ", "Use which staff? "),
    ZAP_ROD_KEY: ("どのロッドを振りますか? ", "Zap which rod? "),
    READ_KEY: ("どの巻物を読みますか? ", "Read which scroll? "),
}
IDENTIFY_ITEM_PROMPT = ("どのアイテムを鑑定しますか? ", "Identify which item? ")

PROTECTED_UNKNOWN_FEELINGS = frozenset(
    {"", "none", "good", "excellent", "special"}
)
from hengbot.quest_navigator import PICKUP_KEY


class IdentificationMixin:
    def _release_chest_left_by_jump(self, snapshot: Snapshot) -> None:
        """An opened chest the player was carried away from is no longer worked.

        Every board: a jump (two or more cells since the last board, a
        teleport) that lands the player farther from an opened chest than its
        contents can lie (Chest::open() -> drop_near(), radius three) ends
        the chest's claim, and the chest counts as processed: what it spilled
        is ordinary loot.  Kept, the claim walked back across the floor as
        ``chest:collect-contents`` only while no hostile was in view, and
        ordinary loot took every other board: n1-b life-332 (Angband 30F,
        11-07 00:42) read Teleportation beside the chest at (16,50), landed at
        (49,100), and a sleeping monster 39 cells away flipping in and out of
        view alternated the two owners at (30,81)/(29,80) until the loop
        detector stopped it."""
        chest = self._chest_position
        previous = self._last_position
        if (
            chest is None
            or previous is None
            or snapshot.in_town
            or self._chest_phase_counts.get("open", 0) <= 0
        ):
            return
        here = snapshot.player.position
        jumped = max(abs(here.y - previous.y), abs(here.x - previous.x)) >= 2
        if not jumped or here.distance_to(chest) <= 3:
            return
        self._processed_chest_positions.add(chest)
        self._chest_position = None
        self._chest_phase_counts = {}
        self._chest_collecting = False
        self._chest_preopen_objects = None

    @claims(ClaimOwner.FLOOR_LOOT)
    def _chest_processing_key(
        self,
        snapshot: Snapshot,
        hostiles: list[MonsterState],
        allowed_positions: set[Position] | None = None,
        preferred_position: Position | None = None,
    ) -> str | None:
        """User-specified chest pipeline: drop → step beside → s ×N → D ×N → o ×N.

        search() reveals an adjacent trapped chest at skill_srh% per press, so
        the chest is searched ``_chest_search_presses`` times (a trap found ends
        the searching).  Owner 2026-11-26 (n1-a life-538) 「探す回数を増やし、外せない
        罠は開けない」: the chest is opened only when a disarm press answered that
        its trap is gone or absent, or answered that no trap is known after every
        search found none (taken as untrapped); a found trap the disarm presses
        did not remove, or a press whose answer was not seen, leaves the chest
        shut.  A locked chest takes several picks.  Budget exhaustion abandons
        the chest (whatever spilled is normal loot)."""
        # Every walker's one veto (policy _walk_veto, owner 2026-11-09 「退却・逃げ・狩り以外を揃える」).
        walk_veto = self._walk_veto(snapshot)
        player = snapshot.player
        quest_profile = self.approved_quest_strategy(snapshot.floor_key[2])
        if hostiles or player.blind or player.confused:
            return None
        # A hostile it yields to stays one out of sight, at its last shown cell
        # (sleeper_reach_memory, owner 2026-11-09 「起きた敵も最後の位置を覚える」), as the
        # loot walk's block does: n1-c life-183 (Angband 49F, 2026-11-09 20:44-20:45) yielded
        # at [5,39] to a ネクサス・クイルスルグ (race 480) in view at [4,58], and one step out of
        # its sight at [4,38] walked '3' back toward the chest at [7,53], three loop stops.
        # On a quest floor too (owner 2026-11-09 「クエストの階にも当てる」, as 2026-11-03's
        # quest chest opened when it is safe).
        if sleeper_reach_memory.remembered(self, snapshot):
            return None
        floor_chests = [
            candidate.position
            for candidate in snapshot.grids.values()
            if candidate.known
            and candidate.object_count > 0
            and (
                TVAL_CHEST in candidate.object_tvals
                or (
                    allowed_positions is not None
                    and candidate.position in allowed_positions
                )
            )
            and candidate.position not in self._processed_chest_positions
            and (
                allowed_positions is None
                or candidate.position in allowed_positions
            )
        ]
        if self._chest_drop_origin is not None:
            nearby = [
                position
                for position in floor_chests
                if position.distance_to(self._chest_drop_origin) <= 3
            ]
            if nearby:
                self._chest_position = min(
                    nearby,
                    key=lambda position: (
                        player.position.distance_to(position), position.y, position.x
                    ),
                )
                self._chest_phase_counts = {}
                self._clear_chest_drop()
                self._chest_drop_unconfirmed = 0
                self._chest_preopen_objects = None
            else:
                carried_chest_count = sum(
                    self._is_processable_chest(item)
                    for item in snapshot.inventory
                )
                posted_chest_still_carried = (
                    carried_chest_count > 0
                    if self._chest_drop_chest_count is None
                    else carried_chest_count >= self._chest_drop_chest_count
                )
                posting = getattr(self, "_chest_drop_posting", None)
                if posted_chest_still_carried and posting is None:
                    # A drop restored without its posting record (an older
                    # checkpoint, a hand-set origin) dates from this board.
                    posting = (self._decision_sequence, snapshot.turn, None)
                    self._chest_drop_posting = posting
                if posted_chest_still_carried and snapshot.turn <= posting[1]:
                    # The drop command has not yet reached the next stable snapshot.
                    # Keep ownership only while the posted chest remains carried.
                    self.last_reason = "chest:await-drop"
                    return WAIT_KEY
                if posted_chest_still_carried:
                    # Game time passed since the drop board and the chest is still
                    # carried: the drop never reached the game (a later rung replaced
                    # the key, or the game refused it).  Waiting can never change
                    # that, so the claim ends here and the carried-chest branch below
                    # posts the drop again, at most CHEST_DROP_UNCONFIRMED_LIMIT times.
                    # n1-a life-526 (town, 2026-11-15 23:52-23:55): the recall's
                    # arrival board posted ``dq`` (chest:drop), periodic:character-dump
                    # replaced it, and chest:await-drop waited at [32,90] until the
                    # stall detector retired the character.
                    self._clear_chest_drop()
                    self._chest_drop_unconfirmed = (
                        getattr(self, "_chest_drop_unconfirmed", 0) + 1
                    )
                else:
                    self._chest_drop_unconfirmed = 0
                origin = self._chest_drop_origin
                origin_grid = snapshot.grids.get(origin)
                if player.position == origin or (
                    origin_grid is not None and origin_grid.object_count > 0
                ):
                    # Objects under the player are omitted from the visible
                    # tval list. Preserve the legacy underfoot fallback only
                    # when no displaced chest was actually observed.
                    self._chest_position = origin
                    self._chest_phase_counts = {}
                    self._chest_preopen_objects = None
                self._clear_chest_drop()
        if self._chest_position is not None:
            chest_pos = self._chest_position
            distance = player.position.distance_to(chest_pos)
            grid = snapshot.grids.get(chest_pos)
            counts = self._chest_phase_counts
            if counts.get("open", 0) == 0:
                # The answer of the previous search or disarm press is on this board.
                if counts.get("search", 0) > 0 and _chest_message_seen(
                        snapshot, CHEST_TRAP_FOUND_TEXTS):
                    counts["trap_found"] = 1
                if counts.get("disarm", 0) > 0:
                    if _chest_message_seen(snapshot, CHEST_TRAP_CLEAR_TEXTS):
                        counts["trap_clear"] = 1
                    elif _chest_message_seen(snapshot, CHEST_TRAP_UNSEEN_TEXTS):
                        counts["trap_unseen"] = 1
            if counts.get("open", 0) > 0:
                # Chest::open() calls drop_near() for every generated item.
                # Contents can therefore land anywhere within radius three,
                # not just on the original chest square (live Q34: three cells).
                contents = set()
                for candidate in snapshot.grids.values():
                    if (
                        not candidate.known
                        or candidate.object_count <= 0
                        or candidate.position.distance_to(chest_pos) > 3
                    ):
                        continue
                    non_chests = sum(
                        tval != TVAL_CHEST for tval in candidate.object_tvals
                    )
                    if self._chest_preopen_objects is None:
                        # Resume compatibility for an already-opened chest whose
                        # pre-open snapshot was owned by the previous process.
                        is_new_content = (
                            candidate.position != chest_pos
                            or candidate.object_count > 1
                            or non_chests > 0
                        )
                    else:
                        before_count, before_non_chests = (
                            self._chest_preopen_objects.get(
                                candidate.position, (0, 0)
                            )
                        )
                        is_new_content = (
                            candidate.object_count > before_count
                            or non_chests > before_non_chests
                        )
                    if is_new_content and not (
                        quest_profile is not None
                        and (candidate.position in self._deferred_loot
                             or self._floor_pile_is_junk(snapshot, candidate))
                    ):
                        contents.add(candidate.position)
                if contents:
                    self._chest_collecting = True
                    if counts.get("collect", 0) >= CHEST_COLLECT_BUDGET:
                        contents.clear()
                    else:
                        counts["collect"] = counts.get("collect", 0) + 1
                if contents:
                    here = snapshot.grids.get(player.position)
                    if player.position in contents and here is not None:
                        if not permits(snapshot, here.object_count):
                            return None
                        if quest_profile is not None:
                            pack_space = self._quest_sweep_pack_space_key(snapshot, here)
                            if pack_space is not None:
                                return pack_space
                            if TVAL_CHEST in here.object_tvals:
                                # The chooser rebuilds after each pick. Leave
                                # chests in place and cancel the remaining pick.
                                skipped = 0
                                picks = []
                                for tval in here.object_tvals:
                                    if tval == TVAL_CHEST:
                                        skipped += 1
                                    else:
                                        picks.append(chr(ord("a") + skipped))
                                selections = "".join(picks)
                                if selections:
                                    self.last_reason = "chest:collect-contents"
                                    return PICKUP_KEY + selections + "\x1b"
                        self.last_reason = "chest:collect-contents"
                        if here.object_count > 1:
                            return PICKUP_KEY + ("a" * here.object_count)
                        return PICKUP_KEY
                    # A pile the budget refuses is no collection goal, even
                    # where it is a sealed pocket's way out (floor_step_fits).
                    step = self._nearest_goal_step(
                        snapshot, lambda candidate: candidate.position in contents
                        and pile_fits(self, snapshot, candidate.position)
                    )
                    if step is not None:
                        self.last_reason = "chest:collect-contents"
                        return self._step_toward(snapshot, step)
                if self._chest_collecting:
                    self._processed_chest_positions.add(chest_pos)
                    self._chest_position = None
                    self._chest_phase_counts = {}
                    self._chest_collecting = False
                    self._chest_preopen_objects = None
                    return None
            if distance > 0 and grid is not None and grid.object_count == 0:
                # Opened and fully looted, or destroyed by its own trap.
                self._processed_chest_positions.add(chest_pos)
                self._chest_position = None
                self._chest_phase_counts = {}
                self._chest_collecting = False
                self._chest_preopen_objects = None
                return None
            if distance == 0:
                # An avoided step-off pick would re-run _step_toward's refusal
                # every decision from this same tile; abandon the chest (the
                # no-neighbour exit) rather than repeat it.
                neighbors = [
                    neighbor
                    for neighbor in self._walkable_neighbors(
                        snapshot, player.position
                    )
                    if neighbor not in walk_veto
                ]
                if not neighbors:
                    self._chest_position = None
                    self._chest_phase_counts = {}
                    self._chest_preopen_objects = None
                    return None
                self.last_reason = "chest:step-off"
                self._declare_reach(neighbors[0])
                return self._step_toward(snapshot, neighbors[0])
            if distance > 1:
                self._claim_target_capture = []
                try:
                    profile = quest_profile
                    navigator = self._quest_navigators.get(snapshot.floor_key[2])
                    if profile is not None and navigator is not None:
                        blocked = {Position(*p) for p in profile.engagement_plan.get("avoid_door_positions", ())}
                        final_door = profile.engagement_plan.get("final_door")
                        if final_door is not None:
                            blocked.discard(Position(*final_door))
                        blocked.update(walk_veto)
                        goals = {Position(y, x) for y, x in navigator.battlefield.terrain
                                 if Position(y, x).distance_to(chest_pos) == 1
                                 and navigator._static_walkable(Position(y, x))}
                        path = navigator._static_path(player.position, goals, blocked=blocked)
                        step = path[1] if len(path) > 1 else None
                    else:
                        step = self._nearest_goal_step(
                            snapshot,
                            lambda g: g.position != chest_pos
                            and g.position.distance_to(chest_pos) == 1,
                        )
                finally:
                    step_target = self._take_claim_target()
                if step is None:
                    self._chest_position = None
                    self._chest_phase_counts = {}
                    self._chest_preopen_objects = None
                    return None
                self.last_reason = "chest:approach"
                self._declare_reach(path[-1] if profile is not None and navigator is not None and path else step_target)
                return self._step_toward(snapshot, step)
            presses = _chest_search_presses(snapshot)
            if (not counts.get("trap_found") and not counts.get("trap_clear")
                    and counts.get("search", 0) < presses
                    and not search_ban.banned(snapshot)):
                counts["search"] = counts.get("search", 0) + 1
                self.last_reason = "chest:search"
                return CHEST_SEARCH_KEY
            direction = self._direction_key(player.position, chest_pos)
            if any(
                monster.position == chest_pos
                for monster in (*snapshot.visible_monsters, *snapshot.detected_monsters)
            ):
                # 'D'/'o' at a monster's square attack it instead (cmd-open-close.cpp:
                # 「モンスターが立ちふさがっている！」), and a visible non-hostile one makes
                # do_cmd_attack ask 「本当に攻撃しますか？」.  The hostile filter above passes
                # friends, so a friendly monster on the chest is waited out here.  n1-c
                # life-216 (Castle 64F, 2026-11-17 00:41) posted ``o8`` at a friendly
                # 大バシリスク standing on the chest at [9,118] and stopped at that question.
                if counts.get("occupied", 0) < CHEST_OCCUPANT_WAIT_LIMIT:
                    counts["occupied"] = counts.get("occupied", 0) + 1
                    self.last_reason = "chest:await-occupant"
                    return WAIT_KEY
                self._chest_position = None
                self._chest_phase_counts = {}
                self._chest_collecting = False
                self._chest_preopen_objects = None
                self._processed_chest_positions.add(chest_pos)
                return None
            # Owner 2026-11-26 「外せない罠は開けない」: open on a disarm press's answer only.
            openable = bool(counts.get("trap_clear")) or (
                bool(counts.get("trap_unseen"))
                and not counts.get("trap_found")
                and counts.get("search", 0) >= presses
            )
            if not openable and counts.get("disarm", 0) < CHEST_DISARM_BUDGET:
                # Class 16 aims an absorbed disarming power at the chest (me_powers).
                power = me_powers.power_key(self, snapshot, me_powers.TRAP, chest_pos)
                if power is not None:
                    return power
                counts["disarm"] = counts.get("disarm", 0) + 1
                self.last_reason = "chest:disarm"
                return CHEST_DISARM_KEY + direction
            if openable and counts.get("open", 0) < CHEST_OPEN_BUDGET:
                if counts.get("open", 0) == 0:
                    self._chest_preopen_objects = {
                        candidate.position: (
                            candidate.object_count,
                            sum(
                                tval != TVAL_CHEST
                                for tval in candidate.object_tvals
                            ),
                        )
                        for candidate in snapshot.grids.values()
                        if candidate.known
                        and candidate.object_count > 0
                        and candidate.position.distance_to(chest_pos) <= 3
                    }
                counts["open"] = counts.get("open", 0) + 1
                self.last_reason = "chest:open"
                return CHEST_OPEN_KEY + direction
            self._chest_position = None
            self._chest_phase_counts = {}
            self._chest_collecting = False
            self._chest_preopen_objects = None
            self._processed_chest_positions.add(chest_pos)
            return None
        if floor_chests:
            if player.hp < player.max_hp * CHEST_OPEN_MIN_HP_RATIO:
                # The game's rest ("R&": as needed, ended by any disturbance) instead of one
                # turn in place per decision while nothing hostile is in view.  n1-c life-251
                # 2026-12-27 14:21 (dungeon 14 49F, HP 646/821, a zombie's slow regeneration):
                # 154 single waits, 11 HP under the line, stopped as stall:chest:wait-health.
                self.last_reason = "chest:wait-health"
                return WAIT_KEY if snapshot.visible_monsters else REST_MACRO
            self._chest_position = min(
                floor_chests,
                key=lambda position: (
                    position.distance_to(preferred_position)
                    if preferred_position is not None else 0,
                    player.position.distance_to(position), position.y, position.x
                ),
            )
            self._chest_phase_counts = {}
            self._chest_preopen_objects = None
            return self._chest_processing_key(
                snapshot, hostiles, allowed_positions=allowed_positions,
                preferred_position=preferred_position,
            )
        chest = next(
            (it for it in snapshot.inventory if self._is_processable_chest(it)),
            None,
        )
        if chest is None:
            return None
        if getattr(self, "_chest_drop_unconfirmed", 0) >= CHEST_DROP_UNCONFIRMED_LIMIT:
            # The named end of the carried chest on this floor: its drop never
            # reached the game this many times.  The chest stays in the pack
            # (sale and disposal judge it like any other item); a new floor
            # resets the count (policy_observation).
            self._offer_execution_no_step(
                producer="identification", work_id="chest:drop",
                cause="chest-drop-unconfirmed-limit",
            )
            return None
        if player.hp < player.max_hp * CHEST_OPEN_MIN_HP_RATIO:
            # A chest trap can hurt; open on a healthy bar.
            return None
        if allowed_positions is not None and player.position not in allowed_positions:
            target = min(
                allowed_positions,
                key=lambda position: (
                    player.position.distance_to(position), position.y, position.x
                ),
            )
            profile = self.approved_quest_strategy(snapshot.floor_key[2])
            step = (
                self._quest_strategy_route_step(snapshot, profile, target)
                if profile is not None
                else None
            )
            if step is None:
                # A completed quest can be resumed with no in-memory record of
                # cleared fixed targets.  Its reviewed route may then reject
                # every path back to the chest's reserved square.  Waiting here
                # can never change that routing evidence, so process the carried
                # chest at the current safe, hostile-free position instead.
                self.last_reason = "chest:drop-unreachable-reserved"
                key = CHEST_DROP_KEY + chest.slot
                self._record_chest_drop(snapshot, key)
                return key
            self.last_reason = "chest:return-reserved-position"
            self._declare_reach(target)
            return self._step_toward(snapshot, step)
        here = snapshot.grids.get(player.position)
        if snapshot.in_town and here is not None and (
                here.store_number >= 0 or here.building_special >= 0 or here.has_entrance):
            # An entrance holds no object: the chest lands beside it and its
            # contents scatter onto the entrance's approach cells.  n1-b
            # life-370 (2026-11-12 02:19, the Outpost Home's three-cell
            # pocket) walled itself in with three piles that way.  The chest
            # waits for a board off the entrance.
            return None
        self.last_reason = "chest:drop"
        key = CHEST_DROP_KEY + chest.slot
        self._record_chest_drop(snapshot, key)
        return key

    def _record_chest_drop(self, snapshot: Snapshot, key: str) -> None:
        """Start the drop phase, bound to this decision's board and key.

        The record lets the await phase tell a drop still on its way from one
        that never reached the game (withdraw_unposted_chest_drop, and the
        game-turn test in _chest_processing_key)."""
        self._chest_drop_origin = snapshot.player.position
        self._chest_drop_chest_count = sum(
            self._is_processable_chest(item) for item in snapshot.inventory
        )
        self._chest_drop_posting = (self._decision_sequence, snapshot.turn, key)
        self._chest_phase_counts = {}
        self._chest_collecting = False
        self._chest_preopen_objects = None

    def _clear_chest_drop(self) -> None:
        self._chest_drop_origin = None
        self._chest_drop_chest_count = None
        self._chest_drop_posting = None

    def withdraw_unposted_chest_drop(self, decision_sequence: int) -> None:
        """A drop whose key a later rung replaced was never posted: forget it.

        Kept, the await phase would wait for a chest that can never leave the
        pack (n1-a life-526, periodic:character-dump over ``dq``)."""
        posting = getattr(self, "_chest_drop_posting", None)
        if posting is not None and posting[0] == decision_sequence:
            self._clear_chest_drop()

    def _pack_pressure_identify_key(self, snapshot: Snapshot) -> str | None:
        """Identify an unknown while the pack is filling, so the disposal/sale
        logic can judge it before it crowds out real loot.

        Dungeon-only (town has its own identify errands); mushrooms are shed, not
        identified. Uses the carried Staff of Identify / Rod / scroll on the first
        unaware, non-food item — command + source slot + target slot.
        """
        if snapshot.in_town:
            self._offer_execution_no_step(
                producer="identification", work_id="identify:pack-pressure",
                cause="town-identification-handled-elsewhere",
            )
            return None
        if PACK_CAPACITY - len(snapshot.inventory) > IDENTIFY_PRESSURE_FREE_SLOTS:
            self._offer_execution_no_step(
                producer="identification", work_id="identify:pack-pressure",
                cause="pack-pressure-absent",
            )
            return None
        return self._identify_carried_item_key(
            snapshot,
            # `aware` only means the base kind is recognized. Equipment can be
            # aware while this specific item is still unidentified (`known=False`),
            # as with the Leather Gloves that filled the live pack and triggered
            # Recall before their "average" pseudo-ID became disposable.
            lambda it: not it.known
            and not it.is_food
            and not self._is_ammunition(it)
            and self._item_signature(it) not in self._unidentifiable_sigs,
            "identify:pack-pressure",
        )

    def _identify_carried_item_key(
        self,
        snapshot: Snapshot,
        target_predicate,
        reason: str,
    ) -> str | None:
        """Compose identification while retaining each prompt-gated segment."""
        if not self._prompt_gated_posting:
            self._offer_execution_no_step(
                producer="identification", work_id="identify:carried",
                cause="prompt-gated-posting-unavailable",
            )
            return None
        power_target = self._first_item(snapshot, target_predicate)
        absorbed = self._absorbed_identify_key(snapshot, power_target, full=False)
        if absorbed is not None:
            self.last_reason = reason
            self._offer_execution(
                absorbed, producer="identification",
                work_id=f"identify:carried:{self._item_signature(power_target)}",
                next_step="identification.use-absorbed-power",
                expected_effect="carried-item-identified",
            )
            return absorbed
        source = self._carried_identification_source(snapshot, full=False)
        if source is None:
            self._offer_execution_no_step(
                producer="identification", work_id="identify:carried",
                cause="source-unavailable",
            )
            return None
        command, src = source
        if command == READ_KEY and not self._can_read_now(snapshot):
            # cmd-read.cpp do_cmd_read_scroll: cmd_limit_blind (blind or no
            # light) and cmd_limit_confused refuse the read with no turn spent
            # (action-limited.cpp 「目が見えない。」).  n1-a life-504 (2026-11-10,
            # 鉄獄24階): blind, the pack-pressure identify posted the refused
            # read fifteen times.  The staff and the rod (preferred above) have
            # no such refusal (cmd-usestaff.cpp, cmd-zaprod.cpp).
            self._offer_execution_no_step(
                producer="identification", work_id="identify:carried",
                cause="scroll-unreadable-now",
            )
            return None
        target = self._first_item(
            snapshot,
            lambda item: item.slot != src.slot and target_predicate(item),
        )
        if (target is not None and realm_spells.is_spell_means(src)
                and self._identify_spell_missed(snapshot, target)):
            # The retried 鑑定 retired on this floor or town visit: a carried staff or scroll.
            source = self._carried_identification_source(snapshot, full=False)
            command, src = source if source is not None else (None, None)
            target = None if src is None else self._first_item(
                snapshot,
                lambda item: item.slot != src.slot and target_predicate(item),
            )
        if target is None:
            self._offer_execution_no_step(
                producer="identification", work_id="identify:carried",
                cause="target-unavailable" if src is not None else "source-unavailable",
            )
            return None
        # Verify the previous attempt landed: if the pack's unknown count is
        # unchanged when the same target comes up again, the device use did not
        # take (a stalled prompt), so after a few tries abandon this target rather
        # than looping on it forever.  A 鑑定 keeps its own count (``_identify_spell_missed``).
        unknown_count = sum(
            1 for it in snapshot.inventory if not it.known and not it.is_food
        )
        watch = (self._item_signature(target), unknown_count)
        if realm_spells.is_spell_means(src):
            pass
        elif watch == self._identify_watch:
            self._identify_fail_streak += 1
            if self._identify_fail_streak >= IDENTIFY_FAIL_LIMIT:
                self._unidentifiable_sigs.add(self._item_signature(target))
                self._identify_watch = None
                self._identify_fail_streak = 0
                self._offer_execution_no_step(
                    producer="identification", work_id="identify:carried",
                    cause="identification-stalled",
                )
                return None
        else:
            self._identify_watch = watch
            self._identify_fail_streak = 0
        if realm_spells.is_spell_means(src):
            # A caster's 鑑定 (realm_spells): m + book + letter + the target, each question answered
            # at its own prompt by realm_spells_input (no staged chain of a scroll's prompts).
            key = self._read_key(snapshot, src, target.slot)
            self.last_reason = reason
            self._offer_execution(
                key, producer="identification",
                work_id=f"identify:carried:{self._item_signature(target)}",
                next_step="identification.use-carried-source",
                arguments=(self._item_signature(src), self._item_signature(target)),
                expected_effect="carried-item-identified",
            )
            return key
        key = (
            self._read_key(snapshot, src, target.slot)
            if command == READ_KEY
            else reserved_item_command(self, snapshot, command, src, suffix=target.slot)
        )
        if key is None or len(key) != 3:
            self._offer_execution_no_step(
                producer="identification", work_id="identify:carried",
                cause="source-command-shape-invalid",
            )
            return None
        self.last_reason = reason
        self._staged_prompt_chain = {
            "owner": reason,
            "key": key,
            "sequence": self._decision_sequence,
            "turn": snapshot.turn,
            "gates": (
                (1, SOURCE_PROMPT[command]),
                (2, IDENTIFY_ITEM_PROMPT),
            ),
        }
        self._declare_non_discardable()
        self._offer_execution(
            key, producer="identification",
            work_id=f"identify:carried:{self._item_signature(target)}",
            next_step="identification.use-carried-source",
            arguments=(self._item_signature(src), self._item_signature(target)),
            expected_effect="carried-item-identified",
        )
        return key

    def _dungeon_equipment_identify_key(
        self,
        snapshot: Snapshot,
        physical_hostiles: list[MonsterState],
    ) -> str | None:
        player = snapshot.player
        if (
            snapshot.in_town
            or physical_hostiles
            or player.blind
            or player.confused
            or player.stunned
            or self._escape_state.owner is not None
        ):
            self._offer_execution_no_step(
                producer="identification", work_id="identify:dungeon-equipment",
                cause="dungeon-identification-context-unavailable",
            )
            return None
        from hengbot.me_staff_sequence import identify_power_available
        source = self._carried_identification_source(snapshot, full=False)
        if identify_power_available(self, snapshot):
            source = ("absorbed-power", None)
        if source is None or (source[0] == READ_KEY and self._is_dark(snapshot)):
            self._offer_execution_no_step(
                producer="identification", work_id="identify:dungeon-equipment",
                cause="reliable-source-unavailable",
            )
            return None
        return self._identify_carried_item_key(
            snapshot,
            lambda item: (
                item.is_equipment
                and self._identification_flow_candidate(item)
                and not item.known
                and item.pseudo_feeling not in {"broken", "cursed", "terrible", "worthless"}
                and self._item_signature(item) not in self._unidentifiable_sigs
                and self._item_signature(item)
                not in self._town_unidentifiable_carried_sigs
            ),
            "identify:dungeon-equipment",
        )

    def _full_pack_destroy_key(self, snapshot: Snapshot) -> str | None:
        """Destroy one disposable item to free a pack slot, verifying progress.

        The previous attempt is watched: if the pack is unchanged when the same
        item comes up for destruction again, the destroy did not take (the game
        refused it, or the keys stalled), so after DESTROY_FAIL_LIMIT tries the
        item is marked undestroyable and skipped. When nothing destroyable is
        left we return None and let the caller fall through to the return-to-town
        path (a full pack already triggers _should_start_town_return), which
        stops the bot collecting more loot it cannot carry.
        """
        return self._verified_destroy_key(
            snapshot,
            self._find_disposable_item,
            "inventory:destroy-disposable-item",
        )

    def _worthless_junk_destroy_key(self, snapshot: Snapshot) -> str | None:
        """Destroy carried worthless remains/junk before the town return (#70)."""
        if self._find_worthless_junk(snapshot) is None:
            return None
        return self._verified_destroy_key(
            snapshot,
            self._find_worthless_junk,
            "inventory:destroy-worthless-junk",
        )

    @claims(ClaimOwner.FLOOR_LOOT)
    def _full_pack_loot_triage_key(self, snapshot: Snapshot) -> str | None:
        """Identify and exchange valuable guardian loot before permitting return."""
        destroy = self._full_pack_destroy_key(snapshot)
        if destroy is not None:
            return destroy
        identify = self._pack_pressure_identify_key(snapshot)
        if identify is not None:
            return identify

        if self._look_floor_key != snapshot.floor_key:
            self._look_floor_items.clear()
            self._look_floor_object_counts.clear()
            self._look_probe_inflight = False
        loot_positions = {
            grid.position
            for grid in snapshot.grids.values()
            if grid.object_count > 0 and grid.position not in self._deferred_loot
        }
        if not loot_positions:
            return None
        if self._look_probe_inflight:
            self._look_probe_inflight = False
        if self._look_floor_key != snapshot.floor_key:
            return self._look_probe_key(snapshot)
        live_counts = {
            position: snapshot.grids[position].object_count
            for position in loot_positions
        }
        cached_counts = {
            position: self._look_floor_object_counts.get(position, live_counts[position])
            for position in loot_positions
        }
        if live_counts != cached_counts:
            # A pickup can leave a non-empty pile whose old identities still
            # look usable. Invalidate all identities and make one fresh probe;
            # the recorded counts prevent a missing response from re-probing.
            return self._look_probe_key(snapshot)

        for position in sorted(
            loot_positions,
            key=lambda candidate: snapshot.player.position.distance_to(candidate),
        ):
            for floor_item in self._look_floor_items.get(position, ()):
                if item_base_cost(
                    floor_item, self._baseitem_costs
                ) is None and self._floor_item_identifiable_at(
                    snapshot, position, floor_item
                ):
                    if position == snapshot.player.position:
                        identify = self._floor_item_identify_key(snapshot, floor_item)
                        if identify is not None:
                            return identify
                    else:
                        step = self._nearest_goal_step(
                            snapshot, lambda grid, target=position: grid.position == target
                        )
                        if step is not None:
                            self.last_reason = "loot:seek-unidentified-floor-item"
                            self._declare_reach(position)
                            return self._step_toward(snapshot, step)

        carried = self._cheapest_exchange_item(snapshot)
        if carried is None:
            return None
        carried_cost = item_base_cost(carried, self._baseitem_costs)
        floor_costs = [
            item_base_cost(item, self._baseitem_costs)
            for position in loot_positions
            for item in self._look_floor_items.get(position, ())
        ]
        if carried_cost is None or not any(
            cost is not None and cost > carried_cost for cost in floor_costs
        ):
            return None
        return self._verified_destroy_key(
            snapshot,
            lambda current, selected=carried: (
                selected
                if self._item_signature(selected) not in self._undestroyable_sigs
                and self._entire_stack_is_surplus(current, selected)
                else None
            ),
            "inventory:exchange-cheapest-surplus",
        )

    def _defer_unavailable_equipment_full_identification(self, snapshot: Snapshot) -> bool:
        """Exclude an equipment candidate once this visit proves its source absent.

        User 2026-09-02: unavailable identification excludes the candidate,
        rather than requiring an income run or restock wait before departure.
        Unknown shelves and a source still held at Home retain their owner.
        """
        signature = self._identification_candidate
        if (
            not snapshot.in_town
            or self._identification_need != "full"
            or signature is None
            or self._home_pending_item is not None
            or self._identification_source_obtainability(snapshot, full=True)
            != "unavailable"
            or not any(
                owned.origin in {"home", "pack"}
                and self._item_signature(owned.item) == signature
                and owned.identification_incomplete
                for owned in self._equipment_catalog.items
            )
            or (
                self._home_knowledge_current
                and any(
                    item.tval == TVAL_SCROLL
                    and item.sval == SV_SCROLL_STAR_IDENTIFY
                    and item.count > 0
                    for item in self._home_knowledge_items[
                        :self._home_knowledge_valid_before
                    ]
                )
            )
        ):
            return False
        self._defer_full_identification(signature)
        self._release_stale_home_candidate_waiting(snapshot)
        return True

    def _release_vanished_identification_candidate(self, snapshot: Snapshot) -> None:
        """Drop the identify request whose candidate no longer exists.

        The candidate can leave without being identified (the game destroys a
        pseudo-felt {壊れている} item, or the bot sold or dropped it).  With
        neither the pack, the equipment nor the current Home list holding it,
        no owner can serve the request; the latched need would otherwise fail
        departure for good (n1-a life-466 2026-11-02 23:18).
        """
        signature = self._identification_candidate
        if (
            signature is None
            or self._home_pending_item is not None
            or not self._home_knowledge_current
        ):
            return
        held = (
            *snapshot.inventory, *snapshot.equipment,
            *self._home_knowledge_items[:self._home_knowledge_valid_before],
        )
        if any(self._item_signature(item) == signature for item in held):
            return
        self._release_identification_source_reservation(signature)
        self._identification_candidate = None
        self._identification_need = None
        self._release_stale_home_candidate_waiting(snapshot)

    def _end_visit_identification_requests(self) -> None:
        """Release the identify request of the candidates a new visit ends.

        The candidates end with their visit (``TownVisit.begin``).  The
        request they hold (the need and the source reserved for them) has no
        owner left once they are gone; a latched request whose candidate is
        gone failed departure for good (n1-a life-466 2026-11-02 23:18, the
        robe destroyed on the trip).  A pending Home item owns its own
        request, as in ``_release_vanished_identification_candidate``.
        """
        ended = [signature for signature in (
            self._identification_candidate, self._device_identification_candidate)
            if signature is not None]
        if not ended or self._home_pending_item is not None:
            return
        for signature in ended:
            self._release_identification_source_reservation(signature)
        self._identification_need = None

    def _full_identification_purchase_wanted(self) -> bool:
        """Retry excluded full-identify candidates on any observed stocked shop."""
        return self._identification_need == "full" or any(
            owned.identification_incomplete
            and self._item_signature(owned.item) in self._unbuyable_full_identify_sigs
            for owned in self._equipment_catalog.items
        )

    def _identification_need_unsatisfiable(self, snapshot: Snapshot) -> bool:
        """Whether a pending identify errand cannot advance this town visit.

        Mirrors the store-needs logic (which adds no store in exactly this case):
        no identify source is carried or buyable because the Alchemist was
        already tried and holds none. A pending withdrawal of the identification
        target is not a source: until a usable source is carried, that withdrawal
        cannot execute and must not keep the incomplete-catalog escape valve shut.
        When an item needs *Identify* the town cannot supply, the need would
        otherwise stay set forever and keep the escape valve shut.
        """
        if self._identification_need is None:
            return False
        source = self._carried_identification_source(
            snapshot,
            full=self._identification_need == "full"
        )
        if source is not None:
            return False
        if (
            self._identification_need != "full"
            and STORE_ALCHEMIST not in self._town_store_attempted
        ):
            return False
        return True

    def _identification_need_actionable(self, snapshot: Snapshot) -> bool:
        """Return whether the current visit can compose the identify errand."""
        if self._identification_need is None:
            return False
        source = self._carried_identification_source(
            snapshot,
            full=self._identification_need == "full"
        )
        if source is not None:
            return True
        refusal = self._shop_selector_diagnostics.get("composition_refusal")
        refusal_sequence = self._shop_selector_diagnostics.get(
            "composition_refusal_sequence"
        )
        if refusal is not None and refusal_sequence == self._decision_sequence:
            return False
        return (
            self._identification_need != "full"
            and STORE_ALCHEMIST not in self._town_store_attempted
        )

    def _defer_identification_candidate(
        self, signature: tuple[str, int, int], home_site: str
    ) -> None:
        """Defer an identification candidate this town visit cannot serve.

        A carried candidate (pack or worn) joins the visit's unidentifiable
        carried set, which every in-town observation keeps; a Home deferral
        of a carried item is released by the next board's carried-catalog
        refresh (``_refresh_carried_equipment_catalog``), so the refused
        worn-item identification asked for the source again on every board
        and the need hid every later town need from the router (n1-a
        life-468 07:26, n1-b life-302 07:32: the town end stopped under
        identify_staff_ready with the Magic shop and Black Market unvisited).
        Anything else is deferred at Home under ``home_site``.
        """
        carried = any(
            owned.origin in {"pack", "equipped"}
            and self._item_signature(owned.item) == signature
            for owned in self._equipment_catalog.items
        )
        if carried:
            self._town_unidentifiable_carried_sigs.add(signature)
            equipment_target.clear_loadout_target(self)
        else:
            self._defer_home_item(signature, home_site)

    def _identification_flow_candidate(
        self, item: InventoryItem | StoreItem,
    ) -> bool:
        """Return whether the town identification scan should own an item."""
        return (
            item.is_equipment
            and (
                (
                    item.known
                    and not item.fully_known
                    and not best_case_gear.sold_unread(self, item)
                    and (
                        item.is_cursed
                        or item_requires_full_identification(item)
                    )
                )
                # Unknown, unless {average} already told what Identify would
                # (owner 2026-11-06: jewellery and unaware kinds are identified
                # even when sensed {average}, worn or carried).
                or awaits_identification(item)
            )
        )

    def _worn_identification_source_missing(self, target, signature) -> None:
        """No source for a worn item: ask for one, or set out as it is worn.

        Once the Alchemist was tried, *Identify* work and sensed jewellery
        (``average_hides_modifiers``; only the C screen waits for it) are
        deferred for the visit; the need would hide every later town need.
        """
        tried = STORE_ALCHEMIST in self._town_store_attempted
        full = target is not None and target.known
        if full and tried:
            self._defer_full_identification(signature)
        elif tried and target is not None and average_hides_modifiers(target):
            self._defer_identification_candidate(signature, "worn-jewellery-source-unavailable")
            self._identification_candidate = None
            self._identification_need = None
        else:
            self._identification_candidate = signature
            self._request_identification("full" if full else "normal")

    def _identification_waiting_item(self, item: InventoryItem | StoreItem) -> bool:
        """Carried work that waits for an identification source.

        Equipment of the identification flow, and an unknown rod, wand or
        staff (the device consumers of plain Identify,
        ``_normal_identification_flow_candidate``).  Owner 2026-11-01: devices
        waiting for identification are shelved at Home like equipment
        (「魔法道具も自宅に預ける」, extending 10-31 「鑑定待ちの装備は自宅に
        預け極力持ち歩かない」).  A known device (food, absorption) never waits.
        An unaware potion or scroll waits the same way (owner 2026-11-15,
        ``_unaware_consumable_awaits_identification``).
        """
        return self._identification_flow_candidate(item) or (
            not item.is_equipment and self._normal_identification_flow_candidate(item))

    def _device_identification_target(self, snapshot: Snapshot):
        """The carried non-equipment item ``_town_device_processing_key``
        identifies: an unknown device, or an unaware potion or scroll a
        carried means identifies now (owner 2026-11-15)."""
        return self._first_item(
            snapshot,
            lambda item: self._normal_identification_flow_candidate(item)
            and not item.is_equipment
            and self._item_signature(item) not in self._deferred_device_items
            and (not self._unaware_consumable_awaits_identification(item)
                 or self._unaware_consumable_identifiable_now(snapshot, item)),
        )

    def _unaware_consumable_identifiable_now(self, snapshot: Snapshot, item) -> bool:
        """A carried means identifies this unaware potion or scroll now.

        The one answer of the town device processor, the waiting deposit and
        the Home junk sweep (item_fate.sweep_identify_ware): the absorbed
        Identify, a carried Identify staff, rod or scroll
        (``item_fate.can_identify_now``, what ``_carried_identify_command``
        composes), unless that command's failure watch gave the kind up.
        Owner 2026-11-15: with no means it is never bought for, sold or tried.
        """
        from hengbot import item_fate
        return (self._item_signature(item) not in self._unidentifiable_sigs
                and item_fate.can_identify_now(self, snapshot, item))

    @staticmethod
    def _equip_blocked_by_identification(
        item: InventoryItem | StoreItem,
    ) -> bool:
        """Return whether identify-first forbids equipping this item."""
        return item.is_equipment and (not item.known or item.is_cursed)

    def _disposal_protected_by_identification(
        self, item: InventoryItem | StoreItem,
    ) -> bool:
        """Protect promising unknown or full-identification-pending items (but not a piece whose
        best case is sold all the same: best_case_gear ``sold_unread``)."""
        if not item.known:
            return item.pseudo_feeling in PROTECTED_UNKNOWN_FEELINGS
        return (
            not item.fully_known
            and not item.is_cursed
            and item_requires_full_identification(item)
            and not best_case_gear.sold_unread(self, item)
        )

    def _identification_flow_owns(
        self, item: InventoryItem | StoreItem
    ) -> bool:
        signature = self._item_signature(item)
        from hengbot import me_powerful_activation
        return (
            self._identification_flow_candidate(item)
            or same_memory(signature, self._home_pending_item)
            or signature in self._home_pending_batch
            # A Magic-Eater's Home take waiting for its spare *Identify*.
            or me_powerful_activation.awaits_identify(self, item)
        )

    def _find_identification_source(
        self,
        snapshot: Snapshot,
        *,
        full: bool,
        reliable_only: bool = False,
        reservation_target: tuple[str, int, int] | None = None,
    ) -> tuple[str, InventoryItem] | None:
        self._bind_identification_source_reservation(snapshot)

        def available(item: InventoryItem) -> bool:
            if (
                item.tval == TVAL_STAFF
                and item.count > 1
                and len(snapshot.inventory) >= PACK_CAPACITY
            ):
                # Hengband un-stacks a used staff into a fresh inventory slot.
                # With no free slot that transient item overflows to the floor.
                return False
            reservation = self._identification_source_reservation
            if reservation is None or reservation.get("state") == "awaiting-source":
                return True
            if reservation_target == reservation.get("target"):
                return True
            source = reservation.get("source")
            if not isinstance(source, dict):
                return True
            if tuple(source.get("signature", ())) != self._item_signature(item):
                return True
            return self._identification_source_units(item) > 1

        if not full:
            # Supervisor 2026-11-27: a caster's 鑑定 is tried first where a failure only costs its
            # mana and a turn (realm_spells.identify_retry_means: the town, or no hostile in view
            # or sensed), down to IDENTIFY_SPELL_MIN_SUCCESS; a carried staff is its backup.
            spell = realm_spells.identify_retry_means(self, snapshot)
            if spell is not None:
                return READ_KEY, spell
            if not reliable_only:
                staff = self._first_item(
                    snapshot,
                    lambda it: it.tval == TVAL_STAFF
                    and it.aware
                    and it.sval == SV_STAFF_IDENTIFY
                    and it.known
                    and it.charges > 0
                    and available(it),
                )
                if staff is not None:
                    return USE_STAFF_KEY, staff
                rod = self._first_item(
                    snapshot,
                    lambda it: it.tval == TVAL_ROD
                    and it.aware
                    and it.sval == SV_ROD_IDENTIFY
                    and it.known
                    and not it.charging
                    and available(it),
                )
                if rod is not None:
                    return ZAP_ROD_KEY, rod
            scroll = self._first_item(
                snapshot,
                lambda it: it.is_scroll
                and it.aware
                and it.sval == SV_SCROLL_IDENTIFY
                and available(it),
            )
            if scroll is not None:
                return READ_KEY, scroll
            # Owner 2026-11-26 「盗賊は魔法を使える」: a caster's 鑑定 (realm_spells), read as the
            # scroll it stands in for (policy._read_key casts it).
            spell = realm_spells.identify_means(self, snapshot, full=False)
            if spell is not None:
                return READ_KEY, spell
            return None

        scroll = self._first_item(
            snapshot,
            lambda it: it.is_scroll
            and it.aware
            and it.sval == SV_SCROLL_STAR_IDENTIFY
            and available(it),
        )
        if scroll is not None:
            return READ_KEY, scroll
        # A caster's 真・鑑定 (realm_spells), as the *Identify* scroll.
        spell = realm_spells.identify_means(self, snapshot, full=True)
        if spell is not None:
            return READ_KEY, spell
        return None

    def _identification_need_met_now(self, snapshot: Snapshot, item) -> bool:
        """The one answer to "can this item's identification need be met now": an unknown item
        needs the normal identification, a known one not fully known the full *Identify*
        (``_carried_identify_command``'s ``full=target.known``); met by a carried source of that
        tier (``_carried_identification_source``) or, for the normal tier, the absorbed Identify
        (me_staff_sequence ``identify_power_available``).

        Supervisor 2026-12-20 (n1a-550-home-relief-1220): n1-a life-550 2026-12-20 00:54-01:02,
        Home 240 of 240, Identify staffs carried but no *Identify* scroll: the full-Home relief
        picked the carried known egos ((聖戦者)カタナ, オログの危ない水着, ...) to identify on the
        normal source alone, then skipped each for want of *Identify*
        (home:full-skip:identification-source-unavailable, 17 times) until the visit stopped on
        town:blocked:stage-deadline:home."""
        full = bool(getattr(item, "known", False))
        if self._carried_identification_source(snapshot, full=full) is not None:
            return True
        if full:
            return False
        from hengbot.me_staff_sequence import identify_power_available
        return identify_power_available(self, snapshot)

    def _carried_identification_source(
        self, snapshot: Snapshot, *, full: bool,
        reservation_target: tuple[str, int, int] | None = None,
    ) -> tuple[str, InventoryItem] | None:
        """The one answer to "is there a carried identification source" (MAINTAINABILITY.md 3).

        Every reader asks here: the worn, carried and device identification
        (their bodies and their terminal admissions), the purchases, the town
        plan, the Home takes and the departure's identification wait.  A staff
        whose modelled rate misses STAFF_IDENTIFY_MIN_SUCCESS is no source: its
        command is never composed, so nothing else may wait for it.  Above it a
        staff or rod serves a worn or device target as it serves a carried one:
        the executor answers the source and the target each at its own observed
        prompt (observed_input ``identify:*``), so a failed use leaves no target
        key on the town map.  n1-a life-550 2026-12-16 11:24 (decisions
        52208-52230): 「記憶が薄れてしまった。」 left the bow, both rings, the amulet
        and the *Destruction* staff unknown; two Identify staffs (20 charges)
        identified the carried ring, and the worn and device identification,
        asking a scroll-only source, refused them as no-identification-source.
        """
        return self._find_identification_source(
            snapshot, full=full,
            reliable_only=(
                self._identify_staff_success_rate(snapshot) < STAFF_IDENTIFY_MIN_SUCCESS
            ),
            reservation_target=reservation_target,
        )

    @staticmethod
    def _identification_source_units(item: InventoryItem) -> int:
        if item.tval == TVAL_STAFF:
            return item.charges
        return item.count

    def _identification_source_items(
        self, snapshot: Snapshot, *, full: bool
    ) -> list[InventoryItem]:
        if full:
            return [
                item
                for item in snapshot.inventory
                if item.is_scroll
                and item.aware
                and item.sval == SV_SCROLL_STAR_IDENTIFY
            ]
        return [
            item
            for item in snapshot.inventory
            if item.is_scroll
            and item.aware
            and item.sval == SV_SCROLL_IDENTIFY
        ]

    def _bind_identification_source_reservation(self, snapshot: Snapshot) -> None:
        reservation = self._identification_source_reservation
        if reservation is None or reservation.get("state") != "awaiting-source":
            return
        full = reservation.get("kind") == "full"
        baseline = reservation.get("baseline")
        if not isinstance(baseline, dict):
            baseline = {}
        current: dict[tuple[str, int, int], int] = {}
        items = self._identification_source_items(snapshot, full=full)
        for item in items:
            signature = self._item_signature(item)
            current[signature] = (
                current.get(signature, 0) + self._identification_source_units(item)
            )
        acquired = next(
            (
                item
                for item in items
                if current[self._item_signature(item)]
                > baseline.get(self._item_signature(item), 0)
            ),
            None,
        )
        if acquired is None:
            return
        reservation["source"] = {
            "signature": self._item_signature(acquired),
            "slot": acquired.slot,
        }
        reservation["state"] = "acquired"

    def _identify_spell_missed(self, snapshot: Snapshot, target: InventoryItem) -> bool:
        """Count a retried 鑑定 that did not land on ``target``; True once it is retired.

        The same target coming up again with the pack's unknown count unchanged is a cast that
        failed (「呪文をうまく唱えられなかった！」).  Supervisor 2026-11-27: after
        IDENTIFY_SPELL_RETRY_LIMIT such casts in a row the spell is retired on this floor or town
        visit (realm_spells ``retire_identify_spell``) and a carried staff or scroll answers; the
        target is not given up as the device watch gives it up (IDENTIFY_FAIL_LIMIT).
        """
        if realm_spells.identify_spell_retired(self, snapshot):
            return True
        unknown_count = sum(1 for it in snapshot.inventory if not it.known and not it.is_food)
        watch = (self._item_signature(target), unknown_count)
        sequence = self._decision_sequence
        previous, streak, counted = getattr(self, "_identify_spell_watch", None) or (None, 0, None)
        if counted == sequence and previous == watch:
            # Asked again within one decision (a predicate composes the same command): one count.
            return False
        streak = streak + 1 if previous == watch else 0
        if streak >= realm_spells.IDENTIFY_SPELL_RETRY_LIMIT:
            realm_spells.retire_identify_spell(self, snapshot)
            self._identify_spell_watch = None
            return True
        self._identify_spell_watch = (watch, streak, sequence)
        return False

    def _identification_source_obtainability(
        self, snapshot: Snapshot, *, full: bool, within_pack_budget: bool = False
    ) -> str:
        """Return ``available``, ``unavailable``, or ``unknown`` for this visit.

        A carried usable source is authoritative.  Negative shelf evidence is
        usable only when the Alchemist page was observed in the current town
        visit, for the current town, and no later than this snapshot.  Older
        checkpoints and pages retained across travel are therefore unknown.
        With ``within_pack_budget`` a shelf scroll the town pack budget refuses
        to carry (town_pack_budget.permits) is not obtainable either.
        """
        if self._carried_identification_source(
            snapshot,
            full=full
        ) is not None:
            return "available"
        observation = self._town_supplier_stock_observations.get(STORE_ALCHEMIST)
        page = self._town_supplier_stock.get(STORE_ALCHEMIST)
        if (
            observation is None
            or page is None
            or observation[0] != self._effective_town_id(snapshot)
            or observation[1] > snapshot.turn
            or snapshot.turn - observation[1] >= STORE_RESTOCK_WAIT_TURNS
        ):
            return "unknown"
        wanted_sval = SV_SCROLL_STAR_IDENTIFY if full else SV_SCROLL_IDENTIFY
        return (
            "available"
            if any(
                item.tval == TVAL_SCROLL
                and item.sval == wanted_sval
                and item.price <= snapshot.player.gold
                and (not within_pack_budget
                     or permits(snapshot, incoming_slots(snapshot, item, 1)))
                for item in page.items
            )
            else "unavailable"
        )

    def _absorbed_identify_key(
        self, snapshot: Snapshot, target: InventoryItem | None, *, full: bool,
    ) -> str | None:
        """Class 16's absorbed Identify power serves what a staff would.

        Owner 2026-10-30: 「以降、鑑定と財宝感知は取り込みで賄う」.  The same
        unknown-count watch as a staff abandons a target whose use never lands.
        """
        from hengbot.me_staff_sequence import identify_power_command

        if target is None:
            return None
        key = identify_power_command(self, snapshot, target, full=full)
        if key is None:
            return None
        unknown_count = sum(
            1 for it in snapshot.inventory if not it.known and not it.is_food
        )
        watch = (self._item_signature(target), unknown_count)
        if watch == self._identify_watch:
            self._identify_fail_streak += 1
            if self._identify_fail_streak >= IDENTIFY_FAIL_LIMIT:
                self._unidentifiable_sigs.add(self._item_signature(target))
                self._identify_watch = None
                self._identify_fail_streak = 0
                return None
        else:
            self._identify_watch = watch
            self._identify_fail_streak = 0
        return key

    def _carried_identify_command(
        self,
        snapshot: Snapshot,
        target: InventoryItem,
        *,
        full: bool,
        reservation_target: tuple[str, int, int] | None = None,
    ) -> str | None:
        """Key that identifies a non-worn carried item, or None if none is usable.

        The carried Staff of Identify is only allowed when its modelled success
        rate clears STAFF_IDENTIFY_MIN_SUCCESS; below that only a reliable
        scroll is accepted. Normal answers are gated even above that rate:
        a staff can still fail without opening the target chooser. A full
        *Identify* always needs a scroll regardless. A device
        that repeatedly fails to land (unknown count unchanged) is abandoned via
        _unidentifiable_sigs so it cannot loop.
        """
        absorbed = self._absorbed_identify_key(snapshot, target, full=full)
        if absorbed is not None:
            return absorbed
        source = self._carried_identification_source(
            snapshot, full=full, reservation_target=reservation_target,
        )
        if source is None:
            return None
        command, source_item = source
        if realm_spells.is_spell_means(source_item) and self._identify_spell_missed(snapshot, target):
            # The retried 鑑定 retired on this floor or town visit: a carried staff or scroll.
            source = self._carried_identification_source(
                snapshot, full=full, reservation_target=reservation_target,
            )
            if source is None:
                return None
            command, source_item = source
        if command in (USE_STAFF_KEY, ZAP_ROD_KEY):
            unknown_count = sum(
                1 for it in snapshot.inventory if not it.known and not it.is_food
            )
            watch = (self._item_signature(target), unknown_count)
            if watch == self._identify_watch:
                self._identify_fail_streak += 1
                if self._identify_fail_streak >= IDENTIFY_FAIL_LIMIT:
                    self._unidentifiable_sigs.add(self._item_signature(target))
                    self._identify_watch = None
                    self._identify_fail_streak = 0
                    return None
            else:
                self._identify_watch = watch
                self._identify_fail_streak = 0
        if realm_spells.is_spell_means(source_item):
            # A caster's 鑑定 / 真・鑑定 (realm_spells): realm_spells_input answers the book, the
            # spell, the item and *Identify*'s pages at their own prompts.
            return self._read_key(snapshot, source_item, target.slot)
        key = (
            command
            + source_item.slot
            + target.slot
            + (FULL_IDENTIFY_DISMISS_SUFFIX if full else "")
        )
        if not full:
            # A device may fail without opening the target chooser. Never
            # queue that target as a command; each answer owns its prompt.
            self._staged_prompt_chain = {
                "owner": "identify:normal", "key": key,
                "sequence": self._decision_sequence, "turn": snapshot.turn,
                "gates": ((1, SOURCE_PROMPT[command]), (2, IDENTIFY_ITEM_PROMPT)),
            }
            self._declare_non_discardable()
        return key

    def _identification_deadlock_recoverable(self, snapshot: Snapshot) -> bool:
        """A pure Home-identification deadlock that only a mining retry re-arms.

        The equipment optimizer is blocked by incomplete gear, yet every blocking
        item is a Home item already burned into _processed_home_items — so
        _find_home_candidate and _has_actionable_incomplete_home_item both skip it
        and no ordinary town errand can make progress. Clearing that skip-cache is
        exactly what the mining-return retry boundary does, so a single
        fundraising run resolves it. An equipped/pack unidentified item (or any
        non-Home blocker) is deliberately NOT treated as recoverable: mining does
        not re-arm it, so fundraising there would loop without ever clearing the
        block. That distinct gap (e.g. an unidentified worn weapon with no town
        identify errand) is left to its own owner rather than papered over with an
        endless mining cycle here.
        """
        if not plays_as_warrior(snapshot.player.class_id) or not snapshot.in_town:
            return False
        if self._fundraising_mode in {"prepare", "mine", "scavenge"}:
            return False
        # An identification errand is already in flight (a scroll is being bought
        # or applied, or a withdrawn Home candidate is waiting): let it finish
        # rather than diverting into a mining trip.
        if self._identification_need is not None or self._home_candidate_waiting:
            return False
        # Fundraising self-cancels once gold reaches the target, so entering it
        # above the target is a no-op (and would recurse); gold is not the
        # constraint for this deadlock in any case.
        if snapshot.player.gold >= FUNDRAISING_GOLD_TARGET:
            return False
        preparation = self._prepare_equipment_optimization(snapshot)
        if (
            preparation is None
            or preparation.result is None
            or "incomplete-equipment-catalog" not in preparation.blockers
        ):
            return False
        incomplete_ids = preparation.result.incomplete_item_ids
        if not incomplete_ids:
            return False
        catalog = {owned.id: owned for owned in self._equipment_catalog.items}
        for item_id in incomplete_ids:
            owned = catalog.get(item_id)
            if owned is None or owned.origin != "home":
                return False
            if self._item_signature(owned.item) not in self._processed_home_items:
                return False
        return True

    def _outstanding_identification_count(self, snapshot: Snapshot, *, full: bool) -> int:
        """How many items still need this identification tier right now.

        full=True counts *Identify* targets (known ego/artifact/dragon-armour
        gear still missing its full traits); full=False counts plain Identify
        targets (an unknown item ``awaits_identification``). Used to
        size a single scroll purchase over the whole outstanding tier instead
        of one scroll per store trip -- discovering each further need only
        after a fresh Home round trip measurably wasted most of a town stay
        (4 separate Alchemist visits for one Home identification batch).

        Mirrors the two mechanisms that actually consume these scrolls: the
        pack scan in prime() that seeds _home_pending_batch (all equipment,
        including lights and diggers that can otherwise block optimization) plus the
        actionable Home gear _has_actionable_incomplete_home_item finds via
        the duplicate-aware equipment catalog (same deferred/processed skip).
        """
        count = sum(
            1
            for item in (*snapshot.inventory, *snapshot.equipment)
            if (
                item.is_equipment
                and item.known
                and item_requires_full_identification(item)
                and not item.fully_known
                and not best_case_gear.sold_unread(self, item)
                if full
                else self._normal_identification_flow_candidate(item)
                # No source is bought for an unaware potion or scroll
                # (owner 2026-11-15, _unaware_consumable_identifiable_now).
                and not self._unaware_consumable_awaits_identification(item)
            )
        )
        for owned in self._equipment_catalog.items:
            if owned.origin != "home" or not owned.identification_incomplete:
                continue
            if owned.item.known != full:
                continue
            signature = self._item_signature(owned.item)
            if signature in self._deferred_home_items:
                continue
            if owned.item.known and signature in self._processed_home_items:
                continue
            count += 1
        if not full:
            # Devices shelved while they waited (owner 2026-11-01) are not in
            # the equipment catalog; _find_home_candidate takes them back
            # (but a staff stage 1 keeps at Home, me_staff_sequence.stows).
            from hengbot.me_staff_sequence import stows as staff_sequence_stows
            # A shelved unaware potion or scroll buys no source: the Home junk
            # sweep takes it only when a carried one identifies it now
            # (item_fate.sweep_identify_ware, owner 2026-11-15).
            count += sum(max(1, item.count) for item in self._home_knowledge_items
                         if not item.is_equipment and self._identification_waiting_item(item)
                         and not self._unaware_consumable_awaits_identification(item)
                         and not staff_sequence_stows(self, snapshot, item)
                         and self._item_signature(item) not in self._deferred_home_items)
        return count

    def _loot_candidates(
        self, snapshot: Snapshot, *, include_unsafe: bool = False,
    ) -> set[Position]:
        """Shared floor value and safety judgment, independent of the router."""
        self._refresh_unseen_loot_deferral(snapshot)
        avoided_loot = self._known_loot & self._engagement_avoid_cells
        if avoided_loot:
            self._deferred_loot.update(avoided_loot)
            self._safety_deferred_loot.update(avoided_loot)
            if avoided_loot & self._paralyzer_avoid_cells:
                self._loot_defer_blocker = "paralyzer-ring"
        candidates = self._known_loot - self._deferred_loot
        candidates -= getattr(self, "_unseen_deferred_loot", set())
        if include_unsafe:
            candidates |= {
                grid.position
                for grid in snapshot.grids.values()
                if grid.object_count > 0 and grid.passable
                and not self._floor_pile_is_junk(snapshot, grid)
            }
        candidates -= self._deferred_loot
        candidates -= getattr(self, "_unseen_deferred_loot", set())
        candidates -= self._engagement_avoid_cells
        # Owner 2026-11-13 「遠い品は拾ってよい」: with only a remembered summoner, the items near
        # its last cell stay blocked (summoner_far_loot).
        if (summoner_far_loot.remembered_summoners(self, snapshot)
                and summoner_far_loot.waived(self, snapshot, self._strategic_hostiles(snapshot))):
            candidates = {position for position in candidates
                          if not summoner_far_loot.near(self, snapshot, position)}
        # A pile the town's slot budget refuses to step on is no target: the
        # walk came back to it each time it left the light, away from the shop
        # route (n1-c life-123 2026-11-04 04:33, owner-retired-burst).
        # The budget alone (pile_fits): a pile admitted only as the way out
        # of a sealed pocket (floor_step_fits) is still no loot target.
        refused_piles = {position for position in candidates
                         if not pile_fits(self, snapshot, position)}
        self._deferred_loot.update(refused_piles)
        candidates -= refused_piles
        # The full Home's dive walks to no pile that needs a new slot and holds nothing it must take
        # (home_full_dive, coordinator 2026-12-22 decision A): seek-loot, the full-pack exchange
        # and the kill drops read these candidates.
        candidates = {position for position in candidates
                      if not home_full_dive.kept_out(self, snapshot, position)}
        candidates = {
            position
            for position in candidates
            if not self._in_unseen_attack_area(snapshot, position)
            and (not include_unsafe or (grid := snapshot.grid_at(position)) is None
                 or not self._floor_pile_is_junk(snapshot, grid))
        }
        return candidates

    def _loot_step(
        self,
        snapshot: Snapshot,
        *,
        include_unsafe: bool = False,
        max_path_distance: int | None = None,
        through: frozenset[tuple[int, int]] = frozenset(),
    ) -> Position | None:
        candidates = self._loot_candidates(snapshot, include_unsafe=include_unsafe)
        if candidates and self._loot_defer_blocker == "navigation-ledger:loot":
            self._loot_defer_blocker = None
        if not candidates:
            self._release_claim_goal("loot-no-candidates", self._loot_target, owners=CLAIM_LOOT_OWNERS)
            self._loot_target = None
            return None
        target = self._loot_target
        # The routes' engagement veto, as the explore and descent walks keep it, and the cells
        # an owner left (left_cells).
        veto = walk_vetoes.route_left(self, snapshot)
        if (
            max_path_distance is None
            and target is not None
            and target in candidates
        ):
            step = self._position_target_step(snapshot, target, through=through, avoid=veto)
            if step is not None:
                self._loot_walked_target = target
                return step

        if target is not None and self._loot_target == target:
            self._release_claim_goal("loot-retarget", target, owners=CLAIM_LOOT_OWNERS)
        self._loot_target = None
        start = snapshot.player.position
        seen = {start}
        queue: deque[tuple[Position, Position | None, int]] = deque(
            [(start, None, 0)]
        )
        while queue:
            pos, first_step, distance = queue.popleft()
            if pos != start and pos in candidates:
                self._loot_target = pos
                self._loot_walked_target = pos
                return first_step
            if max_path_distance is not None and distance >= max_path_distance:
                continue
            for neighbor in self._walkable_neighbors(snapshot, pos, through=through):
                if (
                    neighbor in seen
                    or neighbor in self._engagement_avoid_cells
                    or neighbor in veto
                    or self._in_unseen_attack_area(snapshot, neighbor)
                ):
                    continue
                seen.add(neighbor)
                queue.append(
                    (
                        neighbor,
                        neighbor if first_step is None else first_step,
                        distance + 1,
                    )
                )
        return None

    def _in_unseen_attack_area(self, snapshot: Snapshot, position: Position) -> bool:
        """Is ``position`` in the area of an unseen attack that continues?

        User 2026-10-06 「後ずさりは今のまま・拾いを諦める」: while the attack
        continues (the retreat is armed on this floor, or its last hit is
        inside the quiet window that also defers loot), nothing in the
        direction retreated from is approached again -- not an item, not an
        exploration frontier.  The area is the half plane behind the cell
        where the last unseen hit landed, seen along the retreat direction.
        Angband 30F 2026-10-20 04:01: explore walked '4' back onto the hit
        cells after every retreat until the loop detector stopped the bot.
        """
        floor_key = getattr(snapshot, "floor_key", None)
        if floor_key is None:
            return False
        origin = getattr(self, "_unseen_last_hit_position", None)
        if origin is None or getattr(self, "_unseen_last_hit_floor", None) != floor_key:
            return False
        last_hit_turn = getattr(self, "_unseen_last_hit_turn", None)
        continuing = getattr(self, "_unseen_retreat_floor", None) == floor_key or (
            last_hit_turn is not None
            and 0 <= snapshot.turn - last_hit_turn < UNSEEN_LOOT_QUIET_TURNS
        )
        if not continuing:
            return False
        direction = (
            getattr(self, "_unseen_retreat_direction", None)
            or getattr(self, "_unseen_loot_direction", None)
        )
        if direction is None:
            return False
        dy, dx = direction
        return (position.y - origin.y) * dy + (position.x - origin.x) * dx <= 0

    def _unseen_attack_area_cells(self, snapshot: Snapshot) -> set[Position]:
        return {
            position
            for position in snapshot.grids
            if self._in_unseen_attack_area(snapshot, position)
        }

    def _unseen_attack_area_veto(self, snapshot: Snapshot) -> frozenset[Position]:
        """The unseen attack's area as a walk veto (``_walk_veto``), from outside it.

        Explore, loot targets and the descent kept out of the area; the goal walks
        (``goal_route``) and the loot's route to a target outside it did not.  n1-b
        life-378 (Angband 30F, 2026-11-12 21:14): a 宙に浮かぶ宝珠 (race 912, NEVER_MOVE,
        Magic Missile 1_IN_1) out of the light hit the player at the corridor mouth
        (54,43); ``unseen:reverse-choke`` '9' stepped back to (53,44) and
        ``stuck:seek-stairs`` '1' walked straight back onto (54,43), toward a stair past
        the area, until the loop detector.  Only while the player stands outside the
        area: inside it the retreat owns the way out, and a veto of every neighbour
        would leave no walk at all.  One answer per board (``_walk_veto`` is asked by
        every walker)."""
        cache_key = (id(snapshot), snapshot.turn)
        cached = self.__dict__.get("_unseen_attack_area_veto_cache")
        if cached is not None and cached[0] == cache_key:
            return cached[1]
        veto: frozenset[Position] = frozenset()
        if (getattr(snapshot, "floor_key", None) is not None
                and getattr(self, "_unseen_last_hit_position", None) is not None
                and not self._in_unseen_attack_area(snapshot, snapshot.player.position)):
            veto = frozenset(self._unseen_attack_area_cells(snapshot))
        self._unseen_attack_area_veto_cache = (cache_key, veto)
        return veto

    def _record_unseen_attack(self, snapshot: Snapshot) -> None:
        """Keep the attack's area beside the decision log for a restart."""
        path = getattr(self, "_unseen_attack_path", None)
        origin = getattr(self, "_unseen_last_hit_position", None)
        direction = getattr(self, "_unseen_retreat_direction", None)
        if path is None or origin is None or direction is None:
            return
        record = {
            "floor": list(snapshot.floor_key),
            "turn": getattr(self, "_unseen_last_hit_turn", None),
            "position": [origin.y, origin.x],
            "direction": list(direction),
            "decision_sequence": getattr(self, "_decision_sequence", None),
        }
        try:
            path.write_text(json.dumps(record) + "\n", encoding="utf-8")
        except OSError:
            pass

    def _apply_unseen_attack_restore(self, snapshot: Snapshot) -> None:
        """First board of a process: the previous process's unseen attack.

        Applied only for the same floor inside the quiet window -- the hit
        the player saw before the restart, never hidden information.
        """
        if getattr(self, "_unseen_attack_read", False):
            return
        self._unseen_attack_read = True
        path = getattr(self, "_unseen_attack_path", None)
        if path is None:
            return
        try:
            record = json.loads(Path(path).read_text(encoding="utf-8"))
            floor_key = tuple(record["floor"])
            turn = int(record["turn"])
            position = Position(int(record["position"][0]), int(record["position"][1]))
            direction = (int(record["direction"][0]), int(record["direction"][1]))
        except (OSError, ValueError, KeyError, TypeError, IndexError):
            return
        if (
            floor_key != tuple(snapshot.floor_key)
            or not 0 <= snapshot.turn - turn < UNSEEN_LOOT_QUIET_TURNS
        ):
            return
        self._unseen_last_hit_floor = snapshot.floor_key
        self._unseen_last_hit_turn = turn
        self._unseen_last_hit_position = position
        self._unseen_loot_direction = direction

    def _refresh_unseen_loot_deferral(self, snapshot: Snapshot) -> None:
        floor_key = getattr(snapshot, "floor_key", None)
        retreat_active = (floor_key is not None
                          and getattr(self, "_unseen_retreat_floor", None) == floor_key)
        last_hit_turn = getattr(self, "_unseen_last_hit_turn", None)
        recent_unseen_hit = (
            floor_key is not None
            and getattr(self, "_unseen_last_hit_floor", None) == floor_key
            and last_hit_turn is not None
            and 0 <= snapshot.turn - last_hit_turn < UNSEEN_LOOT_QUIET_TURNS
        )
        unseen_deferred = getattr(self, "_unseen_deferred_loot", set())
        if retreat_active or recent_unseen_hit:
            direction = (
                getattr(self, "_unseen_retreat_direction", None)
                or getattr(self, "_unseen_loot_direction", None)
            )
            if direction is not None:
                dy, dx = direction
                origin = snapshot.player.position
                toward_retreat_origin = {
                    position
                    for position in self._known_loot
                    if (position.y - origin.y) * dy
                    + (position.x - origin.x) * dx <= 0
                }
                unseen_deferred.update(toward_retreat_origin)
        elif unseen_deferred:
            unseen_deferred.clear()

    @claims(ClaimOwner.FLOOR_LOOT)
    def _normal_loot_key(
        self,
        snapshot: Snapshot,
        hostiles: list[MonsterState],
        *,
        max_path_distance: int | None = None,
        seek_reason: str = "seek-loot",
    ) -> str | None:
        """Collect visible drops before shopping or ordinary exploration.

        Adjacent combat and survival have already had priority. Distant weak
        monsters do not erase realised floor value. Trap-undetected grids are
        eligible because ordinary exploration already traverses them.

        The board's walk is noted for loot_walk (``note_walk``, forgotten on any other answer):
        destruction_loot does not begin a place or a fetch while it walks (owner 2026-11-18,
        maintainability Q3 「命の危険が無ければ取り終える」).
        """
        loot_walk.forget_walk(self)
        # Owner 2026-11-24 「決戦装備にしたら速やかに最下層まで降りること。寄り道は不要。」: no loot
        # on the finale expedition's way down (finale_descent).
        if finale_descent.applies(self, snapshot):
            return None
        if self._safety_deferred_loot:
            blocker_now = self._loot_block_reason(snapshot, hostiles)
            if blocker_now not in LOOT_DEFER_BLOCKERS:
                released = (
                    self._safety_deferred_loot
                    - self._nav_ledger_deferred_loot
                    - self._engagement_avoid_cells
                    - self._loot_safety_rearmed
                )
                self._loot_safety_rearmed.update(released)
                self._deferred_loot.difference_update(released)
                self._safety_deferred_loot.difference_update(released)
                if not self._safety_deferred_loot and self._loot_defer_blocker == "paralyzer-ring":
                    self._loot_defer_blocker = None
        guarded = self._guarded_paralyzers(snapshot, hostiles)
        if guarded:
            ranged = self._ranged_attack_key(snapshot, guarded, [])
            if ranged is not None:
                return ranged
            target = min(
                guarded,
                key=lambda monster: snapshot.player.position.distance_to(
                    monster.position
                ),
            )
            if (
                self._has_usable_ranged_option(snapshot)
                and
                snapshot.player.position.distance_to(target.position)
                > RANGED_MAX_DISTANCE
            ):
                self._claim_target_capture = []
                try:
                    step = self._nearest_goal_step(
                        snapshot,
                        lambda grid: (
                            grid.position not in self._paralyzer_avoid_cells
                            and grid.position.distance_to(target.position)
                            <= RANGED_MAX_DISTANCE
                        ),
                    )
                finally:
                    step_target = self._take_claim_target()
                if step is not None:
                    self.last_reason = "paralyzer-guard:approach-range"
                    self._declare_reach(step_target)
                    return self._step_toward(snapshot, step)
        blocker = self._loot_block_reason(snapshot, hostiles)
        if blocker == "pack-full":
            # Owner 2026-11-13 「価値の低い品を捨てて拾う」 (full_pack_exchange).
            exchange = full_pack_exchange.key(self, snapshot, hostiles)
            if exchange is not None:
                return exchange
        if blocker is not None:
            if blocker == "paralyzer-ring":
                guarded_loot = (
                    self._known_loot - self._deferred_loot
                ) & self._paralyzer_avoid_cells
                self._deferred_loot.update(guarded_loot)
                self._safety_deferred_loot.update(guarded_loot)
                self._loot_defer_blocker = "paralyzer-ring"
            if blocker in LOOT_DEFER_BLOCKERS and self._loot_target is not None:
                self._release_claim_goal(
                    f"loot-deferred:{blocker}", self._loot_target, owners=CLAIM_LOOT_OWNERS
                )
                self._deferred_loot.add(self._loot_target)
                self._safety_deferred_loot.add(self._loot_target)
                self._loot_target = None
            return None
        self._refresh_unseen_loot_deferral(snapshot)
        current_loot = self._current_floor_item_key(
            snapshot,
            pickup_reason="pickup",
            trigger_reason="trigger-autodestroy",
        )
        if current_loot is not None:
            # The loot the walk was committed to lies underfoot: arrived.
            self._complete_claim_goal(
                "loot-underfoot", snapshot.player.position, owners=CLAIM_LOOT_OWNERS
            )
            return current_loot
        # Owner 2026-11-18 (maintainability Q3 「命の危険が無ければ取り終える」): a begun
        # *Destruction* fetch is walked to its end before this walk takes the board (loot_walk).
        held = loot_walk.normal_yield_key(self, snapshot)
        if held is not None:
            return held
        step = self._loot_step(
            snapshot, max_path_distance=max_path_distance,
            through=self._loot_route_hostile_cells(hostiles),
        )
        if step is None:
            if max_path_distance is None:
                # Owner 2026-11-13 「その品の方へ探索を寄せる」: the explore plans toward it
                # (loot_frontier).
                loot_frontier.note(self, snapshot, self._loot_candidates(snapshot))
            return None
        self.last_reason = seek_reason
        self._declare_reach(self._loot_target)
        loot_walk.note_walk(self, snapshot, self._loot_target, seek_reason, max_path_distance)
        return self._step_toward(snapshot, step)

    def _set_aside_loot_goal(self, cause: str) -> None:
        """Set the committed loot goal aside while another owner deliberately takes the turns.

        The navigation ledger charges a committed loot goal on every decision
        (_observe_navigation_commitments) and defers it for the floor once its stall
        budget is spent, whoever took the turns.  A goal that is not being pursued is not
        stalled: it leaves the ledger unjudged and the loot owner commits it afresh.
        n1-c life-205 (Orc cave 23F, 2026-11-13 13:26:28-13:26:32): a heavy chain mail two
        cells away was deferred during 25 boards of a choke hold (summoner_wait.hold_key),
        stood on and not picked up, and left on the floor when the explore ran out.
        """
        target = self._loot_target
        if target is None:
            return
        self._release_claim_goal(cause, target, owners=CLAIM_LOOT_OWNERS)
        self._nav_ledger.release("loot", target)
        self._loot_target = None

    def _loot_route_hostile_cells(
        self, hostiles: list[MonsterState]
    ) -> frozenset[tuple[int, int]]:
        """Remembered floor under the visible hostiles that do not block loot.

        The grid index drops every visible monster's cell from the walkable
        floor, so a weak monster standing in the one corridor to the loot
        closed the loot route only while it was in view: n1-c life-100
        (Orc cave 16F, 2026-11-02 03:35) stepped out of the corridor on the
        exploration or descent route when a モングバット was visible, and back in on the
        loot route as soon as it was not, until the loop detector stopped the
        bot.  Hostiles past ``_loot_block_reason`` do not erase floor value
        (``_normal_loot_key``), so the loot route is the same in and out of
        view; combat owns the monster once it is in range or adjacent.
        """
        return frozenset(
            key for monster in hostiles
            if (key := (monster.position.y, monster.position.x)) in self._remembered_floor_t
        )

    def _loot_block_reason(
        self, snapshot: Snapshot, hostiles: list[MonsterState], *, ignore_pack: bool = False,
    ) -> str | None:
        if not ignore_pack and len(snapshot.inventory) >= PACK_CAPACITY:
            return "pack-full"
        if self._physical_adjacent_hostiles(snapshot):
            return "adjacent-hostile"
        # A summoner or breeder that blocks the loot in view blocks it out of sight at its
        # last shown cell (sleeper_reach_memory, owner 2026-11-09 「起きた敵も最後の位置を覚える」):
        # n1-c life-184 (Orc cave 18F, 2026-11-09 22:30) saw a 巨大ドブネズミ (race 156) at
        # [29,47] from [40,38] and walked approach-descent '1' to [41,37], out of its sight,
        # where seek-loot stepped '9' straight back, until the loop detector.
        out_of_sight = sleeper_reach_memory.remembered(self, snapshot)
        if any(monster.can_summon for monster in (*hostiles, *out_of_sight)) and not (
                summoner_far_loot.waived(self, snapshot, hostiles)):
            return "summoner-visible"
        if any(monster.can_multiply for monster in (*hostiles, *out_of_sight)):
            return "multiplier-visible"
        if hostiles and self._predicted_damage(snapshot, hostiles, turns=3) >= (
            snapshot.player.hp * LOOT_THREAT_DAMAGE_RATIO
        ):
            return "material-threat"
        # Sleepers that were the threat stay where they sleep out of sight
        # (n1-b life-341 Angband 49F: three sleeping 青オクタロック at their
        # sight's edge flipped the loot and the explore every step).
        if sleeper_loot_block.holds(self, snapshot):
            return "material-threat"
        if (self._known_loot - self._deferred_loot) & self._paralyzer_avoid_cells:
            return "paralyzer-ring"
        return None

    def _probe_unknown_step(self, snapshot: Snapshot) -> Position | None:
        """Step into an adjacent unknown (absent, in-bounds) tile to reveal it.

        Prefer orthogonal probes, then try diagonals. A tile that keeps blocking
        the move (a wall) is abandoned after PROBE_LIMIT tries so we do not bump
        it forever.
        """
        origin = snapshot.player.position
        marked = self._marked_t
        blocked = self._blocked_unknown
        occupied = {
            (position.y, position.x)
            for position, count in self._visit_counts.items()
            if count > 0
        }
        blocked.difference_update(occupied)
        best: Position | None = None
        best_score: tuple[int, int] | None = None
        stairs = (
            min(
                self._remembered_upstairs,
                key=lambda pos: max(abs(pos.y - origin.y), abs(pos.x - origin.x)),
                default=None,
            )
            or min(
                self._remembered_downstairs,
                key=lambda pos: max(abs(pos.y - origin.y), abs(pos.x - origin.x)),
                default=None,
            )
        )
        probe_offsets = ((-1, 0), (1, 0), (0, -1), (0, 1)) + tuple(
            offset for offset in NEIGHBOR_OFFSETS if offset not in CARDINAL_OFFSETS
        )
        # The walks' one veto, as the explore (owner 2026-11-15, maintainability review Q3
        # 「全部読ませる」).
        walk_veto = self._walk_veto(snapshot)
        for dy, dx in probe_offsets:
            ny = origin.y + dy
            nx = origin.x + dx
            key = (ny, nx)
            if key in marked or key in blocked or key in occupied:
                continue
            if Position(ny, nx) in walk_veto:
                continue
            if not snapshot.in_bounds(Position(ny, nx)):
                continue
            if self._warning_step_refused(snapshot, Position(ny, nx)):
                # The weapon warning refused this grid: probe elsewhere.
                continue
            count = self._probe_counts[key]
            if count >= PROBE_LIMIT:
                continue
            distance = (
                max(abs(ny - stairs.y), abs(nx - stairs.x))
                if self._is_dark(snapshot) and stairs is not None
                else 0
            )
            score = (count, distance)
            if best_score is None or score < best_score:
                best_score = score
                best = Position(ny, nx)
        if best is None:
            self._write_off_frontier(snapshot, origin, "probe-nothing-left")
            return None
        yx = (best.y, best.x)
        self._probe_counts[yx] += 1
        if self._probe_counts[yx] >= PROBE_LIMIT and yx not in occupied:
            # Bumped to the limit without ever stepping in → it is a wall we can't
            # see. Record it so the floor tile beside it stops reading as a
            # frontier (otherwise we are drawn back to that tile forever).
            self._blocked_unknown.add(yx)
            self._note_writeoff(snapshot, yx, "probe-limit-wall")
        return best
