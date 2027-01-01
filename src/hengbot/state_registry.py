"""The declared registry of the policy's state (one row per name).

Whole-bot maintainability review 2026-11-17 (N2), owner 2026-11-16 Q4 「決まりを足し検査で確かめる」
and 2026-11-17 Q8: the policy's state grew by name (``self._xxx`` in ``HengbotPolicy.__init__``,
``X = "_xxx"`` constants of the modules, ``getattr``/``setattr``/``hasattr`` on the policy) with no
place saying who owns it and how long it lives.  This is that place.  Data only: nothing here is
read on the decision path, and no behaviour depends on it.

Each row (``State``):

- ``name``: the policy attribute.
- ``owner``: the module whose state it is (the module of its name constant, of its row in a
  partial table, or the one that writes it most).
- ``lifetime``: how long a value is meant to hold, read from where the source clears it:
  ``decision`` (cleared at the decision boundary, ``HengbotPolicy.choose_key``, or named
  ``_decision_*``), ``floor`` (cleared on a floor change: ``floor_visit_memory.VISIT_MEMORIES``,
  the floor-change block of ``ObservationMixin._observe``, the modules' ``forget_floor_visit``),
  ``visit`` (cleared on entering or leaving town in ``_observe``), ``life`` (everything else: it
  holds until its owner changes it, across floors and visits).
- ``destruction``: the player's own *Destruction* forgets it (a row of
  ``monster_memory.DESTRUCTION_FORGETS``).
- ``saved``: a checkpoint keeps it (every policy attribute but ``latch_onset_capture``'s
  ``_CAPTURE_STATE_NAMES`` and the ``_latch_capture_`` names).
- ``purpose``: one line, from the comment at its definition where it has one; a row whose
  definition has no comment says so (to be written by its owner when the state is next touched).

The two partial tables stay where they are and keep what they do; they are columns of this
registry, and ``scripts/state_registry_lint.py`` fails when they disagree with it (a
``VISIT_MEMORIES`` row has lifetime ``floor`` and the same owner; ``destruction`` is set exactly
on the ``DESTRUCTION_FORGETS`` rows, with the same owner), when a state name of the source is not
declared here, when a row names nothing the source has, and when ``saved`` disagrees with the
checkpoint.

Review 2026-11-18 S4 widened it: an attribute assigned on ``self`` anywhere in HengbotPolicy and
its mixins is a state name too; the town visit's forwarded names are rows read from
``town_visit``'s tables (``town_visit_columns``), not copied; a counter-like entry says where the
source resets it today (``RESET_BY``, the "reset by" column).

Review 2026-11-25 (a)-2 added the "restart" column (``RESTART``, ``restart_column``): what a bot
restart does to each entry (persisted-to-file, rebuilt-from-board, may-be-lost; the rows not yet
read are ``unclassified`` in ``scripts/state_registry_restart_baseline.json``).

A new state: add its row here (the lint names the missing one).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

DECISION = "decision"
FLOOR = "floor"
VISIT = "visit"
LIFE = "life"
LIFETIMES = (DECISION, FLOOR, VISIT, LIFE)


@dataclass(frozen=True)
class State:
    name: str
    owner: str
    lifetime: str
    purpose: str
    destruction: bool = False
    saved: bool = True


S = State

# Names of a partial table's that are not the policy's state (``self`` there is another object).
NOT_POLICY_STATE = {
    "floor_key": "exploration_ledger's own floor (floor_visit_memory.KEPT)",
    "last_floor": "flight_recorder's own floor, diagnostics (floor_visit_memory.KEPT)",
    "left_bound": "quest_navigator's binding of the board (floor_visit_memory.KEPT)",
}

REGISTRY = (
    # ability_gear
    S("_ability_gear_bought", "ability_gear", LIFE,
      "ability_gear: ability gear bought (no comment at its definition)"),
    # alternate_dungeon_record
    S("_alternate_dungeon_record", "alternate_dungeon_record", LIFE,
      "alternate_dungeon_record: alternate dungeon record (no comment at its definition)"),
    # alternate_lease
    S("_alternate_dives", "alternate_lease", LIFE,
      "finished dives of the leased switch so far"),
    S("_alternate_lease", "alternate_lease", LIFE,
      "dives the over-extension switch lasts (alternate_lease)"),
    S("_alternate_lease_gated", "alternate_lease", LIFE,
      "alternate_lease: whether the depth gate may have made the leased switch (2026-11-30; "
      "None: unknown, a lease made before; False: made by dives the gate let down)"),
    # anti_magic_watch
    S("_anti_magic_watch", "anti_magic_watch", LIFE,
      "anti_magic_watch: the anti-magic culprits the barrier message revealed, the worn set at the "
      "last barrier and at the last cast that passed a game turn (2026-11-29)"),
    # magic_absorption
    S("_magic_absorbed", "magic_absorption", LIFE,
      "magic_absorption: the dungeons whose absorption message (NO_MAGIC) the game printed and "
      "the arena floor that refused a magic command (n1-e life-004, 2026-12-08)"),
    # magic_eater_devices
    S("_staple_substitute_probe", "magic_eater_devices", DECISION,
      "magic_eater_devices: set only while staple_substitute_state prices the Tower, whose "
      "supply ledger asks the state again (the probe answers False inside; reset in finally)"),
    # life_records
    S("_life_summary", "life_records", LIFE,
      "life_records: the life's rolling summary per depth band, the last decisions and the "
      "heartbeat's current block, record only (2026-12-01, the Magic-Eater win-rate measurement); "
      "the open 50F+ arrival line (arrival_record), the speed items held (speed_item_record) and "
      "the town visits' time (town_visit_record) in it (2026-12-10, the late-game measurement); "
      "the open depth-gate hold (gate_hold_record, 2026-12-20)"),
    S("_anti_magic_watch_record", "anti_magic_watch", LIFE,
      "anti_magic_watch: the watch last written to its restart record (write cache)"),
    # conquest_budget
    S("_conquest_ledger", "conquest_budget", LIFE,
      "conquest_budget: each conquest target's trips to its last floor, dives that met its guardian, "
      "dives that left it by the crater's Recall (2026-12-22, n1-a life-550), the targets given up for this life and the dive under way (2026-11-26, n1-c "
      "life-222's 119 Recalls to the Mountain 50F)"),
    S("_conquest_ledger_record", "conquest_budget", LIFE,
      "conquest_budget: the budget last written to its restart record (write cache)"),
    # finale_teleport_tour
    S("_finale_teleport_tour_night", "finale_teleport_tour", LIFE,
      "finale_teleport_tour: the inn night between two loops of the 99F/100F Teleportation "
      "circuit (owner 2026-11-20 「一周する毎に宿屋で一泊する」): due, the stay's walk, the "
      "nights taken; cleared on a dungeon board"),
    S("_finale_teleport_tour", "finale_teleport_tour", LIFE,
      "finale_teleport_tour: the cross-town expedition under way is the 99F/100F Teleportation "
      "circuit (owner 2026-11-20 「4つの街を回ってテレポートの巻物を買い足す処理をつけて」); "
      "cleared on a dungeon board"),
    # finale_bm_tour
    S("_finale_bm_tour", "finale_bm_tour", LIFE,
      "finale_bm_tour: the 99F/100F circuit of the four towns' Black Markets for the finale "
      "supplies no town store sells (Restore Mana, owner 2026-11-23 「4つの町の闇市を巡回して買い"
      "足し、目標に届くまで99Fへは行かない」; Healing, *Healing*, Resistance, owner 2026-11-24): "
      "the lap, the towns seen in it, the leg's target, each lap's purchases, each supply's "
      "price last seen, the night between laps, why it closed; cleared on a dungeon board"),
    # angband_finale
    S("_angband_finale_feasibility", "policy_equipment", LIFE,
      "angband_finale: the read-only optimizer search over the owned gear in the finale's rank, "
      "run in the preparation phase's check step (finale_prep), whose chosen set the check "
      "judges; None when not due"),
    # finale_prep
    S("_finale_prep", "finale_prep", LIFE,
      "finale_prep: the 99F/100F preparation phase (owner 2026-11-21 「専用の準備フェイズを作って"
      "準備して」): its step, the swap's fixed target, the cap-lifted mark carried to the next town, "
      "a stop's named reason and the visit's step log"),
    S("_angband_finale", "angband_finale", LIFE,
      "angband_finale: the 99F/100F readiness latched on the last town board (the 95F cap's lift, "
      "owner 2026-11-20), the small-floor option's state, the expedition's Restore Mana uses and "
      "the owned gear's best set in the finale's rank searched once a town visit for the "
      "readiness report (owned_best)"),
    # angband_finale_battle
    S("_angband_finale_battle", "angband_finale_battle", FLOOR,
      "angband_finale_battle: the 99F/100F battle of the floor it names (phase, last-seen target "
      "cell, the stand of the Stone to Mud line, the turn the rod list was browsed for "
      "Restoration); every floor change forgets it (floor_visit_memory: "
      "a level regenerated under the same key is a new floor)"),
    # finale_recharge_food
    S("_finale_recharge_food", "finale_recharge_food", LIFE,
      "finale_recharge_food: the 99F/100F battle's last Scroll of Recharging read on a drained "
      "food wand (owner 2026-11-26 「空腹かつ3本とも空の場合のみ充填して食料とする」): its floor, "
      "game turn and scroll count, and whether a read on that floor was refused (its own floor "
      "key: a new floor forgets it)"),
    # amberite_curse
    S("_amberite_curse_note", "amberite_curse", LIFE,
      "(decision sequence, record);"),
    S("_amberite_curse_readings", "amberite_curse", LIFE,
      "(decision sequence, {indices: reading}): the kill-condition readings of that decision; record only"),
    # approach_answer
    S("_approach_answer_last", "approach_answer", LIFE,
      "the store approach's latest typed answer, stamped with its decision (record only)"),
    S("_approach_yield_notes", "approach_answer", LIFE,
      "stops named after a yielded store approach this decision (decision log, record only)"),
    S("_approach_yield_waits", "approach_answer", VISIT,
      "boards each stop site waited for the town's holder its approach yielded to (Q2 11-18)"),
    # anaguma
    S("_anaguma_latches", "anaguma", LIFE,
      "anaguma: anaguma latches (no comment at its definition)"),
    S("_anaguma_plan", "anaguma", LIFE,
      "anaguma: anaguma plan (no comment at its definition)"),
    S("_anaguma_refused", "anaguma", FLOOR,
      "anaguma: anaguma refused (no comment at its definition)"),
    S("_anaguma_retry", "anaguma", FLOOR,
      "anaguma: anaguma retry (no comment at its definition)"),
    S("_anaguma_stayed_out", "anaguma", LIFE,
      "anaguma: anaguma stayed out (no comment at its definition)"),
    S("_anaguma_wall_passer_seen", "anaguma", FLOOR,
      "anaguma: a wall-passer was read on this floor visit (the pocket's veto holds for the visit)"),
    # area_mapping
    S("_area_mapping_memory", "area_mapping", FLOOR,
      "area_mapping: area mapping memory (no comment at its definition)"),
    # arena
    S("_arena_defeated", "arena", LIFE,
      "arena: arena defeated (no comment at its definition)"),
    S("_arena_stay", "arena", LIFE,
      "arena: arena stay (no comment at its definition)"),
    # bm_tour
    S("_bm_tour", "bm_tour", LIFE,
      "bm_tour: this return's Black Market tour (owner 2026-11-17): decided once at the "
      "first recall read point, the towns seen, why it closed; a dungeon floor ends it"),
    # armor_smith
    S("_armor_smith_stay", "armor_smith", LIFE,
      "armor_smith: armor smith stay (no comment at its definition)"),
    # blind_strike
    S("_blind_strike_memory", "blind_strike", FLOOR,
      "blind_strike: blind strike memory (no comment at its definition)"),
    S("_blind_strike_monsters", "blind_strike", LIFE,
      "The remembered attackers themselves, by cell, for the Magic-Eater's powers.", destruction=True),
    # bm_destruction_fund
    S("_bm_destruction_shelf", "bm_destruction_fund", LIFE,
      "bm_destruction_fund: bm destruction shelf (no comment at its definition)"),
    S("_bm_fund_census", "bm_destruction_fund", LIFE,
      "bm_destruction_fund: bm fund census (no comment at its definition)"),
    S("_bm_fund_planning", "bm_destruction_fund", LIFE,
      "bm_destruction_fund: bm fund planning (no comment at its definition)"),
    S("_bm_fund_probe", "bm_destruction_fund", LIFE,
      "bm_destruction_fund: bm fund probe (no comment at its definition)"),
    # home_round_trip
    S("_home_round_trips", "home_round_trip", LIFE,
      "Per town visit: (visit epoch, {remembered item identity: Home transfer directions}); the "
      "reverse of a recorded transfer is refused (n1-a life-546 2026-11-30)"),
    # home_take_admission
    S("_home_take_refusals", "home_take_admission", LIFE,
      "Home takes the take itself refused this town visit, with the pack weight then: no filer "
      "queues one again until the pack is lighter (n1-a life-545 2026-11-27)"),
    # home_identification
    S("_home_identification_takes", "home_identification", LIFE,
      "Per town visit: (visit epoch, {signature: True}); the identification takes filed this "
      "visit (file_take), so their return unidentified is known (n1-a life-546 2026-12-03)"),
    S("_home_identification_put_back", "home_identification", LIFE,
      "Per town visit: (visit epoch, {signature: pack weight after the deposit}); an "
      "identification take the Home got back unidentified is not filed again until the pack is "
      "lighter (n1-a life-546 2026-12-03)"),
    # home_cash_sale
    S("_home_cash_sale", "home_cash_sale", LIFE,
      "home_cash_sale: Home's cash wares sold before a poverty mining set (owner 2026-11-18): "
      "the last current census held one, the census mark asked for, the stay whose sale ended"),
    # home_claim_settlement
    S("_home_claim_settled", "home_claim_settlement", LIFE,
      "The (pack, Home census) board the stay's last fruitless Home pass closed on: the Home is "
      "not walked again while it stands (n1-b life-472, n1-a life-550 2026-12-26); a dive ends it"),
    # fundraising_route
    S("_fundraising_cause", "fundraising_route", LIFE,
      "The cause the open mining set was opened for (open_set); toolless_set ends only a gold "
      "errand's or, for the Home's cash wares or a purse that pays the shortage, a departure "
      "shortage's set (n1-b life-472 2026-12-26, life-476 2026-12-30 and 12-31)"),
    # breeder_floor_record
    S("_breeder_breakthrough_floor", "breeder_floor_record", FLOOR,
      "breeder_floor_record: breeder breakthrough floor (no comment at its definition)"),
    S("_breeder_floor_record", "breeder_floor_record", LIFE,
      "breeder_floor_record: breeder floor record (no comment at its definition)"),
    # breeder_quest
    S("_breeder_quest_avoid_cells", "breeder_quest", LIFE,
      "breeder_quest: breeder quest avoid cells (no comment at its definition)"),
    # breeder_stalemate
    S("_breeder_attack_sent", "breeder_stalemate", FLOOR,
      "breeder_stalemate: breeder attack sent (no comment at its definition)"),
    S("_breeder_engagement_actions", "breeder_stalemate", FLOOR,
      "breeder_stalemate: breeder engagement actions (no comment at its definition)"),
    S("_breeder_engagement_killed", "breeder_stalemate", FLOOR,
      "breeder_stalemate: breeder engagement killed (no comment at its definition)"),
    S("_breeder_engagement_kills", "breeder_stalemate", FLOOR,
      "Kill lines of breeders in the engagement window (breeder_stalemate, supervisor 2026-11-30)."),
    S("_breeder_engagement_last_turn", "breeder_stalemate", FLOOR,
      "breeder_stalemate: breeder engagement last turn (no comment at its definition)"),
    S("_breeder_engagement_race", "breeder_stalemate", FLOOR,
      "breeder_stalemate: breeder engagement race (no comment at its definition)"),
    S("_breeder_engagement_start_count", "breeder_stalemate", FLOOR,
      "The breeder engagement window (breeder_stalemate, owner 2026-11-02)."),
    S("_breeder_engagement_start_turn", "breeder_stalemate", FLOOR,
      "breeder_stalemate: breeder engagement start turn (no comment at its definition)"),
    S("_breeder_last_board", "breeder_stalemate", LIFE,
      "breeder_stalemate: breeder last board (no comment at its definition)"),
    # cli
    S("_alternate_dungeon_record_path", "cli", LIFE,
      "The switch's restart record (alternate_dungeon_record);"),
    S("_conquest_ledger_record_path", "cli", LIFE,
      "The conquest targets' budget's restart record (conquest_budget);"),
    S("_anti_magic_watch_record_path", "cli", LIFE,
      "The anti-magic watch's restart record (anti_magic_watch);"),
    S("_life_summary_path", "cli", LIFE,
      "The life's records (life_records): life-summary.json beside the decision log;"),
    S("_breeder_floor_record_path", "cli", LIFE,
      "The latch's restart record (breeder_floor_record);"),
    S("_character_calibration_path", "cli", LIFE,
      "cli: character calibration path (no comment at its definition)"),
    S("_character_dump_path", "cli", LIFE,
      "cli: character dump path (no comment at its definition)"),
    S("_cli_no_key_streak", "cli", LIFE,
      "cli: cli no key streak (no comment at its definition)"),
    S("_confirmed_loadout_path", "cli", LIFE,
      "cli: confirmed loadout path (no comment at its definition)"),
    S("_crossarea_fundraising_enforced", "cli", LIFE,
      "A restored checkpoint may predate this attribute;"),
    S("_departure_dump_enabled", "cli", LIFE,
      "The pre-dive dump is for the human;"),
    S("_home_entry_capture", "cli", LIFE,
      "cli: home entry capture (no comment at its definition)", saved=False),
    S("_instance_profile", "strategy_profile", LIFE,
      "The instance's strategy profile (strategy-profile.json, read-only configuration): the skipped fixed quests."),
    S("_in_store_ops_enabled", "cli", LIFE,
      "In-store shop operations and shelf evidence (SOL-DESIGN-store-reentry-20261003, policy_instore.py)."),
    S("_latch_capture_generations", "cli", LIFE,
      "cli: latch capture generations (no comment at its definition)", saved=False),
    S("_latch_capture_path", "cli", LIFE,
      "cli: latch capture path (no comment at its definition)", saved=False),
    S("_latch_capture_rotate_bytes", "cli", LIFE,
      "cli: latch capture rotate bytes (no comment at its definition)", saved=False),
    S("_equipment_journal_path", "cli", LIFE,
      "The equipment visit journal's jsonl beside the decision log (equipment_visit_journal.FILE_NAME)."),
    S("_purchase_source_journal_path", "cli", LIFE,
      "The purchase-source journal's jsonl beside the decision log (purchase_source_journal.FILE_NAME, review 2026-11-23 (b)-6)."),
    S("_loadout_memory_path", "cli", LIFE,
      "The remembered loadout searches beside the decision log (loadout_memory.MEMORY_FILE: the background search's answers, owner 2026-11-24 and 2026-12-17)."),
    S("_best_case_gear_path", "cli", LIFE,
      "The best-case judgement of the pieces owing their *Identify*, beside the decision log (best_case_gear.FILE: the background worker's answer, coordinator 2026-12-25)."),
    S("_loadout_report_path", "cli", LIFE,
      "cli: loadout report path (no comment at its definition)"),
    S("_me_power_resume_reads", "cli", LIFE,
      "The turn-free first read of each absorbed-power list a process lacks (me_powers_refresh.resume_read_key);"),
    S("_owner_retired_forgiven_sequence", "cli", LIFE,
      "cli: owner retired forgiven sequence (no comment at its definition)"),
    S("_owner_retired_handled_sequence", "cli", LIFE,
      "cli: owner retired handled sequence (no comment at its definition)"),
    S("_owner_retired_no_progress_count", "cli", LIFE,
      "cli: owner retired no progress count (no comment at its definition)"),
    S("_owner_retired_progress", "cli", LIFE,
      "cli: owner retired progress (no comment at its definition)"),
    S("_prompt_gated_posting", "cli", LIFE,
      "cli: prompt gated posting (no comment at its definition)"),
    S("_quest_outcome_ledger_path", "cli", LIFE,
      "The fixed-quest attempts' jsonl beside the decision log (quest_attempt_ledger.FILE_NAME, 2026-11-27)."),
    S("_q25_battle_record_path", "cli", LIFE,
      "The Q25 phase battle's restart record (quest25_battle_record);"),
    S("_sweep_kill_record_path", "cli", LIFE,
      "The room sweep's kills' restart record (quest_sweep_record)"),
    S("_quest_plan_record_path", "cli", LIFE,
      "Every floor plan's state's restart record (quest_plan_record, review 2026-11-23 K1 (b)-4)"),
    S("_map_memory_record_path", "cli", LIFE,
      "The floor's map memory's restart record (map_memory_record, n1-c life-221 2026-11-24)"),
    S("_recorder_log_generations", "cli", LIFE,
      "cli: recorder log generations (no comment at its definition)"),
    S("_recorder_log_rotate_bytes", "cli", LIFE,
      "cli: recorder log rotate bytes (no comment at its definition)"),
    S("_town_end_mining_path", "cli", LIFE,
      "cli: town end mining path (no comment at its definition)"),
    S("_town_fuse_previous_reach", "cli", LIFE,
      "cli: town fuse previous reach (no comment at its definition)"),
    S("_town_fuse_previous_reason", "cli", LIFE,
      "cli: town fuse previous reason (no comment at its definition)"),
    S("_town_visit_purchase_path", "cli", LIFE,
      "cli: town visit purchase path (no comment at its definition)"),
    S("_unseen_attack_path", "cli", LIFE,
      "cli: unseen attack path (no comment at its definition)"),
    S("_warning_cell_record_path", "cli", LIFE,
      "Both collections' restart record (warning_cell_record);"),
    # casting_stat_drain
    S("_casting_stat_left_unrestored", "casting_stat_drain", LIFE,
      "casting_stat_drain: the game turn of the last town board that stood with the Magic-Eater's "
      "INT drained, its absorbed powers unreliable and no Restore Intelligence carried (None: "
      "not so); the next return for the drain waits for the shops' restock (2026-12-05, n1-d)"),
    # curse_cure
    S("_curse_cure", "curse_cure", LIFE,
      "curse_cure: curse cure (no comment at its definition)"),
    # damaging_ground
    S("_hazard_crossing", "damaging_ground", FLOOR,
      "damaging_ground: hazard crossing (no comment at its definition)"),
    S("_hazard_entry", "damaging_ground", FLOOR,
      "damaging_ground: hazard entry (no comment at its definition)"),
    S("_hazard_given_up", "damaging_ground", FLOOR,
      "damaging_ground: hazard given up (no comment at its definition)"),
    # dark_recall
    S("_lit_floor_memory", "dark_recall", FLOOR,
      "dark_recall: lit floor memory (no comment at its definition)"),
    # ongoing_damage
    S("_damage_episode", "ongoing_damage", LIFE,
      "ongoing_damage: (floor_key, HP before the loss, last loss turn, largest loss, a rest "
      "broken) of the loss that goes on; None when no loss is going on (2026-12-05, n1-b 429)"),
    S("_damage_rest_sent", "ongoing_damage", LIFE,
      "ongoing_damage: (floor_key, HP) of the decision that sent the rest, else None; the next "
      "board's loss breaks that rest"),
    # deep_teleport
    S("_deep_stuck_reached", "deep_teleport", FLOOR,
      "(floor_key, frozenset of the goals reached)"),
    S("_deep_leave_tour", "deep_teleport", FLOOR,
      "(floor_key, the frontier steps of the stuck walk under the LEAVE verdict, the last turn "
      "counted, the goal kept) (2026-12-01, the frontier 2026-12-02, kept outside the leave "
      "2026-12-11)"),
    # unrevealed_frontier
    S("_unrevealed_frontiers", "unrevealed_frontier", FLOOR,
      "(floor_key, {frontier goal: its unknown neighbours' state}) of the goals written off on a "
      "capable arrival that showed none of them (2026-12-11)"),
    S("_deep_livelock_valve", "deep_teleport", FLOOR,
      "(floor_key, spent) of the navigation livelock handed to stuck_key on this floor (2026-12-01)"),
    # deep_turnback
    S("_deep_turnback_steps", "deep_turnback", FLOOR,
      "(floor_key, the last steps composed on a 50F+ floor in the verdict's scope) (2026-12-01)"),
    S("_deep_teleport_landing", "deep_teleport", LIFE,
      "deep_teleport: deep teleport landing (no comment at its definition)", destruction=True),
    S("_deep_teleport_no_means", "deep_teleport", LIFE,
      "the turn the finders held the teleport back on"),
    S("_deep_teleport_no_means_busy", "deep_teleport", LIFE,
      "the predicate is being computed (re-entry)"),
    # deep_recall_loot
    S("_deep_recall_loot_read", "deep_recall_loot", FLOOR,
      "(floor_key, game turn) of the Recall deep_teleport read in the teleport's place: its wait picks up first (owner 2026-11-23)."),
    # deep_climb
    S("_deep_climb_arrival", "deep_climb", LIFE,
      "(floor_key of the last board, the 50F+ floor entered by a descent without the *Destruction* means or None): the named stop's record (owner 2026-11-22)."),
    # dive_floor
    S("_haste_sustain_last_dose", "haste_sustain", FLOOR,
      "(floor, turn) of the upkeep's last Speed dose: a recast waits out its shortest haste (supervisor 2026-11-27)."),
    # upkeep_substitute
    S("_upkeep_substitute", "upkeep_substitute", DECISION,
      "(decision sequence, the ladder's reason, the substitute's reason) of the last decision whose upkeep filters posted another key: the stuck count reads the ladder's reason (n1-c life-232, 2026-12-07)."),
    S("_angband_speed_ceiling", "angband_cap", DECISION,
      "The floor above the unmet depth speed row of the board's permanent speed, or None (angband_cap: Angband's cap, supervisor 2026-11-27)."),
    S("_climb_recall_reset", "dive_floor", DECISION,
      "(dungeon, band shallowest, band deepest) of the held climb switch or None: the executor's reset-recall answer (owner 2026-11-22 「城は45Fまでにする」)."),
    # t1_spell_range
    S("_t1_spell_range_cells", "t1_spell_range", DECISION,
      "This board's cells within the spell range of a T1 whose casts reach the HP, in the shared avoid set (n1-c life-226, coordinator 2026-11-30)."),
    # deep_t1_verdict
    S("_deep_t1_commit", "deep_t1_verdict", FLOOR,
      "(floor_key, kind, acting T1 keys, HP) of the floor visit's committed DESTROY or LEAVE verdict (coordinator 2026-12-01, n1-c life-224); dropped when the player's own *Destruction* deletes one of its T1s (2026-12-18).", destruction=True),
    S("_deep_t1_verdict", "deep_t1_verdict", DECISION,
      "(turn, kind, reason, acting T1s) of this board's verdict on a known 50F+ T1, for the decision row (coordinator 2026-12-01; the T1s 2026-12-08)."),
    S("_deep_t1_disproved", "deep_t1_verdict", FLOOR,
      "(floor_key, {(index, race): last shown turn}) of the remembered T1s whose last shown cell the floor visit proved empty by the telepathy or a detection (coordinator 2026-12-18: the walk to the powered circle ends 18 off and does not come back)."),
    # deep_fall_guard
    S("_deep_fall_guard", "deep_fall_guard", FLOOR,
      "The floor's trap detections (owner 2026-11-22): the pending use (turn, place), the failed uses per place, the places detected from."),
    # deep_detection_rod
    S("_deep_detection_rod", "deep_detection_rod", FLOOR,
      "The floor's Rod of Detection zaps on 50F+ (owner 2026-11-26 「50F以降は全感知のロッドを持つ」): the pending zap (turn, place), the failed zaps per place, the running wait (first rest, cell, last rest), whether the wait was given up until a detection is ready again, and the give-up's turn (a later wall-digging sound re-opens it, 2026-12-19)."),
    # departure_leaf_classes
    S("_town_end_provision_waiver", "departure_leaf_classes", LIFE,
      "The PROVISIONS leaves this town visit departs without once the town end's 1F mining is spent or cannot start (owner 2026-11-30): the visit epoch and the leaves."),
    # departure_rescues
    S("_departure_rescue_attempts", "departure_rescues", LIFE,
      "departure_rescues: departure rescue attempts (no comment at its definition)"),
    S("_overweight_purchase_release", "departure_rescues", LIFE,
      "departure_rescues: overweight purchase release (no comment at its definition)"),
    # destruction_loot
    S("_destruction_loot_memory", "destruction_loot", FLOOR,
      "the clean place or the pile walked to, the fetch withheld by a hostile in view or a worse floor, the walk's first board (awake hostiles shown, haste: the danger bound), the scene's decisions and the piles tried before a use"),
    # kill_drops
    S("_kill_drops_memory", "kill_drops", FLOOR,
      "the floor's kill drops: the piles that appeared beside a hostile a kill line named within ATTRIBUTION_TURNS, the board before's hostiles and piles they are read against (supervisor 2026-11-29)."),
    # drop_hunt
    S("_drop_hunt_memory", "drop_hunt", FLOOR,
      "the floor visit's hunt targets: the ones read a target and the ones dropped after failing a test while shown (supervisor 2026-11-28)."),
    # dropper_spare
    S("_dropper_spare_memory", "dropper_spare", FLOOR,
      "the floor visit's decisions a non-urgent *Destruction* was moved or held for a good dropper it would erase (HOLD_DECISIONS_MAX), the committed cell of a move, the open scene's droppers and the counts the arrival line reads (fit-dropper-spared-1222)."),
    # hunt_items
    S("_hunt_walk_memory", "hunt_items", FLOOR,
      "the floor visit's walk to the hunt piles before and during a Recall: its decisions (WALK_DECISIONS_MAX) and the piles stood on and not taken (supervisor 2026-11-28)."),
    # drop_seek
    S("_drop_seek_memory", "drop_seek", FLOOR,
      "the floor visit's walk to a detected good dropper: the target walked to, its best distance and stall, the decisions spent (hunt_items.WALK_DECISIONS_MAX), the targets ended (reached, abandoned with the reason), the ones paused on an unfit board with their shortest route (supervisor 2027-01-01) and the counts the arrival line reads (supervisor 2026-12-16)."),
    # hunted_fetch
    S("_hunted_fetch_memory", "hunted_fetch", FLOOR,
      "the floor visit's hunted items (known, fetched), the reason the last ask declined, the fetch's steps and its stop, the shown monsters' cells of the last board (supervisor 2026-12-15), and the *Destruction* uses held for them (before_cast: the held decisions, HUNT_DECISIONS_MAX, and why the holds ended; supervisor 2027-01-01)."),
    # destruction_means
    S("_destruction_home_staves", "destruction_means", LIFE,
      "the last complete Home catalogue's known *Destruction* staves (charged and empty)"),
    S("_destruction_home_books", "destruction_means", LIFE,
      "the last complete Home catalogue's books of the realm's *Destruction* spell"),
    # destruction_use
    S("_destruction_use_memory", "destruction_use", LIFE,
      "destruction_use: destruction use memory (no comment at its definition)"),
    S("_means_spent_loop", "means_spent_loop", LIFE,
      "The dives spent at once on the means-spent Recall (n1-a life-530's loop): the floor entered, the streak to one arrival."),
    S("_means_spent_unsafe", "destruction_use", LIFE,
      "(turn, causes) of this decision;"),
    # destruction_reserve
    S("_destruction_reserve", "destruction_reserve", LIFE,
      "{peak: this trip's highest *Destruction* uses (reset in town), fired: [dungeon, level, uses left] of the last reserve return} (supervisor 2026-12-21)."),
    # dive_floor
    S("_guardian_climb_attempts", "guardian_landing", LIFE,
      "{dungeon: 'planned' once the town end's dive picked its pinned guardian floor's climb landing (the last resort), 'open' while that dive is in the dungeon, 'failed' once it came back to town still pinned} or None: only planned/open makes the guardian floor a climb floor; a failed one is not admitted again in that town visit and is cleared by a dive elsewhere (supervisor 2026-12-20, n1a-550-unlock-1220)."),
    S("_alternate_dive_floor", "dive_floor", LIFE,
      "The dive to the fallback floor's (dungeon, target depth) (dive_floor, owner 2026-11-15); the unsafe-recall fallback's (dungeon, band's shallowest floor) (owner 2026-11-17);"),
    # dive_haul
    S("_dive_acquisitions", "dive_haul", LIFE,
      "dive_haul: kind -> boards it rose on"),
    S("_dive_loot", "dive_haul", LIFE,
      "acquisitions of the current dive (dive_haul)"),
    S("_dive_pack_units", "dive_haul", LIFE,
      "dive_haul: carried units by kind on the board before"),
    S("_dive_start_units", "dive_haul", LIFE,
      "dive_haul: carried units by kind at the dive's start"),
    S("_dive_start_stacks", "dive_haul", LIFE,
      "dive_haul: pack stacks by kind at the dive's start (filled_pack: the free slots the town left)"),
    # departure_shed
    S("_departure_shed", "departure_shed", LIFE,
      "departure_shed: (owner, item name) of the stacks this town visit shed; cleared at the dive's start"),
    # door_detect_cover
    S("_door_detect_cover", "door_detect_cover", FLOOR,
      "door_detect_cover: the door detections of this floor visit (their walls count as searched)"),
    # equipment_visit_journal
    S("_equipment_hand_trail", "equipment_visit_journal", LIFE,
      "The combat hands' worn items on every board, in town and out, across the visits (the last few, with where each was seen); a hand worn A, B, A over the town's edge writes equipment-hand-roundtrip:<slot>, record only (n1-c life-220 2026-11-22)."),
    S("_equipment_visit_journal", "equipment_visit_journal", LIFE,
      "The town visit's loadout searches, wears/take-offs and slot trails; a slot worn A, B, A is a named stop (review 2026-11-22 E0). Renewed by the module itself on a new town visit epoch."),
    # equipment_pack_loss
    S("_equipment_pack_view", "equipment_pack_loss", LIFE,
      "equipment_pack_loss: the previous board's carried equipment, the transaction gear the game took out of the pack, and its record."),
    S("_equipment_transaction_losses", "equipment_pack_loss", LIFE,
      "equipment_pack_loss: equipment transaction losses (no comment at its definition)"),
    S("_equipment_transaction_lost", "equipment_pack_loss", LIFE,
      "equipment_pack_loss: equipment transaction lost (no comment at its definition)"),
    # escape_count
    S("_dive_emergencies", "escape_count", LIFE,
      "escapes counted on the current floor (escape_count)"),
    S("_dive_escapes_total", "escape_count", LIFE,
      "escapes counted on the current dive (over_extension)"),
    S("_escape_cause_board", "escape_count", LIFE,
      "the causes of the board being decided"),
    S("_floor_escape_causes", "escape_count", LIFE,
      "each counted escape's causes (escape_count)"),
    S("_floor_unjudged_escapes", "escape_count", LIFE,
      "this floor's escapes on a Castle climb floor, no over-extension evidence (escape_count)"),
    # esp_tier_hold
    S("_esp_tier_hold", "esp_tier_hold", FLOOR,
      "The rest slot's ESP tier decided first on this floor (esp_tier_hold)."),
    # explored_floor
    S("_explored_floor_window", "explored_floor", FLOOR,
      "the cells the visit's map has shown and their count at its last explore decisions (the growth window)"),
    # deep_stairs
    S("_deep_stairs_floor", "deep_stairs", FLOOR,
      "this floor visit is one of the trip's explored floors left by the stairs (deep_stairs)"),
    S("_deep_stairs_floors", "deep_stairs", LIFE,
      "the explored dead-end floors this trip left by the stairs; a town board clears it "
      "(deep_stairs)"),
    # floor_identify
    S("_floor_identify_tried", "floor_identify", FLOOR,
      "the cells a floor identify was posted on this floor visit (asked once each)"),
    # fled_floor_stairs
    S("_fled_floor_pending", "fled_floor_stairs", FLOOR,
      "fled_floor_stairs: fled floor pending (no comment at its definition)"),
    S("_fled_floor_stairs", "fled_floor_stairs", LIFE,
      "fled_floor_stairs: fled floor stairs (no comment at its definition)"),
    S("_fled_floor_leave", "fled_floor_stairs", FLOOR,
      "(floor key, quiet) of the board that sent a stair key; the next floor change reads it "
      "(fled_floor_stairs note_leave)"),
    S("_fled_floor_quiet", "fled_floor_stairs", LIFE,
      "{floor key: arrival cell} of the stairs back to a floor left quietly by stairs; a town "
      "board clears it (fled_floor_stairs quiet_way_back)"),
    # guardian_bounce_fallback
    S("_guardian_switch_waits", "guardian_bounce_fallback", LIFE,
      "(town visit epoch, bounced dungeon, switches made): the guardian switch's bounded waits "
      "(SWITCH_WAITS, n1-b life-443 2026-12-09); keyed by the visit's epoch, so a new visit "
      "counts afresh."),
    # guardian_rumor
    S("_guardian_rumor_bounced", "guardian_rumor", LIFE,
      "The dungeon that bounced a character whose next destination is a rumor away (guardian_rumor)."),
    # haste_read
    S("_haste_read_memory", "haste_read", LIFE,
      "haste_read: haste read memory (no comment at its definition)"),
    # heal_offset
    S("_heal_potions_carried", "heal_offset", LIFE,
      "{sval: count} of the healing potions on the previous board (the drink's HP offset)."),
    # hunt_target
    S("_hunt_target_memory", "hunt_target", FLOOR,
      "hunt_target: hunt target memory (no comment at its definition)", destruction=True),
    # immobile_threat_memory
    S("_immobile_threat_memory", "immobile_threat_memory", FLOOR,
      "immobile_threat_memory: immobile threat memory (no comment at its definition)", destruction=True),
    # kill_all_patrol
    S("_kill_all_patrol", "kill_all_patrol", LIFE,
      "kill_all_patrol: kill all patrol (no comment at its definition)"),
    # ladder_descent
    S("_fundraising_run_purpose", "policy_fundraising", LIFE,
      "The running fundraising run's purpose, opened by every walk-in departure into its floor."),
    # ladder_objectives
    S("_unknown_lantern_departure_refilled", "ladder_objectives", LIFE,
      "An unidentified lantern hides its fuel."),
    # ladder_rest
    S("_futile_rest", "ladder_rest", LIFE,
      "(floor, cell, HP, max HP, MP, max MP) of the last rest and how many rests were asked on it: FUTILE_REST_LIMIT ends the rest the game ends at once (supervisor 2026-11-27, n1-a life-545)."),
    # lamp_fuel
    S("_lamp_full_memory", "lamp_fuel", LIFE,
      "lamp_fuel: lamp full memory (no comment at its definition)"),
    S("_lamp_seen_out_identity", "lamp_fuel", LIFE,
      "lamp_fuel: lamp seen out identity (no comment at its definition)"),
    # launcher_upgrade
    S("_launcher_supplier_reopened", "launcher_upgrade", LIFE,
      "launcher_upgrade: launcher supplier reopened (no comment at its definition)"),
    S("_new_launcher_ammo", "launcher_upgrade", LIFE,
      "launcher_upgrade: new launcher ammo (no comment at its definition)"),
    S("_worn_launcher_ammo", "launcher_upgrade", LIFE,
      "launcher_upgrade: worn launcher ammo (no comment at its definition)"),
    # left_cells
    S("_enclosure_trace", "retreat_enclosure", LIFE,
      "The enclosure ladder's last asker and the sides it drew, for the decision record (retreat_enclosure._traced)."),
    S("_engagement_owned_avoid_cells", "left_cells", FLOOR,
      "left_cells: engagement owned avoid cells (no comment at its definition)"),
    S("_left_cells", "left_cells", FLOOR,
      "left_cells: left cells (no comment at its definition)", destruction=True),
    S("_left_cells_survival", "left_cells", LIFE,
      "left_cells: left cells survival (no comment at its definition)"),
    S("_left_cells_walker", "left_cells", LIFE,
      "left_cells: left cells walker (no comment at its definition)"),
    # line_of_fire
    S("_escape_line_of_fire", "line_of_fire", LIFE,
      "line_of_fire: escape line of fire (no comment at its definition)"),
    S("_escape_line_of_fire_board", "line_of_fire", LIFE,
      "line_of_fire: escape line of fire board (no comment at its definition)"),
    # locked_doors
    S("_locked_door_picks", "locked_doors", LIFE,
      "locked_doors: locked door picks (no comment at its definition)"),
    S("_locked_doors", "locked_doors", FLOOR,
      "locked_doors: locked doors (no comment at its definition)"),
    S("_stuck_doors", "locked_doors", FLOOR,
      "locked_doors: stuck doors (no comment at its definition)"),
    # loot_frontier
    S("_loot_frontier_tried", "loot_frontier", FLOOR,
      "(floor_key, {frontier: times chosen})"),
    S("_loot_unreachable_note", "loot_frontier", FLOOR,
      "(floor_key, game turn, frozenset of candidates, boards)"),
    # loot_walk
    S("_loot_walk_memory", "loot_walk", FLOOR,
      "the ordinary loot walk in progress: its target, reason and path bound, so destruction_loot begins no place or fetch over it"),
    # magic_eater
    S("_q34_empty_magic_board", "magic_eater", LIFE,
      "magic_eater: q34 empty magic board (no comment at its definition)"),
    # mapped_area
    S("_mapped_area", "mapped_area", LIFE,
      "mapped_area: mapped area (no comment at its definition)"),
    # me_device_attacks
    S("_me_device_lists", "me_device_attacks", LIFE,
      "me_device_attacks: me device lists (no comment at its definition)"),
    S("_me_device_lists_stale", "me_device_attacks", LIFE,
      "the kinds whose displayed absorbed-device list a Restore Mana made stale (its uses unknown "
      "until the game shows the list again; me_powers_refresh reads it on the next board)"),
    # me_inn_refill
    S("_me_inn_refill_stay", "me_inn_refill", LIFE,
      "me_inn_refill: me inn refill stay (no comment at its definition)"),
    S("_me_inn_refresh_turn", "me_inn_refill", LIFE,
      "me_inn_refill: the game turn an inn stay's key was chosen on; the first board on another "
      "turn asks the absorbed-device lists again (me_powers_refresh.request_refresh)"),
    # me_power_success
    S("_me_device_list_boards", "me_power_success", LIFE,
      "me_power_success: me device list boards (no comment at its definition)"),
    S("_me_list_decided_board", "me_power_success", LIFE,
      "the turn, stun rank and inputs of the board the last key was decided on: a power list "
      "that key shows arrives on the next board but was printed under this one's stun"),
    # me_powerful_activation
    S("_me_powerful", "me_powerful_activation", LIFE,
      "me_powerful_activation: me powerful (no comment at its definition)"),
    # me_powers
    S("_me_power_floor", "me_powers", LIFE,
      "me_powers: me power floor (no comment at its definition)"),
    # me_powers_refresh
    S("_me_power_refresh_pending", "me_powers_refresh", LIFE,
      "me_powers_refresh: me power refresh pending (no comment at its definition)"),
    S("_absorbed_teleport_casts", "relocation_means", LIFE,
      "relocation_means: (shown staff list's game turn, absorbed Teleportation casts composed since it) (casts_since_shown)"),
    S("_absorbed_recall_label", "relocation_means", LIFE,
      "relocation_means: the label of the last absorbed Recall cast composed (recall_rung)"),
    S("_me_power_resume_attempts", "me_powers_refresh", LIFE,
      "me_powers_refresh: kind -> (reads asked, decision sequence of the last) of the restarted process's absorbed-power list reads (resume_read_key)"),
    # realm_spells / realm_spell_book (owner 2026-11-26 「盗賊は魔法を使える」)
    S("_identify_spell_retired", "realm_spells", LIFE,
      "the floor / town visit where the retried 鑑定 gave up after IDENTIFY_SPELL_RETRY_LIMIT "
      "misses on one item (supervisor 2026-11-27)"),
    S("_realm_spell_lists", "realm_spells", LIFE,
      "realm_spells: book -> the last spell list the game drew of the caster's Sorcery book (the "
      "spell_list record: each spell's status, name, level, mana and fail, with the mana, level, "
      "stun and decision sequence it was drawn under); a learned spell the game announced is "
      "marked learned in it"),
    S("_realm_spell_refresh_pending", "realm_spell_book", LIFE,
      "realm_spell_book: the books whose spell list the CLI's wall-clock timer latched for a "
      "turn-free re-read (request_spell_list_refresh; the spectator's list older than the "
      "interval, owner 2026-12-15); periodic_key reads them on a safe filler"),
    S("_realm_spell_resume_attempts", "realm_spell_book", LIFE,
      "realm_spell_book: book -> (reads asked, decision sequence of the last) of the turn-free "
      "reads of a carried cast book's missing spell list (resume_read_key)"),
    # me_q1_torch
    S("_me_q1_missile_empty_turn", "me_q1_torch", LIFE,
      "me_q1_torch: me q1 missile empty turn (no comment at its definition)"),
    # me_ranged_first
    S("_me_missile_empty_turn", "me_ranged_first", LIFE,
      "me_ranged_first: me missile empty turn (no comment at its definition)"),
    S("_me_missile_unlearned_floor", "me_ranged_first", FLOOR,
      "me_ranged_first: me missile unlearned floor (no comment at its definition)"),
    # me_staff_sequence
    S("_me_staff_sequence", "me_staff_sequence", LIFE,
      "me_staff_sequence: me staff sequence (no comment at its definition)"),
    # melee_effect
    S("_melee_landed_unhurt", "melee_effect", LIFE,
      "(worn weapon names, landed blows in a row that left their one struck target unhurt, the board's reach of visible monsters): FUTILE_LANDED makes every blow count as doing nothing (n1-c life-238, 2026-12-14; one struck monster n1-a life-550, 2026-12-16)."),
    # monster_memory
    S("_breeder_quest_seen", "monster_memory", LIFE,
      "monster_memory: breeder quest seen (no comment at its definition)", destruction=True),
    S("_disenchant_avoid_seen", "monster_memory", LIFE,
      "monster_memory: disenchant avoid seen (no comment at its definition)", destruction=True),
    S("_kept_guardian_seen", "monster_memory", LIFE,
      "The floor's guardian a *Destruction* must not reach at its last shown cell while out of detection, read by the walk toward a use only (destruction_use._walk_spared_positions; n1-c life-222 2026-11-25, owner answer (b)-4)", destruction=True),
    S("_drop_seek_seen", "monster_memory", LIFE,
      "The hostiles shown on the floor visit at their last shown cell: the good droppers (drop_hunt.race_qualifies) are the goals of the walk to a detected one, all are the company of its fight (monster_memory.DROP_SEEK; drop_seek, supervisor 2026-12-16)", destruction=True),
    S("_deep_t1_seen", "monster_memory", LIFE,
      "The monsters T1 alone from contact at their last shown cell, wherever the tiers act (monster_memory.DEEP_T1; t1_spell_range, n1-c life-226 2026-11-30; every depth since supervisor 2026-12-20, read below 50F only by the recall wait and the rest)", destruction=True),
    S("_paralyser_left", "monster_memory", LIFE,
      "monster_memory: paralyser left (no comment at its definition)"),
    S("_sleeper_loot_block", "monster_memory", LIFE,
      "monster_memory: sleeper loot block (no comment at its definition)", destruction=True),
    S("_sleeper_reach_memory", "monster_memory", LIFE,
      "monster_memory: sleeper reach memory (no comment at its definition)", destruction=True),
    S("_status_threat_latch", "monster_memory", FLOOR,
      "Per-floor marks: (floor_key, frozenset({(index, race)})), the monsters an owner marked on this floor."),
    # oneshot_breath
    S("_oneshot_breath_visit", "oneshot_breath", FLOOR,
      "oneshot_breath: oneshot breath visit (no comment at its definition)", destruction=True),
    # over_extension
    S("_guardian_bounce_dives", "over_extension", LIFE,
      "How many dives of that streak were guardian-kit-insufficient bounces."),
    S("_target_empty_dives", "over_extension", LIFE,
      "consecutive over-extended dives of the target"),
    S("_dive_expedition", "over_extension", VISIT,
      "Whether a board of the dive in progress had the finale's cap lifted (2026-12-17): the "
      "expedition's dive is no streak evidence.  Lost with ``_dive_dungeon`` on a restart."),
    # overextend_ceiling
    S("_overextend_ceiling", "overextend_ceiling", LIFE,
      "A held character's lowered Angband cap after HELD_DIVE_LIMIT over-extended dives (0 = none; supervisor 2026-11-29)."),
    # pingpong_guard
    S("_pingpong_guard", "pingpong_guard", FLOOR,
      "pingpong_guard: pingpong guard (no comment at its definition)", destruction=True),
    # policy
    S("_acquire_store_visit_attempt", "policy", DECISION,
      "policy: acquire store visit attempt (no comment at its definition)"),
    S("_aggregate_ranged_cache", "policy", LIFE,
      "Value-keyed aggregate-p95 cache shared across decisions — see _aggregate_ranged_percentile."),
    S("_baseitem_costs", "policy", LIFE,
      "policy: baseitem costs (no comment at its definition)"),
    S("_breakout_dig_floor", "policy", LIFE,
      "policy: breakout dig floor (no comment at its definition)"),
    S("_breeder_choke_attempt_ended_floor", "policy", FLOOR,
      "policy: breeder choke attempt ended floor (no comment at its definition)"),
    S("_calibration_dump_pending", "policy", LIFE,
      "policy: calibration dump pending (no comment at its definition)"),
    S("_calibration_observed_equipment", "policy", DECISION,
      "The worn gear of the board being decided: the only gear whose effect the displayed stats show (_validated_character_calibration)."),
    S("_calibration_session_id", "policy", LIFE,
      "policy: calibration session id (no comment at its definition)"),
    S("_choke_outcome_budgets", "policy", FLOOR,
      "policy: choke outcome budgets (no comment at its definition)"),
    S("_choke_outcome_floor", "policy", FLOOR,
      "A plan is disposable, but fruitless work against the same observed swarm is not."),
    S("_choke_stall_released", "policy", FLOOR,
      "The floor and the trigger indices of choke plans the stall bound released."),
    S("_claim_store_visit_closed", "policy", LIFE,
      "policy: claim store visit closed (no comment at its definition)"),
    S("_claim_target_capture", "policy", DECISION,
      "the path target an armed claim site captures from its path helper; taken (popped) by "
      "_take_claim_target, and at the decision boundary (choose_key) at the latest"),
    S("_confirmed_loadout", "policy", LIFE,
      "policy: confirmed loadout (no comment at its definition)"),
    S("_confirmed_loadout_loaded", "policy", LIFE,
      "policy: confirmed loadout loaded (no comment at its definition)"),
    S("_cross_decision_latches", "policy", LIFE,
      "Town stores are fixed landmarks."),
    S("_damaging_terrain_elements", "policy", LIFE,
      "policy: damaging terrain elements (no comment at its definition)"),
    S("_damaging_terrain_ids", "policy", LIFE,
      "policy: damaging terrain ids (no comment at its definition)"),
    S("_dark_route_goal", "policy", LIFE,
      "policy: dark route goal (no comment at its definition)"),
    S("_decision_context", "policy", DECISION,
      "policy: decision context (no comment at its definition)"),
    S("_decision_entry_reason", "policy", DECISION,
      "policy: decision entry reason (no comment at its definition)"),
    S("_decision_errand_deferred", "policy", DECISION,
      "policy: decision errand deferred (no comment at its definition)"),
    S("_decision_expectation", "policy", DECISION,
      "policy: decision expectation (no comment at its definition)"),
    S("_decision_goal", "policy", DECISION,
      "policy: decision goal (no comment at its definition)"),
    S("_decision_input_snapshot", "policy", DECISION,
      "policy: decision input snapshot (no comment at its definition)", saved=False),
    S("_decision_non_discardable", "policy", DECISION,
      "policy: decision non discardable (no comment at its definition)"),
    S("_decision_observed_execution_effects", "policy", DECISION,
      "policy: decision observed execution effects (no comment at its definition)"),
    S("_decision_sequence", "policy", LIFE,
      "policy: decision sequence (no comment at its definition)"),
    S("_decision_terminal_admissions", "policy", DECISION,
      "policy: decision terminal admissions (no comment at its definition)"),
    S("_decision_triggers", "policy", DECISION,
      "policy: decision triggers (no comment at its definition)"),
    S("_declare_expectation", "policy", LIFE,
      "policy: declare expectation (no comment at its definition)"),
    S("_deep_damaging_terrain_ids", "policy", LIFE,
      "policy: deep damaging terrain ids (no comment at its definition)"),
    S("_descent_block_countdown", "policy", VISIT,
      "policy: descent block countdown (no comment at its definition)"),
    S("_descent_blocked", "policy", VISIT,
      "policy: descent blocked (no comment at its definition)"),
    S("_destroy_pending", "policy", LIFE,
      "policy: destroy pending (no comment at its definition)"),
    S("_detected_threat_hold", "policy", LIFE,
      "Floor and snapshot turn of the decision that first waited for a detected pack at a reached choke."),
    S("_detected_threat_hold_position", "policy", LIFE,
      "Separate position keeps restored policies with the old two-field timer compatible."),
    S("_detected_threat_route", "policy", LIFE,
      "The anticipatory retreat's committed goal: floor, the covered cell it chose, and the detected pack it was opened for."),
    S("_disposable_armour_cache", "policy", DECISION,
      "policy: disposable armour cache (no comment at its definition)", saved=False),
    S("_disposable_armour_scan_cache", "policy", LIFE,
      "policy: disposable armour scan cache (no comment at its definition)"),
    S("_dive_used_sigs", "policy", LIFE,
      "policy: dive used sigs (no comment at its definition)"),
    S("_dungeon_knowledge", "policy", LIFE,
      "Static dungeon depth/level facts (lib/edit/DungeonDefinitions), also prior knowledge — used to recall into a level-appropriate dungeon when the..."),
    S("_emission_occurrences", "policy", LIFE,
      "Store actions share the decision sequence as a monotonic correctness generation."),
    S("_emitted_t", "policy", LIFE,
      "policy: emitted t (no comment at its definition)"),
    S("_equipment_catalog", "policy", LIFE,
      "Full, duplicate-preserving catalog for the complete-loadout optimizer."),
    S("_equipment_departure_cache_token", "policy", LIFE,
      "policy: equipment departure cache token (no comment at its definition)"),
    S("_equipment_mutation", "policy", LIFE,
      "policy: equipment mutation (no comment at its definition)"),
    S("_equipment_mutation_counted_board", "policy", LIFE,
      "The board the equipment executor's fruitless count last saw.", saved=False),
    S("_equipment_mutation_post_commit", "policy", LIFE,
      "policy: equipment mutation post commit (no comment at its definition)"),
    S("_equipment_optimization_signature", "equipment_target", LIFE,
      "The input signature the stored loadout target was searched with; None forces a re-search "
      "(equipment_target.search_signature / invalidate_search)."),
    S("_equipment_visit_target", "equipment_target", LIFE,
      "The town visit's fixed loadout target (equipment review E3, owner Q1 2026-11-22): the "
      "visit's first deciding search, decided again only on equipment_target.REDECIDE_EVENTS; "
      "read only for its own visit epoch."),
    S("_suppression_unreachable_take", "suppression_take", VISIT,
      "(visit epoch, Home piece ids) left out of the loadout search for this visit: each needs its "
      "random-teleport mark and its take is refused (deferral or pack room) while the worn kit "
      "misses a depth row (suppression_take.search_excluded_ids, 2026-12-21); read only for its "
      "own visit epoch."),
    S("_equipment_retired_worn_item_ids", "policy", VISIT,
      "A structurally actionless failed transaction may retire for the remainder of this town visit."),
    S("_equipment_transaction_failed_items", "policy", VISIT,
      "policy: equipment transaction failed items (no comment at its definition)"),
    S("_equipment_transaction_home_pages", "policy", LIFE,
      "policy: equipment transaction home pages (no comment at its definition)"),
    S("_equipment_transaction_last_failure", "policy", LIFE,
      "policy: equipment transaction last failure (no comment at its definition)"),
    S("_equipment_transaction_operation_outcome", "policy", LIFE,
      "policy: equipment transaction operation outcome (no comment at its definition)"),
    S("_equipment_transaction_posted_catalog_update", "policy", LIFE,
      "policy: equipment transaction posted catalog update (no comment at its definition)"),
    S("_equipment_transaction_prepared_catalog_update", "policy", LIFE,
      "policy: equipment transaction prepared catalog update (no comment at its definition)"),
    S("_equipment_transaction_prepared_key", "policy", LIFE,
      "policy: equipment transaction prepared key (no comment at its definition)"),
    S("_equipment_transaction_restore_remainder", "policy", LIFE,
      "policy: equipment transaction restore remainder (no comment at its definition)"),
    S("_equipment_transaction_restoring", "policy", LIFE,
      "policy: equipment transaction restoring (no comment at its definition)"),
    S("_escape_state", "policy", FLOOR,
      "policy: escape state (no comment at its definition)"),
    S("_escape_sustain_floor", "policy", LIFE,
      "policy: escape sustain floor (no comment at its definition)"),
    S("_escape_wait_budget_floor", "policy", FLOOR,
      "policy: escape wait budget floor (no comment at its definition)"),
    S("_escape_wait_decisions", "policy", LIFE,
      "policy: escape wait decisions (no comment at its definition)"),
    S("_esp_threat_assessment", "policy", LIFE,
      "Last detected-threat rest tiering (esp-threat-rest);"),
    S("_execution_pending_post", "policy", LIFE,
      "policy: execution pending post (no comment at its definition)"),
    S("_exploration_ledger", "policy", LIFE,
      "policy: exploration ledger (no comment at its definition)"),
    S("_explore_goal_identity", "policy", LIFE,
      "Stage 2 observational state: selectors do not read either field."),
    S("_fixed_quest_head_cache", "policy", DECISION,
      "policy: fixed quest head cache (no comment at its definition)", saved=False),
    S("_fixed_quest_offer_cache", "policy", DECISION,
      "Derived only for the current public decision.", saved=False),
    S("_fixed_quest_offers", "policy", LIFE,
      "policy: fixed quest offers (no comment at its definition)"),
    S("_fruitless_disengage_decisions", "policy", LIFE,
      "policy: fruitless disengage decisions (no comment at its definition)"),
    S("_fruitless_disengage_floor", "policy", FLOOR,
      "policy: fruitless disengage floor (no comment at its definition)"),
    S("_fruitless_disengage_marked_high", "policy", FLOOR,
      "policy: fruitless disengage marked high (no comment at its definition)"),
    S("_fruitless_disengage_spent_this_decision", "policy", LIFE,
      "policy: fruitless disengage spent this decision (no comment at its definition)"),
    S("_fundraising_mode", "policy", LIFE,
      "policy: fundraising mode (no comment at its definition)"),
    S("_fundraising_runs_started", "policy", LIFE,
      "Unknown on a fresh attachment until save-backed progress proves that Yeek Cave has never been entered."),
    S("_hazard_cache", "policy", LIFE,
      "policy: hazard cache (no comment at its definition)"),
    S("_heavy_curse_inscription_pending", "policy", LIFE,
      "policy: heavy curse inscription pending (no comment at its definition)"),
    S("_heavy_cursed_items", "policy", LIFE,
      "policy: heavy cursed items (no comment at its definition)"),
    S("_home_atomic_deposit_pending", "policy", LIFE,
      "Ordinary Home deposits are posted while standing on the entrance tile as one stay/deposit/exit string."),
    S("_home_atomic_withdraw_index", "policy", LIFE,
      "policy: home atomic withdraw index (no comment at its definition)"),
    S("_home_atomic_withdraw_move_identity", "policy", VISIT,
      "policy: home atomic withdraw move identity (no comment at its definition)"),
    S("_home_atomic_withdraw_pending", "policy", VISIT,
      "One Home take is bound to a fresh-entry macro."),
    S("_home_atomic_withdraw_posted_turn", "policy", LIFE,
      "policy: home atomic withdraw posted turn (no comment at its definition)"),
    S("_home_atomic_withdraw_procurement_class", "policy", LIFE,
      "policy: home atomic withdraw procurement class (no comment at its definition)"),
    S("_home_claim_uncomposable_signature", "policy", LIFE,
      "policy: home claim uncomposable signature (no comment at its definition)"),
    S("_home_digger_withdraw_pending", "policy", VISIT,
      "policy: home digger withdraw pending (no comment at its definition)"),
    S("_home_disposal", "policy", LIFE,
      "policy: home disposal (no comment at its definition)"),
    S("_home_entry_operation_posted", "policy", LIFE,
      "policy: home entry operation posted (no comment at its definition)"),
    S("_home_errand", "policy", LIFE,
      "policy: home errand (no comment at its definition)"),
    S("_home_full_refused", "policy", LIFE,
      "policy: home full refused (no comment at its definition)"),
    S("_home_knowledge_scan_epoch", "policy", LIFE,
      "policy: home knowledge scan epoch (no comment at its definition)"),
    S("_home_knowledge_scan_leave_turn", "policy", LIFE,
      "A Home leave can briefly yield an interleaved surface page while the game still owns input in the store loop."),
    S("_home_knowledge_scan_requested", "policy", LIFE,
      "policy: home knowledge scan requested (no comment at its definition)"),
    S("_home_knowledge_scan_retries_remaining", "policy", LIFE,
      "policy: home knowledge scan retries remaining (no comment at its definition)"),
    S("_home_knowledge_scan_wait_decisions", "policy", LIFE,
      "policy: home knowledge scan wait decisions (no comment at its definition)"),
    S("_home_knowledge_scan_wait_outcome_recorded", "policy", LIFE,
      "policy: home knowledge scan wait outcome recorded (no comment at its definition)"),
    S("_home_knowledge_scan_wait_sequence", "policy", LIFE,
      "policy: home knowledge scan wait sequence (no comment at its definition)"),
    S("_home_page_size", "policy", LIFE,
      "policy: home page size (no comment at its definition)"),
    S("_home_random_teleport_withdrawal", "policy", LIFE,
      "policy: home random teleport withdrawal (no comment at its definition)"),
    S("_home_full_rejected_deposits", "policy", VISIT,
      "The rejections refused by a full Home only: released when a Home page shows a free slot."),
    S("_home_rejected_deposits", "policy", VISIT,
      "A command can reject one item even while the Home still has free pages."),
    S("_home_scan_burst_pending", "policy", LIFE,
      "policy: home scan burst pending (no comment at its definition)"),
    S("_home_scan_burst_short", "policy", LIFE,
      "policy: home scan burst short (no comment at its definition)"),
    S("_home_scan_prepared", "policy", LIFE,
      "policy: home scan prepared (no comment at its definition)"),
    S("_home_scan_processing", "policy", LIFE,
      "policy: home scan processing (no comment at its definition)"),
    S("_home_scan_source", "policy", LIFE,
      "policy: home scan source (no comment at its definition)"),
    S("_home_scan_take_handoff_sequence", "policy", LIFE,
      "Decision whose Home scan page handed a bound take to the outside composer (not a charged stop pass)."),
    S("_identification_source_reservation", "policy", LIFE,
      "The identification candidates live in the town visit (slice 3-2)."),
    S("_in_store_shadow_last", "policy", LIFE,
      "policy: in store shadow last (no comment at its definition)"),
    S("_intentional_entrance_activation", "policy", DECISION,
      "policy: intentional entrance activation (no comment at its definition)"),
    S("_item_idle_dives", "policy", LIFE,
      "Idle-item tracking: an item carried but never used (consumed or wielded) across several dives is dead weight to stash at home."),
    S("_last_move_key", "policy", LIFE,
      "policy: last move key (no comment at its definition)"),
    S("_last_move_pos", "policy", LIFE,
      "policy: last move pos (no comment at its definition)"),
    S("_last_policy_progress_core", "policy", LIFE,
      "policy: last policy progress core (no comment at its definition)"),
    S("_last_snapshot_store_type", "policy", LIFE,
      "policy: last snapshot store type (no comment at its definition)"),
    S("_last_snapshot_was_store", "policy", LIFE,
      "The emitter can interleave a store-loop snapshot with a main-loop town snapshot at the same door tile."),
    S("_latch_capture_previous", "policy", LIFE,
      "policy: latch capture previous (no comment at its definition)", saved=False),
    S("_latch_capture_remaining", "policy", LIFE,
      "policy: latch capture remaining (no comment at its definition)", saved=False),
    S("_launcher_enchant_attempted", "policy", FLOOR,
      "policy: launcher enchant attempted (no comment at its definition)"),
    S("_launcher_enchant_watch", "policy", FLOOR,
      "policy: launcher enchant watch (no comment at its definition)"),
    S("_look_floor_items", "policy", LIFE,
      "policy: look floor items (no comment at its definition)"),
    S("_look_floor_key", "policy", LIFE,
      "policy: look floor key (no comment at its definition)"),
    S("_look_floor_object_counts", "policy", LIFE,
      "policy: look floor object counts (no comment at its definition)"),
    S("_loot_ledger_rearmed", "policy", FLOOR,
      "policy: loot ledger rearmed (no comment at its definition)"),
    S("_los_only_terrain_ids", "policy", LIFE,
      "Seen through but stopping a projection (glass): the player's own reach."),
    S("_magic_staff_buy_receipt", "policy", LIFE,
      "policy: magic staff buy receipt (no comment at its definition)"),
    S("_magic_staff_buy_watch", "policy", LIFE,
      "policy: magic staff buy watch (no comment at its definition)"),
    S("_map_predicate_snapshot", "policy", LIFE,
      "Predicate results are valid only for one merged decision snapshot.", saved=False),
    S("_mining_runs_completed", "policy", LIFE,
      "policy: mining runs completed (no comment at its definition)"),
    S("_mining_sweep_escape_pairs", "policy", FLOOR,
      "policy: mining sweep escape pairs (no comment at its definition)"),
    S("_mining_veins_dropped", "policy", FLOOR,
      "policy: mining veins dropped (no comment at its definition)"),
    S("_monrace_knowledge", "policy", LIFE,
      "policy: monrace knowledge (no comment at its definition)", saved=False),
    S("_morivant_full_identify", "policy", LIFE,
      "policy: morivant full identify (no comment at its definition)"),
    S("_morivant_full_identify_attempted", "policy", LIFE,
      "policy: morivant full identify attempted (no comment at its definition)"),
    S("_move_repeat", "policy", LIFE,
      "policy: move repeat (no comment at its definition)"),
    S("_nav_known_high", "policy", FLOOR,
      "policy: nav known high (no comment at its definition)"),
    S("_nav_ledger", "policy", FLOOR,
      "R1 navigation redesign: the shared per-floor-visit target ledger and the mode-independent no-progress invariant (see NAV_NO_PROGRESS_LIMIT)."),
    S("_nav_ledger_deferred_loot", "policy", FLOOR,
      "Of the deferred positions, the ones the navigation ledger expired (blocker 'navigation-ledger:loot'), and positions that already used their one..."),
    S("_nav_progress_marker", "policy", FLOOR,
      "policy: nav progress marker (no comment at its definition)"),
    S("_nav_stall_count", "policy", FLOOR,
      "policy: nav stall count (no comment at its definition)"),
    S("_no_safe_destination_set", "policy", LIFE,
      "The two stockout mining plans live in the town visit (slice 3-2)."),
    S("_no_teleport_rearm_pending", "policy", LIFE,
      "policy: no teleport rearm pending (no comment at its definition)"),
    S("_observed_departure_prices", "policy", LIFE,
      "Prices are learned only from shelves actually shown by the emitter."),
    S("_one_step_explore_failures", "policy", FLOOR,
      "policy: one step explore failures (no comment at its definition)"),
    S("_one_step_explore_signatures", "policy", FLOOR,
      "policy: one step explore signatures (no comment at its definition)"),
    S("_overweight_surplus_ledger_path", "policy", LIFE,
      "policy: overweight surplus ledger path (no comment at its definition)"),
    S("_overweight_surplus_record_path", "policy", LIFE,
      "policy: overweight surplus record path (no comment at its definition)"),
    S("_owner_expectations", "policy", LIFE,
      "policy: owner expectations (no comment at its definition)"),
    S("_pending_disposal_item", "policy", LIFE,
      "policy: pending disposal item (no comment at its definition)"),
    S("_pending_disposal_slot", "policy", LIFE,
      "policy: pending disposal slot (no comment at its definition)"),
    S("_pending_hunt_report", "policy", LIFE,
      "policy: pending hunt report (no comment at its definition)"),
    S("_pending_one_step_explore", "policy", FLOOR,
      "A one-step explore route is consumed before the next snapshot can confirm arrival."),
    S("_periodic_dump_requested", "policy", LIFE,
      "policy: periodic dump requested (no comment at its definition)"),
    S("_periodic_save_requested", "policy", LIFE,
      "policy: periodic save requested (no comment at its definition)"),
    S("_permanent_cursed_items", "policy", LIFE,
      "policy: permanent cursed items (no comment at its definition)"),
    S("_plain_gear_baseline_cache", "policy", LIFE,
      "policy: plain gear baseline cache (no comment at its definition)", saved=False),
    S("_plain_gear_dps_memo", "policy", LIFE,
      "policy: plain gear dps memo (no comment at its definition)", saved=False),
    S("_plan_shadow_pending", "policy", LIFE,
      "policy: plan shadow pending (no comment at its definition)"),
    S("_plan_shadow_visits", "policy", LIFE,
      "policy: plan shadow visits (no comment at its definition)"),
    S("_planned_mining_runs", "policy", LIFE,
      "policy: planned mining runs (no comment at its definition)"),
    S("_policy_state_version", "policy", LIFE,
      "policy: policy state version (no comment at its definition)", saved=False),
    S("_posting_refusal_probe", "policy", LIFE,
      "policy: posting refusal probe (no comment at its definition)"),
    S("_prev_inv_counts", "policy", LIFE,
      "policy: prev inv counts (no comment at its definition)"),
    S("_probed_frontiers", "policy", FLOOR,
      "policy: probed frontiers (no comment at its definition)"),
    S("_q2_blue_recovery_perceived", "policy", FLOOR,
      "policy: q2 blue recovery perceived (no comment at its definition)"),
    S("_q34_sequence_door_attempts", "policy", LIFE,
      "policy: q34 sequence door attempts (no comment at its definition)"),
    S("_quest_final_target_last_seen", "policy", LIFE,
      "policy: quest final target last seen (no comment at its definition)"),
    S("_quest_knowledge", "policy", LIFE,
      "policy: quest knowledge (no comment at its definition)"),
    S("_quest_regen_exhausted_floor", "policy", FLOOR,
      "policy: quest regen exhausted floor (no comment at its definition)"),
    S("_quest_regen_id", "policy", LIFE,
      "Regenerating a depleted KILL_LEVEL floor is a two-floor transaction: leave upward, then return immediately."),
    S("_quest_regen_kills_before", "policy", LIFE,
      "policy: quest regen kills before (no comment at its definition)"),
    S("_quest_regen_phase", "policy", LIFE,
      "policy: quest regen phase (no comment at its definition)"),
    S("_quest_regen_zero_rounds", "policy", LIFE,
      "policy: quest regen zero rounds (no comment at its definition)"),
    S("_quest_strategies", "policy", LIFE,
      "policy: quest strategies (no comment at its definition)"),
    S("_quest_strategy_recovery_pickup_posted", "policy", LIFE,
      "policy: quest strategy recovery pickup posted (no comment at its definition)"),
    S("_quest_strategy_visible_never_move", "policy", LIFE,
      "policy: quest strategy visible never move (no comment at its definition)"),
    S("_queue_home_catalogue_shortages", "policy", LIFE,
      "policy: queue home catalogue shortages (no comment at its definition)"),
    S("_read_binding", "policy", LIFE,
      "A read command is a capability bound to one scroll identity, not to a pack letter."),
    S("_remembered_grid_region", "policy", LIFE,
      "Hengband does not mark dark floor permanently, so walked corridors can disappear from later nearby_grids snapshots."),
    S("_remembered_grid_signatures", "policy", LIFE,
      "policy: remembered grid signatures (no comment at its definition)", saved=False),
    S("_remembered_grid_sources", "policy", LIFE,
      "policy: remembered grid sources (no comment at its definition)", saved=False),
    S("_remembered_grid_revision", "policy", LIFE,
      "How many merges changed the map memory (map_memory_record's write mark)"),
    S("_remembered_grids", "policy", LIFE,
      "policy: remembered grids (no comment at its definition)"),
    S("_remove_curse_watch", "policy", LIFE,
      "The restock wait lives in town_visit.TownHolds (stage 3-2a)."),
    S("_rest_count", "policy", FLOOR,
      "policy: rest count (no comment at its definition)"),
    S("_returning_to_town", "policy", VISIT,
      "policy: returning to town (no comment at its definition)"),
    S("_scavenge_entry_gold", "policy", LIFE,
      "Gold when scavenge mode was last entered — the scavenge->prepare transition re-checks latched stores only if gold actually rose."),
    S("_shelf_evidence", "policy", LIFE,
      "policy: shelf evidence (no comment at its definition)"),
    S("_shelf_evidence_cache", "policy", LIFE,
      "policy: shelf evidence cache (no comment at its definition)"),
    S("_skill_exp_at_max", "policy", LIFE,
      "Protocol 3 only: whether the ~f read's two-weapon / shield skill_exp were at the class maximum (the rows' at_max): a value at its maximum never changes (_skill_exp_cache_valid)."),
    S("_skill_exp_cache", "policy", LIFE,
      "Protocol 3 only: the ~f skill list's two-weapon / shield skill_exp, (two_weapon, shield, level read at, town visit epoch read in)."),
    S("_skill_exp_exposed", "policy", LIFE,
      "Protocol 3 only: whether a decided board since the ~f read wore two weapons in hand / a shield in hand, what makes the two-weapon / shield skill_exp grow (_skill_exp_cache_valid)."),
    S("_skill_exp_request_inflight", "policy", LIFE,
      "policy: skill exp request inflight (no comment at its definition)"),
    S("_skill_request_board_messages", "policy", LIFE,
      "policy: skill request board messages (no comment at its definition)"),
    S("_staged_prompt_chain", "policy", DECISION,
      "policy: staged prompt chain (no comment at its definition)"),
    S("_staged_shop_approach", "policy", VISIT,
      "policy: staged shop approach (no comment at its definition)", saved=False),
    S("_staged_store_route_goal", "policy", LIFE,
      "policy: staged store route goal (no comment at its definition)"),
    S("_star_remove_curse_reserve_buy_inflight", "policy", LIFE,
      "policy: star remove curse reserve buy inflight (no comment at its definition)"),
    S("_star_remove_curse_reserve_deposit_inflight", "policy", LIFE,
      "policy: star remove curse reserve deposit inflight (no comment at its definition)"),
    S("_star_remove_curse_reserve_deposit_pending", "policy", LIFE,
      "policy: star remove curse reserve deposit pending (no comment at its definition)"),
    S("_stone_terrain_ids", "policy", LIFE,
      "The terrain Stone to Mud melts (STONE, terrain_knowledge): sealed_pocket ``opens``."),
    S("_store_buy_inflight", "policy", LIFE,
      "A store redraw can repeat the exact pre-purchase state after Hengband has accepted the command."),
    S("_store_entry_failed_owner", "policy", LIFE,
      "policy: store entry failed owner (no comment at its definition)"),
    S("_store_entry_posted_owner", "policy", LIFE,
      "policy: store entry posted owner (no comment at its definition)"),
    S("_store_entry_wait_owner", "policy", LIFE,
      "policy: store entry wait owner (no comment at its definition)"),
    S("_store_entry_wait_turn", "policy", LIFE,
      "policy: store entry wait turn (no comment at its definition)"),
    S("_store_leave_inflight", "policy", LIFE,
      "policy: store leave inflight (no comment at its definition)"),
    S("_stuck_escape_streak", "policy", LIFE,
      "policy: stuck escape streak (no comment at its definition)"),
    S("_survival_return_trigger", "policy", LIFE,
      "Rev 9.2 (S): the trigger the *running* return began with, set where a return starts and cleared where it ends."),
    S("_telmora_q2_errand", "policy", LIFE,
      "policy: telmora q2 errand (no comment at its definition)"),
    S("_total_destruction_uses", "policy", LIFE,
      "policy: total destruction uses (no comment at its definition)"),
    S("_town_border_cache", "policy", LIFE,
      "policy: town border cache (no comment at its definition)"),
    S("_town_hold", "policy", LIFE,
      "S1 attribution: the register records who owns each decision and the goal it declared."),
    S("_town_liveness_claim_retired", "policy", DECISION,
      "policy: town liveness claim retired (no comment at its definition)"),
    S("_town_map_goal_route", "policy", LIFE,
      "policy: town map goal route (no comment at its definition)"),
    S("_town_maps", "policy", LIFE,
      "policy: town maps (no comment at its definition)"),
    S("_town_turn_arbiter", "policy", LIFE,
      "policy: town turn arbiter (no comment at its definition)"),
    S("_town_visit", "policy", LIFE,
      "The town visit owns its per-arrival state (structure stage 3-1);"),
    S("_unbuyable_full_identify_sigs", "policy", LIFE,
      "Full-*Identify* scrolls may not exist in a game."),
    S("_unseen_deferred_loot", "policy", LIFE,
      "policy: unseen deferred loot (no comment at its definition)"),
    S("_unseen_loot_direction", "policy", LIFE,
      "policy: unseen loot direction (no comment at its definition)"),
    S("_unseen_retreat_direction", "policy", LIFE,
      "policy: unseen retreat direction (no comment at its definition)"),
    S("_unseen_retreat_floor", "policy", FLOOR,
      "policy: unseen retreat floor (no comment at its definition)"),
    S("_unverified_stairs", "policy", FLOOR,
      "policy: unverified stairs (no comment at its definition)"),
    S("_unviable_quest_floor", "policy", FLOOR,
      "policy: unviable quest floor (no comment at its definition)"),
    S("_walkable_unprojectable_terrain_ids", "policy", LIFE,
      "Walked through but stopping a projection (a tree, terrain_knowledge): the player's own "
      "reach (_stops_player_projection)."),
    S("_warning_prompt_stops_decision", "policy", LIFE,
      "policy: warning prompt stops decision (no comment at its definition)"),
    S("_warrior_evaluator_cache", "policy", LIFE,
      "policy: warrior evaluator cache (no comment at its definition)"),
    S("_wilderness_map", "policy", LIFE,
      "policy: wilderness map (no comment at its definition)"),
    S("_window_edge_fallback_pending", "policy", FLOOR,
      "policy: window edge fallback pending (no comment at its definition)"),
    S("_withdrawal_unfulfilled_defect", "policy", DECISION,
      "policy: withdrawal unfulfilled defect (no comment at its definition)"),
    S("decision_attribution", "policy", LIFE,
      "policy: decision attribution (no comment at its definition)"),
    S("escape_ladder_telemetry", "policy", LIFE,
      "policy: escape ladder telemetry (no comment at its definition)"),
    S("prompt_owner_handoff", "policy", DECISION,
      "policy: prompt owner handoff (no comment at its definition)"),
    S("read_telemetry", "policy", LIFE,
      "policy: read telemetry (no comment at its definition)"),
    S("town_teleport_refusal", "policy", LIFE,
      "policy: town teleport refusal (no comment at its definition)"),
    # policy_calibration
    S("_calibration_answered_board", "policy_calibration", LIFE,
      "What the last character dump read off the board (its calibration's or refusal's inputs)."),
    S("_calibration_dump_prepared", "policy_calibration", LIFE,
      "policy_calibration: calibration dump prepared (no comment at its definition)"),
    S("_calibration_dump_response", "policy_calibration", LIFE,
      "The correlated C response, held until its posted dump completes."),
    S("_calibration_rejection", "policy_calibration", LIFE,
      "policy_calibration: calibration rejection (no comment at its definition)"),
    S("_calibration_unavailable_reason", "policy_calibration", LIFE,
      "policy_calibration: calibration unavailable reason (no comment at its definition)"),
    S("_character_calibration", "policy_calibration", LIFE,
      "Constants from session-correlated equipped character dumps."),
    S("_character_calibration_loaded", "policy_calibration", LIFE,
      "policy_calibration: character calibration loaded (no comment at its definition)"),
    # policy_combat
    S("_blind_cure_escape_carry", "policy_combat", LIFE,
      "(floor, observed loss, deadline game turn) of a lethal escape the blindness/confusion cure pre-empted;"),
    S("_breeder_breakthrough_frontier_floor", "policy_combat", FLOOR,
      "policy_combat: breeder breakthrough frontier floor (no comment at its definition)"),
    S("_breeder_breakthrough_frontier_goal", "policy_combat", LIFE,
      "policy_combat: breeder breakthrough frontier goal (no comment at its definition)"),
    S("_breeder_breakthrough_frontier_origin", "policy_combat", LIFE,
      "policy_combat: breeder breakthrough frontier origin (no comment at its definition)"),
    S("_breeder_breakthrough_frontier_retired", "policy_combat", LIFE,
      "policy_combat: breeder breakthrough frontier retired (no comment at its definition)"),
    S("_breeder_engagement_floor", "policy_combat", FLOOR,
      "policy_combat: breeder engagement floor (no comment at its definition)"),
    S("_breeder_engagement_score", "policy_combat", LIFE,
      "policy_combat: breeder engagement score (no comment at its definition)"),
    S("_breeder_fled_floor", "policy_combat", LIFE,
      "A breeder floor left by stairs remains an observed walk-out fact until town (or another dungeon) proves the escape complete."),
    S("_choke_engagement_plan", "policy_combat", LIFE,
      "policy_combat: choke engagement plan (no comment at its definition)"),
    S("_combat_fruitful", "policy_combat", LIFE,
      "policy_combat: combat fruitful (no comment at its definition)"),
    S("_combat_outcome_floor", "policy_combat", FLOOR,
      "policy_combat: combat outcome floor (no comment at its definition)"),
    S("_combat_outcomes", "policy_combat", LIFE,
      "policy_combat: combat outcomes (no comment at its definition)"),
    S("_emergency_consumable_issue_watch", "policy_combat", LIFE,
      "Emergency scroll commands can be followed by an exact stale snapshot after the CLI's duplicate retry interval."),
    S("_emergency_escape_pending", "policy_combat", LIFE,
      "policy_combat: emergency escape pending (no comment at its definition)"),
    S("_emergency_return_active", "policy_combat", FLOOR,
      "Once an emergency escape fires, routine return looting stays disabled for the rest of this floor visit even after relocation makes the immediate..."),
    S("_engagement_avoid_cells", "policy_combat", FLOOR,
      "Cells from which the material-engagement gate deliberately retreated."),
    S("_escape_haste_seen", "policy_combat", LIFE,
      "policy_combat: escape haste seen (no comment at its definition)"),
    S("_escape_start_on_threat", "policy_combat", LIFE,
      "An escape episode began with no hostile in view or sensed: its first board with one is its start for the haste decision (n1-a life-530)."),
    S("_escape_speed_attempted", "policy_combat", LIFE,
      "policy_combat: escape speed attempted (no comment at its definition)"),
    S("_escape_speed_baseline", "policy_combat", LIFE,
      "policy_combat: escape speed baseline (no comment at its definition)"),
    S("_escape_sustain_active", "policy_combat", LIFE,
      "policy_combat: escape sustain active (no comment at its definition)"),
    S("_escape_sustain_non_escape_decisions", "policy_combat", LIFE,
      "policy_combat: escape sustain non escape decisions (no comment at its definition)"),
    S("_esp_threat_hunt", "policy_combat", LIFE,
      "Committed STRONG-tier hunt (floor, indices, floor_hp, speed plan) and the cause that last ended one."),
    S("_esp_threat_hunt_end", "policy_combat", LIFE,
      "policy_combat: esp threat hunt end (no comment at its definition)"),
    S("_hunt_cooled_targets", "policy_combat", LIFE,
      "policy_combat: hunt cooled targets (no comment at its definition)"),
    S("_hunt_cooling_exempt_targets", "policy_combat", LIFE,
      "policy_combat: hunt cooling exempt targets (no comment at its definition)"),
    S("_hunt_progress", "policy_combat", LIFE,
      "policy_combat: hunt progress (no comment at its definition)"),
    S("_hunt_progress_floor", "policy_combat", FLOOR,
      "policy_combat: hunt progress floor (no comment at its definition)"),
    S("_hunt_step_target", "policy_combat", LIFE,
      "policy_combat: hunt step target (no comment at its definition)"),
    S("_hunt_target_identities", "policy_combat", LIFE,
      "policy_combat: hunt target identities (no comment at its definition)"),
    S("_immobile_summoner_avoid_cells", "policy_combat", FLOOR,
      "policy_combat: immobile summoner avoid cells (no comment at its definition)"),
    S("_paralyzer_avoid_cells", "policy_combat", LIFE,
      "Floor-visit memory for monsters whose blows can paralyze."),
    S("_ranged_target_attempts", "policy_combat", LIFE,
      "policy_combat: ranged target attempts (no comment at its definition)"),
    S("_ranged_target_guard_position", "policy_combat", LIFE,
      "A targeting macro ending in Escape made no observable progress when the same player/grid pair is offered again."),
    S("_ranged_target_macro_failures", "policy_combat", LIFE,
      "policy_combat: ranged target macro failures (no comment at its definition)"),
    S("_ranged_target_macro_signature", "policy_combat", LIFE,
      "Cursor-targeted fire can fail before launching a projectile (for example when Hengband's target list selects an out-of-range member of a moving pack)."),
    S("_ranged_target_signatures", "policy_combat", LIFE,
      "Last observed HP for cursor-targeted shots."),
    S("_remembered_paralyzers", "policy_combat", FLOOR,
      "policy_combat: remembered paralyzers (no comment at its definition)"),
    S("_sleeper_wake_memo", "policy_combat", LIFE,
      "policy_combat: sleeper wake memo (no comment at its definition)"),
    S("_strong_fight_speed_floor", "policy_combat", FLOOR,
      "Floor of the strong-fight run whose start was handled (a Speed potion quaffed, or haste already shown);"),
    S("_summoner_counter_targets", "policy_combat", FLOOR,
      "(floor, monster index) of summoners a posted shot or throw may have damaged on this floor: they may hold a counter-attack target."),
    S("_swarm_distance_floor", "policy_combat", LIFE,
      "policy_combat: swarm distance floor (no comment at its definition)"),
    S("_swarm_previous_distances", "policy_combat", LIFE,
      "policy_combat: swarm previous distances (no comment at its definition)"),
    S("_threat_prediction_memo", "policy_combat", LIFE,
      "threat_prediction results for the CURRENT snapshot, keyed by object identity — see threat_prediction.", saved=False),
    S("_unseen_recall_damage_streak", "policy_combat", LIFE,
      "policy_combat: unseen recall damage streak (no comment at its definition)"),
    # policy_equipment
    S("_mining_hands_returned", "mining_loadout", LIFE,
      "mining_loadout: a mining run came back to this town visit with a digger in a hand; the hands stay lent (hands_lent: no town re-arm, no swap) until a mining set opens or an ordinary departure asks for the weapon (departure_asks_weapon: then the decision sequence that ended it, read by lending_ended_now for the town end, n1-b life-414), cleared on leaving town (n1-c life-220 2026-11-22)"),
    S("_mining_hands_reclaimed", "mining_loadout", LIFE,
      "mining_loadout: the town visit epoch whose town end took back the hands a mining set held, because its combat_weapon_ready would stop the bot (reclaim_at_town_end, n1-b life-426 2026-12-01); hands_lent is False for that visit"),
    S("_digger_swap", "mining_loadout", LIFE,
      "mining_loadout: (floor, asker's reason) of the digger swap whose combat hand is off and whose digger is not worn yet (swap_in_progress); cleared by the digger worn, the floor left or the swap's abort"),
    S("_digger_wield_attempts", "policy_equipment", LIFE,
      "consecutive un-taking digging-tool wields"),
    S("_equipment_atomic_withdraw_leave_count", "policy_equipment", LIFE,
      "#8 explicit executor grants (town_hold)."),
    S("_equipment_departure_cache_value", "policy_equipment", LIFE,
      "policy_equipment: equipment departure cache value (no comment at its definition)"),
    S("_equipment_departure_preparation_memo", "policy_equipment", LIFE,
      "(decision_sequence, board, preparation): the decision's one read."),
    S("_equipment_shelf_search", "policy_equipment", LIFE,
      "(decision_sequence, board, signature, search catalogue, inputs, finale, cap lifted): the decision's search inputs, read by the shelf evaluation (_shelf_candidate_worn, equipment review E4b)."),
    S("_ability_gear_shelf_verdicts", "policy_equipment", LIFE,
      "(visit epoch, search signature, shelf row identity) -> whether the gear search with that row added wears it (_shelf_candidate_worn, equipment review E4b); this visit's only."),
    S("_equipment_fresh_search_target_ids", "policy_equipment", LIFE,
      "policy_equipment: equipment fresh search target ids (no comment at its definition)"),
    S("_equipment_home_deposit_tombstone", "policy_equipment", LIFE,
      "policy_equipment: equipment home deposit tombstone (no comment at its definition)"),
    S("_equipment_mutation_observed_changes", "policy_equipment", LIFE,
      "policy_equipment: equipment mutation observed changes (no comment at its definition)"),
    S("_equipment_mutation_result", "policy_equipment", LIFE,
      "policy_equipment: equipment mutation result (no comment at its definition)"),
    S("_equipment_optimization_last_depth", "policy_equipment", LIFE,
      "Depth the last optimization pass was asked about, for diagnostics emitted when no snapshot is at hand."),
    S("_equipment_optimization_pack_items", "policy_equipment", LIFE,
      "policy_equipment: equipment optimization pack items (no comment at its definition)"),
    S("_equipment_optimization_preparation", "equipment_target", LIFE,
      "The intended loadout of this visit: the loadout search's last preparation "
      "(equipment_target.target is its one reader)."),
    S("_equipment_optimization_search_surviving_ids", "policy_equipment", LIFE,
      "policy_equipment: equipment optimization search surviving ids (no comment at its definition)"),
    S("_equipment_optimization_telemetry", "policy_equipment", LIFE,
      "policy_equipment: equipment optimization telemetry (no comment at its definition)"),
    S("_equipment_optimizer_input_key", "policy_equipment", LIFE,
      "policy_equipment: equipment optimizer input key (no comment at its definition)"),
    S("_equipment_optimizer_knowledge_key", "policy_equipment", LIFE,
      "policy_equipment: equipment optimizer knowledge key (no comment at its definition)"),
    S("_equipment_optional_failure_pending", "policy_equipment", VISIT,
      "policy_equipment: equipment optional failure pending (no comment at its definition)"),
    S("_equipment_quarantine_burned_ids", "policy_equipment", VISIT,
      "policy_equipment: equipment quarantine burned ids (no comment at its definition)"),
    S("_equipment_quarantine_readmitted_ids", "policy_equipment", LIFE,
      "Item ids readmitted to the optimizer view because a quarantine held every owned source of a mandatory depth gate (strictly diagnostic)."),
    S("_equipment_quarantine_second_chance_ids", "policy_equipment", VISIT,
      "Monotonic second-chance ledger for last-source quarantine escapes."),
    S("_equipment_transaction_abandoned_epoch", "policy_equipment", LIFE,
      "The town-visit epoch in which a session was abandoned on its own failed action (_abandon_blocked_equipment_transaction)."),
    S("_equipment_transaction_owned_items", "policy_equipment", LIFE,
      "Physical equipment removed by the live optimizer transaction remains owned by that transaction until it is observed worn again."),
    S("_equipment_transaction_restore_terminal", "policy_equipment", LIFE,
      "policy_equipment: equipment transaction restore terminal (no comment at its definition)"),
    S("_equipment_transaction_route_abandonment", "policy_equipment", LIFE,
      "policy_equipment: equipment transaction route abandonment (no comment at its definition)"),
    S("_equipment_transaction_route_terminal_pending", "policy_equipment", LIFE,
      "policy_equipment: equipment transaction route terminal pending (no comment at its definition)"),
    S("_equipment_transaction_session", "policy_equipment", LIFE,
      "policy_equipment: equipment transaction session (no comment at its definition)"),
    S("_equipment_transaction_visit_closure", "policy_equipment", LIFE,
      "A Home transaction whose remaining work is known to be retained or impossible is closed for this physical town visit."),
    S("_home_atomic_withdraw_telemetry", "policy_equipment", LIFE,
      "policy_equipment: home atomic withdraw telemetry (no comment at its definition)"),
    S("_home_rearm_seen_pages", "policy_equipment", LIFE,
      "Page signatures already inspected while searching the Home for a combat weapon."),
    S("_pending_mutation_report", "policy_equipment", LIFE,
      "policy_equipment: pending mutation report (no comment at its definition)"),
    S("_terminal_equipment_command", "policy_equipment", LIFE,
      "policy_equipment: terminal equipment command (no comment at its definition)"),
    S("_terminal_item_command", "policy_equipment", LIFE,
      "policy_equipment: terminal item command (no comment at its definition)"),
    S("_town_need_evaluation_include_launcher_enchant", "policy_equipment", LIFE,
      "policy_equipment: town need evaluation include launcher enchant (no comment at its definition)"),
    # policy_fundraising
    S("_fundraising_exit_latch", "policy_fundraising", FLOOR,
      "The return's chosen exit on a fundraising floor: (floor, staircase, door or None), kept while reachable (_fundraising_exit_latch_key)."),
    S("_fundraising_purpose_record", "policy_fundraising", LIFE,
      "policy_fundraising: fundraising purpose record (no comment at its definition)"),
    S("_mining_abort_floor", "policy_fundraising", FLOOR,
      "The income floor a mining run was ended on by a ruled-out unique (_mining_unbeatable_unique_abort_key);"),
    S("_mining_combat_contact_streak", "policy_fundraising", LIFE,
      "policy_fundraising: mining combat contact streak (no comment at its definition)"),
    S("_mining_grids_at_sweep_done", "policy_fundraising", FLOOR,
      "Known-grid high-water mark at the moment the sweep latched done."),
    S("_mining_mark_bumps", "policy_fundraising", FLOOR,
      "Bumping an unseen wall marks it so Hengband will accept the following tunnel command."),
    S("_mining_navigation_visits", "policy_fundraising", FLOOR,
      "policy_fundraising: mining navigation visits (no comment at its definition)"),
    S("_mining_oscillation_retargets", "policy_fundraising", FLOOR,
      "policy_fundraising: mining oscillation retargets (no comment at its definition)"),
    S("_mining_route_visits", "policy_fundraising", FLOOR,
      "policy_fundraising: mining route visits (no comment at its definition)"),
    S("_mining_scroll_used_floor", "policy_fundraising", FLOOR,
      "policy_fundraising: mining scroll used floor (no comment at its definition)"),
    S("_mining_stall_turns", "policy_fundraising", FLOOR,
      "Consecutive stalled (oscillating) turns while mining."),
    S("_mining_sweep_done", "policy_fundraising", FLOOR,
      "Two-phase mining (user design): after each detection read, SWEEP the detected area first (explore -> approaches become walkable), then collect..."),
    S("_mining_sweep_goal", "policy_fundraising", FLOOR,
      "policy_fundraising: mining sweep goal (no comment at its definition)"),
    S("_mining_sweep_goal_distance", "policy_fundraising", FLOOR,
      "policy_fundraising: mining sweep goal distance (no comment at its definition)"),
    S("_mining_sweep_no_progress", "policy_fundraising", FLOOR,
      "policy_fundraising: mining sweep no progress (no comment at its definition)"),
    S("_mining_sweep_revealed_grids", "policy_fundraising", FLOOR,
      "policy_fundraising: mining sweep revealed grids (no comment at its definition)"),
    S("_mining_sweep_steps", "policy_fundraising", FLOOR,
      "policy_fundraising: mining sweep steps (no comment at its definition)"),
    S("_mining_swept_dead_targets", "policy_fundraising", FLOOR,
      "policy_fundraising: mining swept dead targets (no comment at its definition)"),
    S("_mining_target_collected", "policy_fundraising", FLOOR,
      "policy_fundraising: mining target collected (no comment at its definition)"),
    S("_mining_target_distance", "policy_fundraising", FLOOR,
      "policy_fundraising: mining target distance (no comment at its definition)"),
    S("_mining_target_revealed_grids", "policy_fundraising", FLOOR,
      "policy_fundraising: mining target revealed grids (no comment at its definition)"),
    S("_mining_threat_free_streak", "policy_fundraising", LIFE,
      "policy_fundraising: mining threat free streak (no comment at its definition)"),
    S("_mining_unmarkable_grids", "policy_fundraising", FLOOR,
      "policy_fundraising: mining unmarkable grids (no comment at its definition)"),
    S("_mining_viability_pending_floor", "policy_fundraising", FLOOR,
      "policy_fundraising: mining viability pending floor (no comment at its definition)"),
    S("_multiplier_target", "policy_fundraising", FLOOR,
      "policy_fundraising: multiplier target (no comment at its definition)"),
    S("_multiplier_target_grace", "policy_fundraising", FLOOR,
      "policy_fundraising: multiplier target grace (no comment at its definition)"),
    S("_recent", "policy_fundraising", FLOOR,
      "policy_fundraising: recent (no comment at its definition)"),
    S("_scavenge_run_start_turn", "policy_fundraising", LIFE,
      "policy_fundraising: scavenge run start turn (no comment at its definition)"),
    S("_scavenge_without_digger", "policy_fundraising", LIFE,
      "The scavenge run town chose because no digger can be had (2026-10-23)."),
    S("_star_remove_curse_shelf_seen", "policy_fundraising", LIFE,
      "policy_fundraising: star remove curse shelf seen (no comment at its definition)"),
    S("_treasure_target", "policy_fundraising", FLOOR,
      "policy_fundraising: treasure target (no comment at its definition)"),
    S("_upstairs_door_route_goal", "policy_fundraising", LIFE,
      "policy_fundraising: upstairs door route goal (no comment at its definition)"),
    # policy_helpers
    S("_emission_previous_state", "policy_helpers", LIFE,
      "policy_helpers: emission previous state (no comment at its definition)"),
    S("_warning_refused_cells", "policy_helpers", FLOOR,
      "Grids whose entry a TR_WARNING prompt refused (this floor)."),
    # policy_home
    S("_bm_fund_sweep_ended", "policy_home", LIFE,
      "policy_home: bm fund sweep ended (no comment at its definition)"),
    S("_claim_home_knowledge_observed", "policy_home", LIFE,
      "policy_home: claim home knowledge observed (no comment at its definition)"),
    S("_home_cap_tidy", "home_cap", LIFE,
      "the Home cap tidy's memory: the visit it ended in (no second begin that visit but on a "
      "nearly full Home with rows to shed), the begins after an end (home_cap._reopens), the "
      "Home's last seen stack count, the visit a census was asked in (Home root fix stage 2)"),
    S("_home_ledger", "home_ledger", LIFE,
      "the Home ledger's record of this town visit: {epoch, note: (decision sequence, summary)}, "
      "record only (Home root fix stage 1, owner 2026-11-19)"),
    S("_home_capacity_observation", "policy_home", LIFE,
      "policy_home: home capacity observation (no comment at its definition)"),
    S("_home_deposit_abandoned", "policy_home", VISIT,
      "Explicit Home-capacity failures may stop deposits for one town visit."),
    S("_home_disposal_candidates", "policy_home", LIFE,
      "policy_home: home disposal candidates (no comment at its definition)"),
    S("_home_disposal_pass", "policy_home", LIFE,
      "policy_home: home disposal pass (no comment at its definition)"),
    S("_home_disposal_seen_pages", "policy_home", LIFE,
      "policy_home: home disposal seen pages (no comment at its definition)"),
    S("_home_full_relief", "policy_home", LIFE,
      "the full-Home relief running, or None: home_full_relief.HomeFullRelief, its fields "
      "documented there (review 2026-11-18 (a)-7; an old checkpoint's dict is read into it); "
      "read only through home_full_relief.relief_of (review 2026-11-23 (a)-9)"),
    S("_home_full_retry_deposits", "policy_home", LIFE,
      "policy_home: home full retry deposits (no comment at its definition)"),
    S("_home_gate_telemetry", "policy_home", LIFE,
      "policy_home: home gate telemetry (no comment at its definition)"),
    S("_home_history_inflight", "policy_home", LIFE,
      "policy_home: home history inflight (no comment at its definition)"),
    S("_home_junk_sweep_count", "policy_home", LIFE,
      "policy_home: home junk sweep count (no comment at its definition)"),
    S("_home_knowledge_current", "policy_home", LIFE,
      "policy_home: home knowledge current (no comment at its definition)"),
    S("_home_knowledge_invalidated", "policy_home", LIFE,
      "policy_home: home knowledge invalidated (no comment at its definition)"),
    S("_home_knowledge_items", "policy_home", LIFE,
      "``~9`` is authoritative content knowledge, but its order is not a shelf address."),
    S("_home_knowledge_scan_inflight", "policy_home", LIFE,
      "policy_home: home knowledge scan inflight (no comment at its definition)"),
    S("_home_knowledge_valid_before", "policy_home", LIFE,
      "policy_home: home knowledge valid before (no comment at its definition)"),
    S("_home_latch_active", "policy_home", VISIT,
      "policy_home: home latch active (no comment at its definition)"),
    S("_home_observed_addresses", "policy_home", LIFE,
      "policy_home: home observed addresses (no comment at its definition)"),
    S("_home_pending_batch", "policy_home", VISIT,
      "policy_home: home pending batch (no comment at its definition)"),
    S("_home_pending_item", "policy_home", LIFE,
      "policy_home: home pending item (no comment at its definition)"),
    S("_home_pending_quantity", "policy_home", LIFE,
      "policy_home: home pending quantity (no comment at its definition)"),
    S("_home_pending_slot", "policy_home", LIFE,
      "policy_home: home pending slot (no comment at its definition)"),
    S("_home_pending_take_confirmed", "policy_home", LIFE,
      "The pending item whose own posted take was confirmed."),
    S("_home_processing_seen_pages", "policy_home", VISIT,
      "Normal Home processing has the same paged view."),
    S("_home_quest_launcher_seen_pages", "policy_home", LIFE,
      "policy_home: home quest launcher seen pages (no comment at its definition)"),
    S("_home_route_refusal", "policy_home", LIFE,
      "policy_home: home route refusal (no comment at its definition)"),
    S("_home_route_refusal_sequence", "policy_home", LIFE,
      "policy_home: home route refusal sequence (no comment at its definition)"),
    S("_home_scan_item_count", "policy_home", LIFE,
      "policy_home: home scan item count (no comment at its definition)"),
    S("_home_star_remove_curse_count", "policy_home", LIFE,
      "Consumables are deliberately absent from OwnedEquipmentCatalog."),
    S("_home_visit", "policy_home", LIFE,
      "The maximum existing Home bound is installed once per town epoch."),
    S("_home_withdraw_page_probe", "policy_home", VISIT,
      "A knowledge-only withdrawal must visit Home pages until its selector is observed."),
    S("_home_withdrawal_queued", "policy_home", LIFE,
      "policy_home: home withdrawal queued (no comment at its definition)"),
    S("_junk_board", "policy_home", DECISION,
      "the board whose character-dependent junk classes _is_worthless_junk reads while "
      "_home_full_relief_junk ranks the junk (set and deleted within that one call)"),
    S("_latch_capture_assignment", "policy_home", LIFE,
      "policy_home: latch capture assignment (no comment at its definition)", saved=False),
    S("_ordinary_weight_relief_surplus_active", "policy_home", LIFE,
      "policy_home: ordinary weight relief surplus active (no comment at its definition)"),
    S("_overweight_surplus_disposal", "policy_home", LIFE,
      "policy_home: overweight surplus disposal (no comment at its definition)"),
    S("_overweight_surplus_ledger", "policy_home", LIFE,
      "policy_home: overweight surplus ledger (no comment at its definition)"),
    S("_overweight_departure_waiver", "overweight_departure", LIFE,
      "overweight_departure: this town visit's waiver of the weight limit once the relief had "
      "nothing legal left (epoch, weight, allowed weight, limit, cause)"),
    S("_pending_home_visit_report", "policy_home", LIFE,
      "policy_home: pending home visit report (no comment at its definition)"),
    S("_processed_home_items", "policy_home", LIFE,
      "policy_home: processed home items (no comment at its definition)"),
    S("_star_remove_curse_reserve_withdraw_pending", "policy_home", LIFE,
      "policy_home: star remove curse reserve withdraw pending (no comment at its definition)"),
    S("_terminal_home_take", "policy_home", LIFE,
      "policy_home: terminal home take (no comment at its definition)"),
    S("_town_visit_purchase_record", "policy_home", LIFE,
      "policy_home: town visit purchase record (no comment at its definition)"),
    S("_withdrawal_unsatisfied_for", "policy_home", LIFE,
      "Outcome-keyed supervisor for a requested Home take."),
    # policy_identification
    S("_chest_collecting", "policy_identification", FLOOR,
      "policy_identification: chest collecting (no comment at its definition)"),
    S("_chest_drop_chest_count", "policy_identification", FLOOR,
      "policy_identification: chest drop chest count (no comment at its definition)"),
    S("_chest_drop_origin", "policy_identification", FLOOR,
      "policy_identification: chest drop origin (no comment at its definition)"),
    S("_chest_drop_posting", "policy_identification", FLOOR,
      "(decision sequence, game turn, key) of the posted drop, and the drops that never reached the game on this floor (policy_identification)."),
    S("_chest_drop_unconfirmed", "policy_identification", FLOOR,
      "policy_identification: chest drop unconfirmed (no comment at its definition)"),
    S("_chest_phase_counts", "policy_identification", FLOOR,
      "policy_identification: chest phase counts (no comment at its definition)"),
    S("_chest_position", "policy_identification", FLOOR,
      "Chest pipeline: position of the dropped chest and the per-phase key budgets already spent (search/disarm/open)."),
    S("_chest_preopen_objects", "policy_identification", FLOOR,
      "policy_identification: chest preopen objects (no comment at its definition)"),
    S("_deferred_loot", "policy_identification", FLOOR,
      "policy_identification: deferred loot (no comment at its definition)"),
    S("_identify_fail_streak", "policy_identification", VISIT,
      "policy_identification: identify fail streak (no comment at its definition)"),
    S("_identify_watch", "policy_identification", VISIT,
      "policy_identification: identify watch (no comment at its definition)"),
    S("_identify_spell_watch", "policy_identification", LIFE,
      "the retried 鑑定's last (target, unknown count) and its consecutive misses "
      "(_identify_spell_missed, supervisor 2026-11-27)"),
    S("_look_probe_inflight", "policy_identification", LIFE,
      "policy_identification: look probe inflight (no comment at its definition)"),
    S("_loot_defer_blocker", "policy_identification", FLOOR,
      "policy_identification: loot defer blocker (no comment at its definition)"),
    S("_loot_safety_rearmed", "policy_identification", FLOOR,
      "policy_identification: loot safety rearmed (no comment at its definition)"),
    S("_loot_target", "policy_identification", FLOOR,
      "policy_identification: loot target (no comment at its definition)"),
    S("_loot_walked_target", "policy_identification", LIFE,
      "The loot target this decision's own loot walk stepped toward (_loot_step): the navigation ledger charges a committed loot goal only on the board..."),
    S("_processed_chest_positions", "policy_identification", FLOOR,
      "policy_identification: processed chest positions (no comment at its definition)"),
    S("_safety_deferred_loot", "policy_identification", FLOOR,
      "policy_identification: safety deferred loot (no comment at its definition)"),
    S("_unidentifiable_sigs", "policy_identification", VISIT,
      "Pack-pressure identify verification: items whose identify never lands (device use stalls), plus a watch on the last attempt to detect that the..."),
    S("_unseen_attack_area_veto_cache", "policy_identification", LIFE,
      "_unseen_attack_area_veto's one answer per board, keyed by (id(snapshot), turn)"),
    S("_unseen_attack_read", "policy_identification", LIFE,
      "policy_identification: unseen attack read (no comment at its definition)"),
    S("_unseen_last_hit_floor", "policy_identification", FLOOR,
      "policy_identification: unseen last hit floor (no comment at its definition)"),
    # policy_instore
    S("_in_store_breaker", "policy_instore", LIFE,
      "policy_instore: in store breaker (no comment at its definition)"),
    S("_in_store_breaker_path", "policy_instore", LIFE,
      "policy_instore: in store breaker path (no comment at its definition)"),
    S("_in_store_entry_ledger", "policy_instore", LIFE,
      "policy_instore: in store entry ledger (no comment at its definition)"),
    S("_in_store_screen_verified", "policy_instore", LIFE,
      "policy_instore: in store screen verified (no comment at its definition)"),
    S("_in_store_shop_fallback", "policy_instore", LIFE,
      "policy_instore: in store shop fallback (no comment at its definition)"),
    S("_in_store_telemetry", "policy_instore", LIFE,
      "policy_instore: in store telemetry (no comment at its definition)"),
    # policy_navigation
    S("_blocked_doors", "policy_navigation", FLOOR,
      "policy_navigation: blocked doors (no comment at its definition)"),
    S("_blocked_rubble", "policy_navigation", FLOOR,
      "policy_navigation: blocked rubble (no comment at its definition)"),
    S("_blocked_unknown", "policy_navigation", FLOOR,
      "Unknown tiles we probed to the limit and concluded are unrevealable walls;"),
    S("_dark_route", "policy_navigation", LIFE,
      "policy_navigation: dark route (no comment at its definition)"),
    S("_dark_route_expected", "policy_navigation", LIFE,
      "policy_navigation: dark route expected (no comment at its definition)"),
    S("_departure_block", "policy_navigation", LIFE,
      "policy_navigation: departure block (no comment at its definition)"),
    S("_departure_block_sequence", "policy_navigation", LIFE,
      "policy_navigation: departure block sequence (no comment at its definition)"),
    S("_descent_refusal_reason", "policy_navigation", LIFE,
      "Diagnostic only: the latest predicate that declined a remembered descent."),
    S("_descent_target_goal", "policy_navigation", LIFE,
      "A store-entry command becomes outstanding only after the CLI confirms that it was posted."),
    S("_door_attempts", "policy_navigation", FLOOR,
      "policy_navigation: door attempts (no comment at its definition)"),
    S("_door_t", "policy_navigation", LIFE,
      "policy_navigation: door t (no comment at its definition)"),
    S("_explore_path", "policy_navigation", LIFE,
      "policy_navigation: explore path (no comment at its definition)"),
    S("_explore_path_outcome", "policy_navigation", LIFE,
      "policy_navigation: explore path outcome (no comment at its definition)"),
    S("_floor_t", "policy_navigation", LIFE,
      "Per-decision grid indexes (y, x) tuples: floor we can walk onto, closed doors we can open, and all currently-known tiles."),
    S("_floor_trap_disarm_attempts", "policy_navigation", FLOOR,
      "policy_navigation: floor trap disarm attempts (no comment at its definition)"),
    S("_last_dig_signature", "policy_navigation", LIFE,
      "policy_navigation: last dig signature (no comment at its definition)"),
    S("_marked_t", "policy_navigation", LIFE,
      "policy_navigation: marked t (no comment at its definition)"),
    S("_nav_escape_steps", "policy_navigation", FLOOR,
      "policy_navigation: nav escape steps (no comment at its definition)"),
    S("_nav_exhausted", "policy_navigation", FLOOR,
      "policy_navigation: nav exhausted (no comment at its definition)"),
    S("_osc_positions", "policy_navigation", FLOOR,
      "policy_navigation: osc positions (no comment at its definition)"),
    S("_oscillation_outcome_marker", "policy_navigation", FLOOR,
      "policy_navigation: oscillation outcome marker (no comment at its definition)"),
    S("_pending_stair_command", "policy_navigation", FLOOR,
      "A stair command is verified by the following snapshot."),
    S("_probe_counts", "policy_navigation", FLOOR,
      "policy_navigation: probe counts (no comment at its definition)"),
    S("_rejected_dig_attempts", "policy_navigation", LIFE,
      "policy_navigation: rejected dig attempts (no comment at its definition)"),
    S("_remembered_door_t", "policy_navigation", FLOOR,
      "policy_navigation: remembered door t (no comment at its definition)"),
    S("_remembered_downstairs", "policy_navigation", FLOOR,
      "policy_navigation: remembered downstairs (no comment at its definition)"),
    S("_remembered_entrances", "policy_navigation", FLOOR,
      "policy_navigation: remembered entrances (no comment at its definition)"),
    S("_remembered_floor_t", "policy_navigation", FLOOR,
      "policy_navigation: remembered floor t (no comment at its definition)"),
    S("_remembered_known_t", "policy_navigation", FLOOR,
      "policy_navigation: remembered known t (no comment at its definition)"),
    S("_remembered_marked_t", "policy_navigation", FLOOR,
      "policy_navigation: remembered marked t (no comment at its definition)"),
    S("_remembered_rubble_t", "policy_navigation", FLOOR,
      "policy_navigation: remembered rubble t (no comment at its definition)"),
    S("_remembered_upstairs", "policy_navigation", FLOOR,
      "policy_navigation: remembered upstairs (no comment at its definition)"),
    S("_remembered_wall_t", "policy_navigation", FLOOR,
      "policy_navigation: remembered wall t (no comment at its definition)"),
    S("_rubble_t", "policy_navigation", LIFE,
      "policy_navigation: rubble t (no comment at its definition)"),
    S("_stair_observation_waits", "policy_navigation", LIFE,
      "policy_navigation: stair observation waits (no comment at its definition)"),
    S("_terrain_town_id", "policy_navigation", LIFE,
      "The last known town id the routing terrain was learned in (see _with_grid_memory);"),
    S("_warning_step_pending", "policy_navigation", FLOOR,
      "The single walk issued by the previous decision, so the warning prompt reported by the NEXT snapshot can be attributed to the grid that was being..."),
    S("_window_edge_goals", "policy_navigation", FLOOR,
      "policy_navigation: window edge goals (no comment at its definition)"),
    # policy_observation
    S("_abandoned_quest_carry_requirements", "policy_observation", LIFE,
      "A fixed quest's carry contract may ask for stock that no supplier has this visit."),
    S("_alternate_dungeon", "policy_observation", LIFE,
      "switched-to level-fit dungeon"),
    S("_alternate_dungeon_reason", "policy_observation", LIFE,
      "Display-only (spectator, #47): why _alternate_dungeon was switched to."),
    S("_char_dump_done_this_visit", "policy_observation", VISIT,
      "wrote a pre-dive character dump?"),
    S("_character_response_sequence", "policy_observation", LIFE,
      "policy_observation: character response sequence (no comment at its definition)"),
    S("_conquered_seen", "policy_observation", LIFE,
      "Generic conquest-loot: which dungeons we already know are conquered, and the dungeon whose final-guardian drop we are collecting before we recall out."),
    S("_conquest_committed", "policy_observation", LIFE,
      "The conquest target latch (see _conquest_target): sticky once chosen, so consumable possession (a Speed potion bought/drunk/stashed) cannot flip..."),
    S("_dark_goal_counts", "policy_observation", FLOOR,
      "policy_observation: dark goal counts (no comment at its definition)"),
    S("_deepest_level", "policy_observation", LIFE,
      "policy_observation: deepest level (no comment at its definition)"),
    S("_dive_dungeon", "policy_observation", VISIT,
      "dungeon id of the dive in progress"),
    S("_dive_guardian_return", "policy_observation", VISIT,
      "Whether the current dive's return began on a blocked guardian floor (restored checkpoints read False through getattr: not counted)."),
    S("_dive_kept_loot", "policy_observation", LIFE,
      "the last judged dive's kept acquisitions (dive_haul)"),
    S("_dive_next_floor_allowed", "policy_observation", VISIT,
      "Whether the depth gate let the worn kit onto the floor below the dive's landing on a board "
      "of the current dive (2026-11-30; restored checkpoints read True through getattr: counted)."),
    S("_dive_start_recall_depth", "policy_observation", VISIT,
      "policy_observation: dive start recall depth (no comment at its definition)"),
    S("_emergency_recall_sanctioned", "policy_observation", LIFE,
      "Whether this town visit already cancelled a recall as unready (the read/cancel class bound) lives in town_visit.FloorHolds."),
    S("_fixed_quest_speed_floor", "policy_observation", FLOOR,
      "policy_observation: fixed quest speed floor (no comment at its definition)"),
    S("_floor_key", "policy_observation", FLOOR,
      "policy_observation: floor key (no comment at its definition)"),
    S("_fundraising_cleared_for_conquest", "policy_observation", LIFE,
      "The conquest clear is a one-shot transition per target."),
    S("_fundraising_upstairs_door_attempts", "policy_observation", FLOOR,
      "policy_observation: fundraising upstairs door attempts (no comment at its definition)"),
    S("_home_batch_review_items", "policy_observation", VISIT,
      "policy_observation: home batch review items (no comment at its definition)"),
    S("_home_store_block_owner", "policy_observation", LIFE,
      "policy_observation: home store block owner (no comment at its definition)"),
    S("_known_loot", "policy_observation", FLOOR,
      "The town cycle, the departure commitment, the restock suppression, the errand plan and the terminal four-slot pack certificate (accepted only..."),
    S("_known_treasure", "policy_observation", FLOOR,
      "policy_observation: known treasure (no comment at its definition)"),
    S("_last_damage_amount", "policy_observation", LIFE,
      "policy_observation: last damage amount (no comment at its definition)"),
    S("_last_hp", "policy_observation", FLOOR,
      "HP last decision, to notice damage from an attacker we cannot see (a monster in the dark / invisible) — resting through that is fatal."),
    S("_last_overextended_depth", "policy_observation", LIFE,
      "recall depth we could not loot at"),
    S("_last_position", "policy_observation", FLOOR,
      "policy_observation: last position (no comment at its definition)"),
    S("_mining_detection_centers", "policy_observation", FLOOR,
      "policy_observation: mining detection centers (no comment at its definition)"),
    S("_mining_dropped_veins", "policy_observation", FLOOR,
      "policy_observation: mining dropped veins (no comment at its definition)"),
    S("_mining_veins_collected", "policy_observation", FLOOR,
      "policy_observation: mining veins collected (no comment at its definition)"),
    S("_mutation_signature", "policy_observation", LIFE,
      "Refreshed by the existing periodic character observation."),
    S("_no_depth_progress_dives", "policy_observation", LIFE,
      "Loot is useful, but it is not dungeon progression."),
    S("_observed_town_id", "policy_observation", LIFE,
      "policy_observation: observed town id (no comment at its definition)"),
    S("_own_book_tvals", "policy_observation", LIFE,
      "Book tvals of the character sheet's realms (unwanted_kinds)."),
    S("_pending_loot_pickup", "policy_observation", FLOOR,
      "policy_observation: pending loot pickup (no comment at its definition)"),
    S("_pending_shop_approach", "policy_observation", VISIT,
      "policy_observation: pending shop approach (no comment at its definition)"),
    S("_position_changed", "policy_observation", LIFE,
      "policy_observation: position changed (no comment at its definition)"),
    S("_q2_phase_blocked_steps", "policy_observation", FLOOR,
      "policy_observation: q2 phase blocked steps (no comment at its definition)"),
    S("_q2_phase_step_failures", "policy_observation", FLOOR,
      "policy_observation: q2 phase step failures (no comment at its definition)"),
    S("_q2_reconnect_recovery_floor", "policy_observation", FLOOR,
      "Map-based Q2 progress reconstruction is valid only when the first observation of this policy process is already on Q2."),
    S("_q2_speed_attempted", "policy_observation", FLOOR,
      "policy_observation: q2 speed attempted (no comment at its definition)"),
    S("_q2_surveyed_placements", "policy_observation", FLOOR,
      "policy_observation: q2 surveyed placements (no comment at its definition)"),
    S("_quest_light_areas_read", "policy_observation", FLOOR,
      "policy_observation: quest light areas read (no comment at its definition)"),
    S("_quest_light_attempted", "policy_observation", FLOOR,
      "policy_observation: quest light attempted (no comment at its definition)"),
    S("_quest_strategy_cleared_targets", "policy_observation", LIFE,
      "policy_observation: quest strategy cleared targets (no comment at its definition)"),
    S("_quest_strategy_hold_positions", "policy_observation", LIFE,
      "policy_observation: quest strategy hold positions (no comment at its definition)"),
    S("_quest_strategy_initial_hold_turns", "policy_observation", LIFE,
      "policy_observation: quest strategy initial hold turns (no comment at its definition)"),
    S("_quest_strategy_opening_phase", "policy_observation", LIFE,
      "policy_observation: quest strategy opening phase (no comment at its definition)"),
    S("_quest_strategy_post_wave_light_attempted", "policy_observation", LIFE,
      "policy_observation: quest strategy post wave light attempted (no comment at its definition)"),
    S("_quest_strategy_sweep_rounds", "policy_observation", LIFE,
      "policy_observation: quest strategy sweep rounds (no comment at its definition)"),
    S("_quest_strategy_visible_targets", "policy_observation", LIFE,
      "policy_observation: quest strategy visible targets (no comment at its definition)"),
    S("_recent_since_teleport", "policy_observation", FLOOR,
      "(floor, positions observed since) the player's own teleport landed on this floor: ``_recent`` entries older than these are the far side of the jump."),
    S("_rumor_unlock_pending", "policy_observation", LIFE,
      "policy_observation: rumor unlock pending (no comment at its definition)"),
    S("_saw_dungeon_recall", "policy_observation", LIFE,
      "policy_observation: saw dungeon recall (no comment at its definition)"),
    S("_search_counts", "policy_observation", FLOOR,
      "policy_observation: search counts (no comment at its definition)"),
    S("_sell_scavenged_consumables", "policy_observation", LIFE,
      "policy_observation: sell scavenged consumables (no comment at its definition)"),
    S("_shopping_stuck", "policy_observation", VISIT,
      "gave up an unreachable store approach this visit"),
    S("_spectator_melee_expected", "policy_observation", LIFE,
      "policy_observation: spectator melee expected (no comment at its definition)"),
    S("_spectator_sex_title", "policy_observation", LIFE,
      "policy_observation: spectator sex title (no comment at its definition)"),
    S("_stair_rejection_strikes", "policy_observation", FLOOR,
      "policy_observation: stair rejection strikes (no comment at its definition)"),
    S("_startup_town_recall", "policy_observation", VISIT,
      "A fresh policy process can attach while a town recall is already active."),
    S("_supply_stockout_cycles", "policy_observation", LIFE,
      "Supply-stockout time-pass state survives town resets/checkpoints;"),
    S("_target_dungeon_id", "policy_observation", LIFE,
      "policy_observation: target dungeon id (no comment at its definition)"),
    S("_target_dungeon_reason", "policy_observation", LIFE,
      "Display-only (spectator, #47): why _target_dungeon_id holds its value."),
    S("_teleport_read_watch", "policy_observation", FLOOR,
      "(floor, position, game turn, Teleportation scrolls carried; None for the absorbed power's cast) of a posted Teleportation whose landing has not been observed yet;"),
    S("_took_curse_damage", "policy_observation", LIFE,
      "policy_observation: took curse damage (no comment at its definition)"),
    S("_took_damage", "policy_observation", LIFE,
      "policy_observation: took damage (no comment at its definition)"),
    S("_took_trap_or_terrain_damage", "policy_observation", LIFE,
      "policy_observation: took trap or terrain damage (no comment at its definition)"),
    S("_pack_full_room_asking", "pack_full_room", DECISION,
      "pack_full_room.sells_despite_ranking: asking the Home's deposit rule (re-entry guard)"),
    S("_pack_full_room_visit_sales", "pack_full_room", LIFE,
      "pack_full_room.sale: (town visit epoch, signatures of the stacks sold for the pack-full shape)"),
    S("_home_identify_room_epoch", "home_identify_backlog", LIFE,
      "home_identify_backlog.room_work_key: (town visit epoch, walks back to the Home in that visit)"),
    S("_home_star_identify_seen", "home_identify_backlog", LIFE,
      "home_identify_backlog.SEEN: the last Home catalogue, or a deposit after it, held *Identify*"),
    S("_town_visit_epoch", "policy_observation", LIFE,
      "policy_observation: town visit epoch (no comment at its definition)"),
    S("_town_visit_ledger", "policy_observation", LIFE,
      "The town-repetition detector state (TOWN_CYCLE_WINDOW) lives in town_visit.TownHolds."),
    S("_town_wander_streak", "policy_observation", LIFE,
      "policy_observation: town wander streak (no comment at its definition)"),
    S("_town_was_in_town", "policy_observation", LIFE,
      "policy_observation: town was in town (no comment at its definition)"),
    S("_unenterable_explore_goals", "policy_observation", FLOOR,
      "policy_observation: unenterable explore goals (no comment at its definition)"),
    S("_unexplained_damage_streak", "policy_observation", LIFE,
      "policy_observation: unexplained damage streak (no comment at its definition)"),
    S("_unexplained_damage_streak_loss", "policy_observation", LIFE,
      "Total HP lost over the current unexplained-damage streak."),
    S("_unseen_attack_evidence", "policy_observation", LIFE,
      "policy_observation: unseen attack evidence (no comment at its definition)"),
    S("_unseen_hit_pending_blind", "policy_observation", LIFE,
      "Whether that pending hit landed while the player was blind, and whether every hit behind the armed unseen retreat did (read with getattr)."),
    S("_unseen_hit_pending_floor", "policy_observation", FLOOR,
      "Floor of an unseen hit not yet seen by the unseen-attacker retreat (read with getattr: restored checkpoints predate it)."),
    S("_unseen_last_hit_position", "policy_observation", LIFE,
      "policy_observation: unseen last hit position (no comment at its definition)"),
    S("_unseen_last_hit_turn", "policy_observation", LIFE,
      "policy_observation: unseen last hit turn (no comment at its definition)"),
    S("_victory_loot_dungeon", "policy_observation", VISIT,
      "policy_observation: victory loot dungeon (no comment at its definition)"),
    S("_visit_counts", "policy_observation", FLOOR,
      "policy_observation: visit counts (no comment at its definition)"),
    S("_wall_search_counts", "policy_observation", FLOOR,
      "policy_observation: wall search counts (no comment at its definition)"),
    S("_weapon_block_streak", "policy_observation", LIFE,
      "Consecutive in-town decisions spent wielding only a digging tool (no combat weapon)."),
    S("_yeek_conquest_processed", "policy_observation", VISIT,
      "policy_observation: yeek conquest processed (no comment at its definition)"),
    S("_yeek_victory_loot", "policy_observation", VISIT,
      "policy_observation: yeek victory loot (no comment at its definition)"),
    # policy_opening
    S("_fixed_quest_readiness", "policy_opening", LIFE,
      "policy_opening: fixed quest readiness (no comment at its definition)"),
    S("_opening_q1_failure", "policy_opening", LIFE,
      "policy_opening: opening q1 failure (no comment at its definition)"),
    S("_opening_q1_funding", "policy_opening", LIFE,
      "policy_opening: opening q1 funding (no comment at its definition)"),
    S("_opening_q1_funding_left", "policy_opening", LIFE,
      "the opening Q1 income run has left town (set by policy_fundraising._fundraising_key, "
      "cleared by _opening_q1_town_key; no reader in src, record only)"),
    S("_opening_q1_kit_bought", "policy_opening", LIFE,
      "policy_opening: opening q1 kit bought (no comment at its definition)"),
    S("_opening_q1_positions", "policy_opening", LIFE,
      "boards stood per cell since the Q1 town progress (_opening_q1_progress) last changed "
      "(_opening_q1_route_stalled, STORE_STUCK_LIMIT)"),
    S("_opening_q1_released", "policy_opening", LIFE,
      "policy_opening: why the Q34 -> kit -> Q1 route released this character to the ordinary "
      "town (a Q1 requirement it cannot meet with the money at hand, or another quest at the "
      "head; never the Magic-Eater); None while the route owns the town"),
    S("_opening_q1_progress", "policy_opening", LIFE,
      "policy_opening: opening q1 progress (no comment at its definition)"),
    S("_opening_q1_shelves", "policy_opening", LIFE,
      "policy_opening: opening q1 shelves (no comment at its definition)"),
    S("_quest_carry_lowered", "policy_opening", LIFE,
      "policy_opening: quest carry lowered (no comment at its definition)"),
    # policy_quest
    S("_fixed_quest_reward_pending", "policy_quest", LIFE,
      "policy_quest: fixed quest reward pending (no comment at its definition)"),
    S("_fixed_quest_speed_attempted", "policy_quest", LIFE,
      "policy_quest: fixed quest speed attempted (no comment at its definition)"),
    S("_q2_ammo_recovery_floor", "policy_quest", LIFE,
      "policy_quest: q2 ammo recovery floor (no comment at its definition)"),
    S("_q2_blue_recovery_complete", "policy_quest", FLOOR,
      "policy_quest: q2 blue recovery complete (no comment at its definition)"),
    S("_q2_breach_attempts", "policy_quest", FLOOR,
      "policy_quest: q2 breach attempts (no comment at its definition)"),
    S("_q2_breach_complete", "policy_quest", FLOOR,
      "policy_quest: q2 breach complete (no comment at its definition)"),
    S("_q2_breeder_last_seen", "policy_quest", FLOOR,
      "policy_quest: q2 breeder last seen (no comment at its definition)"),
    S("_q2_breeder_last_seen_floor", "policy_quest", FLOOR,
      "policy_quest: q2 breeder last seen floor (no comment at its definition)"),
    S("_q2_cleared_races", "policy_quest", FLOOR,
      "policy_quest: q2 cleared races (no comment at its definition)"),
    S("_q2_final_patrol_target", "policy_quest", FLOOR,
      "policy_quest: q2 final patrol target (no comment at its definition)"),
    S("_q2_final_patrol_visited", "policy_quest", FLOOR,
      "policy_quest: q2 final patrol visited (no comment at its definition)"),
    S("_q2_phase_last_move", "policy_quest", FLOOR,
      "policy_quest: q2 phase last move (no comment at its definition)"),
    S("_q2_phase_light_attempted", "policy_quest", FLOOR,
      "policy_quest: q2 phase light attempted (no comment at its definition)"),
    S("_q2_phase_route_targets", "policy_quest", FLOOR,
      "policy_quest: q2 phase route targets (no comment at its definition)"),
    S("_q2_phase_visited_goals", "policy_quest", FLOOR,
      "policy_quest: q2 phase visited goals (no comment at its definition)"),
    S("_q2_residual_surveyed_races", "policy_quest", FLOOR,
      "policy_quest: q2 residual surveyed races (no comment at its definition)"),
    S("_q34_final_door_attempts", "policy_quest", LIFE,
      "policy_quest: q34 final door attempts (no comment at its definition)"),
    S("_q34_opening_door_attempts", "policy_quest", LIFE,
      "policy_quest: q34 opening door attempts (no comment at its definition)"),
    S("_quest_navigators", "policy_quest", LIFE,
      "policy_quest: quest navigators (no comment at its definition)"),
    S("_quest_strategy_defeated_never_move", "policy_quest", LIFE,
      "policy_quest: quest strategy defeated never move (no comment at its definition)"),
    S("_quest_strategy_pending_recovery", "policy_quest", LIFE,
      "policy_quest: quest strategy pending recovery (no comment at its definition)"),
    S("_quest_strategy_recovery_claims", "policy_quest", LIFE,
      "policy_quest: quest strategy recovery claims (no comment at its definition)"),
    S("_quest_strategy_recovery_pickup_prepared", "policy_quest", LIFE,
      "policy_quest: quest strategy recovery pickup prepared (no comment at its definition)"),
    S("_quest_strategy_recovery_pickup_prepared_key", "policy_quest", LIFE,
      "policy_quest: quest strategy recovery pickup prepared key (no comment at its definition)"),
    S("_quest_strategy_surveyed_placements", "policy_quest", LIFE,
      "policy_quest: quest strategy surveyed placements (no comment at its definition)"),
    S("_quest_strategy_throw_exp", "policy_quest", LIFE,
      "policy_quest: quest strategy throw exp (no comment at its definition)"),
    S("_quest_strategy_visible_target_names", "policy_quest", LIFE,
      "policy_quest: quest strategy visible target names (no comment at its definition)"),
    S("_town_travel_rumor_pending", "policy_quest", LIFE,
      "Inn travel only lists towns marked as visited by the game."),
    S("_unique_combat_committed_race_id", "policy_quest", LIFE,
      "policy_quest: unique combat committed race id (no comment at its definition)"),
    S("_unique_speed_attempted", "policy_quest", LIFE,
      "policy_quest: unique speed attempted (no comment at its definition)"),
    S("_unique_speed_baseline", "policy_quest", LIFE,
      "policy_quest: unique speed baseline (no comment at its definition)"),
    S("_unique_speed_race_id", "policy_quest", LIFE,
      "Speed-potion state for the currently engaged unique."),
    S("_unique_speed_was_active", "policy_quest", LIFE,
      "policy_quest: unique speed was active (no comment at its definition)"),
    S("last_reason", "policy_quest", LIFE,
      "policy_quest: last reason (no comment at its definition)"),
    # policy_shop
    S("_cross_town_shopping_funds", "policy_shop", LIFE,
      "policy_shop: cross town shopping funds (no comment at its definition)"),
    S("_cross_town_funds_set_epoch", "policy_shop", LIFE,
      "The town visit (its epoch) whose cross-town trip opened the fundraising set for its gold; "
      "the set opens once a visit (_cross_town_funds_short)."),
    S("_fundraising_affordable_food_seen", "policy_shop", LIFE,
      "policy_shop: fundraising affordable food seen (no comment at its definition)"),
    S("_home_digger_seen_pages", "policy_shop", VISIT,
      "policy_shop: home digger seen pages (no comment at its definition)"),
    S("_home_identify_staff_sale_pending", "policy_shop", VISIT,
      "True only while a charged Identify staff withdrawn from Home is being carried to the Magic shop for sale."),
    S("_home_identify_staff_sold_this_magic_visit", "policy_shop", VISIT,
      "policy_shop: home identify staff sold this magic visit (no comment at its definition)"),
    S("_home_latch_history", "policy_shop", LIFE,
      "policy_shop: home latch history (no comment at its definition)"),
    S("_home_procurement_fallthrough", "policy_shop", LIFE,
      "policy_shop: home procurement fallthrough (no comment at its definition)"),
    S("_home_procurement_fallthrough_equivalence", "policy_shop", LIFE,
      "policy_shop: home procurement fallthrough equivalence (no comment at its definition)"),
    S("_mana_survival_device_price", "policy_shop", LIFE,
      "policy_shop: mana survival device price (no comment at its definition)"),
    S("_shop_approach_previous_origin", "policy_shop", VISIT,
      "policy_shop: shop approach previous origin (no comment at its definition)"),
    S("_shop_approach_stuck_count", "policy_shop", VISIT,
      "oscillating-approach turns without arriving"),
    S("_shop_approach_stuck_store", "policy_shop", VISIT,
      "policy_shop: shop approach stuck store (no comment at its definition)"),
    S("_shop_observation", "policy_shop", LIFE,
      "Latest authoritative normal-shop page, consumed only while outside."),
    S("_shop_selection_commits", "policy_shop", LIFE,
      "policy_shop: shop selection commits (no comment at its definition)"),
    S("_shop_selector_diagnostics", "policy_shop", LIFE,
      "Diagnostic only: evidence from the latest in-store selector pass."),
    S("_shopping_approach_goal", "policy_shop", LIFE,
      "policy_shop: shopping approach goal (no comment at its definition)"),
    S("_shopping_approach_store_type", "policy_shop", LIFE,
      "policy_shop: shopping approach store type (no comment at its definition)"),
    S("_store_entrance_step_off", "policy_shop", LIFE,
      "policy_shop: store entrance step off (no comment at its definition)"),
    S("_store_entry_wait_key", "policy_shop", LIFE,
      "policy_shop: store entry wait key (no comment at its definition)"),
    S("_terminal_store_sale", "policy_shop", LIFE,
      "policy_shop: terminal store sale (no comment at its definition)"),
    S("_town_plan_projection_telemetry", "policy_shop", LIFE,
      "policy_shop: town plan projection telemetry (no comment at its definition)"),
    # policy_supply
    S("_home_procurement_approach_state", "policy_supply", LIFE,
      "policy_supply: home procurement approach state (no comment at its definition)"),
    S("_unseen_choke_position", "policy_supply", LIFE,
      "policy_supply: unseen choke position (no comment at its definition)"),
    S("_unseen_choke_started_turn", "policy_supply", LIFE,
      "policy_supply: unseen choke started turn (no comment at its definition)"),
    S("_unseen_retreat_blind_only", "policy_supply", LIFE,
      "policy_supply: unseen retreat blind only (no comment at its definition)"),
    S("_unseen_retreat_loss", "policy_supply", LIFE,
      "The largest unseen loss since the unseen retreat armed (a monster in view that covers it ends the retreat)."),
    S("_unseen_retreat_target", "policy_supply", LIFE,
      "policy_supply: unseen retreat target (no comment at its definition)"),
    S("_wilderness_edge_last_position", "policy_supply", LIFE,
      "policy_supply: wilderness edge last position (no comment at its definition)"),
    S("_wilderness_edge_tries", "policy_supply", LIFE,
      "policy_supply: wilderness edge tries (no comment at its definition)"),
    S("_wilderness_global_refused", "policy_supply", LIFE,
      "_pending_recall_dungeon_id lives in town_visit.FloorHolds (stage 3-2b)."),
    # policy_town
    S("_cross_town_shopping", "policy_town", VISIT,
      "policy_town: the supplier circuit of the town stay (its towns, the tried ones, the leg "
      "chosen); the first town board after a dungeon forgets it once every town is tried "
      "(policy_observation, 2026-12-28)"),
    S("_decision_claim_needs", "policy_town", DECISION,
      "(decision_sequence, board, needs) of the last claims evaluation."),
    S("_device_identify_fail_streak", "policy_town", VISIT,
      "policy_town: device identify fail streak (no comment at its definition)"),
    S("_device_identify_watch", "policy_town", VISIT,
      "Town device identification uses the same staff/scroll flow;"),
    S("_dungeon_recall_issue_watch", "policy_town", LIFE,
      "floor, command turn, and pre-read stack count."),
    S("_home_active_from_batch", "policy_town", VISIT,
      "policy_town: home active from batch (no comment at its definition)"),
    S("_identification_need", "policy_town", LIFE,
      "policy_town: identification need (no comment at its definition)"),
    S("_outpost_fare_recovering", "policy_town", LIFE,
      "policy_town: outpost fare recovering (no comment at its definition)"),
    S("_outpost_fare_dive", "policy_town", LIFE,
      "policy_town: the Outpost fare recovery handed the way home to the fundraising dive "
      "(no legal sale funded it); cleared at the Outpost or when the fare is in the purse"),
    S("_outpost_fare_sale_prices", "policy_town", LIFE,
      "policy_town: outpost fare sale prices (no comment at its definition)"),
    S("_supply_stockout_gold_target", "policy_town", LIFE,
      "policy_town: supply stockout gold target (no comment at its definition)"),
    S("_terminal_blocked_recall", "policy_town", LIFE,
      "policy_town: terminal blocked recall (no comment at its definition)"),
    S("_terminal_town_recall_read", "policy_town", LIFE,
      "policy_town: terminal town recall read (no comment at its definition)"),
    S("_terminal_town_travel", "policy_town", LIFE,
      "policy_town: terminal town travel (no comment at its definition)"),
    S("_town_blocked_reason", "policy_town", FLOOR,
      "policy_town: town blocked reason (no comment at its definition)"),
    S("_town_claim_categories", "policy_town", LIFE,
      "policy_town: town claim categories (no comment at its definition)"),
    S("_town_emitted_entrances", "policy_town", LIFE,
      "policy_town: town emitted entrances (no comment at its definition)"),
    S("_town_entrance_cache", "policy_town", LIFE,
      "policy_town: town entrance cache (no comment at its definition)"),
    S("_town_fact_region", "policy_town", LIFE,
      "Region-local town facts are updated from emitted cells."),
    S("_town_fact_snapshot", "policy_town", LIFE,
      "policy_town: town fact snapshot (no comment at its definition)", saved=False),
    S("_town_hunt_commit", "policy_town", LIFE,
      "(index, race) of the town monster the hunt walks to (class default None); read only "
      "while _town_hunt_target is set, so every release of the hunt cell ends it"),
    S("_town_hunters", "town_hostile_avoid", LIFE,
      "(town visit epoch, {monster index: (race, last distance, hunting)}) of the unbeatable "
      "town hostiles seen this visit; another visit's epoch reads as empty"),
    S("_town_inn_accounting", "policy_town", LIFE,
      "policy_town: town inn accounting (no comment at its definition)", saved=False),
    S("_town_map", "policy_town", LIFE,
      "A pre-loaded static town layout (lib/edit/towns) the bot may know in advance, like a returning player — used to route across a dark town to a..."),
    S("_town_need_evaluation_candidates", "policy_town", LIFE,
      "policy_town: town need evaluation candidates (no comment at its definition)"),
    S("_town_need_evaluation_snapshot", "policy_town", LIFE,
      "policy_town: town need evaluation snapshot (no comment at its definition)"),
    S("_town_need_specs", "policy_town", LIFE,
      "policy_town: town need specs (no comment at its definition)", saved=False),
    S("_town_progress_command_pending", "policy_town", LIFE,
      "policy_town: town progress command pending (no comment at its definition)"),
    S("_town_progress_command_window", "policy_town", LIFE,
      "policy_town: town progress command window (no comment at its definition)"),
    S("_town_progress_fingerprint_history", "policy_town", LIFE,
      "Result-level progress is measured across decisions, not inferred from one step alone."),
    S("_town_progress_invariant_defect", "policy_town", DECISION,
      "Result-level town procurement invariant."),
    S("_town_progress_last_command", "policy_town", LIFE,
      "policy_town: town progress last command (no comment at its definition)"),
    S("_town_progress_last_fingerprint", "policy_town", LIFE,
      "policy_town: town progress last fingerprint (no comment at its definition)"),
    S("_town_recall_issue_rod", "policy_town", LIFE,
      "destination, command turn, and pre-read stack count."),
    S("_town_store_positions", "policy_town", LIFE,
      "policy_town: town store positions (no comment at its definition)"),
    S("_town_visit_entrances", "policy_town", LIFE,
      "Shape metadata can flicker between interleaved surface snapshots."),
    # proven_stops
    S("_proven_stops", "proven_stops", FLOOR,
      "The unknown grids the player's silent casts proved closed to its projection, the silent casts "
      "counted toward the next proof and the cast just sent (n1-b life-476, 2026-12-30).",
      destruction=True),
    # purchase_source_journal
    S("_purchase_source_branch", "purchase_source_journal", LIFE,
      "Record only: the branch the last _next_purchase answered from (legacy order, an errand), read by _shop_purchase_key for the purchase-source journal (review 2026-11-23 (b)-6)."),
    # q2_kill_credit
    S("_q2_kill_credit", "q2_kill_credit", LIFE,
      "q2_kill_credit: q2 kill credit (no comment at its definition)"),
    # q2_tower_recharge
    S("_q2_tower_recharge", "q2_tower_recharge", LIFE,
      "q2_tower_recharge: q2 tower recharge (no comment at its definition)"),
    # q34_recharge
    S("_q34_recharge_attempted", "q34_recharge", LIFE,
      "q34_recharge: q34 recharge attempted (no comment at its definition)"),
    S("_q34_recharge_pending", "q34_recharge", LIFE,
      "q34_recharge: q34 recharge pending (no comment at its definition)"),
    # quest_absorbed_attack (n1-b life-434, 2026-12-07)
    S("_final_target_recharge_rests", "quest_absorbed_attack", LIFE,
      "the counted rests before a plan's final target, per floor (final_target_recharge_key)"),
    # quest_attempt_ledger
    S("_quest_outcome_statuses", "quest_attempt_ledger", LIFE,
      "the fixed quests' statuses and the quest floor last seen, to write a row on each change"),
    # quest_entry_supply
    S("_quest_entry_supplies", "quest_entry_supply", LIFE,
      "(floor key, {supply: count}) of the fixed quest floor's first board: the counts it was "
      "entered with, so an in-quest supply floor counts only what the quest spent (2026-11-27)"),
    # quest_value
    S("_quest_value_verdicts", "quest_value", LIFE,
      "the last verdict of each quest asked (take, why, needs, binding), the decision log's view"),
    # quest_opening_readiness
    S("_q34_opening_released", "quest_opening_readiness", LIFE,
      "quest_opening_readiness: why the Q34-first opening released this character to the "
      "ordinary town (an acceptance requirement it cannot buy); None while it owns the town"),
    # quest_sweep_record
    S("_sweep_kill_record", "quest_sweep_record", LIFE,
      "the room sweep's kills last written to the restart record"),
    S("_sweep_kill_record_read", "quest_sweep_record", LIFE,
      "the restart record was read by this process's first decision"),
    S("_sweep_kills_restored", "quest_sweep_record", LIFE,
      "(floor key, kills, board) the restart record restores into the floor's navigator"),
    # map_memory_record
    S("_map_memory_record", "map_memory_record", LIFE,
      "(the map memory's mark last written to the restart record, decisions changed since) (a write cache)"),
    S("_map_memory_record_read", "map_memory_record", LIFE,
      "the restart record was read by this process's first region"),
    # quest_plan_record
    S("_quest_plan_record", "quest_plan_record", LIFE,
      "the digest of the floor plans' state last written to the restart record (a write cache)"),
    S("_quest_plan_record_read", "quest_plan_record", LIFE,
      "the restart record was read by this process's first observation"),
    # quest25_battle_record
    S("_q25_battle_record", "quest25_battle_record", LIFE,
      "quest25_battle_record: q25 battle record (no comment at its definition)"),
    S("_q25_battle_record_read", "quest25_battle_record", LIFE,
      "quest25_battle_record: q25 battle record read (no comment at its definition)"),
    S("_q25_battle_restored", "quest25_battle_record", LIFE,
      "quest25_battle_record: q25 battle restored (no comment at its definition)"),
    # quest_supply_gate
    S("_quest_supply_admitted", "quest_supply_gate", VISIT,
      "untaken quests whose other conditions were met this town visit (keyed by the visit "
      "epoch): their supplies are bought and carried (owner 2026-11-19 条件がそろってから買う)"),
    # quest_sweep_target
    S("_quest_sweep_engage_commit", "quest_sweep_target", FLOOR,
      "quest_sweep_target.COMMIT_ATTRIBUTE"),
    S("_quest_hold_threats", "quest_sweep_target", FLOOR,
      "quest_sweep_target.HOLD_ATTRIBUTE: the enemies the fixed-quest hold's verdict is kept for"),
    S("_quest_hold_served", "quest_sweep_target", FLOOR,
      "quest_sweep_target.SERVED_ATTRIBUTE: the enemies the fixed-quest hold waited out (quest_hold_owner)"),
    # quest_sweep_repeat
    S("_quest_sweep_repeat", "quest_sweep_repeat", FLOOR,
      "quest_sweep_repeat.ATTRIBUTE: the placement sweep's repeat boards with nothing new, and its end on the floor"),
    # quest_supply_leave
    S("_quest_supply_leave", "quest_supply_leave", FLOOR,
      "quest_supply_leave.ATTRIBUTE: the quest floor given up once its Healing and teleports were spent, or its Healing on an 即死 board"),
    # quest_target_search
    S("_quest_target_search", "quest_target_search", LIFE,
      "quest_target_search: the target search of this floor; a *Destruction* drops only its proof of a closed region.", destruction=True),
    # recall_wait_reach
    S("_recall_wait_clock", "recall_wait_reach", FLOOR,
      "the running Recall countdown's read turn and the last board, for the wait's reach"),
    # recall_wait_unknown_path
    S("_recall_wait_unknown_step", "recall_wait_unknown_path", FLOOR,
      "(floor_key, game turn, cell stood on, unknown cell stepped into) of the 50F+ recall wait's last step over an unknown cell: a bump that left it unknown marks it blocked (owner 2026-11-23)."),
    # recall_wait_teleport
    S("_recall_wait_unseen_landed", "recall_wait_teleport", FLOOR,
      "(floor key, game turn) of the last *Destruction* seen to land on the floor visit: the unseen pressure's hits before it are answered (supervisor 2026-12-03)"),
    S("_recall_wait_teleport_busy", "recall_wait_teleport", LIFE,
      "the predicate is being computed (re-entry)"),
    S("_recall_wait_teleport_withheld", "recall_wait_teleport", LIFE,
      "the turn the finders held the teleport back on"),
    S("_recall_wait_unseen_sum", "recall_wait_teleport", LIFE,
      "the turn the big unseen hit held only on the summed standing hits (coordinator 2026-12-19): the decision record's branch"),
    S("_recall_wait_remembered_t1", "recall_wait_teleport", LIFE,
      "the turn the teleport was offered only for a remembered T1 reaching the HP (supervisor 2026-12-20): the decision record's branch"),
    # retreat_enclosure
    S("_enclosure_teleport_read", "retreat_enclosure", FLOOR,
      "(floor, turn) of this floor's latest Teleportation here"),
    # retreat_veto_life
    S("_retreat_veto_life", "retreat_veto_life", FLOOR,
      "retreat_veto_life: retreat veto life (no comment at its definition)", destruction=True),
    # return_start
    S("_last_return_trigger", "return_start", LIFE,
      "why the last town return began"),
    S("_return_trigger_decision", "return_start", LIFE,
      "the decision sequence set_trigger last recorded a trigger on (2026-12-01)"),
    S("_return_trigger_unnamed", "return_start", DECISION,
      "the decision sequence a return began on with no trigger: settle names it (2026-12-01)"),
    # sealed_loot
    S("_sealed_loot_mapped", "sealed_loot", FLOOR,
      "(floor_key, loot grids an enclosure was mapped for) of this floor visit (owner 2026-11-18)"),
    S("_sealed_loot_trap_device_uses", "sealed_loot", LIFE,
      "sealed_loot: sealed loot trap device uses (no comment at its definition)"),
    # sellable_artifacts
    S("_artifact_drop_memory", "sellable_artifacts", FLOOR,
      "{cells a named artifact was dropped on this floor visit (the town's included), the posted "
      "drop awaiting its board, the town walk's steps to a drop cell} (owner 2026-11-20 「捨てて帰還すること」)"),
    # sealed_pocket
    S("_destroyed_circle_teleport", "sealed_pocket", FLOOR,
      "((floor, circles), turn) of the last read"),
    S("_sealed_pocket_memory", "sealed_pocket", FLOOR,
      "sealed_pocket: sealed pocket memory (no comment at its definition)"),
    # sent_away_t1
    S("_sent_away_t1", "sent_away_t1", LIFE,
      "sent_away_t1: sent away t1 (no comment at its definition)", destruction=True),
    # spare_gear
    S("_spare_gear_taken", "spare_gear", LIFE,
      "Per town visit: (visit epoch, signatures of gear Home takes brought out, signatures Home was re-armed for)."),
    # speed_dose
    S("_speed_dose_memory", "speed_dose", FLOOR,
      "speed_dose: speed dose memory (no comment at its definition)"),
    # stationary_bounds
    S("_stationary_bound_episode", "stationary_bounds", LIFE,
      "the running hold episode of a bounded stationary wait: (reason, floor, cell, start turn, "
      "decisions, last decision sequence, hp, mp); cleared by any other decision"),
    # status_cure
    S("_blind_attacker_floor", "status_cure", FLOOR,
      "floor whose unseen attacker no kill has followed"),
    S("_blind_cure_futile_blow", "status_cure", LIFE,
      "the blow text that re-blinded it, if named"),
    S("_blind_cure_futile_floor", "status_cure", FLOOR,
      "floor whose current blindness is not cured"),
    S("_blind_cure_turn", "status_cure", FLOOR,
      "(floor, turn) of the last blindness cure"),
    S("_confusion_cure_turn", "status_cure", FLOOR,
      "(floor, turn) of the last confusion cure"),
    S("_confusion_relapse_floor", "status_cure", FLOOR,
      "floor whose confusion came back after a cure"),
    S("_confusion_relapse_count", "status_cure", FLOOR,
      "(floor, count) of the confusion cures undone beside a faster confuser on that floor"),
    S("_poison_estimate", "status_cure", LIFE,
      "(estimated poison timer, game turn of the estimate) while poisoned; None when not"),
    S("_short_blind_onset", "status_cure", FLOOR,
      "(floor, turn) of a light/darkness blindness"),
    # summon_response
    S("_summon_response_memory", "summon_response", FLOOR,
      "summon_response: summon response memory (no comment at its definition)", destruction=True),
    # summoner_wait
    S("_immobile_summoner_memory", "summoner_wait", FLOOR,
      "summoner_wait: immobile summoner memory (no comment at its definition)", destruction=True),
    S("_detected_hold_outwaited", "summoner_wait", FLOOR,
      "The detected hostiles an expired choke hold waited out on this floor visit: they arm no later detected-pack wait.",
      destruction=True),
    S("_summoner_wait", "summoner_wait", FLOOR,
      "summoner_wait: summoner wait (no comment at its definition)"),
    # surplus_artifact_sale
    S("_surplus_artifact_release", "surplus_artifact_sale", VISIT,
      "(town visit epoch, item signature, cause) of the carried artifact the free-strategy slots' "
      "full-Home sale released this visit (coordinator 2026-12-12)"),
    S("_surplus_artifact_releases", "surplus_artifact_sale", VISIT,
      "(town visit epoch, [record, ...]) of this visit's surplus artifact releases: the cause, the "
      "ware, its value and the pack and load it was released at"),
    # survival_preemption
    S("_decision_survival_preempted", "survival_preemption", DECISION,
      "survival_preemption: decision survival preempted (no comment at its definition)"),
    # threat_tier_memory
    S("_threat_tier_memory", "threat_tier_memory", FLOOR,
      "The threat tiers' decided side per monster for this floor visit (owner 2026-11-08 「境に余裕を持たせる」, threat_tiers.decided);", destruction=True),
    # threat_projection
    S("_unseen_pressure", "threat_projection", FLOOR,
      "the attributable unseen hits of the floor visit (game turn, cell, loss) that stand as a threat for PRESSURE_PLAYER_TURNS player turns (supervisor 2026-12-03, n1-c life-228 94F)"),
    # wall_digger_sound
    S("_wall_digger_sound", "wall_digger_sound", FLOOR,
      "(floor key, game turn) of the floor visit's latest board with the game's wall-digging sound on 50F+: the full detection and the haste upkeep read it (coordinator 2026-12-19, n1-b life-461 88F)."),
    # threat_tiers
    S("_sensed_approach_memory", "threat_tiers", FLOOR,
      "n1-b life-377 (Angband 80F, 2026-11-12 11:24, loop-detected): the ヴェノム・ワーム detected by telepathy 18 cells off was approached by the walk toward...", destruction=True),
    # town_arbiter
    S("_store_visit", "town_arbiter", LIFE,
      "town_arbiter: store visit (no comment at its definition)"),
    S("_store_visit_last_closed", "town_arbiter", LIFE,
      "town_arbiter: store visit last closed (no comment at its definition)"),
    S("_store_visit_pending_goal", "town_arbiter", LIFE,
      "town_arbiter: store visit pending goal (no comment at its definition)"),
    S("_town_blocked_reason_value", "town_arbiter", LIFE,
      "town_arbiter: town blocked reason value (no comment at its definition)"),
    # town_end_mining
    S("_town_end_mining_cycle", "town_end_mining", LIFE,
      "The town end's mining cycle for unmet departure conditions (town_end_mining) and its record beside the decision log."),
    # unwieldable_digger
    S("_unwieldable_digger_runs", "unwieldable_digger", LIFE,
      "Consecutive 1F mining runs that left their floor without the digger in hand; at "
      "RUN_LIMIT no mining set opens and the open one ends on the return (refuses); a run that "
      "wears its digger or a dive floor sets it back to 0 (n1-b life-435 2026-12-07)."),
    # town_pack_budget
    S("_town_pile_memory", "town_pack_budget", FLOOR,
      "the town piles seen on this visit and their pack slots, until the cell is seen empty, so "
      "the floor-step budget does not depend on view (n1-a life-550 2026-12-16)"),
    # town_pack_headroom
    S("_pack_headroom_visit", "town_pack_headroom", LIFE,
      "town_pack_headroom: pack headroom visit (no comment at its definition)"),
    # town_terminal
    S("_terminal_admission_memo", "town_terminal", LIFE,
      "Terminal admission (town_terminal): the per-decision verdict memo and the admission rows of the current decision."),
    # town_visit
    S("_floor_holds", "town_visit", LIFE,
      "the FloorHolds container (town_visit.floor_holds): released on every board of another "
      "floor; its fields are the FLOOR_HOLD_LEGACY_NAMES columns of this registry"),
    S("_town_holds", "town_visit", LIFE,
      "the TownHolds container (town_visit.town_holds): released on leaving the floor or a town "
      "change; its fields are the HOLD_LEGACY_NAMES columns of this registry"),
    # trap_warning
    S("_trap_warning_cells", "trap_warning", FLOOR,
      "Grids warned for a trap, with the searches spent on each (this floor;"),
    # tunnel_feasibility
    S("_tunnel_attempt_memory", "tunnel_feasibility", FLOOR,
      "tunnel_feasibility: tunnel attempt memory (no comment at its definition)"),
    # wand_tower_recharge
    S("_wand_recharge_stay", "wand_tower_recharge", LIFE,
      "wand_tower_recharge: wand recharge stay (no comment at its definition)"),
    S("_wand_recharge_abandoned", "wand_tower_recharge", LIFE,
      "wand_tower_recharge: (the short items' names and charges, the gold) of the last trip that came back without the recharge, or None: a new trip starts only when one of them changed (supervisor 2026-12-20, town-errand-trips-1220)."),
    # warning_cell_record
    S("_warning_cell_record", "warning_cell_record", LIFE,
      "warning_cell_record: warning cell record (no comment at its definition)"),
    S("_warning_cell_record_read", "warning_cell_record", LIFE,
      "warning_cell_record: warning cell record read (no comment at its definition)"),
    # slot_lending
    S("_slot_lending", "slot_lending", LIFE,
      "slot_lending: the recorded lendings {slot: borrower} of the temporary swaps a board does "
      "not tell (the Zul trip's ring slot): each slot returns to the target loadout's piece "
      "(equipment review E5, owner 2026-11-22 Q6), nothing displaced is remembered"),
    # meal
    S("_meal", "meal", LIFE,
      "meal: the ordinary eater's meal under way (started hungry, the nutrition eaten so far, "
      "the pack's food value and turn of the last board; supervisor 2026-12-03)"),
    # zul_trip
    S("_zul_trip", "zul_trip", LIFE,
      "zul_trip: zul trip (no comment at its definition)"),
)

BY_NAME = {row.name: row for row in REGISTRY}


# --- The town visit's forwarded names (review 2026-11-18 S4) ---------------------------------
#
# ``town_visit``'s tables are rows of this registry, read from there and not copied here: each
# former policy attribute forwards to a field of one container (a property of the mixin
# ``TownVisitAttributes``), so its lifetime is its container's.  ``scripts/state_registry_lint.py``
# reads them as declared names and fails when one is also a ``REGISTRY`` row.
TOWN_VISIT_TABLES = (
    # (table in town_visit, container attribute, lifetime of the container's fields)
    ("LEGACY_NAMES", "_town_visit", VISIT),  # TownVisit.begin on a fresh town visit
    ("HOLD_LEGACY_NAMES", "_town_holds", FLOOR),  # TownHolds.release: floor or town change
    ("FLOOR_HOLD_LEGACY_NAMES", "_floor_holds", FLOOR),  # FloorHolds.release: another floor
)


def town_visit_columns() -> tuple:
    """((State, container, field), ...): the town visit's forwarded names as registry rows."""
    from hengbot import town_visit

    rows = []
    for table, container, lifetime in TOWN_VISIT_TABLES:
        for name, field in getattr(town_visit, table).items():
            rows.append((State(name, "town_visit", lifetime,
                               f"forwarded to {container}.{field} (town_visit.{table})"),
                         container, field))
    return tuple(rows)


