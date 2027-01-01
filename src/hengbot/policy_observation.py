from __future__ import annotations

from hengbot import ability_sources, game_messages, haste_sustain, loot_memory, overextend_ceiling, reasons, ring_band
from hengbot import drop_seek, dropper_spare, equipment_target, hunted_fetch
from hengbot import approach_answer, deep_stairs, home_claim_settlement, mining_loadout, return_start, unwieldable_digger
from hengbot import guardian_bounce_fallback, guardian_landing, guardian_rumor, heal_offset, quest_attempt_ledger, quest_entry_supply, quest_plan_record, warning_cell_record
from hengbot import alternate_dungeon_record, departure_shed, angband_cap, conquest_budget, angband_hold, alternate_lease,destruction_loot, destruction_use, dive_floor, dive_haul, escape_count, disenchant_avoid, fallback_depth_floor, fled_floor_stairs, floor_visit_memory, q2_kill_credit, quest_force_rows, blind_strike, breeder_floor_record, breeder_stalemate, dark_recall, hunt_target, immobile_threat_memory, lamp_fuel, left_cells, line_of_fire, oneshot_breath, over_extension, retreat_enclosure, retreat_veto_life, sleeper_loot_block, sleeper_reach_memory, status_cure, summon_response, summoner_wait, threat_tiers, town_end_mining
import json

from hengbot.town_hold import (
    ENTRANCE_OWNERS as CLAIM_ENTRANCE_OWNERS,
    EXPLORE_GOAL_OWNERS as CLAIM_EXPLORE_GOAL_OWNERS,
    LOOT_OWNERS as CLAIM_LOOT_OWNERS,
)
from hengbot.policy_constants import DESTRUCTION_GATE_LABEL, MAX_HP_GATE_LABEL, destruction_dive_permitted, required_depth_gates, speed_gate, EMERGENCY_ESCAPE_REASONS, EMERGENCY_RETURN_COUNT, RELOCATING_ESCAPE_REASONS, EMPTY_DIVE_LIMIT, ExplorationPathOutcome, HOME_PLAN_OWNED_PROCESSING_REASONS, NO_DEPTH_PROGRESS_DIVE_LIMIT, STORE_RETRY_TURNS, STUCK_FAMILY_REASONS, STUCK_NEUTRAL_REASONS, TOWN_CYCLE_IGNORED_REASONS, TOWN_NO_PROGRESS_LIMIT, TOWN_WANDER_LIMIT, TOWN_WANDER_REASONS
from hengbot import kill_drops, max_hp_gate, ongoing_damage, threat_projection
from hengbot import bm_destruction_fund, bm_tour, finale_bm_tour, home_cap, home_cash_sale, home_ledger, home_round_trip, deep_teleport, detected_loot, launcher_upgrade, me_powerful_activation, random_quest_hold, recall_wait_reach, sealed_loot, sellable_artifacts, torch_release, town_end_dive
from hengbot.model import DUNGEON_ANGBAND, DUNGEON_YEEK_CAVE, STORE_FULL_SALE_MESSAGES, STORE_HOME, SV_SCROLL_TELEPORT, TVAL_SCROLL, Snapshot
from hengbot.policy_constants import QUEST_STATUS_FINISHED, QUEST_STATUS_REWARDED
from hengbot.quest_strategies import StrategyProfile, class_throwing_items, lower_carries
from hengbot.policy_types import TownVisitLedger
from hengbot.town_visit import floor_holds, is_fresh_visit, town_holds
from hengbot.warrior_optimization import character_intrinsic_flags
from hengbot.item_reservation import decision_memo
from hengbot.equipment_optimizer import equipment_identity
from hengbot.unwanted_kinds import own_book_tvals
from hengbot import me_powers, town_pack_budget, upkeep_substitute


def _stuck_answer(reason: str | None) -> bool:
    """``reason`` is one the stuck count counts or holds: the stuck family, the upkeep between
    searches, the walled loot's melt (sealed_loot), the 50F+ stuck escape's walk or melt
    (deep_teleport.stuck_key) and the detection the walk itself makes due (me_powers
    ``walk_due_cast``).

    The detection (n1-d life-019, Angband 94F, 2026-12-24, decisions 101180 and 101287): the stuck
    escape's walk came DEEP_REDETECT_WALK from the last Detect Evil, the cast's reason reset the
    count at 60, and the wander walked 60 steps before the escape went on, twice."""
    return reason is not None and (
        reason in STUCK_FAMILY_REASONS or reason in STUCK_NEUTRAL_REASONS
        or reason in sealed_loot.REASONS or reason in deep_teleport.STUCK_HELD_REASONS
        or me_powers.walk_due_cast(reason))


