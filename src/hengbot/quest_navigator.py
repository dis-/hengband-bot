"""Single state-machine owner for approved fixed-quest navigation."""

from __future__ import annotations

from collections import Counter, deque
from dataclasses import dataclass, replace
from enum import Enum
from typing import Any

from hengbot import breeder_quest, combat_answer, kill_all_patrol, locked_doors, me_capped_pickup, quest_exposure, search_ban
from hengbot.item_identity import unidentified_identity
from hengbot.equipment_optimizer import Q34_ITEM_TAG, q34_item_tagged
from hengbot.item_reservation import reserved_item_command
from hengbot.model import Position, Snapshot, TVAL_CHEST, TVAL_GOLD
from hengbot.policy_constants import (
    EQUIPMENT_SLOT_KEY,
    POST_CLEAR_PICKUP_ATTEMPT_LIMIT,
    QUEST_STATUS_TAKEN,
    WAIT_KEY,
)
from hengbot.policy_types import DecisionCandidate, QuestTravelDeclaration
from hengbot.quest_final_room import avoided_doors, door_gates, post_clear_pickup
from hengbot.quest_knowledge import QuestBattlefield


class QuestPhase(str, Enum):
    ENTER = "enter"
    EXECUTE = "execute"
    SWEEP = "sweep"
    EXIT = "exit"


# Searching is a phase transition bound: once every static door on a candidate
# route has consumed this budget, the FSM stops loudly instead of re-entering
# generic exploration. It deliberately matches the policy's established secret
# search evidence budget.
DOOR_SEARCH_BUDGET = 8
# Phase bound fallback when a strategy profile supplies no engagement hold budget.
DEFAULT_HOLD_BUDGET = 2000
# Phase bound prevents an unreachable loot target from trapping the sweep forever.
SWEEP_BUDGET = 200
PICKUP_KEY = "g"
RANGED_VANTAGE_DIRECTIONS = (
    (-1, -1), (-1, 0), (-1, 1), (0, -1),
    (0, 1), (1, -1), (1, 0), (1, 1),
)
Q34_QUEST_ID = 34


def _unidentified_identity(item: Any) -> tuple[int, int, str]:
    """A carried unidentified item's identity, stable when a feeling appears.

    The display name gains ``{並}`` (a pseudo-ID feeling) or an inscription
    block later; strip trailing brace blocks so the item stays the same one.
    """
    return unidentified_identity(item)