# --- The "reset by" column (review 2026-11-18 S4) --------------------------------------------
#
# A counter-like entry (its name matches ``COUNTER_NAME``: an attempt, count, retry, streak,
# budget, deadline...) says where the source resets it today, so "who resets it, when" is
# written down beside its lifetime.  Data only, transcribed from the source:
#
# - ``sites``: every ``module.function`` that writes it back to an empty value (``None``, ``0``,
#   a number, ``False``, an empty container, ``del``, ``.clear()``, ``__dict__.pop``; the lint's
#   ``reset_sites`` says exactly which writes count).  ``__init__`` (the first value) is no reset;
#   ``floor_visit_memory.forget`` is the floor change of every ``VISIT_MEMORIES`` row.
# - ``note``: what the sites do not say: a reset the lint does not see (a value stamped with its
#   floor or visit and read only on that one, an entry dropped by key), or that nothing resets it.
#
# ``scripts/state_registry_lint.py`` fails when a counter-like entry has no row here, when a
# reset site of the source is not listed, and when a listed site resets nothing or is gone.  A
# new reset of a counter: add its site here.
COUNTER_NAME = re.compile(
    r"attempt|count|tries|retry|streak|failures|failed|strikes|budget|deadline|_turns|_boards"
    r"|rounds")


@dataclass(frozen=True)
class Reset:
    sites: tuple[str, ...] = ()
    note: str = ""


