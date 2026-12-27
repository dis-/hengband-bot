"""One idempotent policy upgrade shared by restore, unpickle and decisions."""
from __future__ import annotations
from collections import Counter
from dataclasses import replace
from copy import deepcopy
from hengbot import equipment_target
from hengbot.policy_types import OwnerProgressCore
from hengbot.retired_values import is_retired
from hengbot.town_visit import adopt_legacy_attributes as adopt_town_visit_attributes
from hengbot.town_visit import adopt_legacy_holds as adopt_town_holds
from hengbot.town_visit import remember_items as remember_town_items
from hengbot.item_identity import remembered_list, remembered_set
from hengbot.home_full_relief import adopt_saved as adopt_home_full_relief

# Strip-calibration attributes retained by the equipped C-sheet observation.
_RETAINED_CALIBRATION_NAMES = frozenset({
    "_calibration_dump_prepared", "_calibration_dump_pending",
    "_calibration_dump_response", "_calibration_unavailable_reason",
    "_calibration_rejection", "_calibration_session_id", "_calibration_answered_board",
})


# Record-only claim diagnostics deleted in stage 2 B slice 3 (the S3.3 shadow
# verdict, the declaration mismatch, the completed-Home verdict conflict and
# the unread per-decision gate counters).  Older checkpoints still carry them.
# Equipment review E5 (owner 2026-11-22 Q6 「各系統で元の武器を覚えるのをやめる」): the mining
# swap's remembered combat hands; a slot's lending returns to the target loadout (slot_lending).
_RETIRED_SLOT_MEMORY_NAMES = (
    "_normal_weapon_name", "_normal_weapon_identity", "_normal_weapon_is_optimal",
    "_normal_sub_hand_name", "_normal_sub_hand_identity", "_normal_sub_hand_is_optimal",
    "_mining_combat_loadout_remembered",
)
_RETIRED_CLAIM_RECORD_NAMES = (
    "_claim_last_completed_home", "_claim_active_operation_identity",
    "_decision_declaration_mismatch", "_decision_home_approach_fails_before",
    "_decision_gate_final_count", "_decision_rewrite_refused",
    "_decision_no_step_release", "_decision_cancelled_home_reservation",
    # Slice 4: the decision claim row's own diagnostics.
    "_decision_displaced_producer", "_decision_plan_rebuild_deferred",
    "_decision_plan_change_evidence",
    # Slice 4 step 5: the bar switch (always off) and its per-decision skips.
    "_claim_bar_enforced", "_decision_bar_skips",
    # The dead town liveness stop of the procurement seam (slice 4 step 5).
    "_town_liveness_invariant_defect",
)


def retire_strip_calibration_state(restored) -> None:
    """Drop every retired strip-calibration fact from an old checkpoint.

    The strip phases (deposit, takeoff, naked capture, re-equip, supply
    restore, redress) no longer exist.  Their attributes, their batch Home
    withdrawal, their Home visit kind and their claim family are removed, so
    the restored policy is an ordinary session with no calibration phase.
    """
    state = restored.__dict__
    # Before the markers go: a strip or restore session still open in the
    # checkpoint must never continue (its takeoffs would strip again).
    _cancel_calibration_transaction(state)
    for name in tuple(state):
        if name.startswith("_calibration_") and name not in _RETAINED_CALIBRATION_NAMES:
            del state[name]
    pending = state.get("_home_atomic_withdraw_pending")
    if pending is not None and len(pending) == 5:
        # Only the calibration restore composed a same-page batch take.
        state["_home_atomic_withdraw_pending"] = None
        state["_home_atomic_withdraw_procurement_class"] = None
        state["_home_atomic_withdraw_move_identity"] = None
        state["_home_atomic_withdraw_posted_turn"] = None
        state["_home_atomic_withdraw_index"] = None
        state["_home_entry_operation_posted"] = False
    visit = state.get("_home_visit")
    if visit is not None:
        _retire_home_visit_kind(visit)
    register = getattr(state.get("_town_hold"), "claims", None)
    if register is not None:
        _retire_claim_family(register)
    registry = state.get("_owner_expectations")
    if registry is not None:
        pending_owners = registry.__dict__.get("_pending")
        if isinstance(pending_owners, dict):
            pending_owners.pop("calibration", None)
        pops = registry.__dict__.get("_pops")
        if isinstance(pops, list):
            pops[:] = [pop for pop in pops if pop[0] != "calibration"]