@dataclass
class QuestFloorNavigator:
    quest_id: int
    battlefield: QuestBattlefield
    phase: QuestPhase = QuestPhase.ENTER
    allow_deep_water: bool = False
    allow_diagonal: bool = False

    # Unidentified equipment carried when the Q34 floor was first decided, and
    # the items already sent the inscription.  Class defaults keep restored
    # checkpoints without these attributes on the old behaviour.
    q34_carried_before = None
    q34_inscription_sent = frozenset()
    # The FIND_EXIT choke wait (quest_find_exit): same restored-checkpoint rule.
    exit_hold_cell = None
    exit_hold_turns = 0
    exit_enemy_turns = 0
    exit_fought_at = None
    # A shriek heard since the walk last stood on an unexposed choke (quest_find_exit._shriek_hold).
    exit_shrieked = False
    # The cells of the plan's casters heard shrieking on this floor (quest_find_exit
    # ._attribute_shriek); replaced, never mutated.
    exit_shriekers = frozenset()
    exit_spent_chokes = frozenset()
    # Of those, the ones spent by the quiet wait, with the player action they were spent on
    # (quest_find_exit._readmitted).  Replaced, never mutated.
    exit_quiet_spent = {}
    exit_dug = frozenset()
    exit_abandoned_digs = frozenset()
    exit_dig_attempts = {}  # replaced, never mutated
    exit_cleared_placements = frozenset()
    exit_clear_turns = 0
    exit_clearing_done = False
    exit_tracks = {}  # monster index -> (race, ((turn, (y, x)), ...)); replaced, never mutated
    exit_choke_goal = None  # the choke a walk is under way to (quest_find_exit._to_choke)
    # Monster index -> race of the far ones a choke's enemy bound outwaited beside the walk ahead
    # (quest_find_exit._outwaited).  Replaced, never mutated.
    exit_outwaited = {}
    # The in-view wait (quest_find_exit, owner 2026-11-08): player actions on this floor, the
    # board they were last counted on, and per monster index (race, action, cell, last seen
    # MonsterState, judged) since it was first seen in view or last came.  Replaced, never mutated.
    exit_actions = 0
    exit_action_turn = None
    exit_in_view = {}
    # The ``min_hp`` of the force row the floor was entered under (quest_find_exit records it
    # on the floor's first board; once_quest_recall.below_entry_force reads it).
    entry_force_min_hp = None
    # The room sweep of a KILL_ALL plan (quest_room_sweep): same rule.
    sweep_stage = 0
    sweep_round = 0
    sweep_meet_turns = 0
    sweep_enemy_turns = 0
    sweep_heal_next = False
    sweep_gone = frozenset()
    sweep_lit_rounds = frozenset()
    sweep_last_seen = {}  # never mutated, replaced whole (quest_room_sweep)
    sweep_cover_taken = frozenset()
    sweep_ambush = None  # the cover held for the unseen attacker (quest_room_sweep)
    sweep_ambush_turns = 0
    sweep_light_read = frozenset()  # rooms read and not yet seen lit (quest_room_light)
    sweep_potion_carried = 0  # the plan's potion, last counted (quest_room_light)
    sweep_potion_due = False
    # The kill lines of the tracked summoner races (quest_alignment_split): race -> kills, replaced
    # whole; and the board they were last read from.  Same rule.
    split_kills = {}
    split_board = None
    # Each of those kills as (race, game turn), for the restart record (quest_sweep_record).  Same rule.
    split_kill_turns = ()
    # The answer to a summon received (quest_summon_answer, QUEST_33 owner 2026-11-19): None,
    # "disengaging" (walking out of the summoner's and its summons' lines) or "disengaged"; the
    # steps of that walk.  After the disengage ("disengaged", then "luring", owner 2026-11-19
    # 「まず離脱後の周辺状況を確認…少しずつ釣りだして数を減らす」): the group to reduce, monster index ->
    # (race, last cell, can summon), replaced whole; the member being lured; the holds spent on it.
    # "engaging" (owner 2026-11-19 「予測被害が小さいうちは召還主の撃破を優先する」): going after the
    # group, ``summon_chase`` the monster index chased.  Same rule.
    summon_state = None
    summon_walk = 0
    summon_group = {}
    summon_target = None
    summon_hold = 0
    # The group's members no walk reaches (quest_summon_answer._unreached): index -> the tracked
    # summoners' kills when found so, replaced whole.  Same rule.
    summon_unreached = {}
    # The members' verdict whether they come (quest_summon_answer.never_comes): index -> bool, kept
    # while the member stays in the group, replaced whole.  Same rule.
    summon_comes = {}
    # What each verdict was read under (quest_summon_answer ``never_comes``, owner 2026-11-25 (b)-3):
    # index -> (quest_wait_placement.hide_line of the board it was read on, whether the wait's cap has
    # read it again since), replaced whole, pruned with the verdicts.  Same rule.
    summon_comes_basis = {}
    # The lure's wait as it began (quest_summon_answer ``_lure``, owner 2026-11-25 (b)-6): (the member
    # lured, the cell held, how many other members acted on it then), or None.  Same rule.
    summon_hold_basis = None
    summon_chase = None
    # Where the room sweep waits (quest_wait_placement): the stop being waited for and the chosen
    # quest_wait_placement.Choice, as (stage, round, Choice); and the waits that ran out with nothing
    # come, (monster keys, mean distance), a tuple replaced whole.  Same rule.
    wait_goal = None
    wait_spent = ()
    # The (kills, spent waits) of the last full pass of the stops that found nothing to walk or hold
    # (quest_room_sweep ``_nothing_comes``); None otherwise.  Same rule.
    wait_idle = None
    # The holds spent waking each sleeper the sweep may not walk up to (quest_sweep_end ``wake_key``):
    # monster index -> holds, replaced whole.  Same rule.
    sweep_wake = {}
    # Those of them shown awake since, whose waking had the stops read again (quest_sweep_end ``woken``):
    # a frozenset replaced whole.  Same rule.
    sweep_woken = frozenset()
    # The lure-then-approach phase (quest_lure_approach): holds on the current cell, and the cells
    # spent (held to the bound with nothing come), a frozenset replaced whole.  Same rule.
    lure_hold = 0
    lure_spent = frozenset()
    # The trees and walls the plan opened on this floor (quest_lure_approach, owner 2026-11-19
    # 「壁を溶かして道を作る。邪魔なら木もファイアボルトなどで燃やして良い」), and the uses aimed at each
    # cell: (cell, count) pairs.  Replaced whole.  Same rule.
    opened_cells = frozenset()
    open_tries = ()
    # The tracked monsters' last cells and game turns the boards showed (quest_detect_remaining):
    # index -> (race, cell, turn), replaced whole; and the plan's detections, ((cell, turn), ...);
    # and the last game turn a board showed a member of each tracked race (race -> turn, replaced
    # whole: the detections after it bound the members unseen since).  Same rule.
    remain_seen = {}
    remain_detections = ()
    remain_shown = {}
    # A hostile the plan answered in the current round of the sweep's stops; the last round answered
    # none (quest_room_sweep ``_note_contact``: the walk hands the floor to kill_all_patrol).  Same rule.
    sweep_round_contact = False
    sweep_found_nothing = False
    # The stops gave no step on a board (quest_room_sweep ``walk_key``): the plan's walk is over for
    # this visit and its own end (the patrol, then the give-up) answers.  Same rule.
    sweep_walk_ended = False
    # The sides of QUEST_33 seen mixed and summoning at each other (quest_mixed_assault, owner
    # 2026-11-23 「加速して向かい、強引に邪悪側を排除する。」): latched until the side to kill is dead.
    # Same rule.
    mixed_assault = False
    # The monster index the assault's walk goes for, its target off the board at any age until its
    # last cell is looked at empty (quest_mixed_assault ``_goal_cell``, n1-c life-237); None.  Same rule.
    mixed_assault_goal = None
    # (index, race, cell) of the goal as the last board that showed it had it, for a goal of a race the
    # detections do not keep (``remain_seen`` holds the tracked races only): quest_mixed_assault
    # ``_goal_cell``, n1-d life-017; None.  Same rule.
    mixed_assault_goal_seen = None
    # The phase battle of Q25's revised plan (quest25_battle.Battle): same rule.
    phase_battle = None
    # The cells an owner left (left_cells) as this board's walks read them: (floor key, cell the
    # player stands on, cells), bound by ``bind_left_cells``.  Same restored-checkpoint rule.
    left_bound = None

    def __post_init__(self) -> None:
        self.door_searches: Counter[tuple[int, int]] = Counter()
        self.hold_turns = 0
        self.sweep_turns = 0
        self.post_clear_pickups = 0
        self.floor_key: tuple[int, int, int] | None = None
        self.opened: set[Position] = set()

    def reset_for_floor(self, floor_key: tuple[int, int, int]) -> None:
        if self.floor_key == floor_key:
            return
        self.floor_key = floor_key
        self.phase = QuestPhase.EXECUTE
        self.door_searches.clear()
        self.hold_turns = 0
        self.sweep_turns = 0
        self.post_clear_pickups = 0
        self.opened.clear()
        self.q34_carried_before = None
        self.q34_inscription_sent = frozenset()
        self.exit_hold_cell = None
        self.exit_hold_turns = 0
        self.exit_enemy_turns = 0
        self.exit_fought_at = None
        self.exit_shrieked = False
        self.exit_shriekers = frozenset()
        self.exit_spent_chokes = frozenset()
        self.exit_quiet_spent = {}
        self.exit_dug = frozenset()
        self.exit_abandoned_digs = frozenset()
        self.exit_dig_attempts = {}
        self.exit_cleared_placements = frozenset()
        self.exit_clear_turns = 0
        self.exit_clearing_done = False
        self.exit_tracks = {}
        self.exit_choke_goal = None
        self.exit_actions = 0
        self.exit_action_turn = None
        self.exit_in_view = {}
        self.entry_force_min_hp = None
        self.sweep_stage = 0
        self.sweep_round = 0
        self.sweep_meet_turns = 0
        self.sweep_enemy_turns = 0
        self.sweep_heal_next = False
        self.sweep_gone = frozenset()
        self.sweep_lit_rounds = frozenset()
        self.sweep_last_seen = {}
        self.sweep_cover_taken = frozenset()
        self.sweep_ambush = None
        self.sweep_ambush_turns = 0
        self.sweep_light_read = frozenset()
        self.sweep_potion_carried = 0
        self.sweep_potion_due = False
        self.split_kills = {}
        self.split_kill_turns = ()
        self.split_board = None
        self.summon_state = None
        self.summon_walk = 0
        self.summon_group = {}
        self.summon_target = None
        self.summon_hold = 0
        self.summon_unreached = {}
        self.summon_comes = {}
        self.summon_comes_basis = {}
        self.summon_hold_basis = None
        self.wait_goal = None
        self.wait_spent = ()
        self.wait_idle = None
        self.sweep_wake = {}
        self.sweep_woken = frozenset()
        self.lure_hold = 0
        self.lure_spent = frozenset()
        self.opened_cells = frozenset()
        self.open_tries = ()
        self.remain_seen = {}
        self.remain_detections = ()
        self.remain_shown = {}
        self.sweep_round_contact = False
        self.sweep_found_nothing = False
        self.sweep_walk_ended = False
        self.mixed_assault = False
        self.mixed_assault_goal = None
        self.mixed_assault_goal_seen = None
        self.summon_chase = None
        self.phase_battle = None

    def _q34_inscription_key(self, owner: Any, snapshot: Snapshot, adjacent: list[Any]) -> str | None:
        """Inscribe ``Q34`` on unidentified equipment picked up on the Q34 floor.

        Owner 2026-10-31: 「Q34習得品も付けて良い」 and 「Q34で拾った品を覚える
        必要があるなら銘を刻むこと」.  The game's inscription is the record the
        equipment optimizer reads later (``q34_item_tagged``); the bot keeps no
        private list.  An item counts as picked up here when it was not carried
        at the first decision on this floor (a restart mid-quest therefore
        leaves earlier pickups untagged).  Inscribing takes no game time
        (cmd-item.cpp do_cmd_inscribe uses no energy); it still waits while a
        monster is adjacent.  Each item is sent the command once.
        """
        if self.quest_id != Q34_QUEST_ID:
            return None
        carried = [
            *((item, False) for item in snapshot.inventory),
            *((item, True) for item in snapshot.equipment),
        ]
        unidentified = [
            (item, worn) for item, worn in carried
            if item.is_equipment and not item.known and not q34_item_tagged(item)
        ]
        if self.q34_carried_before is None:
            self.q34_carried_before = frozenset(
                _unidentified_identity(item) for item, _ in unidentified
            )
            return None
        if adjacent:
            return None
        for item, worn in unidentified:
            identity = _unidentified_identity(item)
            if identity in self.q34_carried_before or identity in self.q34_inscription_sent:
                continue
            address = EQUIPMENT_SLOT_KEY.get(item.slot) if worn else None
            if worn and address is None:
                continue
            kind = "inscribe-equipped" if worn else "inscribe"
            prefix = reserved_item_command(
                owner, snapshot, kind, item, "quest-launcher", address=address
            )
            if prefix is None:
                continue
            self.q34_inscription_sent = self.q34_inscription_sent | {identity}
            # An existing inscription opens in overwrite mode; Ctrl-E moves to
            # its end in insert mode first (the heavy-curse marker does the same).
            text = ("\x05 " if item.inscription else "") + Q34_ITEM_TAG
            owner.last_reason = "quest-strategy:q34-inscribe-pickup"
            return prefix + text + "\r"
        return None

    @staticmethod
    def enter_from_town(owner: Any, snapshot: Snapshot, quest_id: int) -> str | None:
        """Route to a fixed entrance using only reviewed town-map/BFS facts."""
        positions = owner._fixed_quest_entrance_positions(snapshot, quest_id)
        context = getattr(owner, "_decision_context", None)
        quest = snapshot.quests.get(quest_id)
        source = (
            owner._effective_town_id(snapshot) if context is not None else 0
        )
        candidate_identity = object()
        if not positions:
            # No public entrance fact exists yet.  Waiting cannot reveal one;
            # hand control back to the existing town explorer instead.
            return None
        # Owner 2026-11-14: a night at the inn refills the absorbed powers a quest's ranged
        # requirement counted full (me_inn_refill) before the walk into the quest.
        from hengbot import me_inn_refill
        refill = me_inn_refill.entry_key(owner, snapshot, quest_id)
        if refill is not None:
            return refill
        if snapshot.player.position in positions:
            if not owner._quest_equipment_entry_allowed(snapshot, quest_id):
                return None
            owner.last_reason = "quest:enter"
            return ">"
        if context is None:
            step = owner._nearest_goal_step(
                snapshot,
                lambda grid: grid.has_quest_enter and grid.quest_id == quest_id,
            )
            if step is None:
                candidates = [
                    owner._town_map_goal_step(snapshot, pos) for pos in positions
                ]
                step = min(
                    (candidate for candidate in candidates if candidate is not None),
                    key=lambda pos: snapshot.player.position.distance_to(pos),
                    default=None,
                )
            if step is None:
                owner.last_reason = "quest:blocked:enter"
                return WAIT_KEY
            if not owner._quest_entry_step_admitted(snapshot, quest_id, step in positions):
                return None
            owner.last_reason = "quest:enter:approach"
            return owner._step_toward(snapshot, step)
        route = owner._nearest_goal_route(
            snapshot, lambda grid: grid.has_quest_enter and grid.quest_id == quest_id
        )
        if route is None:
            candidates = [owner._town_map_goal_route(snapshot, pos) for pos in positions]
            route = min(
                (candidate for candidate in candidates if candidate is not None),
                key=lambda candidate: snapshot.player.position.distance_to(
                    candidate.first_step
                ),
                default=None,
            )
        if route is None:
            return QuestFloorNavigator._unavailable_entry_candidate(
                owner, snapshot, quest_id, quest, source, context,
                candidate_identity,
            )
        reason = "quest:enter:approach"
        # Every step waits on the entry's admission (n1-b life-415, _quest_entry_step_admitted).
        if not owner._quest_entry_step_admitted(
            snapshot, quest_id, route.first_step in positions
        ):
            return None
        # The step's owner is the entering owner before the step is composed
        # (#102: _step_toward admits a quest entrance only for that owner).
        owner.last_reason = reason
        key = owner._step_toward(snapshot, route.first_step)
        owner.last_reason = reason
        if context is None or quest is None:
            return key
        declaration = QuestTravelDeclaration(
            quest_id=quest_id, quest_status=quest.status,
            stage="enter-approach", source_town_id=source,
            destination_town_id=source, floor=snapshot.floor_key,
            goal=route.target, first_step=route.first_step,
            bfs_rank=route.remaining_edges, composed_key=key,
            decision_identity=context.identity,
            candidate_identity=candidate_identity,
            producer_branch="quest-enter-approach",
        )
        return DecisionCandidate(
            key, reason=reason, decision_identity=context.identity,
            route_declaration=declaration, identity=candidate_identity,
        )

    @staticmethod
    def _unavailable_entry_candidate(
        owner: Any, snapshot: Snapshot, quest_id: int, quest: Any,
        source: int, context: Any, candidate_identity: object,
    ) -> str | None:
        if context is None or quest is None or quest.status != QUEST_STATUS_TAKEN:
            return None
        reason = "quest:enter:approach:route-unavailable"
        declaration = QuestTravelDeclaration(
            quest_id=quest_id, quest_status=quest.status,
            stage="enter-approach-route-unavailable", source_town_id=source,
            destination_town_id=source, floor=snapshot.floor_key,
            goal=None, first_step=None, bfs_rank=None, composed_key=WAIT_KEY,
            decision_identity=context.identity,
            candidate_identity=candidate_identity,
            producer_branch="quest-enter-approach",
        )
        owner.last_reason = reason
        return DecisionCandidate(
            WAIT_KEY, reason=reason, decision_identity=context.identity,
            route_declaration=declaration, identity=candidate_identity,
        )

    def decide(self, owner: Any, snapshot: Snapshot, hostiles: list[Any], adjacent: list[Any]) -> str:
        self.reset_for_floor(snapshot.floor_key)
        # Owner 2026-11-02 「全滅要求のクエストは達成できないので放棄。」
        abandon = breeder_quest.abandon_key(owner, snapshot, hostiles)
        if abandon is not None:
            return abandon
        quest = snapshot.quests.get(self.quest_id)
        completed = quest is not None and quest.status == 2

        # Completion never overrides immediate combat. The ordinary survival
        # gates have already run above this call; adjacent enemies are cleared
        # here before the FSM is allowed to walk toward loot or the exit.
        if completed and adjacent and not snapshot.player.afraid and owner._can_fight_in_dungeon(snapshot.floor_key[0]):
            return combat_answer.armed_blow_key(
                owner, snapshot, owner._weakest(adjacent), "quest-strategy:melee")
        if completed and self.phase in {QuestPhase.ENTER, QuestPhase.EXECUTE}:
            self.phase = QuestPhase.SWEEP
        inscription = self._q34_inscription_key(owner, snapshot, adjacent)
        if inscription is not None:
            return inscription

        if self.phase == QuestPhase.EXECUTE:
            action = owner._quest_execute_key(snapshot, hostiles, adjacent)
            if action is not None:
                if owner.last_reason == "quest-strategy:hold":
                    self.hold_turns += 1
                    budget = self._hold_budget(owner)
                    if self.hold_turns > budget:
                        owner.last_reason = "quest:blocked:hold"
                        return "5"
                else:
                    self.hold_turns = 0
                return action
            # Owner 2026-11-13: a KILL_ALL plan that ended with the quest not won patrols,
            # detecting, for what is left (kill_all_patrol).
            patrolled = kill_all_patrol.key(owner, snapshot)
            if patrolled is not None and owner.last_reason != kill_all_patrol.STOP_REASON:
                return patrolled
            if patrolled is not None:
                # The patrol's rounds found nothing: the quest is given up, as the room sweep's
                # floors give it up (quest_room_sweep ``_advance``, quest_sweep_end; owner
                # 2026-11-17 「固定クエストの失敗処理（諦めて帰還）はそんなに手厚くしなくていい」).
                # n1-b life-432 (Q34, 2026-12-07): the plan's held '5' ended in loop-detected.
                from hengbot import quest_sweep_end   # it imports this module

                left = quest_sweep_end.give_up_key(owner, snapshot)
                if left is not None:
                    return left
            owner.last_reason = "quest:blocked:execute"
            return "5"

        if self.phase == QuestPhase.SWEEP:
            action = self._sweep(owner, snapshot, hostiles)
            if action is not None:
                if owner.last_reason == "quest:sweep:collect":
                    # The navigator reports its sweep phase; the completed
                    # decision walks toward floor loot. Use the existing loot
                    # namespace without stealing quest-request's census reasons.
                    owner.last_reason = "loot:seek-quest-sweep"
                    owner._declare_reach(owner._loot_target)
                return action
            self.phase = QuestPhase.EXIT

        if completed:
            pickup = self._post_clear_pickup(owner, snapshot)
            if pickup is not None:
                return pickup
        return self._exit(owner, snapshot)

    def _hold_budget(self, owner: Any) -> int:
        profile = owner.approved_quest_strategy(self.quest_id)
        plan = profile.engagement_plan if profile is not None else {}
        return int(plan.get("hold_budget", DEFAULT_HOLD_BUDGET))

    @staticmethod
    def with_loot_memory(snapshot: Snapshot) -> Snapshot:
        """Use public remembered objects without changing terrain visibility."""
        grids = dict(snapshot.grids)
        for y, x, count, *tvals in snapshot.found_items or ():
            pos = Position(y, x)
            grid = grids.get(pos)
            if grid is not None and grid.object_count == 0:
                grids[pos] = replace(grid, object_count=count, object_tvals=tuple(tvals))
        return replace(snapshot, grids=grids)

    def _sweep(self, owner: Any, snapshot: Snapshot, hostiles: list[Any]) -> str | None:
        if hostiles:
            action = owner._quest_execute_key(
                snapshot, hostiles, owner._strategic_adjacent_hostiles(snapshot)
            )
            if action is not None:
                return action
        here = snapshot.grid_at(snapshot.player.position)
        processed_chests = getattr(owner, "_processed_chest_positions", set())
        profile = owner.approved_quest_strategy(self.quest_id)
        plan = profile.engagement_plan if profile is not None else {}
        chest_value = plan.get("chest_position")
        reserved_chests = (
            {Position(*chest_value)} if chest_value is not None else set()
        )
        if (
            here is not None
            and here.object_count > 0
            and here.position not in processed_chests
            and here.position not in reserved_chests
            and here.position not in getattr(owner, "_deferred_loot", set())
            and not owner._floor_pile_is_junk(snapshot, here)
            and TVAL_CHEST not in here.object_tvals
        ):
            # Owner 2026-11-16 「取り込み回数99なら杖を拾わず壊す」.
            destroy = me_capped_pickup.destroy_key(owner, snapshot)
            if destroy is not None:
                return destroy
            pack_space = owner._quest_sweep_pack_space_key(snapshot, here)
            if pack_space is not None:
                return pack_space
            owner.last_reason = "quest:sweep:pickup"
            if here.object_count > 1:
                return PICKUP_KEY + ("a" * here.object_count)
            return PICKUP_KEY
        # Reuse ordinary loot value/safety judgment; only routing belongs to
        # the fixed-map navigator (including its avoided doors).
        loot = {
            pos for pos in owner._loot_candidates(snapshot, include_unsafe=True)
            if self._static_walkable(pos)
            and pos not in processed_chests
            and pos not in reserved_chests
            and not (
                (grid := snapshot.grid_at(pos)) is not None
                and TVAL_CHEST in grid.object_tvals
            )
        }
        if loot and self.sweep_turns < SWEEP_BUDGET:
            blocked = {
                Position(*raw) for raw in plan.get("avoid_door_positions", ())
            }
            final_door_value = plan.get("final_door")
            if final_door_value is not None:
                blocked.discard(Position(*final_door_value))
            loot.difference_update(blocked)
            path = self.walk_path(
                snapshot.player.position, loot, blocked=blocked
            )
            if len(path) > 1:
                self.sweep_turns += 1
                owner._loot_target = path[-1]
                owner.last_reason = "quest:sweep:collect"
                owner._declare_reach(owner._loot_target)
                return owner._step_toward(snapshot, path[1])
        return None

    def _post_clear_pickup(self, owner: Any, snapshot: Snapshot) -> str | None:
        """Collect the plan's ``post_clear_pickup`` gold before the exit.

        Runs after the loot sweep, so its route budget cannot drop the gold.
        The cell is done once the board shows it without gold or the bounded
        pickup fallback is used up; walking onto gold normally collects it.
        """
        profile = owner.approved_quest_strategy(self.quest_id)
        plan = profile.engagement_plan if profile is not None else {}
        cell = post_clear_pickup(plan)
        if cell is None:
            return None
        grid = snapshot.grid_at(cell)
        if grid is not None and grid.known and TVAL_GOLD not in grid.object_tvals:
            return None
        if snapshot.player.position == cell:
            attempts = getattr(self, "post_clear_pickups", 0)
            if attempts >= POST_CLEAR_PICKUP_ATTEMPT_LIMIT:
                return None
            self.post_clear_pickups = attempts + 1
            owner.last_reason = "quest:post-clear:pickup-gold"
            return PICKUP_KEY
        path = self.walk_path(
            snapshot.player.position, {cell}, blocked=door_gates(snapshot, plan)
        )
        if len(path) < 2:
            return None
        owner.last_reason = "quest:post-clear:seek-gold"
        owner._declare_reach(cell)
        return owner._step_toward(snapshot, path[1])

    def _exit(self, owner: Any, snapshot: Snapshot) -> str:
        target_t = self.battlefield.exit or self.battlefield.entrance
        if target_t is None:
            owner.last_reason = "quest:blocked:exit"
            return "5"
        target = Position(*target_t)
        if snapshot.player.position == target:
            owner.last_reason = "quest:exit"
            return "<"
        profile = owner.approved_quest_strategy(self.quest_id)
        plan = profile.engagement_plan if profile is not None else {}
        blocked = avoided_doors(plan)
        path = self.walk_path(
            snapshot.player.position, {target}, blocked=blocked
        )
        if len(path) < 2:
            path = self._wet_path(snapshot.player.position, {target}, blocked=blocked)
        if len(path) < 2:
            owner.last_reason = "quest:blocked:exit"
            return "5"
        nxt = path[1]
        kind = self.battlefield.terrain.get((nxt.y, nxt.x))
        grid = snapshot.grid_at(nxt)
        if kind == "door" and (grid is None or not grid.enterable):
            door = (nxt.y, nxt.x)
            if (self.door_searches[door] >= DOOR_SEARCH_BUDGET
                    or search_ban.banned(snapshot)):
                owner.last_reason = "quest:blocked:exit"
                return "5"
            self.door_searches[door] += 1
            owner.last_reason = "quest:exit:search-door"
            return "s"
        owner.last_reason = "quest:exit:route"
        return owner._step_toward(snapshot, nxt)

    def _wet_path(
        self,
        start: Position,
        goals: set[Position],
        *,
        blocked: set[Position] | None = None,
    ) -> list[Position]:
        """``_static_path`` through deep water too, for a start no dry walk leaves.

        hp-mp-processor.cpp process_player_hp_mp drowns only an overweight player in deep water
        (calc_inventory_weight > calc_weight_limit, randint1(level) a turn), so a walk out over it
        is the way when nothing dry leads (quest_plan_base ``_least_exposed_walk``, quest_find_exit
        ``_navigator`` read it the same).  n1-c life-211 (2026-11-15 14:01, Quest 25): a Nexus
        quylthulg teleported the player into the Ipsissimus' pen [7,17]-[9,17], ringed by deep
        water; the quest was won there, and the exit walk found no dry way to the stair [13,1]: it
        held '5' (``quest:blocked:exit``) until the loop guard stopped the bot three times and the
        character was replaced."""
        if self.allow_deep_water:
            return []
        self.allow_deep_water = True
        try:
            return self._static_path(start, goals, blocked=blocked)
        finally:
            self.allow_deep_water = False

    def _static_walkable(self, pos: Position) -> bool:
        kind = self.battlefield.terrain.get((pos.y, pos.x))
        return pos in self.opened or kind in quest_exposure.NAVIGATOR_WALK_KINDS or (self.allow_deep_water and kind == "deep_water")

    @staticmethod
    def placement_sweep_blocked(
        owner: Any, snapshot: Snapshot, plan: dict[str, Any]
    ) -> set[Position]:
        """Keep placement routes and their exploration fallback behind door gates."""
        # Q34's final door is opened by the approved engagement phase. Only
        # reuse that crossing after observing it open; the sweep cannot open it.
        blocked = door_gates(snapshot, plan)
        # Static terrain regards every door as walkable. Honour the ordinary
        # movement owner's bounded open failures instead of retrying forever.
        blocked.update(Position(*yx) for yx in owner._blocked_doors)
        blocked.update(Position(*yx) for yx in locked_doors.stuck(owner, snapshot))
        return blocked

    def route_to_static_goals(
        self,
        start: Position,
        goals: set[Position],
        blocked: set[Position] | None = None,
    ) -> Position | None:
        path = self.walk_path(start, goals, blocked=blocked)
        return path[1] if len(path) > 1 else None

    def ranged_vantage_goals(
        self, target: Position, max_distance: int
    ) -> set[Position]:
        """Static dry/shallow firing cells with an unobstructed 8-way ray."""
        goals: set[Position] = set()
        ray_terrain = quest_exposure.WALKABLE_KINDS
        for dy, dx in RANGED_VANTAGE_DIRECTIONS:
            for distance in range(1, max_distance + 1):
                candidate = Position(
                    target.y - dy * distance, target.x - dx * distance
                )
                if not self._static_walkable(candidate):
                    continue
                clear = all(
                    Position(target.y - dy * step, target.x - dx * step) in self.opened
                    or self.battlefield.terrain.get(
                        (target.y - dy * step, target.x - dx * step)
                    ) in ray_terrain
                    for step in range(1, distance)
                )
                if clear:
                    goals.add(candidate)
        return goals

    def observation_goals(
        self, target: Position, max_distance: int
    ) -> set[Position]:
        """Walkable cells near a mobile target's fixed-map start position."""
        return {
            Position(y, x)
            for (y, x) in self.battlefield.terrain
            if Position(y, x).distance_to(target) <= max_distance
            and self._static_walkable(Position(y, x))
        }

    def bind_left_cells(self, owner: Any, snapshot: Snapshot) -> "QuestFloorNavigator":
        """Bind this board's left cells (left_cells ``refused``) for the walks (``walk_path``).

        Owner 2026-11-15 (maintainability review Q2, 「記録は読ませる・危ない範囲は今のまま」): the
        fixed-quest walks read the cells an owner left, as every other walker does; the areas
        round a monster (the walks' ``_walk_veto``) they still do not read.  Bound where the
        quest layers take the navigator, read only from the cell it was bound on."""
        from hengbot import left_cells  # import cycle

        cells = left_cells.refused(owner, snapshot) - {snapshot.player.position}
        self.left_bound = (snapshot.floor_key, snapshot.player.position, frozenset(cells))
        return self

    def walk_path(
        self,
        start: Position,
        goals: set[Position],
        *,
        blocked: set[Position] | None = None,
    ) -> list[Position]:
        """``_static_path`` for a walk: off the bound left cells (``bind_left_cells``) when a
        way off them leads to a goal, else as before (a record never shuts the walk in)."""
        bound = getattr(self, "left_bound", None)
        if bound is not None and bound[0] == self.floor_key and bound[1] == start and bound[2]:
            path = self._static_path(start, goals, blocked=set(blocked or ()) | bound[2])
            if path:
                return path
        return self._static_path(start, goals, blocked=blocked)

    def _static_path(
        self,
        start: Position,
        goals: set[Position],
        *,
        blocked: set[Position] | None = None,
    ) -> list[Position]:
        blocked = blocked or set()
        queue = deque([start])
        previous: dict[Position, Position | None] = {start: None}
        end = None
        while queue:
            current = queue.popleft()
            if current in goals:
                end = current
                break
            directions = (
                RANGED_VANTAGE_DIRECTIONS
                if self.allow_diagonal
                else ((-1, 0), (0, -1), (0, 1), (1, 0))
            )
            for dy, dx in directions:
                nxt = Position(current.y + dy, current.x + dx)
                if (
                    nxt not in previous
                    and nxt not in blocked
                    and self._static_walkable(nxt)
                ):
                    previous[nxt] = current
                    queue.append(nxt)
        if end is None:
            return []
        path = []
        while end is not None:
            path.append(end)
            end = previous[end]
        return list(reversed(path))

    def _route(self, snapshot: Snapshot, goals: set[Position]) -> Position | None:
        path = self._static_path(snapshot.player.position, goals)
        return path[1] if len(path) > 1 else None