RESET_BY = {
    "_guardian_climb_attempts": Reset(note=(
        "guardian_landing.plan writes 'planned'; guardian_landing.observe_climb rewrites it every "
        "board: the first town board back ends an attempt (failed, or dropped once the dungeon is "
        "no longer pinned), a dive elsewhere drops the other dungeons' entries, None when empty"
    )),
    "_anaguma_retry": Reset(("floor_visit_memory.forget",)),
    "_breeder_engagement_start_count": Reset(("breeder_stalemate.forget",)),
    "_cli_no_key_streak": Reset(("cli._run_follow",)),
    "_owner_retired_no_progress_count": Reset(("cli._observe_owner_retired_progress",)),
    "_departure_rescue_attempts": Reset(note=(
        "entries keyed by (town visit epoch, leaf, action); departure_rescues._attempted keeps "
        "only the current visit's entries when it writes (no whole reset)"
    )),
    "_me_device_list_boards": Reset(("me_power_success.forget_list_boards",)),
    "_confusion_relapse_count": Reset(("status_cure._observe_confusion", "floor_visit_memory.forget")),
    "_realm_spell_resume_attempts": Reset(note=(
        "per process; realm_spell_book.resume_read_key only adds reads, bounded by "
        "RESUME_READ_ATTEMPTS per book, and a book whose list arrived is no longer asked"
    )),
    "_me_power_resume_attempts": Reset(note=(
        "per process (a restarted process starts without it); me_powers_refresh.resume_read_key "
        "only adds reads, bounded by RESUME_READ_ATTEMPTS per kind, and a kind whose list arrived "
        "is no longer asked"
    )),
    "_acquire_store_visit_attempt": Reset(note=(
        "rewritten to a fresh record (a non-empty dict) in policy.choose_key, policy._choose_key "
        "and policy_shop._shopping_approach_step; never emptied"
    )),
    "_breeder_choke_attempt_ended_floor": Reset(("policy_observation._observe",)),
    "_choke_outcome_budgets": Reset((
        "policy._inherit_choke_outcome_budget",
        "policy_observation._observe",
    )),
    "_descent_block_countdown": Reset(("policy_observation._observe",)),
    "_equipment_mutation_counted_board": Reset(note=(
        "the board last counted, overwritten in policy._choose_key; never emptied after __init__ "
        "(the checkpoint leaves it out)"
    )),
    "_equipment_transaction_failed_items": Reset((
        "policy._retire_actionless_equipment_failure",
        "policy_observation._observe",
    )),
    "_escape_wait_budget_floor": Reset(("floor_visit_memory.forget",)),
    "_home_knowledge_scan_retries_remaining": Reset((
        "policy._choose_key",
        "policy_observation.observe_town_visit_epoch",
    )),
    "_launcher_enchant_attempted": Reset(("policy_observation._observe",)),
    "_look_floor_object_counts": Reset((
        "floor_identify.key",
        "policy._floor_item_identify_key",
        "policy_identification._full_pack_loot_triage_key",
    )),
    "_morivant_full_identify_attempted": Reset(note=(
        "a set that only grows for the life (policy._finish_morivant_full_identify adds)"
    )),
    "_nav_stall_count": Reset((
        "angband_finale_battle.pocket_key",
        "deep_detection_rod.key",
        "deep_teleport.livelock_key",
        "destruction_use._restart_progress_marks",
        "locked_doors.pick_key",
        "policy._update_navigation_progress",
        "policy_navigation._navigation_livelock_key",
        "policy_observation._observe",
        "quest_target_search._redetect_wait_key",
        "quest_target_search._walk_key",
        "sealed_pocket._spend_melt",
        "sealed_pocket.destroyed_leave_key",
    )),
    "_one_step_explore_failures": Reset(("policy_observation._observe",)),
    "_prev_inv_counts": Reset(note=(
        "replaced by the board's counts in policy._track_idle_items; never emptied"
    )),
    "_q34_sequence_door_attempts": Reset(note=(
        "per-door entries; policy_quest._quest_sequence_door_key drops a door's entry when the "
        "door is open (no whole reset)"
    )),
    "_quest_regen_zero_rounds": Reset(("policy._start_kill_quest_regeneration",)),
    "_rest_count": Reset(("policy._choose_key", "policy_observation._observe")),
    "_store_entry_failed_owner": Reset((
        "policy._choose_key",
        "policy_shop._next_required_store_type",
    )),
    "_stuck_escape_streak": Reset((
        "deep_teleport._recall_key",
        "deep_teleport.stuck_key",
        "ladder_idle.key",
        "policy._stuck_escape_key",
        "policy._town_idle_key",
        "policy_fundraising._leave_fundraising_floor",
        "policy_observation._observe",
        "policy_town._return_to_town_key",
        "sealed_pocket._last_recall_key",
        "sealed_pocket.destroyed_leave_key",
    )),
    "_escape_speed_attempted": Reset(("policy._choose_key", "policy_combat._flee_sustain_key")),
    "_ranged_target_attempts": Reset((
        "policy_combat._ranged_attack_key",
        "policy_quest._q2_ranged_core_key",
    )),
    "_ranged_target_macro_failures": Reset(("policy_combat._ranged_attack_key",)),
    "_summoner_counter_targets": Reset(("floor_visit_memory.forget",)),
    "_unseen_recall_damage_streak": Reset(("policy_combat._emergency_item",)),
    "_digger_wield_attempts": Reset((
        "policy_equipment._equipment_takeoff",
        "policy_equipment._equipment_wield",
        "policy_fundraising._fundraising_key",
        "policy_shop._restore_mining_combat_hand_key",
    )),
    "_equipment_atomic_withdraw_leave_count": Reset((
        "policy._set_equipment_transaction_session",
        "policy_equipment._equipment_transaction_home_key",
        "policy_home._atomic_home_withdraw_dispatch_key",
    )),
    "_mining_combat_contact_streak": Reset(("policy_fundraising._update_mining_combat_streaks",)),
    "_mining_stall_turns": Reset((
        "policy_fundraising._fundraising_key",
        "policy_fundraising._mining_closure_key",
        "policy_observation._observe",
    )),
    "_mining_threat_free_streak": Reset(("policy_fundraising._update_mining_combat_streaks",)),
    "_home_full_retry_deposits": Reset((
        "policy._observe_home_atomic_deposit_outside",
        "policy_home._defer_home_full_deposit",
        "policy_home._home_full_retry_key",
        "policy_home._release_home_full_relief_for_weight",
    )),
    "_home_junk_sweep_count": Reset(note=(
        "(town visit epoch, sweeps) stamped by policy_home._begin_home_junk_sweep and "
        "_end_home_junk_sweep; another visit's epoch reads as 0 (no whole reset)"
    )),
    "_home_scan_item_count": Reset((
        "policy._choose_key",
        "policy_home._invalidate_home_observation",
    )),
    "_home_star_remove_curse_count": Reset(("policy_home._invalidate_home_observation",)),
    "_chest_drop_chest_count": Reset((
        "policy_identification._clear_chest_drop",
        "policy_observation._observe",
    )),
    "_chest_phase_counts": Reset((
        "ladder_plan_approved_quest.key",
        "policy_identification._chest_processing_key",
        "policy_identification._record_chest_drop",
        "policy_identification._release_chest_left_by_jump",
        "policy_observation._observe",
    )),
    "_identify_fail_streak": Reset((
        "policy_equipment._town_equipped_identification_key",
        "policy_identification._absorbed_identify_key",
        "policy_identification._carried_identify_command",
        "policy_identification._identify_carried_item_key",
        "policy_observation._observe",
    )),
    "_door_attempts": Reset((
        "policy_navigation._forget_left_town_terrain",
        "policy_observation._observe",
    )),
    "_floor_trap_disarm_attempts": Reset(("policy_observation._observe",)),
    "_probe_counts": Reset(("policy_observation._observe",)),
    "_rejected_dig_attempts": Reset(("policy_navigation._step_toward",)),
    "_dark_goal_counts": Reset(("policy_observation._observe",)),
    "_fundraising_upstairs_door_attempts": Reset(("policy_observation._observe",)),
    "_q2_phase_step_failures": Reset(("policy_observation._observe",)),
    "_q2_speed_attempted": Reset(("policy_observation._observe",)),
    "_quest_light_attempted": Reset(("policy_observation._observe",)),
    "_quest_strategy_initial_hold_turns": Reset(("policy_observation._observe",)),
    "_quest_strategy_post_wave_light_attempted": Reset(("policy_observation._observe",)),
    "_quest_strategy_sweep_rounds": Reset(("policy_observation._observe",)),
    "_search_counts": Reset(("policy_observation._observe",)),
    "_stair_rejection_strikes": Reset(("policy_observation._observe",)),
    "_town_wander_streak": Reset(("policy_observation._observe", "policy_town._break_town_cycle")),
    "_unexplained_damage_streak": Reset(("policy_observation._observe",)),
    "_unexplained_damage_streak_loss": Reset(("policy_observation._observe",)),
    "_visit_counts": Reset(("policy_observation._observe",)),
    "_wall_search_counts": Reset(("policy_observation._observe",)),
    "_weapon_block_streak": Reset(("policy_observation._observe",)),
    "_fixed_quest_speed_attempted": Reset(("policy_observation._observe",)),
    "_q2_breach_attempts": Reset(("policy_observation._observe",)),
    "_q2_phase_light_attempted": Reset(("policy_observation._observe",)),
    "_q34_final_door_attempts": Reset(("policy_quest._quest_execute_key",)),
    "_q34_opening_door_attempts": Reset(("policy_quest._quest_execute_key",)),
    "_unique_speed_attempted": Reset(("policy_quest._unique_combat_consumable",)),
    "_shop_approach_stuck_count": Reset((
        "policy.choose_key",
        "policy_observation._observe",
        "policy_shop._settle_shopping_approach",
    )),
    "_wilderness_edge_tries": Reset(("policy_supply._wilderness_survival_key",)),
    "_device_identify_fail_streak": Reset((
        "policy_observation._observe",
        "policy_town._town_device_processing_key",
    )),
    "_town_inn_accounting": Reset((
        "policy_state.normalize_policy_state",
        "policy_town._town_inn_route_receipt",
    )),
    "_q34_recharge_attempted": Reset(note=(
        "a set of identities that only grows for the life (q34_recharge.recharge_decision adds)"
    )),
    "_tunnel_attempt_memory": Reset(("floor_visit_memory.forget", "tunnel_feasibility.observe")),
}