_CALIBRATION_ACTION_PREFIXES = ("calibration:", "calibration-restore:")


def _cancel_calibration_transaction(state) -> None:
    """Cancel an equipment session owned by the retired strip calibration.

    Identified as the base code did (``_calibration_session_owned``: the
    session's target loadout is the calibration session target) or by the
    strip/restore action ids it planned.  Gear it already took off stays in
    the pack (or Home), where the ordinary optimizer re-equips it.
    """
    session = state.get("_equipment_transaction_session")
    if session is None:
        return
    target = state.get("_calibration_session_target")
    actions = getattr(getattr(session, "plan", None), "actions", ()) or ()
    owned = (
        (target is not None
         and getattr(session, "target_loadout_id", None) == target)
        or any(str(getattr(action, "item_id", "")).startswith(
            _CALIBRATION_ACTION_PREFIXES) for action in actions)
    )
    if not owned:
        return
    state["_equipment_transaction_session"] = None
    state["_equipment_transaction_prepared_key"] = None
    state["_equipment_transaction_prepared_catalog_update"] = None
    state["_equipment_transaction_restoring"] = False
    state["_equipment_transaction_restore_remainder"] = ()
    delegations = getattr(state.get("_town_hold"), "delegations", None)
    if isinstance(delegations, list):
        delegations[:] = [
            record for record in delegations
            if getattr(record, "parent_family", None) != "calibration"
        ]


def _invalidate_foreign_calibration(state) -> None:
    """Drop constants that this process did not observe (schema/session).

    The disk loader accepts only this session's equipped (schema 2) record;
    a restored or upgraded policy obeys the same boundary, and the optimizer
    and confirmed-loadout caches derived from dropped constants go with it.
    Tests that replay a recorded process inject its record explicitly
    (tests/extraction_calibration.py).
    """
    calibration = state.get("_character_calibration")
    if calibration is None:
        return
    if (getattr(calibration, "schema_version", 1) == 2
            and getattr(calibration, "session_id", "")
            == state.get("_calibration_session_id")):
        return
    state["_character_calibration"] = None
    state["_character_calibration_loaded"] = False
    equipment_target.forget_loadout_search_in_state(state)
    state["_equipment_optimizer_input_key"] = None
    state["_confirmed_loadout"] = None
    state["_confirmed_loadout_loaded"] = False


def _retire_home_visit_kind(visit) -> None:
    state = visit.__dict__
    request = state.get("request")
    report = state.get("report")
    if (request is not None and is_retired(request.kind)) or (
        report is not None and is_retired(report.request.kind)
    ):
        # The restore visit is abandoned, not completed: no effect is
        # reported to any requester and the executor is idle again.
        state["request"] = None
        state["report"] = None
        state["fresh_evidence"] = None
        state["operation"] = None
        state["operation_generation"] = None
        state["visit_effect_observed"] = False
        state["context_token"] = None
        if isinstance(state.get("operation_history"), list):
            state["operation_history"].clear()
        if isinstance(state.get("operation_reports"), list):
            state["operation_reports"].clear()
        from hengbot.home_visit import HomeVisitState
        state["state"] = HomeVisitState.IDLE
    queued = state.get("queued")
    if isinstance(queued, list):
        queued[:] = [item for item in queued if not is_retired(item.kind)]
    previous = state.get("previous_completed_delta")
    if previous is not None and is_retired(previous[2]):
        # Only a standing-digger withdrawal is read from this record.
        state["previous_completed_delta"] = None


def _retire_claim_family(register) -> None:
    state = register.__dict__
    for name in ("_claim", "_closing"):
        claim = state.get(name)
        if claim is not None and is_retired(claim.owner):
            state[name] = None
    for name in ("_suspended", "_bars", "_ended"):
        values = state.get(name)
        if isinstance(values, list):
            values[:] = [value for value in values if not is_retired(value.owner)]