class ObservationMixin:
    def observe_town_visit_epoch(self, in_town: bool, turn: int) -> None:
        """Mint the town-visit identity on entry and end it on exit."""
        if in_town:
            deep_stairs.forget_trip(self)   # the next trip counts its stair floors from none
        if not in_town or self._town_visit_epoch is None:
            approach_answer.forget_visit(self)   # no yield wait carries across visits
        if not in_town:
            if self._overweight_surplus_ledger.get("epoch") is not None:
                self._overweight_surplus_ledger = {"epoch": None, "sold": []}
                self._save_overweight_surplus_ledger()
            self._overweight_surplus_disposal = None
            self._home_store_block_owner = None
            self._town_visit_epoch = None
            self._equipment_transaction_visit_closure = None
            self.settle_home_knowledge_request()
        elif self._town_visit_epoch is None:
            self._home_store_block_owner = None
            self._overweight_surplus_disposal = None
            ledger = self._overweight_surplus_ledger
            path = self._overweight_surplus_ledger_path
            if path.exists():
                ledger = json.loads(path.read_text(encoding="utf8"))
                ledger["sold"] = [tuple(signature) for signature in ledger.get("sold", [])]
            self._town_visit_epoch = ledger.get("epoch") or turn
            self._equipment_transaction_visit_closure = None
            self._overweight_surplus_ledger = {
                "epoch": self._town_visit_epoch, "sold": ledger.get("sold", []),
                "sold_counts": ledger.get("sold_counts", [])}
            pending = ledger.get("pending")
            if pending is not None:
                pending["signature"] = tuple(pending["signature"])
                pending["identity"] = tuple(pending["identity"])
                self._overweight_surplus_ledger["pending"] = pending
                self._overweight_surplus_disposal = {"town": pending["town"], "pending": dict(pending)}
            self._clear_equipment_home_deposit_tombstone()
            self._home_capacity_observation = None
            self._home_knowledge_scan_requested = False
            self._home_knowledge_scan_retries_remaining = 1
            self._home_knowledge_scan_leave_turn = None

    def observe_character_snapshot(self, character, *, envelope=None) -> None:
        """Refresh visible mutations and consume an acknowledged equipped dump."""
        if not isinstance(character, dict):
            return
        # Viewer-only cache: the game already includes blows in each hand's value.
        # Use the response's equipment, not a later board's loadout.
        melee = character.get("melee", {})
        if "expected_damage_per_round" in melee and envelope is not None:
            per_round = melee["expected_damage_per_round"]
            self._spectator_melee_expected = {
                "per_round": list(per_round) if per_round is not None else None,
                "equipment": sorted(
                    (row.get("slot"), row.get("name"))
                    for row in envelope.get("equipment", [])
                ),
                "turn": envelope.get("turn"),
            }
        # Viewer-only cache for the Original32 player picture (C screen title).
        if isinstance(character.get("sex"), str):
            self._spectator_sex_title = character["sex"]
        # The realms decide which cheap books are the character's own.
        if "realms" in character:
            self._own_book_tvals = own_book_tvals(character["realms"])
        mutations = character.get("mutations")
        if mutations is not None:
            try:
                self._mutation_signature = tuple(
                    sorted(int(value) for value in mutations)
                )
            except (TypeError, ValueError):
                pass
        if envelope is not None:
            # Older emitters have no response sequence. The ordered CLI
            # dispatch supplies a local sequence without changing the game.
            envelope = dict(envelope)
            envelope.setdefault("sequence", (self._character_response_sequence or 0) + 1)
        self._consume_equipped_character_sheet(character, envelope)
        if envelope is not None:
            self._character_response_sequence = envelope["sequence"]

    def _observe(
        self, snapshot: Snapshot, *, observation: Snapshot | None = None
    ) -> None:
        from hengbot.policy_state import normalize_policy_state
        normalize_policy_state(self)
        self.observe_town_visit_epoch(snapshot.in_town, snapshot.turn)
        if (
            self._fundraising_mode == "scavenge"
            and snapshot.floor_key == (DUNGEON_YEEK_CAVE, 1, 0)
            and getattr(self, "_scavenge_run_start_turn", None) is None
        ):
            self._scavenge_run_start_turn = snapshot.turn
        if snapshot.store is not None and snapshot.store.store_type == STORE_HOME:
            self._record_observed_home_addresses(snapshot)
        elif (snapshot.store is not None and snapshot.store.store_type not in self._store_sale_refused
                and game_messages.shows(snapshot.messages, STORE_FULL_SALE_MESSAGES)):
            # The open store's own refusal (store/sell-order.cpp 「店にはもう置く場所が
            # ありません」) is learnt from the page, whatever the transport reported and
            # whichever seller asked: n1-c life-217 2026-11-19 17:16 sent 'd2y' to the full
            # Magic shop three times in one entry, and again after a Home trip.
            self.note_store_full(snapshot.store.store_type)
        # The threat memo exists only for repeat lookups within ONE decision
        # (gates + telemetry); a new decision must never see the old entries.
        self._threat_prediction_memo.clear()
        self._observe_remove_curse(snapshot)
        self._observe_launcher_enchant(snapshot)
        launcher_upgrade.observe(self, snapshot)
        self._observe_departure_prices(snapshot)
        bm_destruction_fund.observe(self, snapshot)
        home_cash_sale.observe(self, snapshot)
        home_ledger.observe(self, snapshot)   # record only (Home root fix stage 1)
        home_cap.observe(self, snapshot)
        bm_tour.observe(self, snapshot)
        finale_bm_tour.observe(self, snapshot)
        quest_attempt_ledger.observe(self, snapshot)   # record only (quest_value, 2026-11-27)
        quest_entry_supply.observe(self, snapshot)   # the counts a quest floor was entered with
        self._retire_vanished_pending_withdrawals(snapshot)
        previous_floor = self._floor_key
        if previous_floor is None:
            # A restarted process keeps the recall-target switch its previous
            # process decided (alternate_dungeon_record; n1-b life-362).
            alternate_dungeon_record.restore(self, snapshot)
            # The same for the conquest targets' budget (conquest_budget, 2026-11-26).
            conquest_budget.restore(self, snapshot)
        if self._breeder_fled_floor is not None and (
            snapshot.in_town
            or snapshot.floor_key[0] != self._breeder_fled_floor[0]
        ):
            self._breeder_fled_floor = None
        if self._emergency_recall_sanctioned:
            if previous_floor is not None and previous_floor != snapshot.floor_key:
                self._emergency_recall_sanctioned = False
            elif (
                self._town_blocked_reason != "repetition"
                and not snapshot.player.recalling
            ):
                self._emergency_recall_sanctioned = False
        if snapshot.in_town and not self._town_was_in_town:
            previous_ledger = self._town_visit_ledger
            self._town_visit_ledger = TownVisitLedger()
            self._town_visit_ledger.purchase_churn_exclusions.update(
                getattr(previous_ledger, "purchase_churn_exclusions", ())
            )
            self._town_visit_ledger.purchase_churn_class_exclusions.update(
                getattr(previous_ledger, "purchase_churn_class_exclusions", ())
            )
            if (
                getattr(self, "_home_visit", None) is not None
                and not self._home_visit.active
            ):
                self._home_visit.reset_epoch()
            self._unknown_lantern_departure_refilled = False
            self._abandoned_quest_carry_requirements.clear()
            if previous_floor is not None and previous_floor[1] > 0:
                # The supplier circuit is one town stay's: its towns were tried, or closed by a
                # refused fare, for that stay (policy_shop ``_cross_town_shopping_key``).  The
                # ordinary recall read forgot it, the forced departure did not: n1-b life-472's
                # towns, the last closed at 767 gold on 2026-12-28 11:08:34, still read as tried
                # five dives later, with 4,902 gold at 11:13:57.  A circuit with a town still to ask
                # goes on: the same character's, untried, was forgotten at 20:55:47; a new one was
                # refused for the Restore potions' price, and it dived to 95F with 0 Cure Critical.
                # It goes on as this stay's own (``_renew_cross_town_circuit``).
                circuit = self._cross_town_shopping
                if circuit is not None and set(circuit.candidate_order) <= set(circuit.tried_towns):
                    self._cross_town_shopping = None
                elif circuit is not None:
                    self._renew_cross_town_circuit(snapshot)
        self._town_was_in_town = snapshot.in_town
        if previous_floor is None and snapshot.in_town and snapshot.player.recalling:
            self._startup_town_recall = True
        current_town_id = (
            self._effective_town_id(snapshot) if snapshot.in_town else None
        )
        town_changed = (
            current_town_id is not None
            and self._observed_town_id is not None
            and current_town_id != self._observed_town_id
        )
        if town_changed:
            # Shelf facts and store bounds describe the town just left.
            # Arrival must observe the new suppliers before declaring stock-out.
            previous_ledger = self._town_visit_ledger
            self._town_visit_ledger = TownVisitLedger()
            self._town_visit_ledger.purchase_churn_exclusions.update(
                getattr(previous_ledger, "purchase_churn_exclusions", ())
            )
            self._town_visit_ledger.purchase_churn_class_exclusions.update(
                getattr(previous_ledger, "purchase_churn_class_exclusions", ())
            )
            self._town_supplier_stock_observations.clear()
            # The pages too: the supply ledger reads a seen page as this town's
            # shelf, and the old town's empty Temple would declare a Word of
            # Recall stock-out in the town the circuit came to buy it in
            # (recall_stockout_travel, owner 2026-11-17).
            self._town_supplier_stock.clear()
        self._observed_town_id = current_town_id
        self._observe_stair_command(snapshot, observation=observation)
        if not snapshot.in_town and snapshot.player.recalling:
            self._saw_dungeon_recall = True
            self._emergency_return_active = False
        if (
            snapshot.in_town
            and previous_floor is not None
            and previous_floor[1] > 0
            and previous_floor != snapshot.floor_key
            and self._saw_dungeon_recall
        ):
            self._home_disposal_pass = self._home_disposal.note_dungeon_recall()
            # Owner 2026-11-17 「帰還で町に戻るたび」: this return's Black Market tour.
            bm_tour.note_recall_return(self, snapshot)
            self._home_disposal_seen_pages.clear()
            self._home_disposal_candidates.clear()
            self._saw_dungeon_recall = False
            self._town_errand_plan = None
            self._town_store_attempted.pop(STORE_HOME, None)
        if snapshot.in_town:
            self._home_disposal.reload_decisions()
        if previous_floor is not None and previous_floor != snapshot.floor_key:
            self._quest_strategy_visible_targets.clear()
            self._quest_strategy_cleared_targets.clear()
            self._quest_strategy_pending_recovery.clear()
            self._quest_strategy_recovery_claims.clear()
            self._quest_strategy_recovery_pickup_prepared = None
            self._quest_strategy_recovery_pickup_prepared_key = None
            self._quest_strategy_recovery_pickup_posted = None
            self._quest_strategy_initial_hold_turns.clear()
            self._quest_strategy_surveyed_placements.clear()
            self._quest_strategy_sweep_rounds.clear()
            self._quest_strategy_opening_phase.clear()
            self._quest_strategy_hold_positions.clear()
            self._quest_strategy_post_wave_light_attempted.clear()
            if (
                self._quest_regen_phase == "ascend"
                and self._quest_regen_id is not None
                and snapshot.floor_key[0] == previous_floor[0]
                and snapshot.floor_key[1] == previous_floor[1] - 1
            ):
                self._quest_regen_phase = "descend"
            self._fruitless_disengage_floor = None
            self._fruitless_disengage_decisions = 0
            if self.fixed_quest_supported(snapshot.floor_key[2]):
                self._fixed_quest_speed_floor = snapshot.floor_key
                self._fixed_quest_speed_attempted = False
            else:
                self._fixed_quest_speed_floor = None
                self._fixed_quest_speed_attempted = False
            # Surface-travel bookkeeping is per-visit: positions repeat across
            # town visits (static map), so a stale no-progress latch from the
            # previous visit would suppress native travel forever.
            self._release_town_travel_claim("town-travel:floor-changed")
            # The town's hold flags end with the floor (town_visit.TownHolds).
            town_holds(self).release()
        elif town_changed:
            # Inn travel keeps the surface floor key at (0, 0, 0), but it is a
            # new town visit with different stores and routes.  Carrying the
            # previous town's cycle debt made the first ordinary shopping pass
            # in the destination look like a second repetition offense.
            self._release_town_travel_claim("town-travel:town-changed")
            # The town's hold flags end with the town (town_visit.TownHolds),
            # and the town change forgets three more.
            town_holds(self).release()
            self._town_wander_streak = 0
            self._town_blocked_reason = None
            self._town_visit_unready_recall_cancelled = False
            self._town_store_attempted.clear()
            self._shopping_stuck = False
            self._shop_approach_stuck_count = 0
            self._shop_approach_stuck_store = None
            self._shop_approach_previous_origin = None
            self._staged_shop_approach = None
            self._pending_shop_approach = None
            self._shopping_abandoned = False
        # Count consecutive "stuck" turns on a dungeon floor — searching, probing,
        # breaking out or wandering, but never actually exploring a frontier or
        # fighting (reset by any such progress, or by reaching town) — so a
        # walled-off level triggers a Word-of-Recall escape instead of trapping
        # the bot forever.
        # The previous decision's label, as the escape count below reads it: a Magic-Eater menu
        # label (an absorbed power's ``:absorbed-power``) is dropped at this decision's start
        # (me_powers.drop_standing_label) before this observation.  Read bare, the absorbed
        # Stone to Mud of the walled loot's melt (sealed_loot) reset the count it holds, and the
        # secret-wall walk took the next 60 decisions away from the wall before the stuck escape
        # walked back for one more cast: n1-c life-232 (Orc cave 23F, 2026-12-06 07:59).
        previous = self.last_reason or getattr(self, "_decision_entry_reason", "") or ""
        if not snapshot.in_town and previous in STUCK_FAMILY_REASONS:
            self._stuck_escape_streak += 1
        elif not snapshot.in_town and _stuck_answer(previous):
            # Upkeep between searches, the melt into a walled pocket of loot (sealed_loot), the
            # 50F+ stuck escape's walk or melt toward a goal (deep_teleport.stuck_key), or the
            # detection a walk makes due: hold the streak, do not reset it.
            pass
        elif not snapshot.in_town and _stuck_answer(upkeep_substitute.replaced_reason(self, previous)):
            # An upkeep posted in place of the ladder's stuck answer (the haste dose in place of
            # the stuck escape's melt walk) is no progress: hold the streak (upkeep_substitute,
            # n1-c life-232 Angband 90F: the dose reset it at 60 every time, an hour of wander).
            pass
        else:
            self._stuck_escape_streak = 0
        # Town circuit breaker (see TOWN_WANDER_LIMIT): count the mirror-image
        # streak for town. Any other reason, or leaving town, resets it — the
        # latch below only fires on a genuinely unbroken run of dead-end turns.
        if snapshot.in_town and self.last_reason in TOWN_WANDER_REASONS:
            self._town_wander_streak += 1
        else:
            self._town_wander_streak = 0
        # Generic town-repetition detector (see TOWN_CYCLE_WINDOW): record the
        # previous decision's signature; any real progress (gold, pack or
        # equipment change) resets the window.
        if snapshot.in_town:
            plan = self._town_errand_plan
            marker = (
                snapshot.player.gold,
                len(snapshot.inventory),
                len(snapshot.equipment),
                self._identification_need,
                self._equipment_catalog.home_scan_complete,
                tuple(plan.completed_this_visit) if plan is not None else (),
                tuple(plan.blocked_this_visit) if plan is not None else (),
                # A Home take that piles onto a carried stack changes neither the gold nor the
                # stack count (home_round_trip ``transfers_made``).
                home_round_trip.transfers_made(self),
            )
            if marker != self._town_progress_marker:
                had_marker = self._town_progress_marker is not None
                self._town_progress_marker = marker
                self._town_signature_history.clear()
                self._town_no_progress_count = 0
                self._town_visit_ledger.passes_since_progress = 0
                if had_marker:
                    # Completing an identification/home-scan/errand stage is
                    # real workflow progress even when gold and pack counts do
                    # not change. Do not carry an earlier entrance-wait offense
                    # across that boundary and mislabel the next store visit as
                    # a second town cycle.
                    self._town_cycle_pending = False
                    self._town_cycle_breaks = 0
            if (
                self.last_reason
                and not any(
                    self.last_reason == ignored
                    or self.last_reason.startswith(f"{ignored}:")
                    for ignored in TOWN_CYCLE_IGNORED_REASONS
                )
                and self.last_reason not in HOME_PLAN_OWNED_PROCESSING_REASONS
            ):
                position = snapshot.player.position
                self._town_signature_history.append(
                    (self.last_reason, position.y, position.x)
                )
                self._town_no_progress_count += 1
                self._town_visit_ledger.passes_since_progress += 1
                if (
                    self._town_cycle_detected()
                    or self._town_no_progress_count >= TOWN_NO_PROGRESS_LIMIT
                ):
                    self._town_cycle_pending = True
                    self._town_signature_history.clear()
                    self._town_no_progress_count = 0
        else:
            self._town_signature_history.clear()
            self._town_progress_marker = None
            self._town_no_progress_count = 0
        if (
            snapshot.in_town
            and self._town_wander_streak >= TOWN_WANDER_LIMIT
            and not self._town_cycle_pending
        ):
            # A long but spatially varied wander will not satisfy the generic
            # repeated-signature detector.  Feed it into the same bounded
            # repair path anyway: the first offense suppresses errands and
            # forces departure, while a second offense stops visibly.
            self._town_cycle_pending = True
        # Track how long we have been stuck in town wielding only a pickaxe: the pre-recall
        # weapon check blocks a dive until we re-arm, and this backstop lets us dive anyway
        # if we simply own no combat weapon. Only in-town decisions count — a digger worn
        # for legitimate mining (in the dungeon) must not trip it.
        if snapshot.in_town and self._equipped_digging_tool(snapshot) is not None:
            self._weapon_block_streak += 1
        else:
            self._weapon_block_streak = 0
        if not snapshot.in_town:
            # Away from town, clear the "Home is full" latch so the next visit
            # re-checks (the bot may have withdrawn items or a later Home differs).
            self._home_deposit_abandoned = False
            self._home_rejected_deposits.clear()
            self._home_full_rejected_deposits.clear()
            self._device_identify_watch = None
            self._device_identify_fail_streak = 0
        if snapshot.in_town:
            self._unidentifiable_sigs.clear()
            self._identify_watch = None
            self._identify_fail_streak = 0
            # A store latched into _town_store_attempted (nothing to buy/sell on
            # that visit) would otherwise stay skipped for the rest of an
            # abnormally long town stay, even though real time (game turns) has
            # passed and it may have restocked. Expire each latch on its own
            # schedule so supplies bought there are periodically re-checked
            # instead of draining unnoticed forever (see STORE_RETRY_TURNS).
            expired_stores = [
                store_type
                for store_type, latched_at in self._town_store_attempted.items()
                if snapshot.turn - latched_at >= STORE_RETRY_TURNS
            ]
            for store_type in expired_stores:
                del self._town_store_attempted[store_type]
                if store_type == STORE_HOME:
                    self._home_latch_active = None
        if (
            snapshot.in_town
            and snapshot.player.class_id >= 0
            and snapshot.player.level >= 2
        ):
            # A process restart loses the in-memory deepest-floor watermark.
            # A developed strict-mode character must not regress to the depth-1
            # shopping plan and enter without the depth-2 lantern/escape kit.
            self._deepest_level = max(self._deepest_level, 1)
        # recall_depth is the save-backed deepest level reached in the recall
        # target dungeon (where Word of Recall lands). Unlike the in-memory
        # watermark it survives a restart, so seed from it — otherwise a resumed
        # bot forgets it has been to 5F+ and walks in from the entrance instead of
        # recalling, re-descending the very floors recall exists to skip.
        self._deepest_level = max(self._deepest_level, snapshot.recall_depth)
        if snapshot.dungeon_level > 0:
            self._deepest_level = max(self._deepest_level, snapshot.dungeon_level)

        # The target the bot pursued up to this board, i.e. the recall target of
        # a dive that ends on it.  Target selection below starts over from
        # Angband once its recall is unlocked and only then re-applies an active
        # alternate or conquest target, so the dive judgement (which reads
        # _target_dungeon_id after that reset) sees Angband for every such dive;
        # the guardian-bounce count reads this instead.
        # Release destinations retained by an older policy/checkpoint. Do this
        # before applying alternates and conquest, including when already in
        # an excluded dungeon. Select a safe entered replacement before town
        # work computes its departure needs; the ordinary fallback remains when
        # none exists. Exclusion is not evidence of excessive dungeon depth.
        excluded_destination = (
            not self._destination_allowed(snapshot, self._target_dungeon_id)
            or (self._alternate_dungeon is not None
                and not self._destination_allowed(snapshot, self._alternate_dungeon))
            or (self._conquest_committed is not None
                and not self._destination_allowed(snapshot, self._conquest_committed))
        )
        if (self._alternate_dungeon is not None
                and not self._destination_allowed(snapshot, self._alternate_dungeon)):
            self._alternate_dungeon = None
            self._alternate_dungeon_reason = None
        if not self._destination_allowed(snapshot, self._target_dungeon_id):
            self._target_dungeon_id = DUNGEON_YEEK_CAVE
            self._target_dungeon_reason = "initial_yeek_cave"
        pursued_target = self._target_dungeon_id
        random_quest_hold.settle_target(self, snapshot)
        if random_quest_hold.entry_refused(snapshot, DUNGEON_ANGBAND, self):
            self._rumor_unlock_pending = False
            if self._alternate_dungeon == DUNGEON_ANGBAND:
                self._alternate_dungeon = None
                self._alternate_dungeon_reason = None
        elif snapshot.angband_recall_unlocked:
            self._target_dungeon_id = DUNGEON_ANGBAND
            self._target_dungeon_reason = "angband_recall_unlocked"
            self._rumor_unlock_pending = False
        elif (
            (quest_14 := snapshot.quests.get(14)) is not None
            and quest_14.status in {QUEST_STATUS_REWARDED, QUEST_STATUS_FINISHED}
        ):
            self._rumor_unlock_pending = True
        if (
            self._town_travel_rumor_pending is not None
            and snapshot.visited_town_ids is not None
            and self._town_travel_rumor_pending in snapshot.visited_town_ids
        ):
            self._town_travel_rumor_pending = None

        # --- Over-extension: recall into a level-appropriate dungeon when the main
        # one is too deep to loot. On each dive of the recall target, track both the
        # loot grabbed and the emergency escapes forced; a dive that came back with
        # almost nothing AND had to bail out repeatedly (see OVEREXTEND_* limits) is
        # judged over-extended. A run of them means the dungeon is beyond the
        # character's ability, so switch to a shallower already-unlocked dungeon
        # whose landing depth satisfies the required abilities. ---
        prev_dungeon = previous_floor[0] if previous_floor else 0
        judged_dungeon = None  # the dungeon of a dive that ends on this board
        if not snapshot.in_town:
            if prev_dungeon == 0:  # descended from town: a fresh dive begins
                self._dive_dungeon = snapshot.floor_key[0]
                self._dive_start_recall_depth = snapshot.dungeon_recall_depths.get(
                    self._dive_dungeon,
                    snapshot.recall_depth
                    if snapshot.recall_dungeon_id == self._dive_dungeon
                    else snapshot.dungeon_level,
                )
                dive_haul.start(self, snapshot)
                departure_shed.record_dive_start(self, snapshot)
                escape_count.start_dive(self)
                over_extension.start_dive(self)
                # Set by _should_start_town_return when THIS dive's return
                # starts on a guardian floor the kit cannot pass.
                self._dive_guardian_return = False
                self._dive_next_floor_allowed = False
            # Coordinator 2026-11-30 (n1-b life-424, Angband 30F without resist_chaos): whether
            # the stairs' depth gate let the worn kit onto the floor below the dive's landing on
            # any board of the dive (``_descent_ability_refused``, the one answer the stairs read).
            # Read on the dive's boards, not the town arrival's: a digger in the hands at the
            # arrival (its first dive of 14:55-15:03) is no answer about the dive.
            if (snapshot.floor_key[0] == self._dive_dungeon
                    and not getattr(self, "_dive_next_floor_allowed", True)
                    and not self._descent_ability_refused(
                        snapshot, (self._dive_start_recall_depth or 0) + 1)):
                self._dive_next_floor_allowed = True
            # Owner 2026-11-15: what entered the pack, judged at the dive's end by what is kept.
            dive_haul.board(self, snapshot)
            # Supervisor 2026-12-17: the finale's expedition is marked while it runs; the town
            # arrival that ends it has already dropped the lifted cap (over_extension).
            over_extension.note_board(self)
            # The escape the previous decision took.  A Magic-Eater menu label (the absorbed
            # power's ``:absorbed-power`` escapes, reasons.EMERGENCY / RELOCATING) is dropped at
            # this decision's start (me_powers.drop_standing_label, 2026-11-24) before this
            # observation; the label the decision started with still names it.  n1-b life-421
            # (Angband 49F, 2026-11-28 23:24:57): the absorbed Teleportation from an unseen caster
            # whose darkness storm had hit (proof, line_of_fire) was never counted.
            escape = self.last_reason or getattr(self, "_decision_entry_reason", "") or ""
            if escape in EMERGENCY_ESCAPE_REASONS:
                # Coordinator 2026-12-04 (n1-c life-230): the emergency escape the decision sent
                # joins the count; no second line of fire judges it (escape_count.joined).
                if escape_count.joined(self, escape):
                    escape_count.count(self, judged=not dive_floor.climbing_floor(
                        self, snapshot, previous_floor))
            elif escape in RELOCATING_ESCAPE_REASONS and escape_count.joined(
                    self, escape) and (
                previous_floor != snapshot.floor_key
                or (
                    self._last_position is not None
                    and snapshot.player.position != self._last_position
                )
            ):
                # User 2026-10-02 13:4x 「逃走も緊急脱出に数える」: a status-
                # threat teleport/phase read or stairs taken counts as an
                # emergency once it relocated us; the second one of a dive
                # returns to town whether or not the threat was lethal.
                # Owner 2026-11-09 「全部の逃げを数える」: every relocating
                # escape from enemies does (RELOCATING_ESCAPE_REASONS).
                # One decided on a Castle climb floor is no over-extension
                # evidence (dive_floor.climbing_floor, owner 2026-11-17).
                escape_count.count(self, judged=not dive_floor.climbing_floor(
                    self, snapshot, previous_floor))
                # Owner 2026-11-22 「上りの間は即死以外でもテレポートを許すが」: not on a climb
                # floor (escape_count.returns_on).
                if (self._dive_emergencies >= EMERGENCY_RETURN_COUNT
                        and escape_count.returns_on(self, snapshot, previous_floor)):
                    return_start.start(self, "emergency-repeat")
            elif reasons.emergency_destruction(escape):
                # Supervisor 2026-11-29 (overextend_ceiling): the dive's over-extension evidence
                # only, never the floor's two-escape return (owner 2026-11-04).  Not on a band
                # floor of the Ring of Speed hunt (ring_band, supervisor 2026-12-03): there it is
                # the band's ordinary answer to a sensed T1, not over-extension.
                escape_count.destruction(self, judged=not dive_floor.climbing_floor(
                    self, snapshot, previous_floor) and ring_band.destruction_judged(
                        self, previous_floor))
            # Owner 2026-11-11 「逃げは階が変わればリセット。」: the escape that left a floor
            # was counted for it above; the new floor starts at 0 (escape_count).
            escape_count.after_board(self, snapshot, previous_floor)
            line_of_fire.new_board(self, snapshot)
        elif prev_dungeon != 0 and self._dive_dungeon is not None:
            # A dive just ended. Judge only normal dives of the recall target —
            # fundraising mining of the Yeek Cave is a separate mode, not a dive.
            normal_dive = self._fundraising_mode not in {
                "prepare", "mine", "scavenge"
            }
            # Only a return THIS dive started on the guardian floor counts:
            # _last_return_trigger outlives its return, and several returns
            # (stuck/livelock recall escapes, full-pack triage, disengage and
            # breeder-breakthrough recalls) never write it.
            guardian_bounce = (
                self._last_return_trigger == "guardian-kit-insufficient"
                and getattr(self, "_dive_guardian_return", False)
            )
            judged_dungeon = self._dive_dungeon
            # Owner 2026-11-15 「持ち帰るべき有効な品を5つ以上拾う」: the haul is what is kept.
            self._dive_kept_loot = dive_haul.kept(self, snapshot)
            dive_haul.end(self)
            if self._dive_dungeon == self._target_dungeon_id and normal_dive:
                start_depth = self._dive_start_recall_depth or 0
                end_depth = snapshot.dungeon_recall_depths.get(
                    self._dive_dungeon,
                    snapshot.recall_depth
                    if snapshot.recall_dungeon_id == self._dive_dungeon
                    else start_depth,
                )
                dungeon_info = self._dungeon_knowledge.get(self._dive_dungeon)
                # A dive that started on the floor above a guardian floor the kit
                # cannot pass is at its ceiling, as one at max_depth is: the descent
                # is refused there (C2), so it is no lack of depth progress.
                # The unsafe-recall fallback's Castle is explored in its band,
                # not dived for depth (dive_floor, owner 2026-11-17); a dive
                # landing at or below the Angband cap is at its ceiling too
                # (angband_cap, owner 2026-11-19).  Nor is a dive on whose every board the
                # depth-requirement gate refused the next floor to the worn kit: the stairs' own
                # answer (``_dive_next_floor_allowed``, coordinator 2026-11-30, n1-b life-424's
                # Angband 30F without resist_chaos); the count is left as it is, neither raised
                # nor reset.  A checkpoint from before reads True (counted as before).
                can_descend_further = (
                    self._dive_dungeon != dive_floor.climb_dungeon(self)
                    and not angband_cap.capped_at(self._dive_dungeon, start_depth + 1, self)
                    and dungeon_info is not None
                    and dungeon_info.max_depth > 0
                    and start_depth < dungeon_info.max_depth
                    and not self._guardian_floor_blocked(
                        snapshot, self._dive_dungeon, start_depth + 1
                    )
                    and getattr(self, "_dive_next_floor_allowed", True)
                )
                if end_depth > start_depth:
                    self._no_depth_progress_dives = 0
                elif can_descend_further:
                    self._no_depth_progress_dives += 1
                over_extension.judge_dive(self, snapshot, guardian_bounce=guardian_bounce,
                                          dungeon_id=judged_dungeon)
            elif self._dive_dungeon == pursued_target and normal_dive:
                # A dive of an alternate or conquest target while Angband's
                # recall is unlocked: the judgement above reads the Angband
                # target this observation already reset, so it never sees
                # these dives (live 2026-09-25: seven Orc-cave bounces, streak
                # held at 0).  The depth-progress judgement keeps judging
                # exactly the dives it judged before; the streak counts the
                # alternate's and the conquest target's emergencies too
                # (owner 2026-11-01, D57 and answer 5) -- except for a character held at Angband
                # 50F+, whose streak is Angband's (over_extension, 2026-12-17).
                over_extension.judge_dive(self, snapshot, guardian_bounce=guardian_bounce,
                                          dungeon_id=judged_dungeon)
            alternate_lease.dive_ended(self, judged_dungeon, normal_dive)
            self._dive_dungeon = None
            self._dive_start_recall_depth = None
        conquered_now = set(snapshot.conquered_dungeon_ids)
        first_observation = previous_floor is None
        if first_observation:
            # A resumed process sees historical conquests as its baseline.
            self._conquered_seen |= conquered_now
            if snapshot.yeek_cave_conquered:
                self._yeek_conquest_processed = True
        newly_conquered = conquered_now - self._conquered_seen
        if newly_conquered:
            # A guardian clear ends the current over-extension diversion. Let
            # ordinary target selection choose the next conquest/default dive.
            self._alternate_dungeon = None
            self._last_overextended_depth = 0
            alternate_lease.forget(self)
        if snapshot.in_town and prev_dungeon != 0:
            # Owner 2026-11-17 「町に戻るたびに条件を見て挑む」: the first step of the town's
            # destination, before this board's valves -- a held alternate (no running lease, no
            # conquest target, owner 2026-11-18) gives way to Angband when its landing qualifies
            # (alternate_lease.challenge); no over-extension evidence.
            alternate_lease.challenge(self, snapshot)
        # Owner 2026-11-19 「鉄獄50F以降は浅い階層へのフォールバックをやめる。行き先を変えるのは
        # ダンジョンの主討伐のみとする。」: a held fallback switch of a character held at Angband
        # 50F+ is dropped on every town board (angband_hold); the valves below pick nothing for it.
        angband_hold.settle(self, snapshot)
        # Owner 2026-11-25: the deepest other dungeon a 96F+ dive for the finale's gold took is
        # dropped once that dive is over; the finale's preparation reads its rows again.
        finale_bm_tour.settle_dive(self, snapshot)
        # Coordinator 2026-12-18: the town end's dive (only optional equipment work left, Home
        # unable to serve it) is held until the first town board after it (town_end_dive).
        town_end_dive.settle(self, snapshot, returned=prev_dungeon != 0)
        # Supervisor 2026-12-20: a climb from a pinned guardian floor that came back to town still
        # pinned is not tried again in this town visit (guardian_landing ``observe_climb``).
        guardian_landing.observe_climb(self, snapshot, returned=prev_dungeon != 0)
        # Supervisor 2026-11-29: a held character's streak lowers Angband's cap (no dungeon is
        # picked for it, owner 2026-11-19), at its own limit (overextend_ceiling).
        overextend_ceiling.settle(self, snapshot)
        if overextend_ceiling.applies(self, snapshot):
            overextend_ceiling.trip(self, snapshot)
        elif snapshot.in_town and self._target_empty_dives >= EMPTY_DIVE_LIMIT:
            # User decision 2026-09-25 (guardian-recall-pingpong-r2,
            # 「倒せない階でなければ深くても可」): when every dive of the streak
            # was a guardian bounce, the character was not over-extended by
            # depth, so the switch may land deeper than the bounced landing as
            # long as that landing is not a guardian floor the kit cannot pass.
            guardian_bounces_only = (
                getattr(self, "_guardian_bounce_dives", 0)
                >= self._target_empty_dives
            )
            bounced_dungeon = (
                judged_dungeon if judged_dungeon is not None else pursued_target
            )
            self._last_overextended_depth = snapshot.recall_depth
            # Owner 2026-11-10 (n1-b life-362, over-extended in Angband 70F and
            # the Mountain 50F, sent to the Orc cave 23F): 「収まる中で一番深い
            # 所へ」 -- an over-extended streak takes the deepest entered landing
            # shallower than the depth that was too hard (the Castle 32F there),
            # not the shallowest.  The guardian valve was never over-extended by
            # depth and keeps its own order (Angband first, then the shallowest).
            alt = self._pick_alternate_dungeon(
                snapshot,
                prefer_deepest=not guardian_bounces_only,
                guardian_bounced_dungeon=(
                    bounced_dungeon if guardian_bounces_only else None
                ),
            )
            if alt is not None:
                previous_alternate = self._alternate_dungeon
                previous_reason = self._alternate_dungeon_reason
                self._alternate_dungeon = alt
                self._alternate_dungeon_reason = (
                    "guardian_bounce_valve" if guardian_bounces_only
                    else "over_extended_dives"
                )
                dive_floor.bind(self, snapshot, alt)
                if not guardian_bounces_only:
                    alternate_lease.switched(self, previous_alternate, previous_reason)
                # The safety valve must demote even a latched conquest target.
                # It may be selected again after the existing alternate period,
                # but must not immediately override the alternate below.
                self._conquest_committed = None
            elif guardian_bounces_only:
                # No alternate landing: a rumor may open one.  Without one the
                # town's recall read point gives the switch's last answers
                # (guardian_bounce_fallback: the Yeek cave, else the mining
                # set), not a stop (supervisor 2026-12-07, n1-b life-435; it
                # replaces the 2026-09-25 「見える形で停止する」 latched here).
                guardian_rumor.arm(self, snapshot, bounced_dungeon)
            self._target_empty_dives = 0
            self._guardian_bounce_dives = 0
        if (
            snapshot.in_town
            and not alternate_lease.diverts(self, snapshot)
            and self._no_depth_progress_dives >= NO_DEPTH_PROGRESS_DIVE_LIMIT
        ):
            # Five complete expeditions without increasing the saved Recall
            # depth is a lack of strategic progress even when they recovered
            # miscellaneous loot.  Farm the deepest already-unlocked safe
            # alternative below the blocked landing depth instead of repeating
            # the same Angband floor indefinitely.
            blocked_depth = max(1, snapshot.recall_depth)
            self._last_overextended_depth = blocked_depth
            alt = self._pick_alternate_dungeon(
                snapshot,
                max_entry_depth=max(1, blocked_depth - 1),
                prefer_deepest=True,
            )
            if alt is not None:
                previous_alternate = self._alternate_dungeon
                previous_reason = self._alternate_dungeon_reason
                self._alternate_dungeon = alt
                self._alternate_dungeon_reason = "no_depth_progress"
                dive_floor.bind(self, snapshot, alt)
                self._conquest_committed = None
                alternate_lease.switched(self, previous_alternate, previous_reason)
            self._no_depth_progress_dives = 0
        # Owner 2026-11-11 (C3, C5): the over-extension switch ends after its lease and the
        # target is the deepest recall destination again.
        alternate_lease.settle(self, snapshot)
        # Owner 2026-11-13: a held fallback switch landing under the floor ends the same way.
        fallback_depth_floor.settle(self, snapshot)
        guardian_rumor.settle(self, snapshot)
        # Supervisor 2026-12-07: the guardian switch's Yeek cave ends on every return, so the
        # guardian is asked again (guardian_bounce_fallback).
        guardian_bounce_fallback.settle(self, snapshot, prev_dungeon != 0)
        # A switched target overrides the ordinary selection until its lifecycle
        # ends through conquest, loadout-fallback completion, replacement, or the
        # end of an over-extension switch's lease (alternate_lease, owner 2026-11-11).
        if self._alternate_dungeon is not None:
            if (
                self._alternate_dungeon in snapshot.entered_dungeon_ids
                or self._alternate_dungeon == DUNGEON_ANGBAND
            ):
                self._target_dungeon_id = self._alternate_dungeon
                if self._alternate_dungeon == DUNGEON_ANGBAND:
                    self._rumor_unlock_pending = not snapshot.angband_recall_unlocked
                # The alternate keeps the reason it was switched to.
                self._target_dungeon_reason = (
                    self._alternate_dungeon_reason or "alternate_dungeon"
                )

        # The conquest target's budget (conquest_budget, 2026-11-26): this board's trip or meeting
        # with the guardian is counted before the selection reads it.
        conquest_budget.observe(self, snapshot, previous_floor)
        # HIGHEST PRIORITY target: clear an unconquered dungeon whose bottom is within
        # our resistance limit, for the final guardian's gear. It normally overrides
        # Angband, but the over-extension safety valve temporarily demotes it while
        # the existing alternate lifecycle is active.
        conquest = (
            self._conquest_target(snapshot)
            if self._alternate_dungeon is None
            else None
        )
        if conquest is not None:
            self._target_dungeon_id = conquest
            self._target_dungeon_reason = "conquest"
            # Fundraising is only superseded when the conquest expedition can
            # actually leave town.  In particular, poverty plus a supply gap is
            # still a fundraising problem even when the guardian fight itself is
            # viable.  Remember successful clears by target so observe cannot
            # repeatedly undo a mode re-established by decide.
            if (
                snapshot.in_town
                and conquest != self._fundraising_cleared_for_conquest
                and self._conquest_departure_ready(snapshot)
            ):
                self._fundraising_mode = None
                self._planned_mining_runs = None
                self._fundraising_cleared_for_conquest = conquest

        if (excluded_destination and self._alternate_dungeon is None
                and conquest is None
                and self._fundraising_mode not in {"mine", "scavenge"}):
            alternate = self._pick_alternate_dungeon(
                snapshot, require_shallower=False,
            )
            if alternate is not None:
                self._alternate_dungeon = alternate
                self._alternate_dungeon_reason = "safe_fallback"
                self._target_dungeon_id = alternate
                self._target_dungeon_reason = "safe_fallback"
                self._conquest_committed = None
        quest_dungeon = self._taken_kill_quest_dungeon(snapshot)
        if quest_dungeon is not None:
            self._target_dungeon_id = quest_dungeon
            self._target_dungeon_reason = "quest_dungeon"

        # Fresh conquest: the char just killed a dungeon's final guardian while
        # standing in it. Latch it so the loot phase grabs the drop before recalling
        # out (the user flagged the Yeek Cave reward being left behind). Cleared on
        # reaching town.
        current_dungeon = snapshot.floor_key[0]
        if (
            not snapshot.in_town
            and current_dungeon != DUNGEON_YEEK_CAVE
            and current_dungeon in newly_conquered
        ):
            self._victory_loot_dungeon = current_dungeon
        self._conquered_seen |= conquered_now
        if snapshot.in_town:
            self._victory_loot_dungeon = None

        self._track_idle_items(snapshot, previous_floor)

        if not snapshot.in_town:
            self._startup_town_recall = False
            # The hands a mining run's return lent stay lent within that town visit only.
            mining_loadout.end_lending(self)
            # Left town for the dungeon: re-arm the pre-dive character dump so the
            # next town departure writes a fresh sheet, and clear the shopping-stuck
            # latch so a fresh town visit re-tries the stores.
            self._char_dump_done_this_visit = False
            self._shopping_stuck = False
            self._shop_approach_stuck_count = 0
            self._shop_approach_stuck_store = None
            self._shop_approach_previous_origin = None
            self._staged_shop_approach = None
            self._pending_shop_approach = None
            self._home_processing_seen_pages.clear()
            self._home_withdraw_page_probe = None
            self._home_digger_seen_pages.clear()
            self._home_pending_batch.clear()
            getattr(self, "_home_pending_quantities", {}).clear()
            self._home_procurement_batch_active = False
            self._home_batch_review_items.clear()
            self._home_active_from_batch = False
            self._release_claim_goal(
                "target-unobserved", owners=("home-visit", "home-errand"),
                kinds=("Observe",), sources=("store-operation",),
            )
            self._home_atomic_withdraw_pending = None
            self._home_atomic_withdraw_move_identity = None
            self._home_identify_staff_sale_pending = False
            self._home_identify_staff_sold_this_magic_visit = False
            self._home_digger_withdraw_pending = False
            self._equipment_transaction_failed_items.clear()
            self.__dict__.pop("_equipment_curse_refused_ids", None)
            self._equipment_retired_worn_item_ids = frozenset()
            self._equipment_optional_failure_pending = None
            self._equipment_quarantine_second_chance_ids.clear()
            self._equipment_quarantine_burned_ids.clear()

        if (
            snapshot.floor_key[0] == DUNGEON_YEEK_CAVE
            and DUNGEON_YEEK_CAVE in newly_conquered
            and self._fundraising_mode is None
            and not self._yeek_conquest_processed
        ):
            self._yeek_victory_loot = True

        returned_from_fundraising = (
            snapshot.in_town
            and previous_floor is not None
            and previous_floor[0] == DUNGEON_YEEK_CAVE
            and previous_floor[1] == 1
            and self._fundraising_mode in {"mine", "scavenge"}
        )
        # A run ended by a ruled-out unique (owner 2026-10-31) is not a
        # completed or short run: the planned run is made again on a fresh
        # floor instead of advancing the run and stockout-cycle limits.
        aborted_run = getattr(self, "_mining_abort_floor", None) == previous_floor
        if snapshot.in_town:
            self._mining_abort_floor = None
        if returned_from_fundraising:
            # The run's digger stays in hand through this visit until it opens the next
            # mining set or asks for an ordinary departure (mining_loadout.hands_lent).
            mining_loadout.note_run_return(self, snapshot)
            if (getattr(self, "_supply_stockout_gold_target", None) is not None
                    and not aborted_run):
                self._supply_stockout_cycles = getattr(self, "_supply_stockout_cycles", 0) + 1
            if (self._fundraising_mode == "mine"
                    or getattr(self, "_supply_stockout_gold_target", None) is not None
                    or getattr(self, "_no_safe_destination_set", False)) and not aborted_run:
                self._mining_runs_completed += 1
            if self._fundraising_mode == "scavenge":
                self._sell_scavenged_consumables = True
            if not aborted_run:
                # The town end's cycle is one run: its set ends on return.
                town_end_mining.finish_run(self, snapshot)
            # A run that could not wield its digger is counted: at the stay's limit the set
            # ends here and no other opens (unwieldable_digger).
            unwieldable_digger.close_on_return(self)
            self._mining_scroll_used_floor = None
            self._mining_detection_centers.clear()
            self._town_store_attempted.clear()
            # A completed mining trip is the user-approved retry boundary for
            # postponed Home identification: gear parked in _processed_home_items
            # is only *temporarily* skipped, so re-arm it and force the equipment
            # optimizer to re-plan against a fresh Home scan. The deferred
            # Home/device sets are re-armed by the fresh-town reset just below (it
            # always fires on this dungeon->town floor change); _processed_home_
            # items has no other clear site, so it is cleared here. It is
            # intentionally NOT cleared in the generic fresh-town reset: a quick
            # restock stop between unrelated dives must not force re-withdrawing
            # and re-examining every stored item, and the mining trip is the only
            # boundary the user approved for the identification retry. The
            # identification fundraising driver guarantees this boundary arrives
            # whenever a Home-identification deadlock is what blocks departure.
            self._processed_home_items.clear()
            equipment_target.clear_loadout_target(self)

        if snapshot.in_town and snapshot.player.class_id >= 0 and self._mining_set_runs_done():
            # The set's run-count end is a fact of the board, so it ends
            # before any owner decides on it.  Ended inside the town special
            # key, the owners that ran earlier in the same decision (the
            # departure supplier, the town claims) planned under the still
            # open set, where the shop selector wants no Cure Critical Wounds:
            # the Temple stop was skipped on that plan, and the town end that
            # ran after the set closed saw the Temple neither visited nor
            # skipped -- no purchase gap, no mining cycle -- and stopped
            # (n1-c life-117/118, 2026-11-03 14:22/14:34,
            # town:blocked:survival:cure_critical_ready, the Temple selling it
            # at 125-167 gold with 1295 carried).
            self._end_mining_set()

        if snapshot.in_town:
            self._returning_to_town = False
            self._note_return_end()
            if is_fresh_visit(self, snapshot):
                # A fresh town visit: the visit forgets the previous one
                # (town_visit.TownVisit says what and why).  The arrival's
                # Home identification latch is read against the previous
                # visit's deferred Home items, as it always was, after its
                # identification candidates ended with their request.
                self._end_visit_home_disposal()
                self._end_visit_identification_requests()
                self._town_visit.begin(
                    home_candidate_waiting=(
                        lambda: self._home_identification_candidate_pending(snapshot)
                    ),
                    run_made_again=returned_from_fundraising and aborted_run,
                )

            if (
                not self._home_candidate_waiting
                and self._home_knowledge_current
            ):
                self._home_candidate_waiting = (
                    self._home_identification_candidate_pending(snapshot)
                )

            if snapshot.yeek_cave_conquered and self._yeek_victory_loot:
                self._yeek_victory_loot = False
                self._yeek_conquest_processed = True

        if snapshot.floor_key != self._floor_key:
            # Bind before clearing per-floor policy state: on a real transition
            # the ledger still references the old counters and must flush them
            # before it creates the fresh current-floor state.
            self._exploration_ledger.bind(snapshot)
            self._emergency_return_active = False
            self._q2_reconnect_recovery_floor = (
                snapshot.floor_key
                if previous_floor is None and snapshot.floor_key[2] == 2
                else None
            )
            # The floor's hold flags end with it (town_visit.FloorHolds).
            floor_holds(self).release()
            self._town_visit_ledger.purchase_churn_exclusions.clear()
            self._town_visit_ledger.purchase_churn_class_exclusions.clear()
            self._quest_light_attempted.clear()
            self._q2_phase_light_attempted.clear()
            self._quest_light_areas_read.clear()
            self._q2_phase_visited_goals.clear()
            self._q2_phase_route_targets.clear()
            self._q2_phase_last_move = None
            self._q2_phase_step_failures.clear()
            self._q2_phase_blocked_steps.clear()
            self._q2_speed_attempted.clear()
            self._q2_surveyed_placements.clear()
            self._q2_residual_surveyed_races.clear()
            self._q2_final_patrol_visited.clear()
            self._q2_final_patrol_target = None
            self._q2_breeder_last_seen = None
            self._q2_breeder_last_seen_floor = None
            self._q2_cleared_races.clear()
            self._q2_breach_attempts = 0
            self._q2_breach_complete = False
            self._q2_blue_recovery_complete = False
            self._q2_blue_recovery_perceived.clear()
            self._launcher_enchant_attempted.clear()
            self._launcher_enchant_watch = None
            self._visit_counts.clear()
            self._recent.clear()
            self._osc_positions.clear()
            self._clear_explore_path(ExplorationPathOutcome.INVALIDATE)
            self._pending_one_step_explore = None
            self._one_step_explore_failures.clear()
            self._one_step_explore_signatures.clear()
            self._unenterable_explore_goals.clear()
            self._window_edge_goals.clear()
            self._window_edge_fallback_pending = False
            self._engagement_avoid_cells.clear()
            self._engagement_owned_avoid_cells.clear()
            self._warning_refused_cells.clear()
            self._trap_warning_cells.clear()
            self._warning_step_pending = None
            self._probe_counts.clear()
            self._dark_goal_counts.clear()
            self._clear_dark_route()
            self._floor_trap_disarm_attempts.clear()
            self._door_attempts.clear()
            self._fundraising_upstairs_door_attempts.clear()
            self._blocked_doors.clear()
            self._blocked_unknown.clear()
            self._blocked_rubble.clear()
            self._search_counts.clear()
            self._wall_search_counts.clear()
            self._visit_counts = self._exploration_ledger.visit_counts
            self._probed_frontiers = self._exploration_ledger.probed_frontiers
            self._search_counts = self._exploration_ledger.search_counts
            self._wall_search_counts = self._exploration_ledger.wall_search_counts
            self._blocked_unknown = self._exploration_ledger.blocked_unknown
            self._fruitless_disengage_marked_high = (
                self._exploration_ledger.marked_high
            )
            self._escape_state.release()
            self._remembered_floor_t.clear()
            self._remembered_door_t.clear()
            self._remembered_rubble_t.clear()
            self._remembered_wall_t.clear()
            self._remembered_known_t.clear()
            self._remembered_marked_t.clear()
            self._remembered_downstairs.clear()
            self._remembered_upstairs.clear()
            self._remembered_entrances.clear()
            self._pending_stair_command = None
            self._stair_rejection_strikes.clear()
            self._unverified_stairs.clear()
            self._known_treasure.clear()
            self._release_claim_goal(
                "treasure-floor-changed", self._treasure_target, owners=("fundraising",)
            )
            self._treasure_target = None
            self._mining_mark_bumps.clear()
            self._mining_unmarkable_grids.clear()
            self._mining_detection_centers.clear()
            self._mining_stall_turns = 0
            self._mining_route_visits.clear()
            self._mining_navigation_visits.clear()
            self._mining_oscillation_retargets = 0
            self._mining_sweep_done = False
            self._mining_viability_pending_floor = None
            self._mining_sweep_steps = 0
            self._mining_sweep_no_progress = 0
            self._mining_sweep_revealed_grids = 0
            self._mining_sweep_goal = None
            self._mining_sweep_goal_distance = None
            self._mining_sweep_escape_pairs.clear()
            self._mining_swept_dead_targets.clear()
            self._mining_grids_at_sweep_done = 0
            self._mining_dropped_veins.clear()
            self._mining_veins_collected = 0
            self._mining_veins_dropped = 0
            self._mining_target_distance = None
            self._mining_target_revealed_grids = 0
            self._mining_target_collected = 0
            self._chest_position = None
            self._chest_phase_counts = {}
            self._chest_drop_origin = None
            self._chest_drop_chest_count = None
            self._chest_drop_posting = None
            self._chest_drop_unconfirmed = 0
            self._chest_collecting = False
            self._chest_preopen_objects = None
            self._processed_chest_positions.clear()
            loot_memory.forget(self, "loot-floor-changed")
            self._remembered_paralyzers.clear()
            # A new level reuses the floor key and the monster indices.
            self._status_threat_latch = None
            self._multiplier_target = None
            self._multiplier_target_grace = 0
            if (
                self._choke_engagement_plan is not None
                and self._choke_engagement_plan.floor != snapshot.floor_key
            ):
                self._release_choke_plan("floor-change")
            self._clear_unseen_retreat()
            self._teleport_read_watch = None
            self._recent_since_teleport = None
            self._breeder_breakthrough_floor = None
            summoner_wait.forget_floor_visit(self)
            summon_response.forget_floor_visit(self)
            immobile_threat_memory.forget_floor_visit(self)
            retreat_enclosure.forget_floor_visit(self)
            retreat_veto_life.forget_floor_visit(self)
            left_cells.forget_floor_visit(self)
            threat_tiers.forget_floor_visit(self)
            oneshot_breath.forget_floor_visit(self)
            hunt_target.forget_floor_visit(self)
            breeder_stalemate.forget(self)
            floor_visit_memory.forget(self)
            fled_floor_stairs.observe_floor_change(self, snapshot, previous_floor)
            if snapshot.in_town:
                # Owner rule (2026-10-31): the escape descent cooldown keeps the
                # bot off the floor it fled; back in town every walk-in
                # generates a fresh level, so the cooldown ends here.
                self._descent_blocked = False
                self._descent_block_countdown = 0
            # A blocked-town/fundraising reason latches a permanent WAIT (which
            # then trips the loop-detector and stops the bot). Several of those
            # conditions are transient (a shop temporarily out of food, the inn
            # not yet in view, home briefly full); clear the latch on any floor
            # change so a fresh visit re-attempts instead of ending the run.
            self._town_blocked_reason = None
            self._floor_key = snapshot.floor_key
            self._last_position = None
            self._rest_count = 0
            self._last_hp = None  # HP is not comparable across floors
            # R1: navigation progress accounting is per floor visit.
            self._nav_ledger.reset()
            self._nav_stall_count = 0
            self._nav_exhausted = False
            self._nav_escape_steps = 0
            # The 50F+ valve's one hand-over is per floor visit too (deep_teleport.livelock_key).
            setattr(self, deep_teleport.VALVE_MEMORY, None)
            self._nav_known_high = 0
            self._nav_progress_marker = None
            self._oscillation_outcome_marker = None
            self._choke_outcome_floor = snapshot.floor_key
            self._choke_outcome_budgets.clear()
            self._breeder_choke_attempt_ended_floor = None
            self._choke_stall_released = None
        # The floor plans' state the previous process left on this floor, once per process, after the
        # floor change cleared the floor's memories (quest_plan_record, review K1 (b)-4).
        quest_plan_record.restore(self, snapshot)

        if self._descent_block_countdown > 0:
            self._descent_block_countdown -= 1

        # Lower max HP can clamp current HP without an attack. Count only the
        # drop below that clamp as damage.
        hp = snapshot.player.hp
        max_hp = snapshot.player.max_hp
        # A healing drink since the previous board raised the HP the damage is taken from
        # (heal_offset: n1-c life-216, a Potion of Healing's 300 hid an unseen 225).
        healed = heal_offset.observe(self, snapshot)
        hp_without_damage = (
            min(self._last_hp + healed, max_hp) if self._last_hp is not None else hp
        )
        # The Magic-Eater's Powerful Activation pays its cost in HP: that
        # drop is no hit (me_powerful_activation.own_cost).
        self._took_damage = (hp < hp_without_damage
                             and not me_powerful_activation.own_cost(self, snapshot))
        self._unseen_attack_evidence = next(
            (
                message
                for message in snapshot.messages
                if self._took_damage and self._is_unseen_attack_message(message)
            ),
            None,
        )
        blind_strike.observe(self, snapshot)
        status_cure.observe(self, snapshot)
        dark_recall.observe(self, snapshot)
        lamp_fuel.observe(self, snapshot)
        immobile_threat_memory.observe(self, snapshot)
        hunt_target.observe(self, snapshot)
        q2_kill_credit.observe(self, snapshot)
        disenchant_avoid.observe(self, snapshot)
        sleeper_loot_block.observe(self, snapshot)
        sleeper_reach_memory.observe(self, snapshot)
        recall_wait_reach.observe(self, snapshot)
        destruction_loot.observe(self, snapshot)
        # The kill drops (kill_drops, 2026-11-29): the fetch before a non-urgent *Destruction* and the
        # walk before a planned exit read them.
        kill_drops.observe(self, snapshot)
        self._took_curse_damage = self._took_damage and any(
            " drains HP from you!" in message
            or " drains life from you!" in message
            or "あなたの体力を吸収した" in message
            for message in snapshot.messages
        )
        self._took_trap_or_terrain_damage = self._took_damage and any(
            game_messages.line_text(message) in {
                "トラップが作動してしまいました！",
                "トラップを作動させてしまった！",
                "You set off a trap!",
                "トラップだ！",
                "熱で火傷した！",
                "The heat burns you!",
                "冷気に覆われた！",
                "The cold engulfs you!",
                "電撃を受けた！",
                "The electricity shocks you!",
                "酸が飛び散った！",
                "The acid melts you!",
                "毒気を吸い込んだ！",
                "The gas poisons you!",
                "溺れている！",
                "You are drowning!",
            }
            or "を作動させてしまった！" in message
            or message.startswith("You set off the ")
            or "で火傷した！" in message
            or " burns you!" in message
            or "に凍えた！" in message
            or " frostbites you!" in message
            or "に感電した！" in message
            or " shocks you!" in message
            or "に溶かされた！" in message
            or " melts you!" in message
            or "に毒された！" in message
            or " poisons you!" in message
            for message in snapshot.messages
        )
        self._last_damage_amount = (
            hp_without_damage - hp if self._took_damage else 0
        )
        status_cure.observe_poison(self, snapshot)
        # An unseen hit whose own decision was pre-empted (the emergency cure
        # of the blindness its darkness breath caused) must still reach the
        # unseen-attacker retreat: on the next board the cure has raised HP,
        # so ``_took_damage`` -- and with it the evidence -- is gone, and the
        # floor looked empty (Castle 20F 2026-10-02 13:06:08-14: シャドウ・
        # ハウンド in the dark, emergency:cure-critical then explore/probe).
        if (
            self._unseen_attack_evidence is not None
            and not self._took_curse_damage
            and not self._took_trap_or_terrain_damage
        ):
            self._unseen_hit_pending_floor = snapshot.floor_key
            self._unseen_hit_pending_blind = snapshot.player.blind
            self._unseen_last_hit_floor = snapshot.floor_key
            self._unseen_last_hit_turn = snapshot.turn
            self._unseen_last_hit_position = snapshot.player.position
        elif getattr(self, "_unseen_hit_pending_floor", None) != snapshot.floor_key:
            self._unseen_hit_pending_floor = None
        if getattr(self, "_unseen_last_hit_floor", None) != snapshot.floor_key:
            self._unseen_last_hit_floor = None
            self._unseen_last_hit_turn = None
            self._unseen_last_hit_position = None
            stale = getattr(self, "_unseen_deferred_loot", set())
            stale.clear()
        # The unseen hits that stand as a threat on the next player turns (supervisor 2026-12-03).
        threat_projection.observe_unseen_pressure(self, snapshot)
        # A restarted bot learns the attack its previous process observed on
        # this floor (the record beside the decision log), once.
        self._apply_unseen_attack_restore(snapshot)
        # The same for this town visit's purchases (visit-purchase retention).
        self._carry_town_visit_purchases_across_restart(
            snapshot, previous_floor is None)
        # The same for this floor's breeder breakthrough latch.
        breeder_floor_record.carry(self, snapshot, previous_floor is None)
        # The same for this floor's weapon-warning cells (n1-c life-200).
        warning_cell_record.restore(self, snapshot)
        # The same for the town end's mining cycle.
        town_end_mining.carry(self, snapshot, previous_floor is None, previous_floor)
        # A dive floor ends the stay's count of runs that could not wield their digger.
        unwieldable_digger.observe(self, snapshot)
        # The Home latch of a board whose Home pass composed nothing (home_claim_settlement).
        home_claim_settlement.carry(self, snapshot)
        # The same for the recall-target switch (restored at the start).
        alternate_dungeon_record.record(self, snapshot, force=previous_floor is None)
        conquest_budget.record(self, snapshot, force=previous_floor is None)
        # User 2026-10-03 11:4x 「テレポートで逃げた攻撃では後退しない」:
        # an attack the player's own teleport already left behind is no reason
        # for a retreat after the landing; only a new unseen hit observed from
        # the landing board on starts one, from there.  Live Forest 32F
        # 2026-10-03 11:11:13 and 11:28: the hit before the teleport armed the
        # retreat on the landing board and its reverse direction, taken from
        # the last pre-teleport cell, walked 100+ cells back to the attack.
        teleport_watch = getattr(self, "_teleport_read_watch", None)
        if teleport_watch is not None:
            read_floor, read_position, read_turn, read_count = teleport_watch
            position = snapshot.player.position
            # A landing is the read spent (one scroll fewer) AND a jump (two
            # or more cells).  Either alone misleads: a refused read (cmd-
            # read.cpp: no reading while confused/blind, no energy spent)
            # followed by a step moves the player one cell with the stack
            # intact; a read whose teleport was blocked spends the scroll and
            # a later step moves one cell; a refused read followed by a
            # monster's teleport-to jumps with the stack intact.
            # The absorbed Teleportation (``read_count`` None) spends no scroll: a cast the game
            # did not report failed is the landing's.  Until 2026-12-27 its landing cleared
            # nothing: n1-d life-025 (Quest 33) carried one unseen hit from teleport to teleport,
            # and each quiet landing read as under attack and was teleported from again.
            if read_count is None:
                from hengbot import sealed_pocket  # import cycle
                spent = not any(failure in message for failure in sealed_pocket.USE_FAILED_MESSAGES
                                for message in map(game_messages.line_text, snapshot.messages))
            else:
                spent = sum(
                    item.count
                    for item in snapshot.inventory
                    if item.tval == TVAL_SCROLL and item.sval == SV_SCROLL_TELEPORT
                ) < read_count
            jumped = max(
                abs(position.y - read_position.y),
                abs(position.x - read_position.x),
            ) >= 2
            if read_floor != snapshot.floor_key:
                self._teleport_read_watch = None
            elif spent and jumped:
                self._teleport_read_watch = None
                self._recent_since_teleport = (snapshot.floor_key, 0)
                landing_hit = (
                    self._unseen_attack_evidence is not None
                    and not self._took_curse_damage
                    and not self._took_trap_or_terrain_damage
                )
                if not landing_hit:
                    self._unseen_hit_pending_floor = None
                self._clear_unseen_retreat()
            elif snapshot.turn > read_turn or position != read_position:
                # The game moved on without the landing: the read did not
                # teleport the player.
                self._teleport_read_watch = None
        unexplained = (
            self._took_damage
            and not snapshot.in_town
            and not snapshot.visible_monsters
            and not self._took_curse_damage
            and not self._took_trap_or_terrain_damage
            # Neither cut nor a poison tick (2026-11-26: a poisoned player's loss counts when an
            # attack message or its size shows a hit, status_cure.loss_is_an_attack; before,
            # any poison excluded it, which the never-poisoned Zombie never met).
            and status_cure.loss_is_an_attack(self, snapshot)
        )
        self._unexplained_damage_streak = (
            getattr(self, "_unexplained_damage_streak", 0) + 1 if unexplained else 0
        )
        # The HP the current streak has cost in all (its first loss starts it).
        self._unexplained_damage_streak_loss = (
            0
            if not unexplained
            else self._last_damage_amount
            if self._unexplained_damage_streak == 1
            else getattr(self, "_unexplained_damage_streak_loss", 0)
            + self._last_damage_amount
        )
        # The loss that goes on across the boards (the rests it breaks; ongoing_damage).
        ongoing_damage.observe(self, snapshot)
        self._last_hp = hp

        position = snapshot.player.position
        self._observe_one_step_explore(snapshot)
        self._position_changed = (
            self._last_position is not None and position != self._last_position
        )
        self._release_chest_left_by_jump(snapshot)
        if position != self._last_position:
            self._visit_counts[position] += 1
            self._last_position = position
        self._recent.append(position)
        landing = getattr(self, "_recent_since_teleport", None)
        if landing is not None:
            self._recent_since_teleport = (landing[0], landing[1] + 1)
        self._settle_shopping_approach(snapshot)

        if self._pending_loot_pickup is not None:
            pickup_floor, pickup_position, pickup_count = self._pending_loot_pickup
            if pickup_floor == snapshot.floor_key:
                pickup_grid = snapshot.grid_at(pickup_position)
                if pickup_grid is not None and pickup_grid.object_count >= pickup_count:
                    self._deferred_loot.add(pickup_position)
                    if self._loot_target == pickup_position:
                        self._release_claim_goal(
                            "loot-pickup-failed", pickup_position, owners=CLAIM_LOOT_OWNERS
                        )
                        self._loot_target = None
            self._pending_loot_pickup = None

        # Owner 2026-11-20: the cells a named artifact was dropped on are not loot (sellable_artifacts).
        sellable_artifacts.observe(self, snapshot)
        # The floor-step budget reads the piles seen on this town visit, not only those in view.
        town_pack_budget.observe_piles(self, snapshot)
        treasure_before_observation = set(self._known_treasure)
        for grid in snapshot.grids.values():
            if grid.has_gold:
                self._known_treasure.add(grid.position)
            elif (
                grid.position in self._known_treasure
                and position.distance_to(grid.position) <= 1
            ):
                # Gold gone with us standing next to it: we mined/picked it.
                self._known_treasure.discard(grid.position)
                self._mining_dropped_veins.discard(grid.position)
                self._mining_veins_collected += 1
                if self._treasure_target == grid.position:
                    # The committed vein is gone beside the player: mined.
                    self._complete_claim_goal("treasure-mined", grid.position, owners=("fundraising",))
                    self._treasure_target = None
            # CAVE_UNSAFE means trap detection has not covered this grid.  The
            # bot already traverses such grids during ordinary exploration, so
            # it must not make otherwise reachable floor loot invisible.
            if grid.object_count > 0 and self._floor_pile_is_junk(snapshot, grid):
                # Skeletons and junk have no use or sale value (#70).
                self._known_loot.discard(grid.position)
            elif grid.object_count > 0:
                self._known_loot.add(grid.position)
            elif grid.position in self._known_loot and (
                position.distance_to(grid.position) <= 1
            ):
                self._known_loot.discard(grid.position)
                self._deferred_loot.discard(grid.position)
                self._safety_deferred_loot.discard(grid.position)
                self._nav_ledger_deferred_loot.discard(grid.position)
                if (
                    self._loot_defer_blocker == "navigation-ledger:loot"
                    and not self._deferred_loot
                ):
                    self._loot_defer_blocker = None
                if (
                    self._loot_defer_blocker == "paralyzer-ring"
                    and not (self._deferred_loot & self._paralyzer_avoid_cells)
                ):
                    self._loot_defer_blocker = None
                if self._loot_target == grid.position:
                    # The committed loot cell is empty beside the player:
                    # collected.
                    self._complete_claim_goal("loot-collected", grid.position, owners=CLAIM_LOOT_OWNERS)
                    self._loot_target = None
        # Owner 2026-11-13 「その品の方へ探索を寄せる」: the loot detected on grids the map does
        # not know is loot too (detected_loot).
        detected_loot.observe(self, snapshot)
        # The hunted items of the floor visit and the monsters come nearer (hunted_fetch).
        hunted_fetch.observe(self, snapshot)
        # The detected good droppers and the walk to them (drop_seek, supervisor 2026-12-16).
        drop_seek.seek_observe(self, snapshot)
        # The scenes of the droppers a non-urgent *Destruction* spared (fit-dropper-spared-1222).
        dropper_spare.observe(self, snapshot)
        if self._known_treasure - treasure_before_observation:
            self._mining_stall_turns = 0
            self._mining_route_visits.clear()
            self._mining_oscillation_retargets = 0

    def _current_pinned_identities(
        self, snapshot: Snapshot
    ) -> tuple[tuple[str, str], ...]:
        return tuple(
            sorted(
                (item.slot, equipment_identity(item))
                for item in snapshot.equipment
                if item.is_equipment and item.is_cursed
            )
        )

    def _resolve_observed_uncomposable_stop(
        self, snapshot: Snapshot, *, observed_no_operation: bool = False,
        settle_moved_cursor: bool = False,
    ) -> bool:
        """Settle an observed stop whose one-shot command cannot be composed.

        A terminal shop refusal also settles a shelf after its plan cursor moved.
        Other results (including restock waits) retain the current-stop gate.
        """
        store_type = (
            self._shop_observation[0].store_type
            if self._shop_observation is not None
            else self._shopping_approach_store_type
        )
        plan = self._town_errand_plan
        current_stop = bool(
            plan is not None
            and plan.index < len(plan.stops)
            and plan.stops[plan.index] == store_type
        )
        if (
            store_type is None
            or snapshot.store is not None
            or (not current_stop
                and (store_type == STORE_HOME or not settle_moved_cursor))
        ):
            return False
        here = snapshot.grid_at(snapshot.player.position)
        if here is None or here.store_number != store_type:
            return False
        if store_type == STORE_HOME:
            observed = bool(
                self._equipment_catalog.home_scan_complete
                and self._home_knowledge_current
                and self._home_candidate_waiting
                and self._home_pending_item is None
                and not self._home_pending_batch
                and self._equipment_transaction_session is None
            )
        else:
            observed = bool(
                self._shop_observation is not None
                and self._shop_observation[0].store_type == store_type
            )
        if not observed:
            return False
        if (not observed_no_operation and store_type != STORE_HOME
                and self._wanted_purchase_is_home_first_refused(
                    snapshot, store_type)):
            # The supplier page was observed, but Home-first arbitration
            # refused to ask the shop for the selected item.  Preserve both
            # the page and plan stop so this pass cannot become durable
            # evidence that the supplier had no actionable stock.
            observation_generation = (
                self._shop_observation[1]
                if self._shop_observation is not None
                else self._decision_sequence
            )
            if observation_generation == self._decision_sequence:
                return True
            if current_stop:
                plan.current_stop_passes = 0
                plan.index += 1
            self._shop_observation = None
            self._close_store_visit("home-first-yield")
            return False
        # The observed shelf, rather than the mutable plan cursor, owns this
        # result. _shop may already have moved the plan to another stop; that
        # must not discard the no-operation evidence and re-arm this visit.
        if plan is not None and (
            current_stop or store_type not in plan.blocked_this_visit
        ):
            plan.blocked_this_visit.append(store_type)
        if current_stop:
            plan.current_stop_passes = 0
            plan.index += 1
        self._set_town_store_attempted(store_type, snapshot.turn, "observed-operation-uncomposable")
        if store_type == STORE_HOME:
            home_visit = getattr(self, "_home_visit", None)
            signature = (
                "home-observed-operation-uncomposable",
                self._home_claim_signature(getattr(home_visit, "request", None)),
                self._town_observable_effect_state(snapshot),
            )
            if signature in self._town_visit_ledger.rearmed_work_signatures:
                self._town_visit_ledger.blocked_stores.add(STORE_HOME)
                self._town_blocked_reason = "home-operation-uncomposable"
                self.last_reason = "town:blocked:home-operation-uncomposable"
                return True
            self._town_visit_ledger.rearmed_work_signatures.add(signature)
            self._release_blocked_store_latches(store_type)
        else:
            self._town_visit_ledger.nonhome_attempted_without_effect[
                store_type
            ] = self._town_observable_effect_state(snapshot)
            self._shop_observation = None
            visit = self._store_visit
            if (settle_moved_cursor and observed_no_operation and visit is not None
                    and visit.store_type == store_type
                    and not visit.operation_posted):
                self._close_store_visit("observed-operation-uncomposable")
            if observed_no_operation:
                self._shop_selector_diagnostics["observed_stop_settlement"] = {
                    "store_type": store_type,
                    "reason": "shop:observed-operation-uncomposable",
                    "decision_sequence": self._decision_sequence,
                }
        self.last_reason = "shop:observed-operation-uncomposable"
        return True

    def _strategy_force_for_snapshot(
        self, snapshot: Snapshot, profile: StrategyProfile, *, lowered: bool = True,
    ) -> dict[str, object]:
        """The profile's force for this character.

        ``lowered``: the carries the quest's own kit owner lowered to what the
        gold buys (``_quest_carry_lowered``, policy_opening for Q1, owner
        2026-10-31 「Q1の要求値を下げ、受注可能にする」); False reads the full
        requirement the owner lowers from.
        """
        # The rows are measured once a decision for one board and profile: the pack's retention asks
        # them for every stack of every selector (n1-c life-255 2026-12-29: 110,000 times in 49 keys).
        # The profile is kept with its answer, so its id is not another's meanwhile.
        _profile, resolved = decision_memo(
            self, "strategy-force-rows", snapshot, id(profile),
            lambda: (profile, quest_force_rows.resolve(
                self, snapshot, self._strategy_force_unlowered(snapshot, profile))))
        force = dict(resolved)
        carry = getattr(self, "_quest_carry_lowered", None) if lowered else None
        if carry is not None and carry[0] == profile.quest_id:
            force = lower_carries(force, carry[1])
        if torch_release.released(self, snapshot):
            # Owner 2026-11-12: the worn light crossbow sends the torches Home.
            force = lower_carries(force, {"lit_torch": 0})
        return force

    @staticmethod
    def _strategy_force_unlowered(
        snapshot: Snapshot, profile: StrategyProfile
    ) -> dict[str, object]:
        force: dict[str, object] = dict(profile.required_force)
        if "throwing_items_by_class" in force:
            force["throwing_items"] = class_throwing_items(force, snapshot.player.class_id)
        tiers = force.get("defensive_tiers", ())
        if not isinstance(tiers, list):
            return force
        eligible = [
            tier for tier in tiers
            if isinstance(tier, dict)
            and snapshot.player.ac >= int(tier.get("min_ac", 0))
        ]
        if not eligible:
            return force
        tier = max(eligible, key=lambda item: int(item.get("min_ac", 0)))
        for name in ("min_hp", "heal_potions"):
            if name in tier:
                force[name] = int(tier[name])
        return force

    def _missing_required_abilities(self, snapshot: Snapshot, depth: int, *,
                                    owned: bool = False) -> frozenset:
        # ``owned=False``: what the character has on now (every dungeon gate, and the town's
        # readers of the worn kit: the departure on the worn loadout, the finale's board).
        # ``owned=True`` (equipment review E4, owner Q3 「自宅・荷物にあれば持っている物として数え、
        # 行き先に要るなら着けて行く」): the town's destination gates also count a carried or Home
        # piece the visit's target loadout wears (ability_sources.OWNED; the target is searched
        # for the destination, destination_band_floor).  The one switch point.
        missing = ability_sources.missing_abilities(
            self, snapshot, required_depth_gates(depth),
            sources=ability_sources.OWNED if owned else ability_sources.WORN_ONLY)
        # USER DECISION 2026-11-04 「使える手段がある時だけ解く」: 50F+ needs a
        # means destruction_use can use; scrolls or an intrinsic ability unlock
        # nothing.  This is the ONE place the rule is consulted -- every arrival
        # and descent owner asks this predicate.  The gate label, the ability
        # table (telepathy from 50F), the band-descent rule and the unsafe-recall
        # fallback are untouched, and the refusal keeps its `missing-destruction`
        # wording.  In town a charged Home staff the worn device skill makes
        # reliable is a held use too (owner 2026-11-15 「装備で魔法道具使用能力を
        # 向上させて杖の成功率を上げることで先に進むことができる」; the departure
        # then takes it, destruction_use.holds_means).
        if not destruction_dive_permitted(
                depth, lambda: destruction_use.holds_means(self, snapshot)):
            missing.add(DESTRUCTION_GATE_LABEL)
        else:
            # Below 50F the label is never missing; at 50F+ the means is held.
            missing.discard(DESTRUCTION_GATE_LABEL)
        speed_row = speed_gate(depth)
        if (speed_row is not None and speed_row[0] in missing
                and haste_sustain.row_met(self, snapshot, speed_row)):
            # The depth's speed (+25 at 91F+) reads the one fact the optimizer reads
            # (speed_valuation): the permanent speed, base plus gear, without a timed haste.
            # The 70-90F +10 is also met by the doses sustained for the dive (haste_sustain,
            # supervisor 2026-11-27).
            missing.discard(speed_row[0])
        if MAX_HP_GATE_LABEL in missing and max_hp_gate.met(snapshot):
            # The permanent max HP row (800 from 80F, supervisor 2026-12-20): the max HP without
            # the timed additions, or the maximum level with nothing to restore (max_hp_gate).
            missing.discard(MAX_HP_GATE_LABEL)
        return frozenset(missing)

    def _descent_ability_refused(self, snapshot: Snapshot, destination: int) -> bool:
        """The depth-requirement gate refuses the floor ``destination`` to the worn kit.

        The one answer to "may this character descend onto ``destination`` by its abilities":
        the stairs' gate (``_is_descent_target``), the no-depth-progress count
        (``can_descend_further`` in ``_observe``) and the lease's reason check
        (``alternate_lease.settle``) read it.  Coordinator 2026-11-30: n1-b life-424 lacked
        resist_chaos for Angband 31F, so the stairs refused 31F, but the count asked only the
        dungeon's bottom, the cap and the guardian floor and counted its five Angband 30F dives as
        dives that could have descended; the Orc cave 23F lease that followed took 16.4 of 18.1 h
        at 25.8k exp/h (Angband 30F: 74.9k exp/h)."""
        return bool(self._missing_required_abilities(snapshot, destination))

    def _refresh_warning_avoidance(
        self, snapshot: Snapshot, *, released_cells: set | None = None,
        added_cells: set | None = None,
    ) -> None:
        """Keep warning-refused grids at lethal-danger navigation weight.

        Injected into (or withdrawn from) the shared avoid set once per
        decision so every BFS — loot, exploration, flee, hunt, stairs —
        prices them identically to a lethal-danger cell.  While supplies
        remain, a destination only reachable through one is simply
        unreachable by walking and the existing danger/escape machinery owns
        the situation; only the entirely-exhausted ledger withdraws the
        avoidance so the user-sanctioned forced walk can route through.

        When another owner releases cells, preserve all other contributions,
        including warning latches. This only withdraws that owner's veto;
        the normal per-decision refresh still owns warning supply policy.
        """
        cells = self._warning_refused_cells
        if released_cells is not None:
            self._engagement_avoid_cells -= (
                released_cells - self._engagement_owned_avoid_cells - cells
                - getattr(self, "_paralyzer_avoid_cells", set())
            )
            return
        active = set(added_cells or ())
        if cells and self._warning_supplies_exhausted(snapshot):
            # Withdraw ONLY the warning owner's contribution: a coordinate the
            # engagement/status-threat owner also claims stays avoided — the
            # forced-walk permission must never erase another owner's
            # lethal-danger weight.
            self._engagement_avoid_cells -= (
                cells - self._engagement_owned_avoid_cells
            )
        else:
            active |= cells
        self._engagement_avoid_cells |= active
        if any(step in active for step in self._explore_path):
            # Every new veto invalidates a committed path through it, whether
            # it belongs to a warning refusal or an immobile summoner.
            self._clear_explore_path(ExplorationPathOutcome.INVALIDATE)