# --- The "restart" column (review 2026-11-25 N3, (a)-2) --------------------------------------
#
# What a bot restart (every deploy restarts every bot; a restart builds a fresh policy) does to
# each entry's value.  Data only, read from the source:
#
# - ``persisted-to-file``: a record beside the decision log (``runtime_paths``) carries it, and the
#   first board(s) of the new process read it back (each record has its own conditions: the same
#   floor, the same or a later game turn...).  ``record`` names the module that reads it back.
# - ``rebuilt-from-board``: the new process derives it again from the game's boards.
# - ``may-be-lost``: the new process starts without it.  ``record`` names the module whose source
#   says so (a record's own write cache or once-per-process mark, a plan state its record leaves
#   out on purpose).
# - ``unclassified``: not yet read.  Every row the column did not classify when it was added is in
#   ``scripts/state_registry_restart_baseline.json``; a row added after it, and a ``life`` or
#   ``floor`` row whose owner, lifetime, purpose or flags change, needs its classification here.
#
# The record modules' own tables of the names they carry are rows of this column too, read from
# there and not copied (``RESTART_RECORD_TABLES``).  ``scripts/state_registry_lint.py`` fails on a
# value that is none of the four, a row of no entry, a ``record`` that does not name the entry,
# and an entry that needs a classification and has none.
PERSISTED = "persisted-to-file"
REBUILT = "rebuilt-from-board"
MAY_BE_LOST = "may-be-lost"
UNCLASSIFIED = "unclassified"
RESTART_BEHAVIOURS = (PERSISTED, REBUILT, MAY_BE_LOST, UNCLASSIFIED)