def _restore_terminal_admission_ledger(ledger) -> None:
    """Old checkpoints predate the terminal admission ledger fields."""
    ledger.__dict__.setdefault("terminal_yields", Counter())
    ledger.__dict__.setdefault("closed_terminals", {})
    ledger.__dict__.setdefault("terminal_route_edges", {})
    ledger.__dict__.setdefault("terminal_server_vectors", {})


def _adopt_decision_claim(state) -> None:
    """Move a checkpoint's decision claim row into the town hold's record.

    Until stage 2 B slice 4 the policy kept the latest decision's claim row
    in ``decision_claim``: the next decision's seek-shelter release read its
    reason and the driver's town fuse read its Reach claim and distance.  The
    town hold keeps exactly those now (``TownHold.last_reason`` /
    ``last_reach`` / ``last_rung``); the row itself is gone.
    """
    if "decision_claim" not in state:
        return
    claim = state.pop("decision_claim")
    hold = state.get("_town_hold")
    if hold is None or "last_reason" in hold.__dict__:
        return
    claim = claim if isinstance(claim, dict) else {}
    goal = claim.get("goal") or {}
    distance = claim.get("distance")
    hold.last_reason = claim.get("reason")
    hold.last_reach = (
        (claim.get("claim_id"), distance)
        if goal.get("kind") == "Reach" and isinstance(distance, int)
        else None
    )
    hold.last_rung = claim.get("rung")


def _adopt_town_hold(state) -> None:
    """Move a checkpoint's claim register and delegations into the town hold.

    Until stage 2 B slice 3 the policy kept the claim register in
    ``_claim_register`` and the executor delegations in
    ``_execution_delegations``; both now live in ``town_hold.TownHold``
    (``_town_hold``).  The objects move as they are, so the restored hold
    decides exactly as the restored register did.  Checkpoints pickled before
    the S1 claim register carry neither: a fresh register is the honest
    value (the restored policy has declared nothing yet, and its first
    decision opens claim 1 exactly as a fresh process would).
    """
    if "_town_hold" in state and "_claim_register" not in state:
        return
    # ``town_arbiter`` imports this module, and the register imports the
    # arbiter's families, so the import is local to break that cycle.
    from hengbot.town_hold import ClaimRegister
    from hengbot.town_hold import TownHold

    register = state.pop("_claim_register", ClaimRegister())
    delegations = state.pop("_execution_delegations", None)
    state.setdefault("_town_hold", TownHold(register, delegations))


# The policy's own remembering attributes (the visit's and the holds' are
# town_visit.REMEMBERED_FIELDS).
REMEMBERED_POLICY_ATTRIBUTES = {
    "_heavy_cursed_items": remembered_set,
    "_home_rejected_deposits": remembered_set,
    "_unidentifiable_sigs": remembered_set,
    "_unbuyable_full_identify_sigs": remembered_set,
    "_processed_home_items": remembered_set,
    "_home_pending_batch": remembered_list,
    "_permanent_cursed_items": remembered_set,
}


# The remembered single items: the pending take, the batch's head, the
# disposal and identification candidates.  They keep the recorded display
# signature (it addresses a stack) and are compared by
# ``item_identity.same_memory``; a stack is chosen for them by
# ``item_identity.remembered_stack`` (item_identity_lint holds both).
REMEMBERED_POLICY_VALUES = frozenset({
    "_home_pending_item", "_pending_disposal_item", "_identification_candidate",
    "_device_identification_candidate", "_home_atomic_withdraw_pending",
    "_home_pending_take_confirmed", "_home_random_teleport_withdrawal",
    "_heavy_curse_inscription_pending",
})


def remember_policy_items(state: dict) -> None:
    """Read the remembering attributes of a policy's ``__dict__`` (and of its
    town visit and hold containers) into their remembering containers."""
    for name, reader in REMEMBERED_POLICY_ATTRIBUTES.items():
        if state.get(name) is not None:
            state[name] = reader(state[name])
    for holder in ("_town_visit", "_town_holds", "_floor_holds"):
        container = state.get(holder)
        if container is not None:
            remember_town_items(container.__dict__)