@dataclass(frozen=True)
class Restart:
    behaviour: str
    record: str  # the module whose source says so
    note: str = ""


_ONCE = "the record's own once-per-process mark: a new process reads its record once"
_CACHE = "the record's own write cache: a new process writes its first record"

RESTART = {
    # policy_calibration ``_calibration_dump_answered`` (n1a-dump-loop-1227): the calibration that
    # dump gave belongs to its process too.
    "_calibration_answered_board": Restart(MAY_BE_LOST, "policy_calibration",
                                           "a new process asks for one dump more"),
    # policy_observation (n1-d life-025, 2026-12-27: the absorbed cast is watched too).
    "_teleport_read_watch": Restart(MAY_BE_LOST, "policy_observation",
                                    "one landing unwatched: the pending unseen hit it left behind "
                                    "is per process too"),
    # home_claim_settlement, toolless_set (n1b-fundraise-ascend-churn-1226).
    "_home_claim_settled": Restart(MAY_BE_LOST, "home_claim_settlement",
                                   "one more Home pass records it again"),
    "_fundraising_cause": Restart(MAY_BE_LOST, "fundraising_route",
                                  "read as a gold errand's set; a set that ends is asked again"),
    # restock_wait ``wait_ware``: read only with the wait it belongs to, which is per process too.
    "_town_restock_waiting_ware": Restart(MAY_BE_LOST, "restock_wait",
                                          "lost with its wait: a new process begins one again"),
    # anaguma ``_wall_passer_on_floor`` (n1c-248-anaguma-explore-loop-1223).
    "_anaguma_wall_passer_seen": Restart(MAY_BE_LOST, "anaguma",
                                         "the next board that shows the wall-passer reads it again"),
    "_absorbed_recall_label": Restart(MAY_BE_LOST, "relocation_means",
                                      "read once, by the decision after the cast"),
    # relocation_means ``casts_since_shown`` (n1c-246-enclosed-teleport-1222): counted against the
    # shown staff list, which is per process too; a restarted process reads the list again
    # (me_powers_refresh ``resume_read_key``) and counts from 0 against it.
    "_absorbed_teleport_casts": Restart(MAY_BE_LOST, "relocation_means",
                                        "the count restarts with the list read again"),
    # pack_full_room (n1a-550-packfull-live3-1222): lost on a restart, the same visit may sell up
    # to SALES_PER_VISIT once more.
    "_pack_full_room_asking": Restart(MAY_BE_LOST, "pack_full_room",
                                     "a guard set and cleared inside one question"),
    "_pack_full_room_visit_sales": Restart(MAY_BE_LOST, "pack_full_room",
                                          "up to SALES_PER_VISIT more sales in the same visit"),
    # home_identify_backlog ``room_work_key`` (n1a-550-home-full-1221): the town visit's bounded walks
    # back to the Home for the *Identify* backlog.  Lost on a restart, the next process may walk
    # back once more in the same visit; the take's admission and the pack budget still bound it.
    "_home_identify_room_epoch": Restart(MAY_BE_LOST, "home_identify_backlog",
                                         "one more walk back to the Home in the same visit"),
    "_home_star_identify_seen": Restart(MAY_BE_LOST, "home_identify_backlog",
                                        "read again by the next Home catalogue"),
    # policy_town ``_outpost_fare_recovery_key`` (n1a-550-outpost-fare-1221): asked on every town
    # board away from the Outpost while the purse is under TOWN_TELEPORT_COST (policy.py).  In an
    # inn town the next process finds the same failed sale (no surplus, nothing above the
    # departure targets) and sets it again before any store is entered; in Zul (no inn) it is
    # set from the purse under the fare and fundraising_route ``dives`` POVERTY alone.
    "_outpost_fare_dive": Restart(REBUILT, "policy_town",
                                  "the next town board under the fare re-reads the failed sale "
                                  "(inn town) or the purse and the dive (Zul) and sets it again"),
    # destruction_reserve (destruction-reserve-recall-1221): a new process seeds the trip's highest
    # count from its first dungeon board, so the reserve may not fire on that trip.
    "_destruction_reserve": Restart(MAY_BE_LOST, "destruction_reserve",
                                    "lost: the next board seeds the trip's highest count again"),
    # suppression_take (n1a-550-reachable-band-1221): read only for its own visit epoch; a new
    # process reads the refusals again from the board on the next search.
    "_suppression_unreachable_take": Restart(REBUILT, "suppression_take",
                                             "the refusals (deferral, pack room) are read again "
                                             "from the board by the next search"),
    # wand_tower_recharge: a new process may start the abandoned trip once more.
    "_wand_recharge_abandoned": Restart(MAY_BE_LOST, "wand_tower_recharge",
                                        "lost: one more trip at most, then held again"),
    # loadout_memory (background-loadout-search-1217): the CLI points it at the life's file at
    # start; the remembered searches are that file, read again by the next town search.
    "_loadout_memory_path": Restart(PERSISTED, "cli",
                                    "the file beside the decision log is the memory; the CLI "
                                    "points the path at it again at start"),
    "_best_case_gear_path": Restart(PERSISTED, "cli",
                                    "the file beside the decision log is the answer; the CLI "
                                    "points the path at it again at start"),
    # fled_floor_stairs quiet way back (deep-drained-con-arrival-1217): a new process has no
    # leave and no quiet stair; a crowded arrival right after the restart escapes as before
    # (*Destruction* or the teleport), and the next stair leave records them again.
    "_fled_floor_leave": Restart(MAY_BE_LOST, "fled_floor_stairs",
                                 "lost: the next stair key sent records the leave again"),
    "_fled_floor_quiet": Restart(MAY_BE_LOST, "fled_floor_stairs",
                                 "lost: the escape ladder's other rungs answer until the next "
                                 "quiet stair leave"),
    # surplus_artifact_sale (coordinator 2026-12-12): a new process has no release; the next
    # named stop of the visit releases the lowest-valued ware again (the same ware, or one sold).
    "_surplus_artifact_release": Restart(MAY_BE_LOST, "surplus_artifact_sale",
                                         "lost: the visit's next stop releases the ware again"),
    "_surplus_artifact_releases": Restart(MAY_BE_LOST, "surplus_artifact_sale",
                                          "lost: the records are also printed and in the decision's "
                                          "telemetry"),
    # bm_tour ``observe``: a new process's first town board opens this return's record (n1-a
    # life-546 2026-12-10 21:52, the deploy's restart in town left that visit without a tour).
    "_bm_tour": Restart(REBUILT, "bm_tour", "a new process's first town board opens the record"),
    # town_pack_budget ``observe_piles``: a new process remembers the piles from its first board.
    "_town_pile_memory": Restart(MAY_BE_LOST, "town_pack_budget",
                                 "lost: piles out of view are seen again when the walk passes them"),
    # dive_haul ``filled_pack``: without the dive's start stacks a full pack reads filled (the
    # pack-full return as before the field); the next dive's start records them again.
    "_dive_start_stacks": Restart(MAY_BE_LOST, "dive_haul",
                                  "a new process reads a full pack as filled until the next dive starts"),
    # departure_shed: a new process in the same visit may top the Identify staff up again (a slot
    # the shed then gives back) and its dive-start row lacks the earlier shed.
    "_departure_shed": Restart(MAY_BE_LOST, "departure_shed",
                               "empty in a new process: the Identify charge target holds again"),
    # guardian_bounce_fallback: the guardian switch's waits of this visit; a new process counts
    # afresh (at most SWITCH_WAITS more waits before its mining set).
    "_guardian_switch_waits": Restart(MAY_BE_LOST, "guardian_bounce_fallback",
                                      "a new process counts the visit's switch waits afresh"),
    # Terrain facts (sealed_pocket ``melts``, _stops_player_projection): configuration, not
    # state, read from lib/edit/TerrainDefinitions.jsonc into the policy's constructor at start.
    "_stone_terrain_ids": Restart(PERSISTED, "policy",
                                  "configuration: TerrainDefinitions.jsonc read again at start"),
    "_walkable_unprojectable_terrain_ids": Restart(PERSISTED, "policy",
                                                   "configuration: TerrainDefinitions.jsonc read "
                                                   "again at start"),
    # destruction_loot: the scene's walk, its danger bound's first board and the withheld latch
    # (supervisor 2026-11-28, the n1-c life-224 danger bound) live in the policy only.
    # meal: a new process starts no meal; the next hungry board starts one (one bite at worst).
    # casting_stat_drain (2026-12-05): a new process may make one more return for the drain
    # before the shops' restock window; its next town board sets the mark again.
    "_casting_stat_left_unrestored": Restart(MAY_BE_LOST, "casting_stat_drain",
                                             "lost: at most one more return for the drain, then the "
                                             "next town board sets it again"),
    # ongoing_damage (2026-12-05): a new process has no episode; one more rest may be sent and
    # broken before it refuses the next.
    "_damage_episode": Restart(MAY_BE_LOST, "ongoing_damage",
                               "lost: one more rest may be broken before the next is refused"),
    "_damage_rest_sent": Restart(MAY_BE_LOST, "ongoing_damage",
                                 "lost: the rest sent before the restart is not counted as broken"),
    # quest_absorbed_attack (2026-12-07): a new process may rest up to RECHARGE_REST_LIMIT more.
    "_final_target_recharge_rests": Restart(MAY_BE_LOST, "quest_absorbed_attack",
                                            "lost: a new process may rest the floor's bound again"),
    # policy_shop 2026-12-07 (n1-b life-435): the cross-town trip's fundraising set of a visit.
    "_cross_town_funds_set_epoch": Restart(MAY_BE_LOST, "policy_shop",
                                           "lost: a new process may open the visit's set once "
                                           "more, then the town end settles the short leaf"),
    "_town_hunters": Restart(MAY_BE_LOST, "town_hostile_avoid",
                             "lost: a new process reads a hunter as approaching from its second "
                             "board in view again"),
    "_meal": Restart(MAY_BE_LOST, "meal",
                     "a restart mid-meal ends it; the next hungry board starts the next one"),
    "_destruction_loot_memory": Restart(MAY_BE_LOST, "destruction_loot",
                                        "lost: a new process begins the scene again on its board"),
    # 2026-12-01 one answer for a 50F+ floor the player cannot move on from (deep_teleport
    # ``livelock_key``) and the trigger of a return begun with none (return_start ``settle``).
    "_deep_livelock_valve": Restart(MAY_BE_LOST, "deep_teleport",
                                    "lost: a new process hands the floor's next livelock to "
                                    "stuck_key once more, bounded by the valve's steps"),
    # 2026-12-11 the frontier goals written off on arrival (unrevealed_frontier).
    "_unrevealed_frontiers": Restart(MAY_BE_LOST, "unrevealed_frontier",
                                     "lost: a new process walks to such a goal once more and "
                                     "writes it off again on arrival"),
    # 2026-12-01 the leave's frontier steps of the floor visit (deep_teleport ``stuck_key``).
    "_deep_leave_tour": Restart(MAY_BE_LOST, "deep_teleport",
                                "lost: a new process counts the floor's frontier steps again, "
                                "the tour's bound starts over"),
    # 2026-12-01 the turn-back guard's last steps (deep_turnback ``step_key``).
    "_deep_turnback_steps": Restart(MAY_BE_LOST, "deep_turnback",
                                    "lost: a new process notes the floor's steps again; a turn "
                                    "back needs the full pattern after it"),
    "_return_trigger_decision": Restart(MAY_BE_LOST, "return_start",
                                        "lost: a decision sequence; a new process starts its own"),
    "_return_trigger_unnamed": Restart(MAY_BE_LOST, "return_start",
                                       "lost: named at the end of the decision it was set on"),
    # town_visit.FloorHolds: the worn kit the armed recall read was authorised with.  A new process
    # has none, and the canceller then keeps its loadout leaf (``_recall_worn_changed_since_read``).
    "_town_recall_read_worn": Restart(MAY_BE_LOST, "town_visit",
                                      "lost: the loadout leaf is read as before the record"),
    # breeder_floor_record: the breakthrough latch and the engagement window's floor (the
    # window's own fields are its _ENGAGEMENT_FIELDS, RESTART_RECORD_TABLES).
    "_breeder_breakthrough_floor": Restart(PERSISTED, "breeder_floor_record",
                                           "same dungeon floor, same or later game turn"),
    "_breeder_engagement_floor": Restart(PERSISTED, "breeder_floor_record",
                                         "same dungeon floor, same or later game turn"),
    "_breeder_floor_record": Restart(MAY_BE_LOST, "breeder_floor_record", _CACHE),
    # alternate_dungeon_record (FIELDS in RESTART_RECORD_TABLES).
    # guardian_landing ``observe_climb``: a new process may try a failed climb landing once more.
    "_guardian_climb_attempts": Restart(MAY_BE_LOST, "guardian_landing",
                                        "lost: one more attempt at most, then failed again"),
    "_alternate_dive_floor": Restart(PERSISTED, "alternate_dungeon_record",
                                     "DIVE_FLOOR_FIELD; same or later game turn"),
    "_alternate_dungeon_record": Restart(MAY_BE_LOST, "alternate_dungeon_record", _CACHE),
    # policy_observation (2026-11-30): a new process judges no dive it did not see start
    # (``_dive_dungeon`` is lost with it); a restored checkpoint reads True (counted as before).
    "_dive_next_floor_allowed": Restart(MAY_BE_LOST, "policy_observation",
                                        "lost: no dive is judged before the next one starts"),
    # over_extension (2026-12-17): the expedition mark goes with ``_dive_dungeon``.
    "_dive_expedition": Restart(MAY_BE_LOST, "over_extension",
                                "lost: no dive is judged before the next one starts"),
    "_alternate_lease_gated": Restart(PERSISTED, "alternate_dungeon_record",
                                      "GATED_FIELD; same or later game turn"),
    # conquest_budget: the life's budget (a life has its own decision log directory).
    "_conquest_ledger": Restart(PERSISTED, "conquest_budget", "same or later game turn"),
    "_conquest_ledger_record": Restart(MAY_BE_LOST, "conquest_budget", _CACHE),
    # anti_magic_watch: the life's culprits (a life has its own decision log directory).
    "_anti_magic_watch": Restart(PERSISTED, "anti_magic_watch", "same or later game turn"),
    "_anti_magic_watch_record": Restart(MAY_BE_LOST, "anti_magic_watch", _CACHE),
    # magic_absorption: the NO_MAGIC dungeons are static data; only a message-learned one is lost.
    "_magic_absorbed": Restart(MAY_BE_LOST, "magic_absorption",
                               "lost: the dungeon's static NO_MAGIC flag answers again; a learned "
                               "one is learned again from its next absorption message"),
    # magic_eater_devices: a flag held only inside one staple_substitute_state call.
    "_staple_substitute_probe": Restart(MAY_BE_LOST, "magic_eater_devices",
                                        "lost: False outside the call that sets it"),
    "_anti_magic_watch_record_path": Restart(PERSISTED, "cli",
                                             "configuration, not state: cli points it beside the "
                                             "decision log again at start"),
    "_conquest_ledger_record_path": Restart(PERSISTED, "cli",
                                            "configuration, not state: cli points it beside the "
                                            "decision log again at start"),
    # life_records: the life's summary (a life has its own decision log directory); the last
    # board's facts in it (the previous turn, wall time, pending use) start again in a new process.
    # 2026-12-10: the open 50F+ arrival line and the last board's floor (arrival_record), the
    # speed items held (speed_item_record) and the open town visit (town_visit_record) are in the
    # summary: persisted at each game save period and at the exit, so a killed process loses at
    # most that period of the open line's counters (a restart on another floor closes the stored
    # line as "gap"); the previous town decision's wall time is rebuilt (not counted across).
    "_life_summary": Restart(PERSISTED, "life_records",
                             "life-summary.json and last-decisions.jsonl, reloaded at start; "
                             "the arrival, speed-item and town-time records in it"),
    "_life_summary_path": Restart(PERSISTED, "cli",
                                  "configuration, not state: cli points it beside the "
                                  "decision log again at start"),
    # warning_cell_record.
    "_warning_refused_cells": Restart(PERSISTED, "warning_cell_record",
                                      "same dungeon floor, same or later game turn"),
    "_trap_warning_cells": Restart(PERSISTED, "warning_cell_record",
                                   "same dungeon floor, same or later game turn"),
    "_warning_cell_record": Restart(MAY_BE_LOST, "warning_cell_record", _CACHE),
    "_warning_cell_record_read": Restart(MAY_BE_LOST, "warning_cell_record", _ONCE),
    # map_memory_record (restored_grids, set by HengbotPolicy._with_grid_memory).
    "_remembered_grids": Restart(PERSISTED, "policy",
                                 "same dungeon region, same or later game turn; the last "
                                 "SAVE_CADENCE decisions' new cells may be lost"),
    "_map_memory_record": Restart(MAY_BE_LOST, "map_memory_record", _CACHE),
    "_map_memory_record_read": Restart(MAY_BE_LOST, "map_memory_record", _ONCE),
    # quest_plan_record (CARRIED in RESTART_RECORD_TABLES).
    "_quest_plan_record": Restart(MAY_BE_LOST, "quest_plan_record", _CACHE),
    "_quest_plan_record_read": Restart(MAY_BE_LOST, "quest_plan_record", _ONCE),
    # quest25_battle_record (the battle itself is a navigator field, phase_battle).
    "_q25_battle_record": Restart(MAY_BE_LOST, "quest_plan_record", _CACHE),
    "_q25_battle_record_read": Restart(MAY_BE_LOST, "quest_plan_record", _ONCE),
    "_q25_battle_restored": Restart(MAY_BE_LOST, "quest_plan_record",
                                    "quest25_battle_record's own pending restore"),
    # quest_sweep_record (the kills themselves are navigator fields, split_kills).
    "_sweep_kill_record": Restart(MAY_BE_LOST, "quest_plan_record", _CACHE),
    "_sweep_kill_record_read": Restart(MAY_BE_LOST, "quest_plan_record", _ONCE),
    "_sweep_kills_restored": Restart(MAY_BE_LOST, "quest_plan_record",
                                     "quest_sweep_record's own pending restore"),
    # quest_attempt_ledger / quest_value (2026-11-27).
    "_quest_outcome_ledger_path": Restart(PERSISTED, "cli",
                                          "configuration, not state: cli points it beside the "
                                          "decision log again at start"),
    "_quest_outcome_statuses": Restart(REBUILT, "quest_attempt_ledger",
                                       "the first board of a process seeds the statuses without "
                                       "a row; a change during the restart is not written"),
    "_futile_rest": Restart(MAY_BE_LOST, "ladder_rest",
                            "a new process asks the futile rest FUTILE_REST_LIMIT times again "
                            "before it gives the board back"),
    "_melee_landed_unhurt": Restart(MAY_BE_LOST, "melee_effect",
                                    "a new process measures the landed blows again: up to "
                                    "FUTILE_LANDED more blows that do nothing"),
    "_proven_stops": Restart(MAY_BE_LOST, "proven_stops",
                             "a new process proves a closed line again: PROOF_CASTS more casts"),
    "_upkeep_substitute": Restart(MAY_BE_LOST, "upkeep_substitute",
                                  "a new process starts its decision sequence again; the first "
                                  "board reads no substitute and counts the stuck streak as before"),
    "_haste_sustain_last_dose": Restart(MAY_BE_LOST, "haste_sustain",
                                        "a new process recasts at once on a hasted board only "
                                        "after the haste ends"),
    "_angband_speed_ceiling": Restart(REBUILT, "angband_cap",
                                      "observe reads it from every board's permanent speed"),
    "_drop_hunt_memory": Restart(MAY_BE_LOST, "drop_hunt",
                                 "a new process reads the targets again from the board; a dropped "
                                 "one may be hunted again"),
    "_dropper_spare_memory": Restart(MAY_BE_LOST, "dropper_spare",
                                     "a new process spares the droppers within a fresh "
                                     "HOLD_DECISIONS_MAX; the visit's counts restart"),
    "_kill_drops_memory": Restart(MAY_BE_LOST, "kill_drops",
                                  "lost: the drops of the kills before the restart are not "
                                  "told apart again (the ordinary loot walk still takes them)"),
    "_hunt_walk_memory": Restart(MAY_BE_LOST, "hunt_items",
                                 "a new process walks to the piles again within a fresh "
                                 "WALK_DECISIONS_MAX"),
    "_drop_seek_memory": Restart(MAY_BE_LOST, "drop_seek",
                                 "a new process may walk again to a dropper it ended before the "
                                 "restart, within a fresh bound; the visit's counts restart"),
    "_hunted_fetch_memory": Restart(MAY_BE_LOST, "hunted_fetch",
                                    "a new process counts the floor's hunted items again from "
                                    "its board and walks within the hunt walker's bound"),
    "_quest_value_verdicts": Restart(REBUILT, "quest_value",
                                     "the log's view: the next decision asks the verdicts again"),
    # town_end_mining.
    "_town_end_mining_cycle": Restart(PERSISTED, "town_end_mining",
                                      "same or later game turn"),
    # unwieldable_digger 2026-12-07 (n1-b life-435).
    "_unwieldable_digger_runs": Restart(MAY_BE_LOST, "unwieldable_digger",
                                        "lost: a new process may send RUN_LIMIT more runs down, "
                                        "then the stay refuses mining again"),
    # policy_identification._apply_unseen_attack_restore.
    "_unseen_last_hit_floor": Restart(PERSISTED, "policy_identification",
                                      "same floor, inside UNSEEN_LOOT_QUIET_TURNS"),
    "_unseen_last_hit_turn": Restart(PERSISTED, "policy_identification",
                                     "same floor, inside UNSEEN_LOOT_QUIET_TURNS"),
    "_unseen_last_hit_position": Restart(PERSISTED, "policy_identification",
                                         "same floor, inside UNSEEN_LOOT_QUIET_TURNS"),
    "_unseen_loot_direction": Restart(PERSISTED, "policy_identification",
                                      "same floor, inside UNSEEN_LOOT_QUIET_TURNS"),
    "_unseen_attack_read": Restart(MAY_BE_LOST, "policy_identification", _ONCE),
    # threat_projection: the unseen pressure is rebuilt from the next unseen hit.
    "_unseen_pressure": Restart(MAY_BE_LOST, "threat_projection",
                                "lost: the hits before the restart no longer count; the next unseen hit starts it again"),
    # wall_digger_sound: a new process waits for the next sound.
    "_wall_digger_sound": Restart(MAY_BE_LOST, "wall_digger_sound",
                                  "lost: the next sound asks for the detection and the haste again"),
    # recall_wait_teleport: with the pressure lost too, the next unseen hit is answered as fresh.
    "_recall_wait_unseen_landed": Restart(MAY_BE_LOST, "recall_wait_teleport",
                                          "lost with _unseen_pressure: the next unseen hit is answered as fresh"),
    # The decision record's note of one decision (2026-12-19): rewritten on the next decision.
    "_recall_wait_unseen_sum": Restart(MAY_BE_LOST, "recall_wait_teleport",
                                       "a decision record note: the next decision writes its own"),
    "_recall_wait_remembered_t1": Restart(MAY_BE_LOST, "recall_wait_teleport",
                                          "a decision record note: the next decision writes its own"),
    # hunted-fetch-abandon-1222: floor visit memories (floor_visit_memory VISIT_MEMORIES).
    "_recall_wait_unknown_step": Restart(MAY_BE_LOST, "recall_wait_unknown_path",
                                         "one step's bump check: a new process steps again"),
    "_deep_recall_loot_read": Restart(MAY_BE_LOST, "deep_recall_loot",
                                      "the Recall read is seen again on the board (player.recalling)"),
    # door_detect_cover: a new process searches the walls again until its next door detection.
    "_door_detect_cover": Restart(MAY_BE_LOST, "door_detect_cover",
                                  "no record carries it: the next door detection notes it again"),
    # deep_detection_rod: a new process counts the failed zaps of a place again from none; the
    # zaps themselves read the board's unsafe_rows.
    "_deep_detection_rod": Restart(MAY_BE_LOST, "deep_detection_rod",
                                   "the board's unsafe_rows still show what was detected"),
    # monster_memory.KEPT_GUARDIAN (destruction_use.observe_kept_guardian): shown again after a restart.
    "_kept_guardian_seen": Restart(MAY_BE_LOST, "monster_memory",
                                   "a new process remembers the guardian from the next board "
                                   "that shows it"),
    # monster_memory.DEEP_T1 (t1_spell_range): the deep T1s shown before a restart are lost.
    "_drop_seek_seen": Restart(MAY_BE_LOST, "monster_memory",
                               "a new process remembers them from the next board that shows them"),
    "_deep_t1_seen": Restart(MAY_BE_LOST, "monster_memory",
                             "a new process remembers them from the next board that shows them"),
    "_t1_spell_range_cells": Restart(REBUILT, "t1_spell_range",
                                     "rebuilt from the board and the memory every decision"),
    "_deep_t1_commit": Restart(MAY_BE_LOST, "deep_t1_verdict",
                               "lost: a new process commits the floor's next DESTROY or LEAVE afresh"),
    "_deep_t1_verdict": Restart(REBUILT, "deep_t1_verdict",
                                "asked again on every decision"),
    "_deep_t1_disproved": Restart(MAY_BE_LOST, "deep_t1_verdict",
                                  "lost: a new process proves the cells again from the board"),
    # policy_home._carry_town_visit_purchases_across_restart.
    "_town_visit_purchases": Restart(PERSISTED, "policy_home",
                                     "same town floor, same or later game turn"),
    "_town_visit_purchase_quantities": Restart(PERSISTED, "policy_home",
                                               "same town floor, same or later game turn"),
    "_town_visit_purchase_record": Restart(MAY_BE_LOST, "policy_home", _CACHE),
    # finale_recharge_food: a refused read is noted again on the next refused board.
    "_finale_recharge_food": Restart(MAY_BE_LOST, "finale_recharge_food",
                                     "a new process reads a scroll again; a refused read is noted "
                                     "again from the next board's scroll count"),
    # policy._skill_exp_cache_valid: a new process has no ~f cache and reads the list again;
    # these describe that read.
    "_skill_exp_at_max": Restart(MAY_BE_LOST, "policy",
                                 "a new process reads ~f again (no _skill_exp_cache)"),
    "_skill_exp_exposed": Restart(MAY_BE_LOST, "policy",
                                  "a new process reads ~f again (no _skill_exp_cache)"),
    # departure_leaf_classes.waive_for_visit: a new process's town end reads the same spent mining
    # and waives again.
    "_mining_hands_reclaimed": Restart(MAY_BE_LOST, "mining_loadout",
                                       "lost: a new process lends the hands again until its own "
                                       "town end reclaims them"),
    "_town_end_provision_waiver": Restart(MAY_BE_LOST, "departure_leaf_classes",
                                          "the town end reads the same spent mining on the next "
                                          "board and waives again"),
    # deep_stairs: a new process counts the trip's explored floors again from none.
    "_deep_stairs_floor": Restart(MAY_BE_LOST, "deep_stairs",
                                  "a new process counts this floor again when it leaves it"),
    "_deep_stairs_floors": Restart(MAY_BE_LOST, "deep_stairs",
                                   "a new process counts the trip's floors from none (at most "
                                   "EXTRA_FLOORS more before the Recall)"),
    # overweight_departure.give_way: a new process's relief reads the same board and waives again.
    "_overweight_departure_waiver": Restart(MAY_BE_LOST, "overweight_departure",
                                            "the relief finds nothing legal on the next board "
                                            "and waives again (written to the overweight record)"),
    # policy_observation._observe: a town visit's first board reads the overweight ledger.
    "_overweight_surplus_ledger": Restart(PERSISTED, "policy_observation",
                                          "read when a town visit starts (no epoch yet)"),
    # realm_spells: a new process without the checkpoint's lists reads each carried book's list
    # again at the head of a decision (realm_spell_book.resume_read_key, turn-free).
    "_realm_spell_lists": Restart(MAY_BE_LOST, "realm_spells",
                                  "the next decision's turn-free browse shows each carried book's "
                                  "list again; the *Destruction* book at Home is read by the "
                                  "formula until it is taken (``_unread_destruction``)"),
    "_realm_spell_refresh_pending": Restart(MAY_BE_LOST, "realm_spell_book",
                                            "the CLI timer latches it again while the "
                                            "spectator's list is older than the interval"),
    "_realm_spell_resume_attempts": Restart(MAY_BE_LOST, "realm_spell_book",
                                            "per process: a new process asks again"),
    # quest_opening_readiness: the next opening decision evaluates the same readiness again.
    # policy_opening: the latched _opening_q1_failure, else the next route decision evaluates
    # the same requirement and releases again.
    "_opening_q1_released": Restart(REBUILT, "policy_opening",
                                    "a restored latched failure, or the first route decision of a "
                                    "new process, releases again"),
    "_q34_opening_released": Restart(REBUILT, "quest_opening_readiness",
                                     "the first opening decision of a new process rejects the "
                                     "same readiness and releases again"),
    # status_cure.observe_poison (2026-11-26): a new process poisoned has no estimate until the
    # next poisoning; meanwhile the cure waits for HP below half (poison_cure_due).
    # status_cure (2026-12-07): a new process counts the undone confusion cures afresh (at most
    # CONFUSION_RELAPSE_FIGHT_COUNT more cures before it fights the confuser again).
    "_confusion_relapse_count": Restart(MAY_BE_LOST, "status_cure",
                                        "None in a new process: two more undone cures are counted"),
    "_poison_estimate": Restart(MAY_BE_LOST, "status_cure",
                                "None in a new process: only the HP line cures the poison"),
    # realm_spells / policy_identification: a new process retries the 鑑定 afresh (at most
    # IDENTIFY_SPELL_RETRY_LIMIT more casts on the item before it retires again).
    "_identify_spell_retired": Restart(MAY_BE_LOST, "realm_spells",
                                       "None in a new process: the spell is tried again"),
    "_identify_spell_watch": Restart(MAY_BE_LOST, "policy_identification",
                                     "None in a new process: the count starts again"),
    # home_round_trip: a new process has no record; one reverse transfer more can happen.
    # home_cap (2026-12-08): the tidy's memory is the policy's own state; lost, a new process
    # may begin the tidy once more in the visit and counts its begins after an end afresh.
    "_home_cap_tidy": Restart(MAY_BE_LOST, "home_cap",
                              "fresh in a new process: the tidy may begin again in the visit"),
    "_home_round_trips": Restart(MAY_BE_LOST, "home_round_trip",
                                 "empty in a new process: the visit records again from there"),
    # home_take_admission: a new process has no refusal; the take itself refuses again once and
    # records it (one entrance step-off more).
    "_home_take_refusals": Restart(MAY_BE_LOST, "home_take_admission",
                                   "empty in a new process: the next refused take records again"),
    # home_identification: a new process has no record; one put-back take more can happen.
    "_home_identification_takes": Restart(MAY_BE_LOST, "home_identification",
                                          "empty in a new process: the next take records again"),
    "_home_identification_put_back": Restart(MAY_BE_LOST, "home_identification",
                                             "empty in a new process: the next put-back records "
                                             "again"),
    # destruction_means HOME_STAFF (2026-11-28: the known staves, empty ones too): a new process
    # without it reads the Home page knowledge, and destruction_use.observe writes it again from the
    # next complete catalogue; an older checkpoint's charged list still reads (staff_home_items).
    "_destruction_home_staves": Restart(REBUILT, "destruction_means",
                                        "the next complete Home catalogue writes it again"),
    "_destruction_home_books": Restart(REBUILT, "destruction_means",
                                       "the next complete Home catalogue writes it again"),
    # strategy_profile.for_run: cli reads the instance's strategy-profile.json again at start.
    "_instance_profile": Restart(PERSISTED, "strategy_profile",
                                 "configuration, not state: the file is read again at start"),
}

# (record module, table): the policy attributes a record carries, read from the record's own
# table (each is ``persisted-to-file``, its ``record`` the module).
RESTART_RECORD_TABLES = (
    ("breeder_floor_record", "_ENGAGEMENT_FIELDS"),
    ("alternate_dungeon_record", "FIELDS"),
    ("quest_plan_record", "CARRIED"),
)


def restart_column() -> dict:
    """{name: Restart}: ``RESTART`` with the record tables' names (``RESTART_RECORD_TABLES``)."""
    import importlib

    column = {}
    for module, table in RESTART_RECORD_TABLES:
        for name in getattr(importlib.import_module(f"hengbot.{module}"), table):
            column[name] = Restart(PERSISTED, module, f"{module}.{table}")
    column.update(RESTART)
    return column