def normalize_policy_state(restored, *, restart=False):
    """Upgrade ``restored`` in place to the current policy state version.

    Idempotent.  A current-version policy returns at once, so decisions and
    observations may call this every time; a restored checkpoint
    (``restart=True``) or an older pickle runs the full upgrade.  The upgrade
    never raises on retired strip-calibration state: it drops it, so old
    checkpoints and recordings keep deciding as an ordinary session without a
    calibration phase.  Physical strip debt is a startup question answered
    once from the persisted calibration file (``cli``), never here.
    """
    _adopt_town_hold(restored.__dict__)
    _adopt_decision_claim(restored.__dict__)
    # Structure stage 3: the per-visit attributes live in the town visit
    # (a name an old checkpoint lacks keeps the field's default; the stockout
    # plans' False is their former set-end behavior).
    adopt_town_visit_attributes(restored.__dict__)
    # Town rebuild stage 3-2: the hold flags live in their containers.
    adopt_town_holds(restored.__dict__)
    # Owner 2026-11-18 (review Q1): remembered items are held by the memory
    # reading; an older checkpoint's plain sets and lists are read into the
    # remembering containers.
    remember_policy_items(restored.__dict__)
    # Review 2026-11-18 (a)-7: the full-Home relief is a typed container; an older
    # checkpoint's dict is read into it.
    adopt_home_full_relief(restored.__dict__)
    current_ledger = restored.__dict__.get("_town_visit_ledger")
    for name in _RETIRED_CLAIM_RECORD_NAMES + _RETIRED_SLOT_MEMORY_NAMES:
        restored.__dict__.pop(name, None)
    # E5: the Zul trip's remembered ring (signature, slot) is now the lending of its slot.
    replaced_ring = restored.__dict__.pop("_zul_replaced_ring", None)
    if replaced_ring is not None:
        lending = dict(restored.__dict__.get("_slot_lending") or {})
        lending.setdefault(replaced_ring[1], "zul-levitation")
        restored.__dict__["_slot_lending"] = lending
    restored.__dict__.setdefault("_trap_warning_cells", {})
    # The warning cells' restart record (warning_cell_record) postdates them.
    restored.__dict__.setdefault("_warning_cell_record_path", None)
    restored.__dict__.setdefault("_warning_cell_record", None)
    restored.__dict__.setdefault("_warning_cell_record_read", False)
    # A scavenge run's 10,000-turn clock begins on its first Yeek Cave 1F
    # board; old checkpoints have not recorded that boundary yet.
    restored.__dict__.setdefault("_scavenge_run_start_turn", None)
    # The breeder latch's restart record (breeder_floor_record).
    restored.__dict__.setdefault("_breeder_floor_record_path", None)
    restored.__dict__.setdefault("_breeder_floor_record", None)
    # The breeder engagement window counts player actions (breeder_stalemate).
    restored.__dict__.setdefault("_breeder_engagement_actions", 0)
    restored.__dict__.setdefault("_breeder_engagement_last_turn", None)
    restored.__dict__.setdefault("_breeder_engagement_race", None)
    restored.__dict__.setdefault("_breeder_engagement_killed", False)
    restored.__dict__.setdefault("_breeder_engagement_kills", 0)
    restored.__dict__.setdefault("_breeder_attack_sent", False)
    restored.__dict__.setdefault("_breeder_last_board", None)
    # The threat tiers' decided side (owner 2026-11-08 「境に余裕を持たせる」, threat_tiers.decided):
    # a checkpoint from before it has decided nothing yet.
    restored.__dict__.setdefault("_threat_tier_memory", None)
    # The rest slot's ESP tier decided first on the floor (esp_tier_hold).
    restored.__dict__.setdefault("_esp_tier_hold", None)
    # The escape's haste seen in its episode (_flee_sustain_key, n1-a life-525): a checkpoint
    # from before it has seen none, so its first board at +0 asks as before.
    restored.__dict__.setdefault("_escape_haste_seen", False)
    # An escape episode begun with no hostile (n1-a life-530): none pending in an older checkpoint.
    restored.__dict__.setdefault("_escape_start_on_threat", False)
    if current_ledger is not None:
        current_ledger.__dict__.setdefault("purchase_churn_exclusions", set())
        current_ledger.__dict__.setdefault(
            "purchase_churn_class_exclusions", set()
        )
        _restore_terminal_admission_ledger(current_ledger)
    restored.__dict__.setdefault("_terminal_admission_memo", None)
    restored.__dict__.setdefault("_terminal_town_travel", None)
    restored.__dict__.setdefault("_terminal_town_recall_read", False)
    restored.__dict__.setdefault("_terminal_store_sale", None)
    restored.__dict__.setdefault("_terminal_home_take", None)
    restored.__dict__.setdefault("_terminal_equipment_command", None)
    restored.__dict__.setdefault("_terminal_item_command", None)
    restored.__dict__.setdefault("_terminal_blocked_recall", None)
    restored.__dict__.setdefault("_decision_terminal_admissions", [])
    # Display-only recall-target reason (#47): a checkpoint saved before it
    # does not know why its target was chosen.
    restored.__dict__.setdefault("_target_dungeon_reason", None)
    restored.__dict__.setdefault("_alternate_dungeon_reason", None)
    # The switch's restart record (alternate_dungeon_record) postdates them.
    restored.__dict__.setdefault("_alternate_dungeon_record_path", None)
    restored.__dict__.setdefault("_alternate_dungeon_record", None)
    # escape_count (owner 2026-11-11) postdates them.
    restored.__dict__.setdefault("_dive_escapes_total", restored.__dict__.get("_dive_emergencies", 0))
    restored.__dict__.setdefault("_floor_escape_causes", [])
    restored.__dict__.setdefault("_floor_unjudged_escapes", 0)
    restored.__dict__.setdefault("_alternate_lease", 0)
    restored.__dict__.setdefault("_alternate_dives", 0)
    # alternate_lease.GATED postdates them (2026-11-30): None, unknown, as an older record reads.
    restored.__dict__.setdefault("_alternate_lease_gated", None)
    restored.__dict__.setdefault("_escape_cause_board", {})
    # The town end's mining cycle (town_end_mining) postdates version 5.
    restored.__dict__.setdefault("_town_end_mining_cycle", None)
    restored.__dict__.setdefault("_town_end_mining_path", None)
    # equipment_pack_loss postdates version 5.
    restored.__dict__.setdefault("_equipment_pack_view", None)
    restored.__dict__.setdefault("_equipment_transaction_lost", [])
    restored.__dict__.setdefault("_equipment_transaction_losses", [])
    if not restart and restored.__dict__.get("_policy_state_version") == 5:
        return restored
    retire_strip_calibration_state(restored)
    if restart:
        # A posted dump request belongs to the process that posted it; a
        # restored policy waits for its own next periodic request.
        restored._calibration_dump_pending = None
        restored._calibration_dump_prepared = None
        restored._calibration_dump_response = None
        # The calibration that dump gave is dropped with its process (_invalidate_foreign_calibration),
        # so its answer is too: the new process asks once.
        restored._calibration_answered_board = None
    if restart or not restored.__dict__.get("_calibration_session_id"):
        # A restored or upgraded policy belongs to this process's session.
        from hengbot.policy_calibration import process_calibration_session_id
        restored._calibration_session_id = process_calibration_session_id()
    _invalidate_foreign_calibration(restored.__dict__)
    token_was_present = "_home_knowledge_scan_epoch" in restored.__dict__
    restored.__dict__.setdefault("_remembered_grid_sources", {})
    restored.__dict__.setdefault("_q34_opening_door_attempts", 0)
    restored.__dict__.setdefault("_q34_final_door_attempts", 0)
    restored.__dict__.setdefault("_q34_sequence_door_attempts", {})
    restored.__dict__.setdefault("_quest_final_target_last_seen", {})
    restored.__dict__.setdefault("_quest_sweep_engage_commit", None)
    restored.__dict__.setdefault("_quest_strategy_visible_target_names", {})
    restored.__dict__.setdefault("_quest_strategy_throw_exp", {})
    restored.__dict__.setdefault("_remembered_grid_signatures", {})
    restored.__dict__.setdefault("_threat_prediction_memo", {})
    restored.__dict__.setdefault("_map_predicate_snapshot", None)
    restored.__dict__.setdefault("_equipment_transaction_posted_catalog_update", None)
    restored.__dict__.setdefault("_equipment_transaction_home_pages", None)
    restored.__dict__.setdefault("_equipment_optional_failure_pending", None)
    from hengbot.runtime_paths import runtime_path
    restored.__dict__.setdefault("_home_store_block_owner", None)
    restored.__dict__.setdefault("_overweight_surplus_disposal", None)
    restored.__dict__.setdefault("_overweight_surplus_ledger", {"epoch": None, "sold": []})
    restored.__dict__.setdefault("_overweight_surplus_ledger_path", runtime_path("overweight-surplus-ledger.json"))
    restored.__dict__.setdefault("_overweight_surplus_record_path", runtime_path("overweight-surplus-disposal.jsonl"))
    restored.__dict__.setdefault("_equipment_home_deposit_tombstone", None)
    restored.__dict__.setdefault("_home_full_rejected_deposits", set())
    restored.__dict__.setdefault("_decision_input_snapshot", None)
    restored.__dict__.setdefault("_town_fact_snapshot", None)
    restored.__dict__.setdefault("_equipment_mutation_counted_board", None)
    # Checkpoints created before recovery pickup observation existed must be
    # upgraded explicitly; trajectory replay is evidence and may not hide a
    # missing attribute behind a broad exception.
    restored.__dict__.setdefault("_quest_strategy_recovery_claims", {})
    restored.__dict__.setdefault("_quest_strategy_recovery_pickup_prepared", None)
    restored.__dict__.setdefault("_quest_strategy_recovery_pickup_posted", None)
    restored.__dict__.setdefault("_q2_blue_recovery_perceived", set())
    restored.__dict__.setdefault("_quest_light_areas_read", set())
    restored.__dict__.setdefault("_crossarea_fundraising_enforced", False)
    restored.__dict__.setdefault("_fundraising_run_purpose", None)
    restored.__dict__.setdefault("_fundraising_purpose_record", None)
    restored.__dict__.setdefault("_fundraising_runs_started", None)
    restored.__dict__.setdefault("_fundraising_affordable_food_seen", False)
    restored.__dict__.setdefault("_scavenge_without_digger", False)
    restored.__dict__.setdefault("_fundraising_cause", None)
    restored.__dict__.setdefault("_home_claim_settled", None)
    restored.__dict__.setdefault("_supply_stockout_cycles", 0)
    restored.__dict__.setdefault("_mining_abort_floor", None)
    restored.__dict__.setdefault("_fundraising_exit_latch", None)
    restored.__dict__.setdefault("_upstairs_door_route_goal", None)
    restored.__dict__.setdefault("_supply_stockout_gold_target", None)
    # Older captures predate the detected-threat rest tiering record; None is
    # the "no assessment yet" value it is rewritten from on every rest check.
    restored.__dict__.setdefault("_esp_threat_assessment", None)
    # Older captures predate the anticipatory retreat's committed goal; None is
    # "no episode in progress", the value a fresh preparation writes.
    restored.__dict__.setdefault("_detected_threat_route", None)
    # No committed detected-threat hunt existed before the owner was added.
    restored.__dict__.setdefault("_esp_threat_hunt", None)
    restored.__dict__.setdefault("_esp_threat_hunt_end", None)
    restored.__dict__.setdefault("_staged_prompt_chain", None)
    restored.__dict__.setdefault("_prompt_gated_posting", True)
    restored.__dict__.setdefault("_home_latch_active", None)
    restored.__dict__.setdefault("_home_latch_history", [])
    restored.__dict__.setdefault("_home_gate_telemetry", {})
    restored.__dict__.setdefault("_town_visit_epoch", None)
    restored.__dict__.setdefault("_home_observed_addresses", {})
    # Older captures predate the read/cancel class bound; False is "no recall
    # cancelled as unready this visit", what a fresh visit starts with.
    restored.__dict__.setdefault("_safety_deferred_loot", set())
    restored.__dict__.setdefault("_loot_safety_rearmed", set())
    restored.__dict__.setdefault("_loot_walked_target", None)
    restored.__dict__.setdefault("_home_knowledge_scan_epoch", None)
    if not token_was_present:
        restored.__dict__["_home_knowledge_scan_inflight"] = False
    restored.__dict__.setdefault("_equipment_fresh_search_target_ids", frozenset())
    # Older captures predate the own-teleport landing record; None is "no
    # Teleportation read in flight / no landing on this floor".
    # A watch without its scroll count (b1e0e349) is dropped.
    watch = restored.__dict__.setdefault("_teleport_read_watch", None)
    if watch is not None and len(watch) != 4:
        restored.__dict__["_teleport_read_watch"] = None
    restored.__dict__.setdefault("_recent_since_teleport", None)
    restored.__dict__.setdefault("_summoner_counter_targets", frozenset())
    restored.__dict__.setdefault("_strong_fight_speed_floor", None)
    restored.__dict__.setdefault("_enclosure_teleport_read", None)
    restored.__dict__.setdefault("_unexplained_damage_streak_loss", 0)
    # (floor, loss, deadline turn); a carry without its deadline is dropped.
    carry = restored.__dict__.setdefault("_blind_cure_escape_carry", None)
    if carry is not None and len(carry) != 3:
        restored.__dict__["_blind_cure_escape_carry"] = None
    pending_deposit = restored.__dict__.get("_home_atomic_deposit_pending")
    if (
        pending_deposit is not None
        and len(pending_deposit) == 4
        and isinstance(pending_deposit[0], tuple)
        and len(pending_deposit[0]) == 3
        and isinstance(pending_deposit[0][0], str)
    ):
        signature, count_before, posted_turn, unchanged_pages = pending_deposit
        restored._home_atomic_deposit_pending = (
            ((signature, count_before, 1),),
            None,
            posted_turn,
            unchanged_pages,
        )
    latches = restored.__dict__.get("_cross_decision_latches", {})
    town_block = latches.get("_town_blocked_reason")
    # Permanent values added after a checkpoint was pickled (the second is
    # the guardian-bounce terminal, guardian-recall-pingpong-r3).
    for permanent in ("restock-wait-exhausted", "guardian-bounce-no-alternate"):
        if (
            town_block is not None
            and permanent not in town_block.permanent_values
        ):
            town_block = replace(
                town_block,
                permanent_values=(*town_block.permanent_values, permanent),
            )
            latches["_town_blocked_reason"] = town_block
    # S2a.1: the per-decision goal slots (reset at every ``choose_key`` entry
    # anyway), the register's pending closing, and the expectation
    # registry's record of why it popped an owner.  Absent means "nothing
    # recorded yet", which is exactly what a fresh process holds.
    restored.__dict__.setdefault("_decision_goal", None)
    restored.__dict__.setdefault("_decision_expectation", None)
    # S2b.1 round 2 (rev 10.1 item 9): the per-decision trigger slot, reset
    # at every ``choose_key`` entry like the two above.
    restored.__dict__.setdefault("_decision_triggers", None)
    # In-store shop operations (SOL-DESIGN-store-reentry-20261003 3.2):
    # captures before the switch existed held no in-store entry, breaker,
    # shelf evidence or shadow state; off/empty is what they behaved as.
    restored.__dict__.setdefault("_in_store_ops_enabled", False)
    restored.__dict__.setdefault("_in_store_breaker", None)
    restored.__dict__.setdefault("_in_store_breaker_path", None)
    restored.__dict__.setdefault("_in_store_entry_ledger", None)
    restored.__dict__.setdefault("_in_store_screen_verified", None)
    restored.__dict__.setdefault("_in_store_shop_fallback", None)
    restored.__dict__.setdefault("_in_store_shadow_last", {})
    restored.__dict__.setdefault("_in_store_telemetry", None)
    restored.__dict__.setdefault("_shelf_evidence", {})
    restored.__dict__.setdefault("_shelf_evidence_cache", {})
    restored.__dict__.setdefault("_plan_shadow_pending", {})
    restored.__dict__.setdefault("_plan_shadow_visits", {})
    restored.__dict__.setdefault("_hunt_step_target", None)
    # Rev 9.2 (S): a checkpoint taken before the shadow existed does not know
    # which trigger its running return began with; unknown is not survival.
    restored.__dict__.setdefault("_survival_return_trigger", None)
    # Round 4 (F3): a capture is per call; none is ever restored.
    restored.__dict__.pop("_claim_target_capture", None)
    register = restored._town_hold.claims
    if register is not None:
        # S2b.1 (design rev 10.1 item 5): a checkpoint pickled before the
        # suspended stack held no suspended claim; an empty stack is exact.
        register.__dict__.setdefault("_suspended", [])
        # S2b.2: a checkpoint pickled before the bar table held no bar and
        # no pending ending; empty is exact.
        register.__dict__.setdefault("_bars", [])
        register.__dict__.setdefault("_ended", [])
    restored.__dict__.setdefault("_town_turn_arbiter", None)
    if restart:
        restored.__dict__["_town_inn_accounting"] = None
    else:
        restored.__dict__.setdefault("_town_inn_accounting", None)
    # A pre-executor checkpoint: the Home visit executor is rebuilt lazily on
    # its first operation, which reports restart-refile-required instead of
    # inheriting an unknown posted visit (every reader guards None).
    restored.__dict__.setdefault("_home_visit", None)
    ledger = restored.__dict__.get("_town_visit_ledger")
    if ledger is not None:
        ledger.__dict__.setdefault("blocked_store_work_signatures", {})
        ledger.__dict__.setdefault("rearmed_work_signatures", set())
        ledger.__dict__.setdefault("purchase_churn_exclusions", set())
        ledger.__dict__.setdefault("purchase_churn_class_exclusions", set())
    # Older checkpoints can retain the two pre-ARB restocked-*-unreachable
    # values.  Normalize them at the compatibility boundary so restored work
    # follows the surviving canonical release path without keeping either
    # orphaned name in live clearing sets.
    if restored.__dict__.get("_town_blocked_reason_value") in {
        "restocked-food-store-unreachable",
        "restocked-recall-store-unreachable",
    }:
        restored.__dict__["_town_blocked_reason_value"] = (
            "restock-store-unreachable"
        )
    # Older captures predate the split of the deferred-loot set by cause.  An
    # empty pair reproduces their former behavior exactly: nothing is treated
    # as ledger-expired, so the calm return hands out no second budget.
    restored.__dict__.setdefault("_nav_ledger_deferred_loot", set())
    restored.__dict__.setdefault("_loot_ledger_rearmed", set())
    restored.__dict__.setdefault("_dark_goal_counts", Counter())
    restored.__dict__.setdefault("_fundraising_upstairs_door_attempts", Counter())
    restored.__dict__.setdefault("_dark_route", [])
    restored.__dict__.setdefault("_dark_route_goal", None)
    restored.__dict__.setdefault("_dark_route_expected", None)
    restored.__dict__.setdefault("_equipment_atomic_withdraw_leave_count", 0)
    restored.__dict__.setdefault(
        "_remembered_marked_t",
        set(restored.__dict__.get("_remembered_known_t", set())),
    )
    registry = restored.__dict__.get("_owner_expectations")
    if registry is not None:
        registry.__dict__.setdefault("_pops", [])
        for owner, pending in tuple(registry._pending.items()):
            core = pending.progress_core
            if not hasattr(core, "decision_sequence"):
                upgraded = OwnerProgressCore(
                    floor=core.floor,
                    position=core.position,
                    store_type=getattr(core, "store_type", None),
                    turn=getattr(core, "turn", 0),
                    decision_sequence=0,
                    hp=getattr(core, "hp", 0),
                    recalling=getattr(core, "recalling", False),
                    gold=core.gold,
                    experience=core.experience,
                    inventory=core.inventory,
                    equipment=core.equipment,
                )
                registry._pending[owner] = replace(
                    pending, progress_core=upgraded
                )
    # Every remaining attribute of a fresh policy, last: the explicit legacy
    # defaults above win (for example ``_town_turn_arbiter=None`` keeps a
    # pre-arbiter checkpoint's ``_store_visit`` on its migration path, where
    # a fresh arbiter would resurrect it after an explicit close).  Construct
    # defaults separately; never rerun __init__ on restored physical state.
    # Missing mutable values are independent, not shared across policies.
    defaults = type(restored)(monrace_knowledge={})
    for name, value in defaults.__dict__.items():
        if name not in restored.__dict__:
            restored.__dict__[name] = deepcopy(value)
    restored._policy_state_version = 5
    return restored
