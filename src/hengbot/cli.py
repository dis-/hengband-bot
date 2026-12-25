from __future__ import annotations

import argparse
from enum import Enum
import atexit
import copy
import faulthandler
import json
import os
import re
import sys
import time
import uuid
from collections import deque
from datetime import datetime
from pathlib import Path
from typing import Iterable, Mapping

from hengbot import ability_sources
from hengbot import best_case_gear
from hengbot import angband_finale
from hengbot import angband_finale_battle
from hengbot import __version__ as HENGBOT_VERSION
from hengbot import deep_climb, dive_floor, means_spent_loop, spare_gear, torch_release
from hengbot import wilderness_floor_event
from hengbot import town_blocked_carry

_CONTROL_OWNER_HANDLES: dict[int, object] = {}
_TOWN_IDLE_D0_SESSION_ID = uuid.uuid4().hex

from hengbot.model import (
    Position,
    STORE_HOME,
    TVAL_WAND,
    MissingMonraceKnowledgeError,
    _parse_items,
    observed_item_state,
    parse_snapshot,
)
from hengbot.protocol import NON_BOARD_SNAPSHOT_TYPES, snapshot_protocol_version
from hengbot.monrace_knowledge import find_monrace_definitions, load_monrace_knowledge
from hengbot.baseitem_knowledge import load_baseitem_costs
from hengbot.terrain_knowledge import find_terrain_definitions, load_terrain_facts
from hengbot.dungeon_knowledge import find_dungeon_definitions, load_dungeon_knowledge
from hengbot.quest_knowledge import find_quest_definitions, load_quest_knowledge
from hengbot.quest_strategies import find_quest_strategies, load_quest_strategies
from hengbot.town_maps import TownMap, find_outpost_map, find_town_map, parse_town_map
from hengbot.town_travel import is_travel_macro
from hengbot.town_hold import decision_reach, decision_rung, offer_buffer, open_offers, standing_claim, take_offers, town_hold
from hengbot.wilderness_map import find_wilderness_definition, load_wilderness_map
from hengbot.slow_decisions import SlowDecisionRecorder
from hengbot.memory_relief import MemoryRelief
from hengbot.wait_telemetry import WaitTelemetry
from hengbot.home_entry_capture import HomeEntryCapture
from hengbot import amberite_curse, anti_magic_watch, approach_answer, conquest_budget, cross_rules, deep_teleport, destruction_use, equipment_visit_journal, home_ledger, pingpong_guard, purchase_source_journal, quest_attempt_ledger, safety_watch, quest_plan_record, map_memory_record
from hengbot import recall_wait_reach
from hengbot import deep_exposure, life_records
from hengbot import stationary_bounds
from hengbot import tunnel_feasibility
from hengbot import ranged_progress
from hengbot import loot_progress
from hengbot import strategy_profile
from hengbot import plan_generic_gate
from hengbot.loop_detection import LOOP_MAX_DISTINCT, LOOP_WINDOW
from hengbot.policy import (
    ESCAPE_BUDGETED_WAIT_LIMITS,
    EXTENDED_STUCK_WINDOW,
    FUNDRAISING_START_GOLD,
    PACK_CAPACITY,
    ConservativePolicy,
    TOWN_TRAVEL_STALL_LIMIT,
    TOWN_TRAVEL_TURN_STALL_LIMIT,
    WAIT_KEY,
    required_depth_gates,
    staged_prompt_chain_matches,
)
# After hengbot.policy: threat_tiers' dependencies import through it (a cycle otherwise).
from hengbot import threat_tiers
from hengbot import town_visit_plan
from hengbot import spectator_threat
from hengbot import reasons
from hengbot.reasons import SURVIVAL_PREFIXES
from hengbot.policy_constants import (
    DIRECTION_DELTAS,
    CHARACTER_DUMP_MACRO,
    COMBAT_REASON_PREFIXES,
    ENTER_DUNGEON_MACRO,
    HOME_CHARACTER_DUMP_MACRO,
    HOME_KNOWLEDGE_MACRO,
    IN_STORE_BREAKER_REASON_PREFIX,
    IN_STORE_BUY_REASON,
    IN_STORE_DONE_REASON,
    IN_STORE_OPERATION_REASONS,
    LEAVE_STORE_KEY,
    OWNER_RETIRED_BURST_AFTER_PREFIX,
    POLICY_FINAL_STOP_REASONS,
    POLICY_FINAL_STOP_PREFIXES,
    UNPROFITABLE_UNIQUE_FRUITLESS_REASON,
    REST_MACRO,
    STAGE_DEADLINE_STOP_PREFIX,
    TOWN_END_SUPPLY_LOAD_STOP_PREFIX,
    TOWN_END_SURVIVAL_STOP_PREFIX,
    TOWN_END_UNMET_STOP_PREFIX,
    ANGBAND_EXCHANGE_PACK_RETAINED,
    SKILL_KNOWLEDGE_MACRO,
    TERMINAL_NUDGE_LIMIT,
    WALK_IN_DEPARTURE_REASONS,
)
from hengbot.policy_identification import IDENTIFY_ITEM_PROMPT
from hengbot.item_reservation import reservation_decision_scope
from hengbot.policy_supply import supply_ledger_observer_memo
from hengbot.policy_equipment import observer_defers_optimizer_search
from hengbot.exploration_ledger import EXPLORATION_LEDGER_PATH
from hengbot.runtime_paths import runtime_dir, runtime_path
from hengbot.flight_recorder import (
    DEFAULT_CAPTURE_LOG_ROTATE_BYTES,
    DEFAULT_CHECKPOINT_INTERVAL,
    DEFAULT_DISK_BUDGET_BYTES,
    DEFAULT_LOG_GENERATIONS,
    DEFAULT_LOG_ROTATE_BYTES,
    FlightRecorder,
    append_session_marker,
    map_memory_summary,
    rotate_log,
)
from hengbot.save_archive import LIVE_SAVE_PATH, SaveArchiveCoordinator
from hengbot.loadout_memory import MEMORY_FILE
from hengbot import loadout_worker
from hengbot.spectator import SPECTATE_BACKLOG_POLL_SECONDS, SpectatorWriter
from hengbot.input_executor import (
    CARRIED_IDENTIFY_OWNERS,
    FLOOR_PICKUP_PROMPT_PATTERN,
    Continuation,
    Operation,
    OperationBarrierRegistry,
    OperationExecutor,
    PreparedIntent,
    compose_barrier_board,
    ScreenKind,
    Transport,
    _store_page_is_on_screen,
)

CAPTURE_LEDGER_ROOT = Path(__file__).resolve().parents[2] / "capture-ledger"
READ_BATCH_LEDGER_PATH = CAPTURE_LEDGER_ROOT / "read-batches.jsonl"
KNOWLEDGE_RESPONSE_LEDGER_PATH = CAPTURE_LEDGER_ROOT / "knowledge-responses.jsonl"


# Character posted to the window to dismiss a message / "-more-" prompt that the
# game shows without emitting a new bot snapshot (e.g. the level feeling printed
# right after descending). Escape (0x1B) clears any such prompt and is a harmless
# no-op if the game has already returned to the command loop.
NUDGE_KEY = "\x1b"

# Who may post through the input port (_ExecutorInputPort.submit_operation)
# for the town-work receipts.  A decision sender posts the decided key's
# compiled prefix or tail under that decision's mapped record; a driver
# function's own sends (floor-change and stall clears, look barriers,
# stuck-prompt probes) are driver work (town_work.driver_record).  n1-b
# life-348: the follow loop's floor-change Escape on arriving in town was a
# town:blocked:work-contract:unmapped-producer.
DECISION_SEGMENT_SITES = frozenset({
    "cli.py:_send_new_decision_key", "cli.py:_send_prompt_gated_decision_key",
    "cli.py:_release_prompt_gated_tail"})
DRIVER_OWNED_SEND_SITES = frozenset({
    "cli.py:main", "cli.py:_run_follow", "cli.py:_send_stall_recovery_nudge"})

# After issuing a rest, the game runs many turns without emitting a snapshot;
# hold off the stall nudge this long so it does not cut the rest short.
REST_STALL_GRACE = 20.0

# Emit a live Python stack when one follow-loop iteration stops making progress.
# Re-arming at the top of every iteration means normal polling never reaches the
# deadline; a stuck read/parse/decision/send path repeats the dump once a minute.
# Bounded equipment optimization is intentionally allowed 25 seconds. Leave a
# margin so a normal optimization timeout cannot itself produce a false hang
# dump; truly stuck work still emits a diagnostic shortly afterwards.
DECISION_WATCHDOG_SECONDS = 90

# The game save's period; the character dump and the Magic-Eater list refresh keep
# their own, longer ones (below).  The CLI owns wall-clock time; policy only receives
# a deterministic request and waits for a safe filler turn.
DUMP_INTERVAL_SECONDS = 180
# n1-c life-222 (Lv50, 2026-11-26): a dump every 180 s spent bookkeeping boards that no
# reader needs that often.  Its readers are the spectator's dump link, the ended-life
# copy (ended_lives.py) and the calibration, which asks a dump of its own when the
# character changes (policy_calibration ``request_character_dump``); every town visit
# writes one before the recall (``town:character-dump``).  The periodic one comes on a
# level-up and otherwise at most every CHARACTER_DUMP_INTERVAL_SECONDS.
CHARACTER_DUMP_INTERVAL_SECONDS = 1800
# The spectator's absorbed-device lists (viewer only): a kind older than this is read
# again; a list the bot opened for its own use is fresh already.
ME_POWERS_REFRESH_SECONDS = 600
# The spectator's caster spell lists (owner 2026-12-15 「覚えている魔法と現在の成功率の一覧」):
# the same cadence as the absorbed-device lists; a list a cast or study drew is fresh already.
REALM_SPELLS_REFRESH_SECONDS = ME_POWERS_REFRESH_SECONDS


class CharacterDumpCadence:
    """When the periodic character dump is due beside the game-save timer.

    Due at process start (a new process holds no calibration of its own session), on a
    character level above the highest this process saw, and after ``interval_seconds``
    since the last request."""

    def __init__(self, interval_seconds: float = CHARACTER_DUMP_INTERVAL_SECONDS) -> None:
        self.interval_seconds = interval_seconds
        self.next_at: float | None = None
        self.level: int | None = None

    def due(self, now: float, level: int | None) -> bool:
        levelled = (level is not None and self.level is not None and level > self.level)
        if level is not None:
            self.level = level if self.level is None else max(self.level, level)
        return self.next_at is None or now >= self.next_at or levelled

    def requested(self, now: float) -> None:
        self.next_at = now + self.interval_seconds


def _request_due_dump(
    policy, now: float, next_dump_at: float,
    dump_interval_seconds: float = DUMP_INTERVAL_SECONDS,
    cadence: CharacterDumpCadence | None = None, level: int | None = None,
) -> float:
    """Deliver one elapsed wall-clock request and return its next deadline.

    The game save is requested every ``dump_interval_seconds``; the character dump with
    it when ``cadence`` is None or says it is due (``CharacterDumpCadence``)."""
    if dump_interval_seconds == 0:
        return next_dump_at
    if now >= next_dump_at:
        if cadence is None or cadence.due(now, level):
            policy.request_character_dump()
            if cadence is not None:
                cadence.requested(now)
        policy.request_game_save()
        return now + dump_interval_seconds
    return next_dump_at


def _periodic_interval(dump_interval_seconds: float, floor_seconds: float) -> float:
    """A periodic refresh's interval: 0 (off) with the dumps, else at least ``floor_seconds``."""
    if dump_interval_seconds == 0:
        return 0
    return max(dump_interval_seconds, floor_seconds)


def _request_due_me_powers_refresh(
    policy, spectator, now: float, next_refresh_at: float,
    interval_seconds: float = ME_POWERS_REFRESH_SECONDS,
) -> float:
    """Latch one turn-free Magic-Eater list refresh for the spectator.

    Viewer-only, so it needs a spectator.  Its cadence is the age of the
    lists the spectator holds, which survive a bot restart (the soak runner
    restarts a stopped bot within seconds; a timer due at process start
    refreshed on every restart).  At most one cycle per interval per process,
    and only of the kinds whose list is that old (a list the bot opened for its
    own use is fresh).
    """
    if (spectator is None or interval_seconds == 0 or now < next_refresh_at
            or getattr(policy, "_me_power_refresh_pending", ())):
        return next_refresh_at
    stale = spectator.magic_eater_stale_kinds(interval_seconds)
    if not stale:
        return next_refresh_at
    from hengbot.me_powers_refresh import request_refresh
    request_refresh(policy, stale)
    return now + interval_seconds


def _request_due_realm_spells_refresh(
    policy, spectator, now: float, next_refresh_at: float,
    interval_seconds: float = REALM_SPELLS_REFRESH_SECONDS,
) -> float:
    """Latch one turn-free re-read of the caster's spell lists the spectator shows.

    As ``_request_due_me_powers_refresh``: viewer-only (it needs a spectator), the cadence is
    the age of the lists the spectator holds (they survive a restart), at most one cycle per
    interval per process, and only the books whose list is that old.  The read itself is
    realm_spell_book.periodic_key's (a safe filler only; the browse takes no game time).
    """
    from hengbot import realm_spell_book
    if (spectator is None or interval_seconds == 0 or now < next_refresh_at
            or getattr(policy, realm_spell_book.REFRESH_PENDING, ())):
        return next_refresh_at
    stale = spectator.realm_spell_stale_books(interval_seconds)
    if not stale:
        return next_refresh_at
    realm_spell_book.request_spell_list_refresh(policy, stale)
    return now + interval_seconds


def _arm_decision_watchdog() -> None:
    faulthandler.cancel_dump_traceback_later()
    faulthandler.dump_traceback_later(
        DECISION_WATCHDOG_SECONDS,
        repeat=True,
        file=sys.stderr,
    )
# Measured Release-build serialization is ~250 ms even for a 4.5 MB town
# snapshot. This long grace is reserved for native travel, which legitimately
# runs many turns without a snapshot. Ordinary shop commands must fall back to
# the configured stall timeout; giving every rejected Home/store command twelve
# quiet seconds made a single stale slot look like a very long deliberate wait.
COMMAND_RESPONSE_GRACE = 12.0

# A live process that remains silent after one complete ESC/look recovery round
# is parked in an input modal, not recovered. Streak 8 runs the terminal blast,
# streak 9 runs the one ESC/look probe, and streak 10 stops.
MODAL_RECOVERY_ROUNDS = 1


def _modal_recovery_action(recovery_attempts: int) -> str:
    """Return the finite post-nudge recovery phase for a silent live game."""
    if recovery_attempts <= TERMINAL_NUDGE_LIMIT:
        return "nudge"
    if recovery_attempts < TERMINAL_NUDGE_LIMIT + 1 + MODAL_RECOVERY_ROUNDS:
        return "esc-look"
    return "stop"


def _silent_game_incident(window_pid) -> str:
    """Give process death priority when terminal modal recovery is exhausted."""
    return "stuck-prompt" if _game_process_alive(window_pid) else "player-death"
# Loop / stuck detection: LOOP_WINDOW (loop_detection, shared with the ping-pong guard).
# Multipliers repeatedly appear and disappear between melee turns as their pack
# shifts around the player. Give that productive fight longer to resolve, while
# retaining a finite guard for a genuinely unwinnable engagement.
MULTIPLIER_COMBAT_LOOP_WINDOW = 80
MULTIPLIER_COMBAT_GRACE = 10
STARVING_STOP_LIMIT = 60


def _advance_starving_streak(
    streak: int,
    *,
    food_state: str,
    has_edible: bool,
    reason: str,
    position_changed: bool,
) -> int:
    """Count starvation decisions, sparing active escape/recall workflows."""
    starving = food_state in {"weak", "fainting"} and not has_edible
    advancing_escape = reason.startswith(("return:", "survival:", "livelock:"))
    if not starving or advancing_escape:
        return 0
    return streak + 1


# Bound how long the desynchronization look barrier waits when its response is
# lost. The value is unchanged from the former duplicate retry.
LOOK_BARRIER_TIMEOUT_SECONDS = 2.0
# Snapshots can advance their turn/message state before a posted movement key is
# consumed.  Sending the next route correction then leaves one direction queued;
# live failures overshot a Q34 chest and orbited six cells around fundraising loot.
# Hold deterministic chest/loot navigation until its position change is visible;
# combat remains unthrottled because an attack legitimately holds position.
CHEST_MOVE_RESPONSE_SECONDS = 2.0
CHEST_MOVEMENT_REASONS = frozenset(
    {"chest:step-off", "chest:approach", "chest:collect-contents"}
)
DIRECTION_KEYS = frozenset("12346789")


def _movement_command_needs_ack(key: str, reason: str) -> bool:
    """Throttle only direction commands whose success must move the player."""
    return key in DIRECTION_KEYS and (
        reason in CHEST_MOVEMENT_REASONS or reason.endswith("seek-loot")
    )
# A command that repeatedly returns the same turn, player state, inventory, and
# equipment consumed no energy and made no useful progress. This catches invalid
# digs and other rejected commands even when their reason is exempt from the
# position-based loop detector.
STALLED_COMMAND_STATE_LIMIT = 12
# Zero-energy travel rejection must fall back before the CLI stops the bot.
assert TOWN_TRAVEL_STALL_LIMIT < STALLED_COMMAND_STATE_LIMIT
# Turn stalls operate after energy consumption, where the CLI signature changes.
assert TOWN_TRAVEL_TURN_STALL_LIMIT == 12
# Both finite travel guards are far below the town-residence net. (The
# constant is defined later in this module; the literal here would silently
# diverge if the net were retuned, so assert against the real value at the
# bottom of the module instead.)
# These gaps existed because the game DISCARDED queued input: flush_failure
# routed "various failures" through term_flush(), so a key that arrived while a
# prompt was still redrawing was thrown away, and every delay here was tuned to
# out-wait that window (0.25 for generic prompt chains; 0.5 after ``d`` because
# a 49-stack Home lost the inventory letter at 0.25).
#
# The BOT_PLAY pref now turns that option off (``X:flush_failure``), which is a
# verified precondition of the macro path — see _valid_bot_play_macro_pref. With
# input no longer discarded, 2026-07-31 measurements over full store, Home and
# travel macro traffic showed no lost keys at the values below, so a human's
# uninterrupted typing cadence is what the bot uses too. If a key ever goes
# missing again, check that the pref is still installed and still disables
# flush_failure BEFORE raising these numbers.
MULTI_KEY_DELAY_SECONDS = 0.02
STORE_ITEM_PROMPT_DELAY_SECONDS = 0.05
# The live torch macro accepted the first digit of ``10`` but lost the second
# at the generic cadence. Multi-digit store quantities get the proven margin.
STORE_QUANTITY_DIGIT_DELAY_SECONDS = 0.5
# Tunnelling raises a direction prompt more slowly than ordinary item prompts on
# the live Windows Release build. Posting the direction at the generic 250 ms
# interval leaves the game blocked at that prompt; two seconds is verified to
# advance a real digging turn.
TUNNEL_PROMPT_DELAY_SECONDS = 2.0

# The bot character's pref binds these otherwise-unused control characters to complete
# tunnelling commands. A single WM_CHAR then lets Hengband's own macro queue
# supply both ``T`` and the direction without racing the direction prompt.
BOT_PLAY_MACRO_PREF_MARKER = "HENGBOT_INPUT_MACROS_V4"
TUNNEL_MACRO_TRIGGERS = {
    # Ctrl+A is Hengband's built-in repeat-command control.  Use the otherwise
    # unused Ctrl+Y for southwest tunnelling so it expands atomically too.
    "1": "\x19",
    "2": "\x02",
    "3": "\x03",
    "4": "\x04",
    "6": "\x05",
    "7": "\x06",
    "8": "\x07",
    "9": "\x08",
}
TUNNEL_MACRO_PREF_TRIGGERS = {
    "1": "^Y",
    "2": "^B",
    "3": "^C",
    "4": "^D",
    "6": "^E",
    "7": "^F",
    "8": "^G",
    "9": "^H",
}
# Native travel uses five external key messages without a loaded macro. Busy
# target-selector redraws intermittently flushed one of them at 250 ms, leaving
# the game at destination selection until the duplicate retry. The verified
# BOT_PLAY macro path replaces each complete sequence with one WM_CHAR, and the
# same pref disables the discard — see MULTI_KEY_DELAY_SECONDS.
TRAVEL_PROMPT_DELAY_SECONDS = 0.05
INPUT_DELAY_DEFAULTS = {
    "input_key_delay": MULTI_KEY_DELAY_SECONDS,
    "input_item_prompt_delay": STORE_ITEM_PROMPT_DELAY_SECONDS,
    "input_tunnel_prompt_delay": TUNNEL_PROMPT_DELAY_SECONDS,
    "input_travel_prompt_delay": TRAVEL_PROMPT_DELAY_SECONDS,
}

# cmd-knowledge.cpp:111-113 emits the Home catalogue before opening the Home
# viewer, and the menu loop's plain inkey() read at line 69 does not flush
# input.  The trailing Escapes therefore close both menus after the response;
# they cannot suppress the catalogue.


TRAVEL_MACRO_TRIGGERS = {
    "\x1b`n!.": "\x0b",
    "\x1b`n\".": "\x0c",
    "\x1b`n#.": "\x0e",
    "\x1b`n$.": "\x0f",
    "\x1b`n%.": "\x10",
    "\x1b`n&.": "\x11",
    "\x1b`n'.": "\x12",
    "\x1b`n(.": "\x15",
    "\x1b`n>.": "\x14",
}
TRAVEL_MACRO_PREF_TRIGGERS = {
    "\x1b`n!.": "^K",
    "\x1b`n\".": "^L",
    "\x1b`n#.": "^N",
    "\x1b`n$.": "^O",
    "\x1b`n%.": "^P",
    "\x1b`n&.": "^Q",
    "\x1b`n'.": "^R",
    "\x1b`n(.": "^U",
    "\x1b`n>.": "^T",
}

# Decision reasons that legitimately hold the player on one tile and so must
# NOT feed the loop detector (searching a dead end, meleeing in place, waiting
# out a Word of Recall countdown, the bounded productive holds, fixed-quest
# attacks from one post, item use, ranged attacks and chests).  The knowledge,
# with each reason's bound, lives in the registry (hengbot.reasons
# STATIONARY_ROWS); these names are its views, read by _cell_loop_guard_applies
# (tests patch them).  scripts/reason_registry_lint.py fails on a hand list here.
STATIONARY_REASONS = reasons.stationary_set(reasons.HOLD)
STATIONARY_EXEMPT_REASONS = reasons.stationary_set(reasons.EXEMPT)
QUEST_COMBAT_REASON_PREFIXES = reasons.stationary_prefixes(reasons.QUEST_COMBAT)
STATIONARY_ACTION_PREFIXES = reasons.stationary_prefixes(reasons.ACTION)

# Consecutive town:blocked:* decisions before the bot stops itself. The block
# is a deliberate stationary latch, so this is a short fuse — it exists because
# store-door snapshots reset the cell-based loop guard and could otherwise hide
# the latched state forever.
TOWN_BLOCKED_STOP_LIMIT = 30
# Fighting, fleeing and the survival ladder in town answer a monster, not the
# blocked visit; a town:blocked:* line followed by a fight with a fleeing town
# monster is not thirty idle decisions (n1-c life-057 2026-10-31 08:45).
TOWN_FUSE_COMBAT_REASON_PREFIXES = (
    COMBAT_REASON_PREFIXES + SURVIVAL_PREFIXES + ("town:kill-mob",)
)
# Outermost town safety net. Policy-level repetition checks deliberately reset
# when gold, pack, or equipment changes, so transaction ping-pong can evade
# them forever. A continuous town residence this long is faulty regardless of
# the recorded reasons (about 25+ minutes at normal decision cadence).  A step
# that brings a walk closer to its goal than it has been is not counted
# (_town_walk_advanced): a trip is one decision as the game's travel makes it.
TOWN_RESIDENCE_STOP_LIMIT = 1500
# Defined in policy_constants so a reader of recorded rows can name it without
# importing the driver; re-exported here, where its operator banner lives.


def _declaration_requires_no_send(key: str | None, reason: str | None) -> bool:
    """The driver must stop before writing a command for a typed declaration defect."""
    return key is None and bool(reason and reason.startswith(
        "ownership:declaration-"))


def _count_owner_retirements(policy, retirements=1) -> None:
    """Count retirements since admitted work last made observed progress.

    The count is the retirement record's (retirements_without_progress); it
    no longer stops the visit.  Owner 2026-11-12: the owner-retired burst (the
    third retirement without progress) became the town visit's per-stage
    deadlines (town_visit_plan.STAGE_DEADLINES, town rebuild stage 3-5).
    """
    policy._owner_retired_no_progress_count = (
        getattr(policy, "_owner_retired_no_progress_count", 0) + retirements)


# Bookkeeping (periodic save/dump, character dump) runs between errand steps
# and is not errand work: its retirement is logged and forgiven but never
# counts toward the burst. Live 2026-10-09 01:02: two periodic character-dump
# retirements during a productive walk ended the visit as a burst.
BOOKKEEPING_RETIREMENT_PREFIXES = ("periodic:", "town:character-dump")


def _bookkeeping_retirement(policy, owners) -> bool:
    reason = policy.last_reason or ""
    return (bool(owners) and all(owner == "misc" for owner in owners)
            and reason.startswith(BOOKKEEPING_RETIREMENT_PREFIXES))


# The game's own receipt of a completed store trade (store/purchase-order.cpp,
# store/sell-order.cpp), Japanese and English builds.  n1-a life-487
# 2026-11-06 00:02/00:09: Home round trips that identified, sold and stashed
# (withdraw -> *Identify* -> deposit -> withdraw -> sell; buy -> deposit)
# leave the pack as it was, so the owners' vectors repeated and three
# retirements made owner-retired-burst although every cycle traded.  The
# store visit's own effect flag never rose for these one-shot operations.
# Each distinct receipt text is progress once per visit: repeating the same
# purchase or sale (a buy/sell or withdraw/deposit ping-pong) earns nothing.
TRADE_RECEIPT_PATTERNS = (
    re.compile(r"を \$\d+で購入しました。"),
    re.compile(r"を \$\d+で売却しました。"),
    re.compile(r"You bought .+ for \d+ gold\."),
    re.compile(r"You sold .+ for \d+ gold\."),
)


def _trade_receipts(snapshot) -> set:
    return {("trade-receipt", message)
            for message in (getattr(snapshot, "messages", None) or ())
            if isinstance(message, str)
            and any(pattern.search(message) for pattern in TRADE_RECEIPT_PATTERNS)}


def _observe_owner_retired_progress(policy, snapshot, key, observed_visit=None) -> None:
    """Settle bounded existing effect receipts and observed route minima.

    Slice 1 does not activate new all-kind business observers. Only a completed
    admitted execution with evidence, or the existing store effect observer,
    earns effect credit. Baselines, admissions and UI state changes earn none.
    """
    from hengbot.town_work import current_record
    state = getattr(policy, "_owner_retired_progress", None)
    visit = ((getattr(snapshot, "town_id", -1), snapshot.floor_key)
             if snapshot.in_town or snapshot.store is not None else None)
    if state is None or state["visit"] != visit:
        state = dict(visit=visit, routes={}, effects=set(), admitted=set(),
                     sequence=None, last_settlement={})
        policy._owner_retired_progress = state
        policy._owner_retired_no_progress_count = 0
        baseline = True
    else:
        baseline = False
    sequence = getattr(policy, "_decision_sequence", None)
    if visit is None or (sequence is not None and state["sequence"] == sequence):
        return
    state["sequence"] = sequence
    tokens = _trade_receipts(snapshot)
    magic_receipt = getattr(policy, "_magic_staff_buy_receipt", None)
    if magic_receipt is not None:
        tokens.add(("magic-staff-buy", *magic_receipt))
    for candidate in (observed_visit, getattr(policy, "_store_visit", None)):
        if (candidate is not None and candidate.operation_effect_observed
                and candidate.posted_sequence is not None):
            tokens.add(("store-effect", candidate.store_type, candidate.posted_sequence))
    if town_hold(policy) is not None:
        completed = (*offer_buffer(policy).no_steps,
                     *getattr(policy, "_decision_observed_execution_effects", ()))
        for producer, work_id, evidence, _, status in completed:
            if status == "done" and evidence and work_id in state["admitted"]:
                tokens.add(("execution-effect", producer, work_id, evidence))
    productive = bool(tokens - state["effects"]) and not baseline
    matched_effects = sorted(repr(token) for token in tokens - state["effects"])
    state["effects"].update(tokens)
    record = current_record(policy, key)
    minimum_before = None
    minimum_after = None
    inn_state = getattr(policy, "_town_inn_accounting", None)
    inn_receipt = (inn_state["receipt"] if inn_state is not None
                   and inn_state["sequence"] == sequence else None)
    if inn_receipt is not None:
        productive = productive or inn_receipt["productive"]
        minimum_before = inn_receipt["minimum_before"]
        minimum_after = inn_receipt["minimum_after"]
    if record is not None:
        claim = standing_claim(policy)
        execution = getattr(claim, "execution", None)
        # The work this decision sends ("acting") or observes ("awaiting"):
        # ClaimRegister.declare_execution has no "ready"/"posted" state, so
        # a sent command's later evidenced completion (a Home junk sweep's
        # observed destroy, n1-a life-464 2026-11-02 04:35) never earned
        # credit and three Home re-entries made a burst.
        if execution is not None and execution.state in {"acting", "awaiting"}:
            state["admitted"].add(execution.work_id)
        # Do not use the legacy vector's final integer: some walkers put
        # Manhattan distance there, and some do not name a target at all.
        # Measure the current admitted Reach goal on the observed legal map.
        goal = getattr(getattr(claim, "goal", None), "cell", None)
        arbiter = getattr(policy, "_town_turn_arbiter", None)
        owner = arbiter.owner_for_reason(policy.last_reason) if arbiter else None
        if goal is not None:
            goal = Position(*goal)
        elif owner in {"store-router", "equipment-txn", "survival"}:
            goal = getattr(policy, "_shopping_approach_goal", None)
        elif owner in {"detectors", "misc"} and hasattr(policy, "_staged_store_route_goal"):
            # A store walk staged on this decision under another label (the
            # progress seam's redirect, a loot label left standing) earns the
            # router's route credit.
            goal = policy._staged_store_route_goal()
        route_method = getattr(policy, "_town_map_goal_route", None)
        route = (route_method(snapshot, goal)
                 if route_method is not None and goal is not None and snapshot.store is None
                 else None)
        if route is not None and not (inn_receipt and (
                inn_receipt["owner"] is not None or inn_receipt.get("settled_owner") is not None)):
            target = (visit, route.target)
            rank = route.remaining_edges
            minimum = state["routes"].get(target)
            minimum_before = minimum
            minimum_after = rank if minimum is None else min(rank, minimum)
            if minimum is not None and rank < minimum:
                productive = True
            state["routes"][target] = minimum_after
    state["last_settlement"] = {
        "operation_identity": ((inn_receipt or {}).get("operation_identity")
                               or (record or {}).get("work_id")),
        "visit_epoch": getattr(policy, "_town_visit_epoch", None),
        "minimum_before": minimum_before,
        "minimum_after": minimum_after,
        "matched_effect_identity": matched_effects,
    }
    if productive:
        policy._owner_retired_no_progress_count = 0


def _policy_final_stop_required(policy) -> bool:
    reason = policy.last_reason or ""
    sequence = getattr(policy, "_decision_sequence", None)
    forgiven = (reason == "town:blocked:owner-retired"
                and sequence is not None
                and getattr(policy, "_owner_retired_forgiven_sequence", None) == sequence)
    return ((reason in POLICY_FINAL_STOP_REASONS and not forgiven)
            or reason.startswith(POLICY_FINAL_STOP_PREFIXES)
            or reason.startswith(("ownership:holder-silent:",
                                  "ownership:declaration-",
                                  "ownership:contract-conflict:fundraising:")))


def _policy_final_stop_kind(reason: str) -> str:
    """The incident kind of a policy-declared final stop."""
    if reason == "town:blocked:departure-unsatisfiable":
        return "departure-unsatisfiable"
    return reason


def _handle_owner_retirement(args, snapshot, key, policy, observed_visit=None):
    """The single driver retirement entrance, before polls and final stops."""
    _observe_owner_retired_progress(policy, snapshot, key, observed_visit)
    arbiter = getattr(policy, "_town_turn_arbiter", None)
    pending = bool(arbiter is not None and arbiter.retirement_pending)
    labelled = policy.last_reason == "town:blocked:owner-retired"
    if not (pending or labelled):
        return key
    # Independent typed failures retain their own final stop; log-only is
    # permission to forgive errand retirement alone.
    if _policy_final_stop_required(policy) and not labelled:
        if getattr(args, "owner_retired_log_only", False):
            _record_owner_retired_log_only(args, snapshot, key, policy, forgive=False)
        return key
    if getattr(args, "owner_retired_log_only", False):
        sequence = getattr(policy, "_decision_sequence", None)
        if sequence is not None and getattr(policy, "_owner_retired_handled_sequence", None) == sequence:
            return key
        policy._owner_retired_handled_sequence = sequence
        owners = arbiter.pending_retirement_owners if arbiter is not None else ()
        counted = 0 if _bookkeeping_retirement(policy, owners) else max(1, len(owners))
        _count_owner_retirements(policy, counted)
        # Every retirement is logged and forgiven; the visit's stage
        # deadlines bound it instead of a burst (town rebuild stage 3-5).
        _record_owner_retired_log_only(args, snapshot, key, policy, forgive=True)
        policy._owner_retired_forgiven_sequence = sequence
        if snapshot.store is not None:
            if policy.last_reason in IN_STORE_OPERATION_REASONS:
                # The retired in-store operation ends with its own exit:
                # ESC under the operation's reason is an in-store buy
                # without prompt gates, which the executor refuses and
                # the in-store breaker turns into a stop (D28, 2026-10-30
                # n1-c life-045 and four more captures).
                key = policy._in_store_leave(snapshot, IN_STORE_DONE_REASON)
            else:
                key = LEAVE_STORE_KEY
            # The exit replaces the decided key after _choose_key armed (or
            # did not arm) its visit; bind the visit to the exit posted now.
            policy.arm_store_leave(snapshot)
            from hengbot.town_work import bind_driver_override
            bind_driver_override(policy, key, site='cli.py:_handle_owner_retirement')
        return key
    else:
        policy.last_reason = "town:blocked:owner-retired"
    # Route empty/poll retirements through the existing final-stop machinery.
    return WAIT_KEY


def _record_owner_retired_log_only(args, snapshot, key, policy, *, forgive=True) -> None:
    """Log an owner retirement and give town owners a fresh budget."""
    arbiter = getattr(policy, "_town_turn_arbiter", None)
    telemetry = getattr(arbiter, "telemetry", None) if arbiter is not None else None
    from hengbot.town_work import current_record
    work = current_record(policy, key)
    progress_state = getattr(policy, "_owner_retired_progress", None) or {}
    settlement = progress_state.get("last_settlement") or {}
    arbiter_data = telemetry if isinstance(telemetry, dict) else {}
    retirement_data = getattr(arbiter, "_retirement_diagnostic", None) or {}
    producer_owner = arbiter_data.get("producer_owner")
    registration = (getattr(arbiter, "registry", {}).get(producer_owner)
                    if producer_owner is not None else None)
    d0 = {
        "schema": 1,
        "process_session_id": _TOWN_IDLE_D0_SESSION_ID,
        "build_version": os.environ.get("HENGBOT_BUILD_VERSION", HENGBOT_VERSION),
        "decision_sequence": getattr(policy, "_decision_sequence", None),
        "visit_epoch": getattr(policy, "_town_visit_epoch", None),
        "operation_identity": (settlement.get("operation_identity")
                               or (work or {}).get("work_id")),
        "operation_producer": (work or {}).get("producer"),
        "own_unsuccessful_count": retirement_data.get(
            "own_unsuccessful_count",
            getattr(arbiter, "_no_progress_by_owner", {}).get(producer_owner)
            if producer_owner is not None else None,
        ),
        "own_unsuccessful_bound": retirement_data.get(
            "own_unsuccessful_bound",
            registration.budget if registration is not None else None,
        ),
        "retirement_entry_points": retirement_data.get("entry_points", []),
        "trigger_category": retirement_data.get("trigger_category"),
        "recurrence_key": retirement_data.get("recurrence_key"),
        "recurrence_count": retirement_data.get("recurrence_count"),
        "recurrence_limit": retirement_data.get("recurrence_limit"),
        "last_pair_before": retirement_data.get("last_pair_before"),
        "last_pair_after": retirement_data.get("last_pair_after"),
        "minimum_before": settlement.get("minimum_before"),
        "minimum_after": settlement.get("minimum_after"),
        "matched_effect_identity": settlement.get("matched_effect_identity", []),
        "raw_key": key,
        "raw_reason": policy.last_reason,
        # An unforgiven retirement keeps the independent final stop it came
        # with (no burst since town rebuild 3-5): its key and reason stand.
        "final_key": (LEAVE_STORE_KEY if forgive and snapshot.store is not None else key),
        "final_reason": policy.last_reason,
    }
    record = {
        "time": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "turn": getattr(snapshot, "turn", None),
        "floor": list(getattr(snapshot, "floor_key", ()) or ()),
        "key": key,
        "reason": policy.last_reason,
        "retirement_reason": "town:blocked:owner-retired",
        "forgiven": forgive,
        "retirement_owners": list(arbiter.pending_retirement_owners) if arbiter is not None else [],
        "retirements_without_progress": getattr(policy, "_owner_retired_no_progress_count", 0),
        "arbiter": telemetry if isinstance(telemetry, dict) else None,
        "town_idle_d0": d0,
    }
    path = None
    if getattr(args, "decision_log", None):
        path = Path(args.decision_log).with_name("owner-retired-log-only.jsonl")
    if path is not None:
        try:
            with open(path, "a", encoding="utf-8") as stream:
                stream.write(json.dumps(record, ensure_ascii=False) + "\n")
        except OSError:
            pass
    outcome = "continuing" if forgive else "stopping"
    print(f"<owner-retired-log-only> turn={record['turn']} recorded; {outcome}",
          file=sys.stderr, flush=True)
    if forgive and arbiter is not None and hasattr(arbiter, "forgive_retirement"):
        arbiter.forgive_retirement()


def _policy_final_stop_banner(reason: str) -> str:
    if reason.startswith("ownership:contract-conflict:fundraising:"):
        return (f"<{reason}> fundraising has no valid purpose continuation; "
                "stopping the bot for investigation")
    if reason.startswith(TOWN_END_SURVIVAL_STOP_PREFIX):
        return (f"<{reason}> no town owner answered and this departure-minimum "
                "(survival) leaf is unmet; stopping the bot for investigation")
    if reason.startswith(OWNER_RETIRED_BURST_AFTER_PREFIX):
        return (f"<{reason}> three retirements in this town visit had no observed work "
                "or distance progress, the last on the typed wait "
                f"{reason[len(OWNER_RETIRED_BURST_AFTER_PREFIX):]}; "
                "stopping the bot for investigation")
    if reason.startswith(approach_answer.WAIT_STOP_PREFIX):
        return (f"<{reason}> the store approach yielded to the town's holder for "
                f"{approach_answer.WAIT_LIMIT} boards and the holder never finished; "
                "stopping the bot for investigation")
    if equipment_visit_journal.is_stop(reason):
        return equipment_visit_journal.stop_message(reason)
    if stationary_bounds.is_stop(reason):
        return stationary_bounds.stop_message(reason)
    if reason.startswith(plan_generic_gate.STOP_PREFIX):
        return plan_generic_gate.stop_message(reason)
    if reason.startswith(STAGE_DEADLINE_STOP_PREFIX):
        return (f"<{reason}> this town visit spent the stage's deadline of decisions "
                "(twice the measured per-visit maximum); stopping the bot for investigation")
    if reason.startswith(TOWN_END_SUPPLY_LOAD_STOP_PREFIX):
        return (f"<{reason}> the load the retention rules keep (weight or pack slots) refused the "
                "wanted wares on this visit's shelves; the record (supply_load_retained) names "
                "the refusals and the carried stacks; stopping the bot for investigation")
    if reason.startswith(TOWN_END_UNMET_STOP_PREFIX):
        return (f"<{reason}> no town owner answered, this departure condition "
                "is unmet and the mining cycle cannot leave; stopping the bot "
                "for investigation")
    if reason.startswith("ownership:holder-silent:"):
        return (f"<{reason}> the town claim has no safe continuation; "
                "stopping the bot for investigation")
    if reason.startswith("ownership:declaration-"):
        return (f"<{reason}> the town claim has no valid execution declaration; "
                "stopping the bot for investigation")
    messages = {
        "equipment-transaction:restore-blocked-terminal": "recoverable gear restored; missing owned items remain",
        "dark:locomotion-exhausted": "dark movement probes and remembered routes are exhausted",
        "town:blocked:departure-unsatisfiable": "no state-changing owner can satisfy the remaining departure conjunct",
        f"town:blocked:{ANGBAND_EXCHANGE_PACK_RETAINED}": "the exchange the Angband gate waits for has no pack slot, the Home is full and every carried stack is retained; the record (angband_exchange_pack_retained) names them",
        "town:blocked:overweight-home-unreachable": "the overweight character cannot reach Home to deposit surplus",
        "town:blocked:overweight-surplus-destroy-unobserved": "the posted destruction of an overweight surplus ware never showed on the board",
        "town:blocked:overweight-retained-only": "only retained items remain above the weight limit; the record names their retention reasons",
        "town:blocked:overweight-surplus-rebuy-loop": "the same overweight surplus item had to be sold twice in this town visit (sell/rebuy loop)",
        "town:blocked:home-withdraw-failed-stock-present": "Home still records the requested item after its bounded withdrawal failed",
        "town:blocked:owner-retired": "the town arbiter exhausted the selected owner's visit budget",
        "town:blocked:owner-retired-burst": "three retirements in this town visit had no observed work or distance progress",
        "town:blocked:home-known-empty-withdrawal": "current Home knowledge proves the requested withdrawal is absent",
        "town:blocked:procurement-home-unavailable": "required Home procurement is unavailable",
        "town:blocked:procurement-home-unroutable": "required Home procurement has no route",
        "town:blocked:shop-required-operation-uncomposable": "a required operation on the observed shop page could not be completed within its existing transaction budget",
        "town:blocked:survival-mana-no-charges": "MANA survival has no reachable Home device charge",
        "town:blocked:quest-reward-first": "a town-map quest reward holds the town and no owner can report or pick it up",
        "town:blocked:pack-full-no-room": "a quest reward held in town finds no free pack slot, and no carried stack can be shelved at Home, sold or destroyed",
        "town:blocked:recall-readiness-contradiction": "a recall was authorised and then contradicted with no state change",
        "town:blocked:walk-in-entrance-unavailable": "the mining plan refuses recall, and this town has no entrance the walk can use",
        "town:blocked:outpost-fare-no-sale": "no legal surplus or releasable reserved sale remains available to fund the Outpost return fare",
        "town:blocked:outpost-fare-return-route-unavailable": "the recovered Outpost fare has no admitted return route",
        "town:blocked:outpost-fare-recall-active": "a recall is already active during Outpost fare recovery",
        "town:blocked:destruction-means-spent-loop": means_spent_loop.STOP_MESSAGE,
        "town:blocked:guardian-bounce-no-alternate": "every entered dungeon's recall landing is a guardian floor the current kit cannot pass",
        "quest:blocked:opening-route": "the Q34 -> mining kit -> Q1 route cannot continue; inspect _opening_q1_failure in the policy checkpoint",
        "quest:blocked:q34-opening-door-locked": "the Q34 opening door stayed locked after the bounded lock-pick attempts",
        "quest:blocked:q34-final-door-locked": "the Q34 final door stayed locked after the bounded lock-pick attempts",
        "quest:blocked:q34-sequence-door-locked": "a Q34 door after the final door stayed locked after the bounded lock-pick attempts",
        "quest:blocked:q34-recovery-no-progress": "a posted Q34 recovery pickup made no progress",
        "quest:blocked:q34-throw-point-unreachable": "the approved Q34 throwing point has no route",
        "quest:blocked:q2-breach-tool": "the Q2 breach corridor still has walls and no Stone to Mud charge or qualifying digger is carried",
        "quest:blocked:q2-tower-recharge": "the Q2 Stone to Mud recharge trip to Morivant's Tower cannot continue; inspect _q2_tower_recharge.failure in the policy checkpoint",
        "quest:blocked:me-staff": "the Magic-Eater staff sequence cannot continue; inspect _me_staff_sequence.failure in the policy checkpoint",
        "quest:blocked:quest-patrol-rounds": "a KILL_ALL quest floor stayed unwon after the patrol's rounds (kill_all_patrol.ROUNDS); inspect the floor's remaining monsters",
        "quest:blocked:fixed-target-not-visible": "the fixed target cannot be confirmed from its approved throwing point",
        "quest:blocked:quest25-sealed-pocket-no-line": "Quest 25's sweep remembers only sealed cells and no melted granite wall of the map opens a line of fire to any of them (quest25_pocket NO_LINE_REASON); inspect battle.detected in q25-battle.json",
        "wilderness:no-safe-route": "global-map route to town is unavailable",
        deep_climb.STOP_REASON: deep_climb.STOP_MESSAGE,
        UNPROFITABLE_UNIQUE_FRUITLESS_REASON: "the disengage from an unprofitable unique spent FRUITLESS_DISENGAGE_LIMIT decisions without leaving the floor (policy._unprofitable_unique_disengage_key)",
        **torch_release.HALT_MESSAGES,
    }
    return f"<{reason}> {messages[reason]}; stopping the bot for investigation"
# Relocated from the travel-guard block: assert against the real constant so
# a retuned residence net cannot silently invert the guard ordering.
assert max(TOWN_TRAVEL_STALL_LIMIT, TOWN_TRAVEL_TURN_STALL_LIMIT) < TOWN_RESIDENCE_STOP_LIMIT


# The rest a recovering board exempts from the cell window is the game's rest command itself
# (REST_MACRO, cmd-move.cpp REST_UNTIL_DONE), whichever producer sent it.  A monster that moves
# while the player senses it (monster.ml: in view, or by telepathy) disturbs the rest
# (monster-floor/monster-move.cpp: disturb_move / disturb_near / disturb_high / disturb_unknown),
# so a rest beside monsters ends after a turn while the HP still rises.  The exemption was a list
# of reasons, and each new producer's rest was missed until it stopped a bot: the ordinary
# "rest" (n1-a life 490, 11-06 Q18), the 99F/100F battle's "angband-finale:rest" (n1-b life-411,
# 2026-11-21 13:59, 29 rests, HP 1041 -> 1111 of 1153) and Quest 33's
# "quest-strategy:summoned-rest" (n1-c life-220, 2026-11-22 18:29, 40 rests on (2,4), HP
# 737 -> 973 of 978).


def _melted_a_wall(snapshot) -> bool:
    """The board names a wall turned to mud (effect/effect-feature.cpp, sealed_pocket's
    MELTED_MESSAGES): the previous board's Stone to Mud use changed the map."""
    from hengbot.sealed_pocket import MELTED_MESSAGES

    return any(text in message for message in getattr(snapshot, "messages", ())
               for text in MELTED_MESSAGES)


def _rest_recovering(previous_player, player) -> bool:
    """The rest sent on the previous board restored something: HP or MP rose, or an
    ailment the rest wears off eased."""
    if previous_player is None:
        return False
    ailments = ("blind", "confused", "afraid", "poisoned", "stunned", "cut",
                "paralyzed", "hallucinated")
    eased = sum(getattr(previous_player, name) for name in ailments) > sum(
        getattr(player, name) for name in ailments)
    ranks = any(
        before is not None and after is not None and after < before
        for before, after in ((previous_player.cut_rank, player.cut_rank),
                              (previous_player.stun_rank, player.stun_rank)))
    return player.hp > previous_player.hp or player.mp > previous_player.mp or eased or ranks


def _cell_loop_guard_applies(
    snapshot, reason: str, previous_position=None, previous_player=None, key=None, policy=None
) -> bool:
    """Leave town repetition to the policy's bounded repair path.

    Town deliberately has its own cycle/no-progress counters and a visible
    blocked-state stop.  Feeding the same decisions to the generic dungeon
    cell guard can stop the bot before ``town:cycle-break`` is emitted.

    A rest (``key`` is the game's rest command, REST_MACRO) on the same cell that is recovering
    (``previous_player`` is the player of the previous guarded board) is no loop: a monster moving in
    view or in the ESP range disturbs it after one turn, and n1-a life 490
    (2026-11-06, Q18) stopped after 40 rests on (1,12) with HP 550 -> 604
    of 716.  A rest that restores nothing still counts.
    """
    if snapshot.inside_arena:
        return False  # a closed room with one fight: arena.py
    if previous_position is None:
        previous_position = snapshot.player.position
    if (
        key == REST_MACRO
        and previous_position == snapshot.player.position
        and _rest_recovering(previous_player, snapshot.player)
    ):
        return False
    if (
        policy is not None
        and previous_position == snapshot.player.position
        and tunnel_feasibility.digging_on(policy, snapshot, key)
    ):
        # A dig in progress on one cell (``key`` digs on, the board reports the previous try)
        # is no loop under any reason; its bound is the dig predicate's (tunnel_feasibility
        # ``digging_on``: n1-c life-225, 2026-11-29, rubble on Angband 69F).
        return False
    if previous_position == snapshot.player.position and _melted_a_wall(snapshot):
        # A Stone to Mud use from this cell turned a wall to mud (the board names it): the
        # map changed, no loop.  A battle's stand opens a line through several walls and a
        # sealed pocket digs a tunnel one wall a use from where the player stands; n1-b
        # life-411 (Angband 99F, 2026-11-21 13:18) melted twelve walls from (11,169) and
        # twelve from (4,192), each use a wall, and the window stopped it as confined.  A use
        # that melts nothing names no wall and still counts.
        return False
    if (previous_position == snapshot.player.position and reasons.strikes(reason)
            and ranged_progress.shot_landed(snapshot)):
        # The attack goes on from this cell and the board reports that the previous shot hit
        # (ranged_progress ``shot_landed``): the target lost HP and a round was spent, no loop.
        # n1-a life-546 (Angband 58F, 2026-11-30 23:32): 37 bolts at a never-moving unique, the
        # health bar from 10 stars to 2, stopped as confined.  A volley that hits nothing (bolts
        # on glass, n1-c life-216 2026-11-18) names no hit and still counts.
        return False
    return (
        not snapshot.in_town
        and not (
            previous_position == snapshot.player.position
            and reasons.stationary_matches(
                reason,
                STATIONARY_REASONS,
                STATIONARY_EXEMPT_REASONS,
                QUEST_COMBAT_REASON_PREFIXES + STATIONARY_ACTION_PREFIXES,
            )
        )
    )


CELL_WINDOW_CLEAR, CELL_WINDOW_HOLD, CELL_WINDOW_COUNT = "clear", "hold", "count"


def _cell_window_entry(snapshot, reason: str, previous_board=None, key=None, policy=None) -> str:
    """What the dungeon loop does with this decision in the cell window.

    ``CELL_WINDOW_CLEAR``: the cell guard does not apply (``_cell_loop_guard_applies``), and the
    window is emptied.  ``CELL_WINDOW_HOLD``: the board shows the loot on the player's cell and in
    the pack worked through since the previous guarded board (loot_progress ``advanced``); the
    decision is not counted and the window is kept, so the steps of a cycle that do not advance
    still fill it.  ``CELL_WINDOW_COUNT``: the cell goes into the window.  ``previous_board`` is
    the previous guarded board (None for the first).
    """
    previous_position = previous_board.player.position if previous_board is not None else None
    previous_player = previous_board.player if previous_board is not None else None
    if not _cell_loop_guard_applies(
        snapshot, reason, previous_position, previous_player, key, policy
    ):
        return CELL_WINDOW_CLEAR
    if loot_progress.advanced(previous_board, snapshot):
        return CELL_WINDOW_HOLD
    return CELL_WINDOW_COUNT


def _uses_multiplier_combat_grace(reason: str) -> bool:
    """Recognize the fundraising multiplier-combat label."""
    return reason.startswith("fundraise:eliminate-multiplier")


def _advance_town_blocked_streak(
    streak: int,
    reason: str,
    *,
    key: str | None = None,
    in_town: bool = True,
    floor_changed: bool = False,
    durable_progress: bool = False,
    consecutive: bool = False,
    advancing: bool = False,
) -> int:
    """Count unproductive decisions during one uninterrupted town visit.

    ``advancing`` is a step of the same claim that closed the distance to its
    declared Reach goal: the walk the block handed over to, not another
    unproductive decision (n1-c life-057 2026-10-31 08:34, a 44-step walk to
    the town's down staircase after one town:blocked line).
    """
    if floor_changed or not in_town:
        return 0
    if durable_progress:
        streak = 0
    # Only a WAIT actually spends the policy's registered escape budget. Let
    # those waits reach its visible terminal; ESC, step-off, and travel keys
    # remain covered by the short town-block fuse.
    if (
        key == WAIT_KEY
        and reason == "town:blocked:repetition"
        and reason in ESCAPE_BUDGETED_WAIT_LIMITS
    ):
        return streak
    # A sustained run of the repetition latch's own departure -- the walk to
    # the entrance, the recall countdown -- is the remedy the block hands over
    # to, not another unproductive decision.  Counting every step stopped a
    # latched visit 29 steps into a long Outpost walk to the entrance (c4-a
    # life-004 20261017-033140).  The first departure decision still counts,
    # so a cycle that only touches the departure once per lap keeps its fuse.
    if consecutive and reason.startswith(
        ("town:repetition-depart", "town:wait-recall")
    ):
        return streak
    if reason.startswith("town:blocked:"):
        return streak + 1
    if advancing or reason.startswith(TOWN_FUSE_COMBAT_REASON_PREFIXES):
        return streak
    if streak and reason != "shop:leave":
        return streak + 1
    return streak


def _advance_town_blocked_iteration(
    policy,
    snapshot,
    streak: int,
    previous_durable_state,
    *,
    key: str | None = None,
    floor_changed: bool = False,
):
    """Apply the production town-fuse projection and authoritative gate."""
    current_durable_state = policy._town_progress_fingerprint(snapshot)
    durable_progress = (
        previous_durable_state is not None
        and current_durable_state != previous_durable_state
    )
    previous_reason = getattr(policy, "_town_fuse_previous_reason", None)
    policy._town_fuse_previous_reason = policy.last_reason
    # The town hold's Reach progress of this decision: (claim_id, distance).
    reach = decision_reach(policy)
    previous_reach = getattr(policy, "_town_fuse_previous_reach", None)
    policy._town_fuse_previous_reach = reach
    streak = _advance_town_blocked_streak(
        streak,
        policy.last_reason,
        key=key,
        in_town=snapshot.in_town,
        floor_changed=floor_changed,
        durable_progress=durable_progress,
        consecutive=previous_reason == policy.last_reason,
        advancing=(
            reach is not None
            and previous_reach is not None
            and reach[0] == previous_reach[0]
            and reach[1] < previous_reach[1]
        ),
    )
    return streak, current_durable_state


def _town_walk_advanced(
    reach: tuple[int, int] | None, best_reach: tuple[int, int] | None
) -> tuple[bool, tuple[int, int] | None]:
    """Whether this decision's walk beat its claim's best distance, and the new best.

    ``reach`` is the decision's town-hold Reach progress (``decision_reach``:
    claim id, distance to the claim's goal on the board the decision was made
    on).  A decision advances when its claim is the claim of ``best_reach`` and
    its distance is strictly below the best that claim reached; the first
    decision of a claim never advances.  A claim therefore advances at most its
    starting distance times, so a walk is finite however it is cut up: the
    game's travel goes to the entrance in one decision, but every disturb()
    with stop_travel ends it after a step (core/disturbance.cpp:46-63; a
    sensed hostile's move, telepathy included, under disturb_unknown -- a
    race never killed, on by default -- or disturb_high,
    monster-floor/monster-move.cpp:457-463), and the bot re-issues it each
    decision (n1-b life-437 2026-12-08 15:47, a telepathic Mind Flayer and an
    Ixitxachitl priest in the town's water).
    """
    if reach is None:
        return False, best_reach
    if best_reach is None or best_reach[0] != reach[0]:
        return False, reach
    if reach[1] < best_reach[1]:
        return True, reach
    return False, best_reach


def _advance_town_residence_streak(
    streak: int,
    previous_floor_key: tuple | None,
    floor_key: tuple,
    advanced: bool = False,
) -> int:
    """Count decisions in one uninterrupted residence on the town floor.

    A decision that ``advanced`` its walk (``_town_walk_advanced``) is the
    route's length, not another decision of the visit's work: it is not
    counted, so a trip costs the same whether the game's travel reached the
    entrance in one decision or was cut after every step.
    """
    if floor_key != previous_floor_key:
        streak = 0
    if floor_key[0] == 0 and floor_key[1] == 0:
        return streak if advanced else streak + 1
    return 0


def _floor_transition_needs_prompt_clear(
    previous_floor_key: tuple | None, floor_key: tuple
) -> bool:
    """Clear level-arrival messages once before sending the first floor action."""
    return previous_floor_key is not None and floor_key != previous_floor_key


def _objective_for_reason(reason: str) -> str:
    if reason == "loop-detected":
        return "Stopped for loop investigation"
    prefix = reason.split(":", 1)[0]
    if prefix in {"flee", "unseen", "summoner", "item"}:
        return "Survive and disengage"
    if prefix in {"melee", "hunt"}:
        return "Fight visible threats"
    if prefix == "return":
        return "Return to town"
    if prefix in {"shop", "home", "town", "identify", "equipment"}:
        return "Town maintenance and resupply"
    if prefix == "fundraise":
        return "Raise funds on Yeek cave level 1"
    if prefix == "victory":
        return "Collect conquest drops and return"
    if reason in {"pickup", "seek-loot"}:
        return "Collect visible floor items"
    if prefix in {"descend", "seek-downstairs", "approach-descent", "clear-descent"}:
        return "Reach the next dungeon level"
    if prefix in {"explore", "probe", "search", "breakout", "stuck"}:
        return "Explore and break out of dead ends"
    if prefix in {"rest", "eat", "wield-light", "refill-light"}:
        return "Recover and maintain supplies"
    if prefix in {"confused", "wait"}:
        return "Wait safely"
    return "Continue conservative progression"


def _command_state_signature(snapshot, reason: str, key: str) -> tuple:
    """Return the stable, player-visible state relevant to command progress."""
    store_signature = None
    if snapshot.store is not None:
        store_signature = (
            snapshot.store.store_type,
            tuple(snapshot.store.items),
        )
    return (
        snapshot.floor_key,
        snapshot.turn,
        snapshot.player,
        tuple(snapshot.inventory),
        tuple(snapshot.equipment),
        store_signature,
        reason,
        key,
    )


def _advance_stalled_command_count(
    count: int,
    *,
    signature: tuple,
    previous_signature: tuple | None,
) -> int:
    """Count repeated commands that consume no turn and change no useful state."""
    if signature == previous_signature:
        return count + 1
    return 0


def _last_activity_after_read(last_activity: float, now: float, chunk: str) -> float:
    """Treat a partial snapshot write as live emitter activity.

    Live snapshots can be several megabytes.  Waiting for the terminating
    newline before refreshing the stall clock lets the prompt recovery path
    enqueue Escapes while the emitter is still writing.  Those Escapes then sit
    ahead of the policy command and manufacture a stream of stale snapshots.
    """
    return now if chunk else last_activity


def _delay_spec_after_macro_key(
    key: str,
    index: int,
    *,
    in_store: bool = False,
    input_delays: Mapping[str, float] = INPUT_DELAY_DEFAULTS,
) -> tuple[float, str | None]:
    """Return the delay and telemetry category after one macro character."""
    if len(key) <= 1 or index >= len(key) - 1:
        return 0.0, None
    # Store buy/sell and in-store inscription prompt chains do not flush input;
    # they are synchronized entirely by key count and are safe as one blast.
    if in_store and key[0] in {"d", "p", "{"}:
        return 0.0, None
    if key.startswith("T") and index == 0:
        return input_delays["input_tunnel_prompt_delay"], "input:tunnel-prompt"
    if is_travel_macro(key) and index in {1, 2, 3}:
        return input_delays["input_travel_prompt_delay"], "input:travel-prompt"
    # f/v raise an item-selection prompt before the direction prompt, the same
    # settle shape as store drop/get.
    if key[0] in {"d", "g", "f", "v"} and index == 0:
        return input_delays["input_item_prompt_delay"], "input:item-prompt"
    if key[0] in {"p", "d"} and key[index].isdigit() and key[index + 1].isdigit():
        return STORE_QUANTITY_DIGIT_DELAY_SECONDS, "input:quantity-digit"
    return input_delays["input_key_delay"], "input:generic-prompt"


def _delay_after_macro_key(
    key: str,
    index: int,
    *,
    in_store: bool = False,
    input_delays: Mapping[str, float] = INPUT_DELAY_DEFAULTS,
) -> float:
    """Return the prompt-settling delay after one character in a macro."""
    return _delay_spec_after_macro_key(
        key, index, in_store=in_store, input_delays=input_delays
    )[0]


def _add_input_delay_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--input-key-delay",
        type=float,
        default=MULTI_KEY_DELAY_SECONDS,
    )
    parser.add_argument(
        "--input-item-prompt-delay",
        type=float,
        default=STORE_ITEM_PROMPT_DELAY_SECONDS,
    )
    parser.add_argument(
        "--input-tunnel-prompt-delay",
        type=float,
        default=TUNNEL_PROMPT_DELAY_SECONDS,
    )
    parser.add_argument(
        "--input-travel-prompt-delay",
        type=float,
        default=TRAVEL_PROMPT_DELAY_SECONDS,
    )


def _input_delay_values(args: argparse.Namespace) -> dict[str, float]:
    return {name: getattr(args, name) for name in INPUT_DELAY_DEFAULTS}


def _intentional_action_wait_category(key: str, reason: str) -> str | None:
    """Classify commands whose purpose is to spend time without repositioning."""
    if key.startswith("R"):
        return f"action:{reason or 'rest'}"
    if key == "5":
        return f"action:{reason or 'wait'}"
    return None


def _command_response_grace(key: str, reason: str) -> float:
    """Extra snapshot silence allowed only for genuinely multi-turn commands."""
    repeat_command = (
        is_travel_macro(key)
        or key.startswith("T")
        or (key.startswith("R") and len(key) > 1)
        or key.startswith(".")
    )
    if repeat_command:
        if reason == "shop:travel":
            # A rejected symbol selection stays in point_target without
            # consuming a turn.  Do not grant that modal selector the full
            # multi-turn travel window: one share of the existing no-progress
            # allowance is enough to distinguish prompt settling from silence.
            return COMMAND_RESPONSE_GRACE / TOWN_TRAVEL_STALL_LIMIT
        return COMMAND_RESPONSE_GRACE
    return 0.0


def _bot_play_macro_pref_path(monrace_path: Path) -> Path | None:
    """Find bot-test.prf beside the lib tree used by the running game.

    ``-u BOT_PLAY`` selects the savefile, but Hengband loads character prefs by
    PlayerType.base_name. The established BOT_PLAY character is named bot-test.
    """
    try:
        hengband_root = monrace_path.resolve().parents[2]
    except (IndexError, OSError):
        return None
    return hengband_root / "lib" / "user" / "bot-test.prf"


def _valid_bot_play_macro_pref(path: Path) -> bool:
    try:
        text = path.read_text(encoding="ascii")
    except (OSError, UnicodeError):
        return False
    if BOT_PLAY_MACRO_PREF_MARKER not in text:
        return False
    normalized = text.replace("\r\n", "\n")
    # The input cadence above assumes the game no longer discards queued keys,
    # which this pref line is what actually guarantees. Verify it here rather
    # than trusting it: a pref that lost the line must fall back to the slow
    # macro-less path instead of silently typing into a flushing terminal.
    if "\nX:flush_failure\n" not in f"\n{normalized}\n":
        return False
    # A bare Enter at the command loop opens the command menu and can consume a
    # following macro as menu navigation. Keep that menu disabled for BOT_PLAY.
    if "\nX:command_menu\n" not in f"\n{normalized}\n":
        return False
    tunnel_bindings_valid = all(
        f"A:T{direction}\nP:{trigger}" in normalized
        for direction, trigger in TUNNEL_MACRO_PREF_TRIGGERS.items()
    )
    travel_bindings_valid = all(
        f"A:{macro.replace(chr(27), r'\e')}\nP:{trigger}" in normalized
        for macro, trigger in TRAVEL_MACRO_PREF_TRIGGERS.items()
    )
    return tunnel_bindings_valid and travel_bindings_valid


def _bot_play_macros_ready(
    state_file: Path,
    monrace_path: Path,
    window_pid: int | None,
) -> bool:
    """Whether this game process loaded the verified BOT_PLAY macro file.

    The lifecycle writes hengband.pid immediately after process creation. The
    pref must predate that marker: a pref installed while an existing game is
    running is not in that process's macro table and must use the slow fallback.
    """
    if not window_pid:
        return False
    pref_path = _bot_play_macro_pref_path(monrace_path)
    pid_path = state_file.parent / "hengband.pid"
    if pref_path is None or not _valid_bot_play_macro_pref(pref_path):
        return False
    try:
        recorded_pid = int(pid_path.read_text(encoding="ascii").strip())
        return (
            recorded_pid == window_pid
            and pref_path.stat().st_mtime_ns <= pid_path.stat().st_mtime_ns
        )
    except (OSError, ValueError):
        return False


def _transport_key(key: str, tunnel_macros_ready: bool) -> str:
    if tunnel_macros_ready and key in TRAVEL_MACRO_TRIGGERS:
        return TRAVEL_MACRO_TRIGGERS[key]
    if tunnel_macros_ready and len(key) == 2 and key[0] == "T":
        return TUNNEL_MACRO_TRIGGERS.get(key[1], key)
    return key


def _write_posted_character(
    path: Path | None,
    character: str,
    composed_key: str,
    character_index: int,
    decision: dict | None,
) -> None:
    """Record one successfully posted WM_CHAR, including its decision join."""
    if path is None:
        return
    with path.open("a", encoding="utf-8") as file:
        json.dump(
            {
                "time": datetime.now().astimezone().isoformat(),
                "character": character,
                "character_repr": repr(character),
                "composed_key": composed_key,
                "character_index": character_index,
                "decision": decision,
            },
            file,
            ensure_ascii=False,
        )
        file.write("\n")


def _decision_record(
    snapshot,
    key: str,
    reason: str,
    procurement_requirements: list[dict] | None = None,
    abandoned_quest_carry_requirements: dict[str, str] | None = None,
    over_extension: dict | None = None,
    depth_safety: dict | None = None,
    threat_prediction: dict | None = None,
    equipment_optimization: dict | None = None,
    loot: dict | None = None,
    mining: dict | None = None,
    fundraising: dict | None = None,
    town_plan: dict | None = None,
    fixedquest_readiness: dict | None = None,
    departure_block: dict | None = None,
    cross_town_shopping: dict | None = None,
    quest_strategy: dict | None = None,
    escape_ladder: dict | None = None,
    shop_selector: dict | None = None,
    identification_source_reservation: dict | None = None,
    map_memory: dict | None = None,
    descent_refusal: str | None = None,
    home_scan: dict | None = None,
    choke_engagement: dict | None = None,
    town_teleport_refusal: dict | None = None,
    read: dict | None = None,
    town_stall_report: dict | None = None,
    decision_sequence: int | None = None,
    timing: dict | None = None,
    equipment_mutation_report: str | None = None,
    home_visit_report: str | None = None,
    hunt_report: str | None = None,
    prompt_owner_handoff: str | None = None,
    home_procurement_fallthrough: dict | None = None,
    shopping_approach_store_type: int | None = None,
    store_visit: dict | None = None,
    acquire_store_visit_called: bool = False,
    requested_owner: str | None = None,
    requested_store: int | None = None,
    acquire_result: str | None = None,
    arbiter: dict | None = None,
    home_route_refusal: dict | None = None,
    retention_reservations: list[dict] | None = None,
    deposit_keep_conflict: dict | None = None,
    home_gate: dict | None = None,
    staged_prompt_chain: dict | None = None,
    home_atomic_withdraw: dict | None = None,
    home_candidate_waiting: bool | None = None,
    identification_need: str | None = None,
    rung: str | None = None,
    terminal_admission: list | None = None,
    town_idle_d0: dict | None = None,
) -> dict:
    player = snapshot.player
    active_status = [
        name
        for name in (
            "blind",
            "confused",
            "afraid",
            "poisoned",
            "stunned",
            "cut",
            "paralyzed",
            "hallucinated",
        )
        if getattr(player, name)
    ]
    return {
        "time": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "decision_sequence": decision_sequence,
        "turn": snapshot.turn,
        "objective": _objective_for_reason(reason),
        "reason": reason,
        "key": key,
        "home_candidate_waiting": home_candidate_waiting,
        "identification_need": identification_need,
        # The rung the town hold ranked this decision at, and the town
        # terminal admissions it refused (town_terminal).  Absent on a row no
        # ``choose_key`` produced.
        **({"rung": rung} if rung else {}),
        **({"terminal_admission": terminal_admission} if terminal_admission else {}),
        **(
            {"home_atomic_withdraw": home_atomic_withdraw}
            if home_atomic_withdraw
            else {}
        ),
        "acquire_store_visit_called": acquire_store_visit_called,
        "requested_owner": requested_owner,
        "requested_store": requested_store,
        "acquire_result": acquire_result,
        "prompt_owner_handoff": prompt_owner_handoff,
        "store_visit": store_visit,
        "shopping_approach_store_type": shopping_approach_store_type,
        **(
            {"grid_map_schema_error": True}
            if snapshot.grid_map_schema_error
            else {}
        ),
        **({"arbiter": arbiter} if arbiter is not None else {}),
        **({"town_idle_d0": town_idle_d0} if town_idle_d0 is not None else {}),
        # Preserve the player-visible evidence associated with the exact board
        # against which this key was chosen.  In particular, repeat counters in
        # the message line let an incident review distinguish a newly rejected
        # command from an older message carried by a later snapshot.
        "messages": list(snapshot.messages),
        "floor": {
            "dungeon_id": snapshot.floor_key[0],
            "level": snapshot.floor_key[1],
            "quest_id": snapshot.floor_key[2],
            **(
                {"feeling": snapshot.feeling}
                if snapshot.feeling is not None
                else {}
            ),
        },
        **(
            {"light_radius": snapshot.light_radius}
            if snapshot.light_radius is not None
            else {}
        ),
        **(
            {"unsafe_rows_malformed": True}
            if snapshot.unsafe_rows_malformed
            else {}
        ),
        "position": {"y": player.position.y, "x": player.position.x},
        "player": {
            "level": player.level,
            "hp": player.hp,
            "max_hp": player.max_hp,
            "mp": player.mp,
            "max_mp": player.max_mp,
            "gold": player.gold,
            "food_state": player.food_state,
            "status": active_status,
            # The Word of Recall countdown bounds every *:wait-recall hold
            # (randint0(21) + 15 ticks of 10 game turns).  Without it a
            # watcher reading only these rows took a fast character's ~100
            # identical town waits for a stall (n1-b life-411 2026-11-18
            # 22:40 stall:town:wait-recall, 283 of up to 350 game turns).
            "recalling": player.recalling,
        },
        "inventory": {
            "used": len(snapshot.inventory),
            "free": max(0, PACK_CAPACITY - len(snapshot.inventory)),
        },
        "procurement_requirements": procurement_requirements or [],
        "abandoned_quest_carry_requirements": (
            abandoned_quest_carry_requirements or {}
        ),
        "visible_hostiles": sum(monster.hostile for monster in snapshot.visible_monsters),
        "threat_prediction": threat_prediction or {},
        "store_type": snapshot.store.store_type if snapshot.store is not None else None,
        "over_extension": over_extension or {},
        "depth_safety": depth_safety or {},
        "equipment_optimization": equipment_optimization or {},
        "loot": loot or {},
        "mining": mining or {},
        "fundraising": fundraising or {},
        **({"town_plan": town_plan} if town_plan else {}),
        **({"fixedquest_readiness": fixedquest_readiness} if fixedquest_readiness else {}),
        # A missing key can mean either that the departure gate was not
        # evaluated this decision or that it evaluated ready and returned {}.
        # Consumers must not distinguish those byte-identical cases.
        **({"departure_block": departure_block} if departure_block else {}),
        **(
            {"cross_town_shopping": cross_town_shopping}
            if cross_town_shopping
            else {}
        ),
        **({"quest_strategy": quest_strategy} if quest_strategy is not None else {}),
        **({"escape_ladder": escape_ladder} if escape_ladder else {}),
        **({"shop_selector": shop_selector} if shop_selector else {}),
        **({"home_gate": home_gate} if home_gate else {}),
        **(
            {"staged_prompt_chain": staged_prompt_chain}
            if staged_prompt_chain is not None
            else {}
        ),
        **(
            {"identification_source_reservation": identification_source_reservation}
            if identification_source_reservation
            else {}
        ),
        "map_memory": map_memory or {},
        **({"descent_refusal": descent_refusal} if descent_refusal else {}),
        **({"home_scan": home_scan} if home_scan else {}),
        **({"choke_engagement": choke_engagement} if choke_engagement else {}),
        **(
            {"town_teleport_refusal": town_teleport_refusal}
            if town_teleport_refusal
            else {}
        ),
        **({"read": read} if read else {}),
        **({"town_stall_report": town_stall_report} if town_stall_report else {}),
        **({"timing": timing} if timing is not None else {}),
        **(
            {"equipment_mutation_report": equipment_mutation_report}
            if equipment_mutation_report is not None
            else {}
        ),
        **(
            {"home_visit_report": home_visit_report}
            if home_visit_report is not None
            else {}
        ),
        **(
            {"home_route_refusal": home_route_refusal}
            if home_route_refusal is not None
            else {}
        ),
        "retention_reservations": retention_reservations or [],
        **(
            {"deposit_keep_conflict": deposit_keep_conflict}
            if deposit_keep_conflict is not None
            else {}
        ),
        **({"hunt_report": hunt_report} if hunt_report is not None else {}),
        **(
            {"home_procurement_fallthrough": home_procurement_fallthrough}
            if home_procurement_fallthrough is not None
            else {}
        ),
    }


class EconomyLedger:
    """Append confirmed gold changes with the command that caused them."""

    def __init__(self, path: Path | None) -> None:
        self.path = path
        self.previous_gold: int | None = None
        self.previous_reason: str | None = None
        self.previous_key: str | None = None
        self.previous_store_type: int | None = None
        self.previous_floor: tuple[int, int, int] | None = None

    def prime(self, snapshot) -> None:
        self.previous_gold = snapshot.player.gold
        self.previous_store_type = (
            snapshot.store.store_type if snapshot.store is not None else None
        )
        self.previous_floor = snapshot.floor_key

    def observe(self, snapshot, key: str, reason: str) -> dict | None:
        current_gold = snapshot.player.gold
        event = None
        if self.previous_gold is not None and current_gold != self.previous_gold:
            delta = current_gold - self.previous_gold
            event = {
                "time": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                "turn": snapshot.turn,
                "kind": "income" if delta > 0 else "expense",
                "amount": abs(delta),
                "delta": delta,
                "gold_before": self.previous_gold,
                "gold_after": current_gold,
                "cause_reason": self.previous_reason or "unattributed",
                "cause_key": self.previous_key or "",
                "store_type": self.previous_store_type,
                "floor": {
                    "dungeon_id": self.previous_floor[0],
                    "level": self.previous_floor[1],
                    "quest_id": self.previous_floor[2],
                } if self.previous_floor is not None else None,
            }
            if self.path is not None:
                try:
                    rotate_log(
                        self.path,
                        getattr(self, "rotate_bytes", DEFAULT_LOG_ROTATE_BYTES),
                        getattr(self, "generations", DEFAULT_LOG_GENERATIONS),
                    )
                    self.path.parent.mkdir(parents=True, exist_ok=True)
                    with self.path.open("a", encoding="utf-8") as file:
                        json.dump(event, file, ensure_ascii=False)
                        file.write("\n")
                except OSError as exc:
                    print(f"failed to write economy log: {exc}", file=sys.stderr)

        self.previous_gold = current_gold
        self.previous_reason = reason
        self.previous_key = key
        self.previous_store_type = (
            snapshot.store.store_type if snapshot.store is not None else None
        )
        self.previous_floor = snapshot.floor_key
        return event


def _over_extension_state(policy) -> dict:
    """Surface the policy's over-extension counters so the switch is observable.

    The decision to abandon an over-deep dungeon builds up across several dives in
    private policy state; exposing it here lets the viewer (and a watching human)
    see the streak climb and the alternate target get chosen, instead of the switch
    appearing from nowhere.
    """
    knowledge = getattr(policy, "_dungeon_knowledge", {}) or {}

    def name(dungeon_id):
        if dungeon_id is None:
            return None
        info = knowledge.get(dungeon_id)
        return info.name if info is not None else None

    target = getattr(policy, "_target_dungeon_id", None)
    alternate = getattr(policy, "_alternate_dungeon", None)
    return {
        "target_dungeon_id": target,
        "target_dungeon": name(target),
        "over_extended_dive_streak": getattr(policy, "_target_empty_dives", 0),
        "alternate_dungeon_id": alternate,
        "alternate_dungeon": name(alternate),
        "last_overextended_depth": getattr(policy, "_last_overextended_depth", 0),
        "alternate_target_depth": dive_floor.target(policy),
        "dive_loot": getattr(policy, "_dive_loot", 0),
        "dive_kept_loot": getattr(policy, "_dive_kept_loot", 0),
        "dive_emergencies": getattr(policy, "_dive_emergencies", 0),
        # The dive's over-extension evidence (escapes and emergency *Destruction*, escape_count)
        # and a held character's lowered Angband cap (overextend_ceiling).
        "dive_overextend_total": getattr(policy, "_dive_escapes_total", 0),
        "angband_overextend_ceiling": getattr(policy, "_overextend_ceiling", 0) or None,
        # The dive in progress is the finale's expedition: no streak evidence (over_extension).
        "dive_expedition": bool(getattr(policy, "_dive_expedition", False)),
        "last_return_trigger": getattr(policy, "_last_return_trigger", None),
    }


def _mining_state(policy) -> dict:
    """Surface the mining coverage counters so the user's design goal —
    collect every low-dig-cost treasure before leaving a floor — is verifiable
    live: detected_total should end ~equal to collected, with dropped the
    (small) walk-failure remainder."""
    known = getattr(policy, "_known_treasure", None) or set()
    dropped_set = getattr(policy, "_mining_dropped_veins", None) or set()
    collected = getattr(policy, "_mining_veins_collected", 0)
    dropped = getattr(policy, "_mining_veins_dropped", 0)
    remaining = len(known - dropped_set)
    return {
        "collected": collected,
        "dropped": dropped,
        "remaining_known": remaining,
        "detected_total": collected + dropped + remaining,
        "sweep_done": getattr(policy, "_mining_sweep_done", False),
        "sweep_steps": getattr(policy, "_mining_sweep_steps", 0),
    }


def _fundraising_state(snapshot, policy) -> dict:
    mode = getattr(policy, "_fundraising_mode", None)
    return {
        "mode": mode,
        "planned_runs": getattr(policy, "_planned_mining_runs", None),
        "kit_secured": policy._fundraising_kit_secured(snapshot),
        "gold_trigger": (
            snapshot.in_town
            and snapshot.player.class_id >= 0
            and snapshot.player.gold < FUNDRAISING_START_GOLD
            and mode in {"prepare", "mine", "scavenge"}
        ),
    }


def _town_plan_state(policy) -> dict:
    plan = getattr(policy, "_town_errand_plan", None)
    if plan is None:
        return {}
    names = (
        "General Store",
        "Armoury",
        "Weapon Smiths",
        "Temple",
        "Alchemist",
        "Magic Shop",
        "Black Market",
        "Home",
    )

    def name(store_type):
        return names[store_type] if 0 <= store_type < len(names) else str(store_type)

    skipped = [name(store_type) for store_type in plan.skipped_latched]
    in_store = (
        policy.in_store_decision_telemetry()
        if hasattr(policy, "in_store_decision_telemetry") else None
    ) or {}
    # SOL-DESIGN-store-reentry-20261003 3.3.3: stops not added because a
    # valid shelf observation proves them fruitless.
    shelf_skips = sorted({
        name(entry["store"]) for entry in in_store.get("shelf_evidence_skips", ())
    })
    state = {
        "stops": [name(store_type) for store_type in plan.stops],
        "index": plan.index,
        "inserted_this_visit": [name(store_type) for store_type in plan.inserted_this_visit],
        "skipped_latched": skipped + [store for store in shelf_skips if store not in skipped],
    }
    if shelf_skips:
        state["skipped_reasons"] = {store: "shelf-evidence" for store in shelf_skips}
    return state


def _town_stall_report(
    snapshot,
    policy,
    reason: str,
    repeating_reason_count: int = 0,
    *,
    stopping: bool = False,
) -> dict | None:
    """Describe a repeating town stall without changing policy state."""
    if policy is None or not snapshot.in_town:
        return None
    claims = list(getattr(policy, "_town_claim_categories", ()))
    ledger = getattr(policy, "_town_visit_ledger", None)
    passes = getattr(ledger, "passes_since_progress", 0)
    fallback = (
        reason == "breakout"
        or reason.startswith("breakout:")
        or reason == "explore"
        or reason.startswith("explore:")
        or reason == "stuck:wander"
    )
    named_block = reason.startswith("town:blocked:")
    if not stopping and (
        (fallback and (not claims or passes < EXTENDED_STUCK_WINDOW))
        or not (fallback or named_block)
        or (named_block and repeating_reason_count < EXTENDED_STUCK_WINDOW)
        or (named_block and repeating_reason_count % EXTENDED_STUCK_WINDOW)
        or (fallback and passes % EXTENDED_STUCK_WINDOW)
    ):
        return None

    visit = getattr(policy, "_store_visit", None)
    plan = getattr(policy, "_town_errand_plan", None)
    session = getattr(policy, "_equipment_transaction_session", None)
    selector = getattr(policy, "_shop_selector_diagnostics", {})

    def action_state(action) -> dict | None:
        if action is None:
            return None
        return {
            "phase": action.phase,
            "kind": action.kind,
            "item_id": action.item_id,
            "target_slot": action.target_slot,
        }

    return {
        "trigger": {
            "window": "passes_since_progress",
            "value": passes,
            "cadence": EXTENDED_STUCK_WINDOW,
        },
        "town_claims": claims,
        "store_visit": None if visit is None else {
            "owner": visit.owner,
            "store": visit.store_type,
            "opened_sequence": visit.opened_sequence,
        },
        "town_blocked_reason": getattr(policy, "_town_blocked_reason", None),
        **(
            {
                "repeating_named_block": {
                    "reason": reason,
                    "consecutive_decisions": repeating_reason_count,
                    "out_ranked_candidate": (
                        selector.get("wanted_purchase")
                        or selector.get("considered_candidate")
                    ),
                    "shop_selector": selector,
                }
            }
            if named_block
            else {}
        ),
        "town_plan": None if plan is None else {
            "stops": list(plan.stops),
            "index": plan.index,
        },
        "visit_ledger": {
            "store_visits": dict(getattr(ledger, "store_visits", {})),
            "need_attempts": dict(getattr(ledger, "need_attempts", {})),
            "approach_fails": dict(getattr(ledger, "approach_fails", {})),
            "unsatisfied_passes": dict(
                getattr(ledger, "unsatisfied_passes", {})
            ),
            "blocked_stores": sorted(getattr(ledger, "blocked_stores", ())),
            "passes_since_progress": passes,
        },
        "equipment_transaction": None if session is None else {
            "target_loadout_id": session.target_loadout_id,
            "index": session.index,
            "complete": session.complete,
            "blockers": list(session.blockers),
            "required_context": session.required_context,
            "current_action": action_state(session.current_action),
            "pending_action": action_state(session.pending_action),
        },
        "equipment_transaction_owned_items": [
            list(item)
            for item in getattr(policy, "_equipment_transaction_owned_items", ())
        ],
        "calibration_source": "equipped-c-screen",
        "calibration_unavailable_reason": getattr(policy, "_calibration_unavailable_reason", None),
        "choke_engagement": policy.choke_engagement_state(),
    }


def _advance_repeating_reason_iteration(
    snapshot,
    policy,
    previous_reason: str | None,
    repeating_reason_count: int,
) -> tuple[str, int, dict | None]:
    """Count one live decision reason and build its town-stall diagnostic."""
    reason = policy.last_reason
    if reason == previous_reason:
        repeating_reason_count += 1
    elif reason.startswith("periodic:") and repeating_reason_count:
        # Periodic CLI housekeeping neither belongs to nor makes progress on a
        # policy stall. Preserve the named-block count across the whole class;
        # the measured character dump is one member, not a special case.
        pass
    else:
        repeating_reason_count = 1
    tracked_reason = (
        previous_reason
        if reason.startswith("periodic:") and previous_reason is not None
        else reason
    )
    return (
        tracked_reason,
        repeating_reason_count,
        _town_stall_report(snapshot, policy, reason, repeating_reason_count),
    )


def _stopping_town_stall_report(
    snapshot,
    policy,
    repeating_reason_count: int,
    blocked_streak: int,
) -> dict | None:
    """Build the diagnostic attached to either town-stall stop path."""
    if (
        blocked_streak < TOWN_BLOCKED_STOP_LIMIT
        and policy.last_reason != "livelock:exhausted"
    ):
        return None
    return _town_stall_report(
        snapshot,
        policy,
        policy.last_reason,
        repeating_reason_count,
        stopping=True,
    )


def _town_stall_report_terminates_named_block(
    report: dict | None, reason: str
) -> bool:
    """Treat the existing named-block report cadence as its terminal bound."""
    return report is not None and reason.startswith("town:blocked:")


def _depth_safety(snapshot, policy) -> dict:
    """Surface the depth-requirement check so a lethal resistance gap is visible
    (the bot gates its descent on this — see AGENTS.md)."""
    depth = max(1, snapshot.floor_key[1])
    required = sorted(required_depth_gates(depth))
    missing = (
        sorted(policy._missing_required_abilities(snapshot, depth)) if policy else []
    )
    facts = {
        "depth": depth,
        "required": required,
        "missing": missing,
        "has": sorted(ability_sources.held_abilities(snapshot.player)),
    }
    if policy is not None and getattr(snapshot, "in_town", False):
        # In town the floor is 1: the departure's landing is the depth its gates read (the
        # departure minimum's ``depth_abilities``, deep_climb ``departure_gaps``).  n1-a life-546
        # 2026-12-04 02:23 stopped on town:blocked:survival:depth_abilities with this record's
        # missing [] at depth 1 and resist_conf missing at the 50F landing.
        from hengbot import deep_climb
        try:
            landing = policy._equipment_departure_destination_depth(snapshot)
            gaps = deep_climb.departure_gaps(policy, snapshot, landing)
        except (AttributeError, TypeError, ValueError):
            landing, gaps = None, ()
        facts["destination_depth"] = landing
        facts["destination_missing"] = sorted(gaps)
    return facts


_AUTO_TOWN_STALL_REPORT = object()


def _empty_decision_facts() -> dict:
    """Return the stable decision-fact schema without evaluating policy state."""
    return {
        "requirements": [], "abandoned_quest_carries": {},
        "over_extension": {}, "depth_safety": {}, "threat_prediction": {},
        "threat_tiers": {},
        "equipment_optimization": {}, "loot": {}, "mining": {},
        "fundraising": {}, "town_plan": {}, "visit_stage": {}, "fixedquest_readiness": {},
        "departure_block": {}, "cross_town_shopping": {},
        "quest_strategy": None,
        "retention_reservations": [], "deposit_keep_conflict": None,
        "carried_spare_gear": [],
        "staged_prompt_chain": None,
        deep_exposure.FACTS: {},
    }


_OBSERVER_COPIED_CONTAINERS = (dict, list, set, deque)
# Policy attributes that are not containers themselves but memoize in place
# inside their own objects.  The warrior evaluator cache holds the component
# memos of one combat context (warrior_optimization.WarriorEvaluatorCache),
# and an optimizer search run for telemetry both fills them and replaces the
# evaluator when its context differs.
#
# The town visit (town_visit.TownVisit) holds former policy attributes, most
# of them containers; copied the same way, each is the private copy it was
# as a policy attribute.
# The full-Home relief (home_full_relief.HomeFullRelief) was a dict: copied the
# same way, its containers are the private copies the dict's were.
_OBSERVER_COPIED_MEMO_OBJECTS = ("_warrior_evaluator_cache", "_town_visit", "_home_full_relief")
# The town hold (town_hold.TownHold) copies itself for an observer: its
# claim register rebinds its current claim (a frozen value) on every
# transition, so one shallow copy isolates it, and its delegation list is
# copied.  A producer's closing line (release / complete) that an evaluator
# reaches during the capture must not close the claim the next decision reads.
_OBSERVER_SELF_COPIED_OBJECTS = ("_town_hold",)
_OBSERVER_MEMO_OBJECT_DEPTH = 2
# A producer reached by a telemetry evaluator must not leave a disposal audit
# row or advance the persisted visit ledger. Keep these sidecars with the
# policy bindings in the observer's rollback boundary.
_OBSERVER_ROLLBACK_SIDECARS = (
    "_overweight_surplus_record_path", "_overweight_surplus_ledger_path",
)


def _observer_container_copy(value):
    """Copy a container and every container nested in it (not other objects)."""
    if isinstance(value, dict):
        duplicate = copy.copy(value)
        for key, item in value.items():
            if isinstance(item, _OBSERVER_COPIED_CONTAINERS):
                duplicate[key] = _observer_container_copy(item)
        return duplicate
    if isinstance(value, (list, deque)):
        duplicate = copy.copy(value)
        for index, item in enumerate(value):
            if isinstance(item, _OBSERVER_COPIED_CONTAINERS):
                duplicate[index] = _observer_container_copy(item)
        return duplicate
    return copy.copy(value)


def _observer_memo_object_copy(value, depth: int = _OBSERVER_MEMO_OBJECT_DEPTH):
    """Copy an object that memoizes into its own attributes, with its memos."""
    if not hasattr(value, "__dict__") or depth <= 0:
        return value
    duplicate = copy.copy(value)
    for name, attribute in vars(value).items():
        if isinstance(attribute, _OBSERVER_COPIED_CONTAINERS):
            setattr(duplicate, name, _observer_container_copy(attribute))
        elif hasattr(attribute, "__dict__"):
            setattr(duplicate, name, _observer_memo_object_copy(attribute, depth - 1))
    return duplicate


class _PolicyObserverScope:
    """Run telemetry evaluators as observers: every policy binding survives.

    The decision-row evaluators share their implementation with the decision
    path, and that implementation memoizes into the policy (the equipment
    optimization preparation, the town fact and need caches, the threat and
    fixed-quest memos, the lazily loaded calibration).  Telemetry must not
    feed any of that into a later decision, so inside this scope the
    evaluators see the policy's current state with private copies of its
    containers, and on exit every attribute binding is put back exactly: an
    attribute rebound, created or deleted by an evaluator is restored, and an
    in-place write lands in a discarded copy.
    """

    def __init__(self, policy):
        self._policy = policy
        self._bindings = None

    def __enter__(self):
        # A fresh optimizer search would be discarded on exit (see
        # policy_equipment._OBSERVER_DEFERS_OPTIMIZER_SEARCH).
        self._search_deferral = observer_defers_optimizer_search()
        self._search_deferral.__enter__()
        state = self._policy.__dict__
        self._bindings = dict(state)
        # The hold's copy shares the offer slot: an evaluator that opens it must
        # not hand its offers to the next decision.
        self._offers_open = open_offers(self._policy) is not None
        for name, value in self._bindings.items():
            if isinstance(value, _OBSERVER_COPIED_CONTAINERS):
                state[name] = _observer_container_copy(value)
            elif name in _OBSERVER_COPIED_MEMO_OBJECTS and value is not None:
                state[name] = _observer_memo_object_copy(value)
            elif name in _OBSERVER_SELF_COPIED_OBJECTS and value is not None:
                state[name] = value.observer_copy()
        self._sidecars = {}
        for attribute in _OBSERVER_ROLLBACK_SIDECARS:
            path = getattr(self._policy, attribute, None)
            if path is not None:
                self._sidecars[path] = path.read_bytes() if path.exists() else None
        return self._policy

    def __exit__(self, *_exc):
        if not self._offers_open:
            take_offers(self._policy)
        for path, previous in self._sidecars.items():
            current = path.read_bytes() if path.exists() else None
            if current != previous:
                if previous is None:
                    path.unlink()
                else:
                    path.write_bytes(previous)
        state = self._policy.__dict__
        state.clear()
        state.update(self._bindings)
        self._bindings = None
        self._search_deferral.__exit__(None, None, None)
        return False


def _capture_decision_facts(snapshot, policy) -> dict:
    """Evaluate decision-row policy telemetry without endangering the driver.

    The capture is a pure observer: whether it runs, and how often, never
    changes a later decision, key or policy state (see _PolicyObserverScope).
    """
    if policy is None:
        return _empty_decision_facts()
    posted_board, snapshot = snapshot, _decided_board(policy, snapshot)
    # The capture reads the supply ledger of this board hundreds of times in
    # town; those reads share results (keyed on the ledger inputs the capture
    # itself can write) and the memo is dropped with the scope.  The capture is
    # one decision of its own for the decision-local answers (decision_memo, the
    # reservation view): each is built once for this board, as in choose_key,
    # instead of on every read (reservation_decision_scope).
    with (_PolicyObserverScope(policy), supply_ledger_observer_memo(),
          reservation_decision_scope(policy)):
        try:
            facts = _capture_decision_facts_unchecked(snapshot, policy)
        except RecursionError as exc:
            facts = _empty_decision_facts()
            facts["capture_error"] = f"{type(exc).__name__}: {exc}"
            return facts
    spectator_threat.note_engagement(posted_board, facts["threat_tiers"])
    return facts


def _decided_board(policy, snapshot):
    """Protocol 3: the board the policy decided on (the ~f skill list values filled in);
    while they are unknown every evaluator reports its result as unknown/blocked."""
    known_board = getattr(policy, "with_known_skill_exp", None)
    return known_board(snapshot) if known_board is not None else snapshot


def _spectator_threat(policy, snapshot) -> dict:
    """Viewer-only: the threat tiers of the listed monsters (spectator_threat), judged as an
    observer on the board the policy decided on, like the decision row's facts."""
    if policy is None:
        return {}
    board = _decided_board(policy, snapshot)
    with _PolicyObserverScope(policy):
        return spectator_threat.board_judgement(
            policy, board, spectator_threat.noted_engagement(snapshot))


def _timed_decision_facts(snapshot, policy, timing: dict) -> dict:
    """Capture decision facts and add the elapsed time to ``facts_ms``."""
    started_at = time.perf_counter()
    try:
        return _capture_decision_facts(snapshot, policy)
    finally:
        _add_phase_ms(timing, "facts_ms", started_at)


def _add_phase_ms(timing: dict, name: str, started_at: float) -> None:
    timing[name] = round(
        timing.get(name, 0.0) + (time.perf_counter() - started_at) * 1000, 3
    )


def _capture_decision_facts_unchecked(snapshot, policy) -> dict:
    """Evaluate decision-row policy telemetry once, before the writer phase."""
    fixedquest_readiness = policy.fixed_quest_readiness_state()
    retention = policy.retention_reservation_state(snapshot)
    quest_id = snapshot.floor_key[2] or int(fixedquest_readiness.get("quest_id", 0))
    facts = {
        "requirements": policy.procurement_requirements(snapshot),
        "abandoned_quest_carries": dict(policy._abandoned_quest_carry_requirements),
        "over_extension": _over_extension_state(policy),
        "depth_safety": _depth_safety(snapshot, policy),
        "threat_prediction": policy.threat_prediction(
            snapshot,
            [monster for monster in snapshot.visible_monsters if monster.hostile],
        ),
        # Threat tiers, plan step 1 (docs/threat-tiers-design.md): observe only.
        "threat_tiers": threat_tiers.facts(policy, snapshot),
        "equipment_optimization": policy.equipment_optimization_state(snapshot),
        "loot": policy.loot_state(snapshot),
        "mining": _mining_state(policy),
        "fundraising": _fundraising_state(snapshot, policy),
        "town_plan": _town_plan_state(policy),
        # Town rebuild stage 3-1: the visit's stage (observe only).
        "visit_stage": town_visit_plan.facts(policy),
        "fixedquest_readiness": fixedquest_readiness,
        "departure_block": policy.departure_block_state(snapshot),
        "cross_town_shopping": policy.cross_town_shopping_state(),
        "quest_strategy": (
            {
                "quest_id": quest_id,
                "approved_profile": policy.approved_quest_strategy(quest_id) is not None,
            }
            if quest_id > 0
            else None
        ),
        "retention_reservations": retention["retention_reservations"],
        "carried_spare_gear": spare_gear.carried_names(policy, snapshot),
        "deposit_keep_conflict": retention["deposit_keep_conflict"],
        "staged_prompt_chain": None,
    }
    # Record only (life_records, deep_exposure): the 50F+ teleport's reading of this board, read
    # after the tiers so the projection they made is reused.  Not written to the decision row.
    facts[deep_exposure.FACTS] = deep_exposure.board_facts(policy, snapshot, facts["threat_tiers"])
    return facts


def _write_decision(
    path: Path | None,
    snapshot,
    key: str,
    reason: str,
    policy=None,
    economy_ledger: EconomyLedger | None = None,
    repeating_reason_count: int = 0,
    town_stall_report: dict | None | object = _AUTO_TOWN_STALL_REPORT,
    timing: dict | None = None,
    decision_facts: dict | None = None,
) -> None:
    if economy_ledger is not None:
        economy_ledger.observe(snapshot, key, reason)
    if path is None:
        return
    facts = None
    try:
        rotate_log(
            path,
            getattr(policy, "_recorder_log_rotate_bytes", DEFAULT_LOG_ROTATE_BYTES),
            getattr(policy, "_recorder_log_generations", DEFAULT_LOG_GENERATIONS),
        )
        with path.open("a", encoding="utf-8") as file:
            facts = (
                decision_facts
                if decision_facts is not None
                else _capture_decision_facts(snapshot, policy)
            )
            record = _decision_record(
                    snapshot,
                    key,
                    reason,
                    facts["requirements"],
                    facts["abandoned_quest_carries"],
                    facts["over_extension"],
                    facts["depth_safety"],
                    facts["threat_prediction"],
                    facts["equipment_optimization"],
                    facts["loot"],
                    facts["mining"],
                    facts["fundraising"],
                    facts["town_plan"],
                    facts["fixedquest_readiness"],
                    facts["departure_block"],
                    facts["cross_town_shopping"],
                    facts["quest_strategy"],
                    (
                        policy.escape_ladder_telemetry
                        if policy is not None
                        else None
                    ),
                    (
                        getattr(policy, "_shop_selector_diagnostics", {})
                        if policy is not None
                        else {}
                    ),
                    (
                        getattr(policy, "_identification_source_reservation", None)
                        if policy is not None
                        else None
                    ),
                    map_memory_summary(policy) if policy is not None else {},
                    (
                        getattr(policy, "_descent_refusal_reason", None)
                        if policy is not None
                        and getattr(policy, "_remembered_downstairs", None)
                        and not reason.startswith("descend")
                        else None
                    ),
                    (
                        {
                            "source": getattr(policy, "_home_scan_source", None),
                            "item_count": getattr(
                                policy, "_home_scan_item_count", None
                            ),
                        }
                        if policy is not None
                        and getattr(policy, "_home_scan_source", None)
                        else None
                    ),
                    (
                        policy.choke_engagement_state()
                        if policy is not None
                        else {}
                    ),
                    (
                        policy.town_teleport_refusal
                        if policy is not None
                        else None
                    ),
                    (
                        policy.read_telemetry
                        if policy is not None
                        else None
                    ),
                    (
                        _town_stall_report(
                            snapshot, policy, reason, repeating_reason_count
                        )
                        if town_stall_report is _AUTO_TOWN_STALL_REPORT
                        else town_stall_report
                    ),
                    getattr(policy, "_decision_sequence", None),
                    timing,
                    (
                        policy.consume_pending_mutation_report()
                        if policy is not None
                        else None
                    ),
                    (
                        policy.consume_pending_home_visit_report()
                        if policy is not None
                        else None
                    ),
                    (
                        policy.consume_pending_hunt_report()
                        if policy is not None
                        else None
                    ),
                    (
                        policy.prompt_owner_handoff
                        if policy is not None
                        else None
                    ),
                    (
                        policy.consume_pending_home_procurement_fallthrough_report()
                        if policy is not None
                        else None
                    ),
                    (
                        getattr(policy, "_shopping_approach_store_type", None)
                        if policy is not None
                        else None
                    ),
                    (
                        {
                            "owner": policy._store_visit.owner,
                            "purpose": policy._store_visit.purpose,
                            "store_type": policy._store_visit.store_type,
                            "visit_origin": getattr(
                                policy._store_visit, "visit_origin", None
                            ),
                            "opened_sequence": policy._store_visit.opened_sequence,
                            "phase": policy._store_visit.phase.value,
                            "operation_posted": policy._store_visit.operation_posted,
                            "operation_released": policy._store_visit.operation_released,
                            "operation_effect_observed": policy._store_visit.operation_effect_observed,
                            "posted_sequence": policy._store_visit.posted_sequence,
                            "posted_turn": policy._store_visit.posted_turn,
                        }
                        if policy is not None
                        and getattr(policy, "_store_visit", None) is not None
                        else None
                    ),
                    *(
                        (
                            bool(attempt.get("acquire_store_visit_called")),
                            attempt.get("requested_owner"),
                            attempt.get("requested_store"),
                            attempt.get("acquire_result"),
                        )
                        if policy is not None
                        and (
                            attempt := getattr(
                                policy, "_acquire_store_visit_attempt", {}
                            )
                        )
                        else (False, None, None, None)
                    ),
                    (
                        {
                            **(
                                getattr(
                                    getattr(policy, "_town_turn_arbiter", None),
                                    "telemetry",
                                    None,
                                )
                                or {}
                            ),
                            "decision_attribution": getattr(
                                policy, "decision_attribution", "unregistered"
                            ),
                        }
                        if policy is not None
                        and (snapshot.in_town or snapshot.store is not None)
                        else None
                    ),
                    (
                        policy.home_route_refusal_state()
                        if policy is not None
                        else None
                    ),
                    facts["retention_reservations"],
                    facts["deposit_keep_conflict"],
                    (
                        getattr(policy, "_home_gate_telemetry", {})
                        if policy is not None
                        and getattr(policy, "_home_gate_telemetry", {}).get(
                            "decision_sequence"
                        ) == getattr(policy, "_decision_sequence", None)
                        else {}
                    ),
                    (
                        {
                            name: facts["staged_prompt_chain"][name]
                            for name in (
                                "key", "gates", "outcome",
                                "released_through", "posted",
                            )
                        }
                        if facts.get("staged_prompt_chain") is not None
                        else None
                    ),
                    (
                        getattr(policy, "_home_atomic_withdraw_telemetry", {})
                        if policy is not None
                        and getattr(
                            policy, "_home_atomic_withdraw_telemetry", {}
                        ).get("decision_sequence")
                        == getattr(policy, "_decision_sequence", None)
                        else {}
                    ),
                    (
                        getattr(policy, "_home_candidate_waiting", None)
                        if policy is not None
                        else None
                    ),
                    (
                        getattr(policy, "_identification_need", None)
                        if policy is not None
                        else None
                    ),
                    (
                        decision_rung(policy)
                        if policy is not None
                        else None
                    ),
                    (
                        list(getattr(policy, "_decision_terminal_admissions", None) or ())
                        if policy is not None
                        else None
                    ),
                )
            if facts.get("threat_tiers"):
                record["threat_tiers"] = facts["threat_tiers"]
            if facts.get("visit_stage"):
                record["visit_stage"] = facts["visit_stage"]
            if facts.get("carried_spare_gear"):
                record["carried_spare_gear"] = facts["carried_spare_gear"]
            if policy is not None and (pingpong := pingpong_guard.report(policy)) is not None:
                record["pingpong"] = pingpong
            if policy is not None and (deep := deep_teleport.report(policy)) is not None:
                record["deep_teleport"] = deep
            # The 99F/100F finale's state (finale_prep's step, lifted, stopped; the battle's
            # phase and last-seen cell): record only (angband_finale_battle ``report``).
            if policy is not None and (finale := angband_finale_battle.report(policy)) is not None:
                record["angband_finale"] = finale
            if policy is not None and (spent := destruction_use.unsafe_report(policy)) is not None:
                record["means_spent"] = spent  # record only (destruction_use, owner 2026-11-16)
            if policy is not None and (used := destruction_use.use_report(policy)) is not None:
                record["destruction"] = used  # record only (destruction_use, 2026-11-23 loot yield)
            if policy is not None and (amberite := amberite_curse.report(policy)) is not None:
                record["amberite"] = amberite  # record only (amberite_curse, owner 2026-11-17)
            if policy is not None and (readings := amberite_curse.readings_report(policy)) is not None:
                record["amberite_readings"] = readings  # record only (amberite_curse, 2026-11-23)
            if policy is not None and (yielded := approach_answer.report(policy)) is not None:
                record["approach_yielded"] = yielded  # record only (approach_answer, review 11-18 S2)
            if policy is not None and (crossing := cross_rules.report(policy)) is not None:
                record["cross_rule"] = crossing  # record only (cross_rules)
            if policy is not None and (ledger := home_ledger.report(policy)) is not None:
                record["home_ledger"] = ledger  # record only (home_ledger, owner 2026-11-19)
            if policy is not None and (gates := safety_watch.report()):
                # Record only (safety_watch): each safe-now gate's answer beside the strict one.
                record["safety_gates"] = [
                    [name, answer, strict, list(safety_watch.differences(facts))]
                    for name, answer, strict, facts in gates]
            if policy is not None:
                from hengbot.town_work import current_record, receipts
                arbiter = getattr(policy, "_town_turn_arbiter", None)
                arbiter_data = getattr(arbiter, "telemetry", None)
                arbiter_data = arbiter_data if isinstance(arbiter_data, dict) else {}
                retirement_data = getattr(arbiter, "_retirement_diagnostic", None) or {}
                producer_owner = arbiter_data.get("producer_owner")
                registration = (getattr(arbiter, "registry", {}).get(producer_owner)
                                if producer_owner is not None else None)
                work = current_record(policy, key)
                progress_state = getattr(policy, "_owner_retired_progress", None) or {}
                settlement = progress_state.get("last_settlement") or {}
                record["town_idle_d0"] = {
                    "schema": 1,
                    "process_session_id": _TOWN_IDLE_D0_SESSION_ID,
                    "build_version": os.environ.get("HENGBOT_BUILD_VERSION", HENGBOT_VERSION),
                    "decision_sequence": getattr(policy, "_decision_sequence", None),
                    "visit_epoch": getattr(policy, "_town_visit_epoch", None),
                    "operation_identity": (settlement.get("operation_identity")
                                           or (work or {}).get("work_id")),
                    "operation_producer": (work or {}).get("producer"),
                    "own_unsuccessful_count": retirement_data.get(
                        "own_unsuccessful_count",
                        getattr(arbiter, "_no_progress_by_owner", {}).get(producer_owner)
                        if producer_owner is not None else None,
                    ),
                    "own_unsuccessful_bound": retirement_data.get(
                        "own_unsuccessful_bound",
                        registration.budget if registration is not None else None,
                    ),
                    "retirement_entry_points": retirement_data.get("entry_points", []),
                    "trigger_category": retirement_data.get("trigger_category"),
                    "recurrence_key": retirement_data.get("recurrence_key"),
                    "recurrence_count": retirement_data.get("recurrence_count"),
                    "recurrence_limit": retirement_data.get("recurrence_limit"),
                    "last_pair_before": retirement_data.get("last_pair_before"),
                    "last_pair_after": retirement_data.get("last_pair_after"),
                    "minimum_before": settlement.get("minimum_before"),
                    "minimum_after": settlement.get("minimum_after"),
                    "matched_effect_identity": settlement.get("matched_effect_identity", []),
                    "raw_key": key,
                    "raw_reason": reason,
                    "final_key": key,
                    "final_reason": reason,
                }
                record['town_work'] = receipts(policy)
            in_store = (
                policy.in_store_decision_telemetry()
                if policy is not None
                and hasattr(policy, "in_store_decision_telemetry")
                else None
            )
            if in_store:
                # SOL-DESIGN-store-reentry-20261003 3.6: the shadow, the
                # in-store operation and the shelf-evidence (would-be) skips.
                record["in_store"] = {
                    name: value for name, value in in_store.items()
                    if name != "decision_sequence"
                }
            json.dump(record, file, ensure_ascii=False)
            file.write("\n")
    except OSError as exc:
        print(f"failed to write decision log: {exc}", file=sys.stderr)
    if policy is not None:
        _record_life(policy, snapshot, key, reason, facts, timing)


def _record_life(policy, snapshot, key: str, reason: str, facts: dict | None,
                 timing: dict | None = None) -> None:
    """The life's records (life_records, record only): count this decision and, every game save
    period, write them with the heartbeat's ``current`` read as an observer."""
    try:
        now = time.time()
        if life_records.observe(policy, snapshot, key, reason, facts, now,
                                DUMP_INTERVAL_SECONDS, timing):
            with _PolicyObserverScope(policy):
                current = life_records.current(policy, snapshot, now)
            life_records.flush(policy, current)
    except Exception as exc:  # noqa: BLE001 -- a record never stops the decision writer
        print(f"failed to write life records: {type(exc).__name__}: {exc}", file=sys.stderr)
    try:
        # The game's dungeon-0 floor bug: one event for the watcher (wilderness_floor_event).
        wilderness_floor_event.observe(policy, snapshot)
    except Exception as exc:  # noqa: BLE001 -- a record never stops the decision writer
        print(f"failed to write the wilderness floor event: {type(exc).__name__}: {exc}",
              file=sys.stderr)


def _record_life_end(policy, snapshot, outcome: str) -> None:
    """The life's terminal record (life_records.write_end, record only)."""
    try:
        life_records.write_end(policy, snapshot, outcome, time.time())
    except Exception as exc:  # noqa: BLE001 -- a record never changes the stop
        print(f"failed to write life end: {type(exc).__name__}: {exc}", file=sys.stderr)


def _record_life_exit(policy) -> None:
    """The process ends: the life's records count the exit and are written (record only)."""
    try:
        life_records.at_exit(policy, getattr(policy, "last_reason", None), time.time())
    except Exception as exc:  # noqa: BLE001 -- a record never changes the exit
        print(f"failed to write life records at exit: {type(exc).__name__}: {exc}",
              file=sys.stderr)


def _report_state_stream_rollover(policy) -> None:
    """Tell the policy that unread JSONL replies may have been discarded.

    bot-json-output.cpp write_snapshot truncates the file once it reaches
    BOT_JSON_OUTPUT_MAX_BYTES before writing the next record, so a reply
    written just before that rollover (a posted ``~9`` Home list) can vanish
    unread (n1-a life-464 2026-11-02 06:10, no-key-exhausted).
    """
    observe = getattr(policy, "observe_state_stream_rollover", None)
    if observe is not None:
        observe()


def _rewind_if_truncated(file, path: Path) -> bool:
    """Rewind a tail reader after the emitter rolls over its JSONL file."""
    try:
        if path.stat().st_size >= file.tell():
            return False
        file.seek(0)
        return True
    except OSError:
        return False


def _duplicate_snapshot_ready(
    line: str,
    previous_line: str | None,
    previous_reason: str | None = None,
) -> bool:
    if line == previous_line and previous_reason is not None and (
        previous_reason.startswith("shop:buy-")
        or previous_reason.startswith("shop:sell")
        or previous_reason.startswith("town:overweight-surplus-")
        or previous_reason.startswith("home:deposit")
        or previous_reason.startswith("home:atomic-")
        or previous_reason.startswith("home-visit:")
    ):
        # A store transaction can complete without advancing the game turn.
        # Retrying the generic stale-snapshot path then addresses the shifted
        # shelf/pack with the old letter and leaves the macro tail as bare store
        # commands.  Wait for any newly serialized state (gold, inventory, or
        # store stock) before allowing another mutating transaction.
        return False
    return True


def _posting_effect_signature(snapshot, owner: str, key: str) -> tuple:
    """Project the observable effect relevant to one posted operation.

    In general an effect is observed when a later snapshot changes the turn,
    floor/position, store context, pack, equipment, gold, or recall
    state.  Recall reads are deliberately stricter: only a changed
    ``player.recalling`` value acknowledges that operation, because unrelated
    turn advance must not authorize a second read that cancels the first.
    """
    player = snapshot.player
    recalling = getattr(player, "recalling", None)
    if "recall" in owner and key.startswith("r"):
        return (recalling,)

    item_state = observed_item_state
    store = snapshot.store
    store_state = None if store is None else (
        getattr(store, "store_type", None),
        getattr(store, "stock_num", None),
        getattr(store, "page_top", None),
        tuple(item_state(item) for item in getattr(store, "items", ())),
    )
    position = player.position
    return (
        getattr(snapshot, "turn", None),
        getattr(snapshot, "floor_key", None),
        (position.y, position.x),
        store_state,
        tuple(item_state(item) for item in snapshot.inventory),
        tuple(item_state(item) for item in snapshot.equipment),
        getattr(player, "gold", None),
        recalling,
    )


def _open_game_prompt(messages) -> str | None:
    """Return a serialized prompt only when it is the newest message.

    Completed input checks remain in message history.  In particular, the
    dual-wield question is emitted only after its composed answer has already
    completed the command, while the which-hand selector is never serialized.
    Older prompt-shaped history therefore cannot represent an open input owner.
    """
    newest = tuple(messages)[-1] if messages else None
    if newest is None:
        return None
    # asking-player.cpp:225-247 serializes only input_check_strict prompts,
    # with one of these exact suffixes.  Its default input_quantity prompt at
    # :341-349 is rendered directly rather than added to message history, but
    # recognize that input surface when an emitter supplies it.  A trailing
    # <xN> is a repeat count on a completed history message, never open input.
    check_suffixes = ("[Y/n]", "[y/n]", "[(O)k/(C)ancel]")
    quantity_prompt = re.search(
        r"(?:いくつですか|Quantity) \(1-\d+\):\s*$", newest
    )
    if newest.endswith(check_suffixes) or quantity_prompt is not None:
        return newest
    return None


class PostingContract:
    """Universal sender-side observation and prompt-ownership contract."""

    def __init__(self) -> None:
        self._posted_by_owner: dict[str, tuple[str, tuple, tuple[str, ...]]] = {}
        self._last_posted_owner: str | None = None
        self._last_posted_key: str | None = None
        self._last_posted_effect: tuple | None = None
        self.last_incident: dict[str, object] | None = None
        self.flight_recorder = None
        self._barriers = OperationBarrierRegistry()
        self._accepted_reference: tuple[object, ...] | None = None
        self._accepted_key: str | None = None
        self._settled_post: tuple[str, str] | None = None
        self._settled_transport_by_owner: dict[str, str] = {}

    def prepare(self, snapshot, key: str, owner: str, sequence: int | None) -> None:
        """Capture sender facts without imposing an accepted-input wait."""
        before = (
            _posting_effect_signature(snapshot, owner, key),
            tuple(getattr(snapshot, "messages", ())),
        )
        self._barriers.prepare(PreparedIntent(
            "posting-contract", sequence, owner, key, before,
        ))

    def cancel_prepared(self) -> None:
        self._barriers.cancel("posting-contract")

    def accepted(self, operation: Operation, segment: str) -> None:
        """Bind the prepared producer only at the executor acceptance seam."""
        if not operation.accepted_segment_records:
            return
        watch = self._barriers.accept(
            "posting-contract", operation, operation.accepted_segment_records[-1]
        )
        if watch is None:
            return
        if watch.segment.keys != segment:
            return
        reference = watch.reference
        prepared = watch.intent
        effect, messages = prepared.before
        self._accepted_reference = (
            reference.sequence, reference.owner, reference.executor_scope,
            reference.admission_boundary,
        )
        self._accepted_key = prepared.expected_keys
        self._posted_by_owner[prepared.owner] = (
            prepared.expected_keys, effect, messages,
        )
        self._last_posted_owner = prepared.owner
        self._last_posted_key = prepared.expected_keys
        self._last_posted_effect = effect

    def settle(self, snapshot) -> bool:
        """Consume one matching terminal receipt; duplicate delivery is inert."""
        receipt = (
            snapshot.get("_completed_operation_receipt")
            if isinstance(snapshot, Mapping)
            else getattr(snapshot, "completed_operation_receipt", None)
        )
        record = self._barriers.settle(
            "posting-contract", receipt,
            lambda _watch, _receipt: "effect-observed",
        )
        if record.result == "not-applicable":
            return False
        owner = str(receipt.get("owner"))
        if self._last_posted_owner == owner and self._last_posted_key == self._accepted_key:
            self._last_posted_owner = None
            self._last_posted_key = None
            self._last_posted_effect = None
        self._accepted_reference = None
        self._settled_post = (owner, self._accepted_key or "")
        self._settled_transport_by_owner[owner] = self._accepted_key or ""
        self._accepted_key = None
        return True

    def allow(
        self,
        snapshot,
        key: str,
        owner: str,
        *,
        prompt_owner_handoff: str | None = None,
    ) -> bool:
        self.last_incident = None
        self.settle(snapshot)
        prompt = _open_game_prompt(getattr(snapshot, "messages", ()))
        effect = _posting_effect_signature(snapshot, owner, key)
        if (
            prompt is not None
            and self._last_posted_owner is not None
            and owner != self._last_posted_owner
            and prompt_owner_handoff != self._last_posted_owner
        ):
            self.last_incident = {
                "marker": "posting-contract:prompt-owner-mismatch",
                "prompt_owner": self._last_posted_owner,
                "answer_owner": owner,
                "key": key,
                "prompt": prompt,
            }
            return False
        previous = self._posted_by_owner.get(owner)
        messages = tuple(getattr(snapshot, "messages", ()))
        if (
            previous is not None
            and previous[0] == key
            and self._settled_transport_by_owner.get(owner) != key
            and previous[1] == effect
            and len(messages) > len(previous[2])
            and messages[:len(previous[2])] == previous[2]
        ):
            self.last_incident = {
                "marker": "posting-contract:identical-repost-unobserved",
                "owner": owner,
                "key": key,
            }
            return False
        if (
            previous is not None
            and previous[0] == key
            and "recall" in owner
            and key.startswith("r")
            and getattr(getattr(snapshot, "player", None), "recalling", False)
        ):
            self.last_incident = {
                "marker": "posting-contract:recall-already-active",
                "owner": owner,
                "key": key,
            }
            return False
        if previous is not None and previous[0] == key and previous[1] != effect:
            recorder = self.flight_recorder
            if recorder is not None:
                recorder.note_observed_effect(owner, key)
        return True

    def posted(self, snapshot, key: str, owner: str) -> None:
        # The accepted callback already committed executor-backed sends.  The
        # later SENT callback is deliberately idempotent; public/replay callers
        # retain the legacy behavior below.
        if self._accepted_reference is not None and self._accepted_key == key:
            return
        if self._settled_post == (owner, key):
            return
        effect = _posting_effect_signature(snapshot, owner, key)
        self._posted_by_owner[owner] = (
            key, effect, tuple(getattr(snapshot, "messages", ()))
        )
        self._last_posted_owner = owner
        self._last_posted_key = key
        self._last_posted_effect = effect


def _write_posting_contract_incident(
    path: Path | None, snapshot, incident: dict[str, object], *, visible: bool = True
) -> None:
    marker = str(incident["marker"])
    if visible:
        print(f"<{marker}> {incident}", file=sys.stderr, flush=True)
    if path is None:
        return
    try:
        with path.open("a", encoding="utf-8") as file:
            json.dump(
                {
                    "time": datetime.now().astimezone().isoformat(),
                    "turn": getattr(snapshot, "turn", None),
                    "reason": marker,
                    "key": "",
                    "contract_incident": incident,
                },
                file,
                ensure_ascii=False,
            )
            file.write("\n")
    except OSError as exc:
        print(f"failed to write decision log: {exc}", file=sys.stderr)


def _freeze_incident_safely(
    recorder, kind: str, policy, snapshot, decision_log: Path | None,
    reasons: list[str], *, owner_reason: str = "", key: str = "",
) -> Path | None:
    """Freeze diagnostics without ever changing gameplay control flow."""
    try:
        capture = recorder.freeze(
            kind, policy, snapshot, decision_log, reasons,
            owner_reason=owner_reason, key=key,
        )
    except Exception as exc:
        print(f"flight recorder failed to freeze incident: {exc}", file=sys.stderr)
        capture = None
    if capture is None:
        _write_posting_contract_incident(
            decision_log,
            snapshot,
            {
                "marker": "instrument:incident-freeze-failed",
                "incident_kind": kind,
            },
            visible=False,
        )
    return capture


class SendResult(str, Enum):
    SENT = "sent"
    DESIGNED_WAIT = "designed-wait"
    TERMINAL = "terminal"
    PLAYER_DEATH = "player-death"

    def __bool__(self) -> bool:
        return self is SendResult.SENT


def _cap_lifted(policy) -> bool:
    """The finale's expedition lifted the 95F cap (angband_finale ``lifted``): the executor
    refuses the reset-recall-depth question then (n1-c life-217 2026-11-21 12:29:06: the recall
    read on 98F answered y and the saved depth fell from 99 to 98)."""
    if policy is None:
        return False
    from hengbot import angband_finale
    return angband_finale.lifted(policy)


def _angband_cap(policy):
    """Angband's cap read with the policy (angband_cap ``cap``: the speed ceiling included,
    supervisor 2026-11-27): the executor answers the reset-recall-depth question y on it."""
    if policy is None:
        return None
    from hengbot import angband_cap
    from hengbot.model import DUNGEON_ANGBAND
    return angband_cap.cap(DUNGEON_ANGBAND, policy)


def _climb_reset(policy):
    """The held climb switch's band (dive_floor ``RECALL_RESET``): the executor answers the
    reset-recall-depth question y on its floors (owner 2026-11-22 「城は45Fまでにする」)."""
    if policy is None:
        return None
    from hengbot import dive_floor
    return getattr(policy, dive_floor.RECALL_RESET, None)


class _ExecutorInputPort:
    """The sole producer-facing live input port.

    Producers describe operations here; only ``OperationExecutor`` can reach
    the private TCP/WM transport adapters.
    """

    def __init__(self, executor: OperationExecutor, *, tunnel_macros_ready: bool,
                 request_budget: float, policy=None, work_receipt=None) -> None:
        self.executor = executor
        self.tunnel_macros_ready = tunnel_macros_ready
        self.request_budget = request_budget
        self.last_result = None
        self.policy = policy
        self.work_receipt = work_receipt

    def __call__(self, key: str, *, in_store: bool = False,
                 decision: dict | None = None) -> SendResult:
        return self.submit_operation(key, decision=decision)

    def submit_operation(self, key: str, *, decision: dict | None = None,
                         continuations: list[Continuation] | None = None) -> SendResult:
        decision = decision or {}
        from hengbot.town_work import (current_record, driver_record, frame_site,
                                       note, validate_emit)
        frame = sys._getframe(1)
        if frame.f_code.co_name == '__call__':
            frame = frame.f_back
        site = frame_site(frame)
        work = current_record(self.policy, key) if self.policy is not None else None
        if work is None:
            parent = (current_record(self.policy, decision.get('key'))
                      if self.policy is not None else None)
            if parent and site in DECISION_SEGMENT_SITES:
                # The exact mapped parent authorizes its compiled prefix/tail.
                work = dict(parent, key=key, segment_producer=site,
                            segment_line=frame.f_lineno)
            elif site in DRIVER_OWNED_SEND_SITES:
                # Only actual driver-owned clears/probes synthesize cleanup
                # work. Normal policy sends cannot hide an unmapped producer.
                work = driver_record(self.policy, key, site=site,
                                     sequence=decision.get('sequence'))
        receipt = validate_emit(self.executor.ready_board, key, work,
                                seam='driver-submit', producer=site)
        if self.policy is not None:
            note(self.policy, receipt)
        if self.work_receipt is not None:
            self.work_receipt(receipt)
        operation = Operation(
            decision.get("sequence"),
            str(decision.get("reason", "unknown")),
            key,
            # Live decision metadata carries no board. Bind the admitted
            # operation to the executor's current observed command boundary;
            # prompt-time state must be compared with this pre-command state.
            decision.get("observation", self.executor.ready_board),
            continuations=list(continuations or ()),
            response_grace=COMMAND_RESPONSE_GRACE,
            transport=(Transport.TCP if self.executor.client is not None
                       else Transport.WM),
            work_record=work,
            cap_lifted=_cap_lifted(self.policy),
            angband_cap=_angband_cap(self.policy),
            climb_reset=_climb_reset(self.policy),
        )
        from hengbot.observed_input import compile_observed_input
        if self.executor.active is None and self.executor.ready_board is not None:
            try:
                prefix, steps = compile_observed_input(
                    key, self.executor.ready_screen.kind if self.executor.ready_screen else None,
                    self.executor.ready_board, operation.owner, operation.continuations,
                    screen=self.executor.ready_screen_value,
                )
            except ValueError as error:
                self.last_result = self.executor._terminal(
                    operation, "admission", str(error), self.executor.ready_screen)
                print(self.last_result.stop_line, file=sys.stderr, flush=True)
                return SendResult.TERMINAL
            operation.keys, operation.continuations = (
                _transport_key(prefix, self.tunnel_macros_ready), steps)
            _record_composed_passthrough(self.executor, operation.owner, key, prefix)
        budget = max(
            self.request_budget,
            _command_response_grace(key, str(decision.get("reason", "unknown"))),
        )
        if operation.continuations:
            budget = max(budget, COMMAND_RESPONSE_GRACE)
        if key.startswith("R"):
            budget = max(budget, REST_STALL_GRACE)
        self.last_result = self.executor.submit(
            operation, deadline=time.monotonic() + budget
        )
        if self.last_result.outcome == "completed":
            return SendResult.SENT
        if self.last_result.outcome == "busy":
            return SendResult.DESIGNED_WAIT
        if self.last_result.outcome == "player-death":
            if self.last_result.reason:
                print(self.last_result.reason, file=sys.stderr, flush=True)
            return SendResult.PLAYER_DEATH
        if self.last_result.reason:
            print(self.last_result.stop_line or self.last_result.reason,
                  file=sys.stderr, flush=True)
        return SendResult.TERMINAL


def _record_composed_passthrough(executor, owner: str, key: str, prefix: str) -> None:
    """Count a composed key sent whole in the input-context log (review 2026-11-23 K4,
    (a)-3).  Record only: a failure here never changes what is sent."""
    try:
        from hengbot.observed_input import composed_passthrough
        record = composed_passthrough(key, prefix)
        shadow = getattr(executor, "input_context_shadow", None)
        if record is not None and shadow is not None:
            shadow.composed_passthrough(owner, record)
    except Exception:  # noqa: BLE001 - recording must not stop an admitted operation
        pass


def _send_new_decision_key(
    send,
    snapshot_line: str,
    key: str,
    posted_line: str | None,
    posted_keys: set[str],
    *,
    in_store: bool,
    suppress: bool = False,
    decision: dict | None = None,
    snapshot=None,
    posting_contract: PostingContract | None = None,
    quest_leave_owned: bool = False,
) -> tuple[bool, str]:
    """Post a policy key after ownership checks.

    Causal completion belongs to ``OperationExecutor``.  ``posted_line`` and
    ``posted_keys`` remain diagnostic inputs for older callers, but equal
    serialized boards or keys are not completion evidence and cannot suppress
    a command selected from a fresh barrier board.
    """
    if posting_contract is not None:
        posting_contract.last_incident = None
    posted_line = snapshot_line
    if suppress:
        return SendResult.DESIGNED_WAIT, posted_line
    if not key:
        return SendResult.DESIGNED_WAIT, posted_line
    owner = str((decision or {}).get("reason", "unknown"))
    sequence = (decision or {}).get("sequence")
    prompt_owner_handoff = (decision or {}).get("prompt_owner_handoff")
    if (
        posting_contract is not None
        and snapshot is not None
        and not posting_contract.allow(
            snapshot,
            key,
            owner,
            prompt_owner_handoff=(
                str(prompt_owner_handoff)
                if prompt_owner_handoff is not None
                else None
            ),
        )
    ):
        return SendResult.DESIGNED_WAIT, posted_line
    quest_continuations = _quest_entry_continuations(snapshot, key, owner)
    quest_leave = _quest_leave_continuations(snapshot, key, quest_leave_owned)
    dungeon_entrance = _dungeon_entrance_continuation(snapshot, key, owner)
    if dungeon_entrance is not None and not isinstance(send, _ExecutorInputPort):
        # A bare sender cannot observe the message/confirmation boundary.
        return SendResult.TERMINAL, posted_line
    home_modal = _home_modal_continuation(snapshot, key, owner)
    store_buy = _store_buy_continuations(key, owner, snapshot)
    if store_buy is None and owner == IN_STORE_BUY_REASON:
        # An in-store purchase is posted only behind its observed prompts.
        if isinstance(send, _ExecutorInputPort):
            send.last_result = None
        return SendResult.TERMINAL, posted_line
    pile_pickup = _floor_pile_pickup_continuations(snapshot, key)
    if (posting_contract is not None and snapshot is not None
            and hasattr(posting_contract, "prepare")):
        posting_contract.prepare(snapshot, key, owner, sequence)
    if dungeon_entrance is not None and isinstance(send, _ExecutorInputPort):
        prefix, continuations = dungeon_entrance
        sent = send.submit_operation(
            prefix, decision=decision, continuations=continuations
        )
    elif home_modal is not None and isinstance(send, _ExecutorInputPort):
        prefix, continuations = home_modal
        sent = send.submit_operation(
            prefix, decision=decision, continuations=continuations
        )
    elif store_buy is not None and isinstance(send, _ExecutorInputPort):
        prefix, continuations = store_buy
        sent = send.submit_operation(
            prefix, decision=decision, continuations=continuations
        )
    elif pile_pickup is not None and isinstance(send, _ExecutorInputPort):
        prefix, continuations = pile_pickup
        sent = send.submit_operation(
            prefix, decision=decision, continuations=continuations
        )
    elif quest_continuations and isinstance(send, _ExecutorInputPort):
        sent = send.submit_operation(
            key, decision=decision, continuations=quest_continuations
        )
    elif quest_leave and isinstance(send, _ExecutorInputPort):
        sent = send.submit_operation(
            key, decision=decision, continuations=quest_leave
        )
    else:
        sent = send(key, in_store=in_store, decision=decision)
    if (isinstance(send, _ExecutorInputPort) and posting_contract is not None
            and hasattr(posting_contract, "settle")):
        board = getattr(send.last_result, "board", None)
        if sent and board is not None:
            settlement_started = time.perf_counter()
            posting_contract.settle(board)
            send.last_result.timing["posting_contract_settlement_ms"] = round(
                (time.perf_counter() - settlement_started) * 1000, 3
            )
        elif not sent and hasattr(posting_contract, "cancel_prepared"):
            posting_contract.cancel_prepared()
    if sent:
        posted_keys.add(key)
        if posting_contract is not None and snapshot is not None:
            posting_contract.posted(snapshot, key, owner)
        recorder = getattr(posting_contract, "flight_recorder", None)
        if recorder is not None:
            recorder.note_successfully_posted_key(key)
    return sent, posted_line


def _merge_send_timing(decision_timing: dict, send) -> None:
    """Fold one executor operation into its decision; request detail is capped at 12."""
    result = getattr(send, "last_result", None)
    operation_timing = getattr(result, "timing", None)
    if not isinstance(operation_timing, Mapping):
        return
    additive = (
        "ack_wait_ms", "screen_wait_ms", "screen_classification_ms",
        "state_wait_ms", "jsonl_drain_ms", "jsonl_drain_bytes",
        "jsonl_drain_records", "jsonl_decode_ms", "state_deepcopy_ms",
        "board_compose_ms", "posting_contract_settlement_ms", "segments",
        "requests", "observation_epoch_refreshes", "request_first_byte_ms",
        "first_last_byte_ms", "request_json_decode_ms", "response_bytes",
    )
    for key in additive:
        decision_timing[key] = round(
            float(decision_timing.get(key, 0)) + float(operation_timing.get(key, 0)),
            3,
        )
    for key in ("retry_send_added", "post_ack_grace_extended"):
        decision_timing[key] = bool(decision_timing.get(key)) or bool(
            operation_timing.get(key)
        )
    decision_timing["known_cells"] = operation_timing.get(
        "known_cells", decision_timing.get("known_cells", 0)
    )
    details = list(decision_timing.get("control_requests", ()))
    details.extend(operation_timing.get("control_requests", ()))
    decision_timing["control_requests"] = details[:12]


def _home_modal_continuation(snapshot, key: str, owner: str):
    """Own each source-proven Home modal boundary through its caller return."""
    if key == SKILL_KNOWLEDGE_MACRO:
        # cmd-knowledge.cpp case 'f': the skill list opens the same file
        # viewer as '9' and returns to the knowledge menu, closed by ESC.
        return "~f", [
            Continuation(frozenset({ScreenKind.FILE_VIEWER}), "\x1b",
                         "skill-proficiency", exact_feature=True),
            Continuation(frozenset({ScreenKind.KNOWLEDGE}), "\x1b"),
        ]
    if key == angband_finale.SMALL_FLOOR_MACRO:
        # Owner 2026-11-20 「99F/100Fに降りる前に常に小さめのフロアを選択するオプションを有効にする」:
        # cmd-dump.cpp do_cmd_pref asks one pref line; interpret-pref-file.cpp's ``Y:`` sets the
        # GAMEPLAY option (no game time) and the command screen follows.
        return '"', [
            Continuation(frozenset({ScreenKind.PREF_COMMAND}), angband_finale.SMALL_FLOOR_PREF + "\r"),
        ]
    if key == HOME_KNOWLEDGE_MACRO:
        return "~9", [
            Continuation(frozenset({ScreenKind.FILE_VIEWER}), "\x1b",
                         "home-inventory", exact_feature=True),
            # cmd-knowledge.cpp:27-72,111-114,171-174: '9' returns to the
            # menu loop; menu ESC restores its saved caller, STORE inside
            # Home and COMMAND when the same macro was opened on the map.
            Continuation(frozenset({ScreenKind.KNOWLEDGE}), "\x1b"),
        ]
    if (
        key != CHARACTER_DUMP_MACRO
        and (
            snapshot is None
            or snapshot.store is None
            or snapshot.store.store_type != STORE_HOME
        )
    ):
        return None
    if key in {CHARACTER_DUMP_MACRO, HOME_CHARACTER_DUMP_MACRO}:
        return "C", [
            Continuation(frozenset({ScreenKind.CHARACTER}), "f"),
            Continuation(frozenset({ScreenKind.FILE_NAME}), "\r"),
            # files-util.cpp:65-73 and asking-player.cpp:226-246: only the path
            # may vary in these complete rendered questions, and the question
            # is absent when the default file does not exist.
            Continuation(frozenset({ScreenKind.CONFIRM}), "y",
                         (r"現存するファイル .+ に上書きしますか\? \[y/n\]",
                          r"Replace existing file .+\? \[y/n\]"),
                         optional=True, feature_pattern=True),
            # files-util.cpp:88-101 reports status via msg_print/msg_erase;
            # OperationExecutor owns MORE, then this closes cmd-draw.cpp:143.
            Continuation(frozenset({ScreenKind.CHARACTER}), "\x1b"),
        ]
    return None


_QUEST_ENTRY_QUESTIONS = (
    "クエストに入りますか？[y/n]",
    "Do you enter? [y/n]",
)


_FIRST_DUNGEON_ENTRANCE_QUESTIONS = (
    "\u672c\u5f53\u306b\u3053\u306e\u30c0\u30f3\u30b8\u30e7\u30f3\u306b\u5165\u308a\u307e\u3059\u304b\uff1f[y/n]",
    "Do you really get in this dungeon? [y/n]",
)


def _dungeon_entrance_continuation(snapshot, key: str, owner: str):
    """Post the entrance command before answering its optional first-visit question.

    cmd-move.cpp prints the entrance message before input_check; msg_erase may
    show -more- while clearing it. OperationExecutor owns that page and only
    posts y once the exact question is visible. Subsequent entries have no
    question, so the optional continuation is dropped at the command board.
    """
    if (key != ENTER_DUNGEON_MACRO or snapshot is None or not snapshot.in_town
            or owner not in WALK_IN_DEPARTURE_REASONS):
        return None
    return ">", [Continuation(
        frozenset({ScreenKind.CONFIRM}), "y",
        _FIRST_DUNGEON_ENTRANCE_QUESTIONS,
        exact_feature=True, optional=True,
    )]


def _quest_entry_continuations(snapshot, key: str, owner: str) -> list[Continuation]:
    """Bind quest-entry confirmation only to its producing entrance action."""
    if snapshot is None or owner not in {
        "quest:enter", "quest:enter:approach", "fixedquest:enter",
    }:
        return []
    here = snapshot.grid_at(snapshot.player.position)
    enters = bool(here is not None and here.has_quest_enter and key == ">")
    if key in DIRECTION_KEYS:
        target = snapshot.grid_at(_movement_destination(snapshot.player.position, key))
        enters = bool(target is not None and target.has_quest_enter)
    if not enters:
        return []
    return [Continuation(
        frozenset({ScreenKind.CONFIRM}), "y", _QUEST_ENTRY_QUESTIONS,
        exact_feature=True,
    )]


# cmd-move.cpp confirm_leave_level: input_check appends "[y/n]"; the Japanese
# text is the feature the live executor classified on Angband 24F (2026-10-02
# 18:28:13 / 18:29:04 stderr: "unowned confirm: 本当にこの階を去りますか？[y/n]").
_QUEST_LEAVE_QUESTIONS = (
    "本当にこの階を去りますか？[y/n]",
    "Really leave this floor? [y/n]",
)


def _quest_leave_continuations(snapshot, key: str, owned: bool) -> list[Continuation]:
    """Bind the quest-floor leave question to a stair key the policy owns.

    ``owned`` is ``HengbotPolicy.quest_leave_confirmation_owned``: true only
    after the quest exit lock released.  Optional: a quest that does not
    caution (or confirm_quest off) changes floor without asking.
    """
    if owned is not True or snapshot is None or key not in {"<", ">"}:
        return []
    return [Continuation(
        frozenset({ScreenKind.CONFIRM}), "y", _QUEST_LEAVE_QUESTIONS,
        exact_feature=True, optional=True,
    )]


def _record_in_store_terminal(decision_log, snapshot, policy, send, reason, key) -> bool:
    """An in-store operation ended at an unowned screen: trip the breaker.

    SOL-DESIGN-store-reentry-20261003 3.1: the named reason goes to the
    decision log and the sidecar keeps in-store operations off when the bot
    is resumed with the same flags. Cancel under the failed operation's
    ownership and continue only after its fresh barrier is established.
    """
    result = getattr(send, "last_result", None)
    owner = getattr(getattr(result, "operation", None), "owner", None) or reason
    if owner not in IN_STORE_OPERATION_REASONS:
        return False
    breaker = policy.trip_in_store_breaker("terminal")
    if decision_log is not None:
        try:
            with decision_log.open("a", encoding="utf-8") as file:
                json.dump({
                    "time": datetime.now().astimezone().isoformat(),
                    "turn": getattr(snapshot, "turn", None),
                    "reason": IN_STORE_BREAKER_REASON_PREFIX + "terminal",
                    "key": "",
                    "in_store_breaker": {
                        **breaker,
                        "owner": owner,
                        "key": key,
                        "detail": getattr(result, "reason", None),
                    },
                }, file, ensure_ascii=False)
                file.write("\n")
        except OSError as exc:
            print(f"failed to write decision log: {exc}", file=sys.stderr)
    executor = getattr(send, "executor", None)
    if executor is None or result is None:
        return False
    recovered = executor.cancel_in_store_terminal(
        result, deadline=time.monotonic() + send.request_budget)
    send.last_result = recovered
    if recovered.outcome != "completed":
        return False
    policy.reconcile_input_operation(owner, "failed:terminal")
    return True


def _decision_store_screen_verified(executor, board) -> bool | None:
    """Design 3.1 condition 3 for the executor's ready board, else None."""
    screen = getattr(executor, "ready_screen", None)
    store = board.get("store") if isinstance(board, Mapping) else None
    if screen is None or screen.kind is not ScreenKind.STORE or not isinstance(store, Mapping):
        return None
    screen_value = getattr(executor, "ready_screen_value", None)
    if not isinstance(screen_value, Mapping):
        return False
    return _store_page_is_on_screen(screen_value, store)


# store/purchase-order.cpp prompt_to_buy + input_check_strict(DEFAULT_Y);
# store/store.cpp input_stock prefix, shared by every store's chooser.
_STORE_CHOOSER_PREFIX = (
    r"\(Items .*ESC to exit\).*",
    r"\((?:商品|アイテム):.-., ESCで中断\) .*",
)


def _in_store_buy_continuations(key: str, snapshot) -> tuple[str, list[Continuation]] | None:
    """Gate an in-store purchase on its own observed prompts (design 3.1).

    Chooser: the ``input_stock`` prefix (Black market 「どれ? 」 included).
    Quantity: only for a shelf stack.  Confirmation: the exact total
    ``price x amount`` of the observed row, except a wand bought from a
    stack, whose copy's charges are rounded (generic price prompt).  No
    trailing Escape: the entry's own exit is a separate decision.
    """
    store = getattr(snapshot, "store", None)
    match = re.fullmatch(r"p([a-zA-Z])(?:(\d+)\r)?\r", key)
    if store is None or match is None:
        return None
    letter, amount = match.group(1), match.group(2)
    row = next((item for item in store.items if item.letter == letter), None)
    if row is None:
        return None
    quantity = int(amount) if amount is not None else 1
    if (amount is not None) != (row.count > 1):
        return None
    continuations: list[Continuation] = [Continuation(
        frozenset({ScreenKind.ITEM_SOURCE}), letter, _STORE_CHOOSER_PREFIX,
        feature_pattern=True,
    )]
    if amount is not None:
        continuations.append(Continuation(
            frozenset({ScreenKind.QUANTITY}), f"{amount}\r",
            (r"\s*いくつですか \(1-\d+\):(?: .*)?",),
            exact_feature=True, feature_pattern=True,
        ))
    if row.tval == TVAL_WAND and row.count > 1:
        prices = (r"\s*買値 \$\d+ で買いますか？\[Y/n\]",
                  r"\s*Do you buy for \$\d+\? \[Y/n\]")
    else:
        total = row.price * quantity
        prices = (rf"\s*買値 \${total} で買いますか？\[Y/n\]",
                  rf"\s*Do you buy for \${total}\? \[Y/n\]")
    continuations.append(Continuation(
        frozenset({ScreenKind.CONFIRM}), "\r", prices,
        exact_feature=True, feature_pattern=True,
    ))
    return "p", continuations


def _store_buy_continuations(key: str, owner: str, snapshot=None) -> tuple[str, list[Continuation]] | None:
    """Split the historical buy macro into prompt-owned executor segments."""
    if owner == IN_STORE_BUY_REASON and key.startswith("p"):
        return _in_store_buy_continuations(key, snapshot)
    if owner != "shop:one-shot-buy" or not key.startswith("p") or len(key) < 4:
        return None
    body = key[:-1] if key.endswith("\x1b") else key
    prefix = body[:2]
    tail = body[2:]
    # A chooser may still be observed after the historical atomic p+slot
    # prefix. Recover only this operation's slot on an actual store chooser.
    continuations: list[Continuation] = [Continuation(
        frozenset({ScreenKind.ITEM_SOURCE}), prefix[1],
        (r"\(Items .*ESC to exit\).*", r"\((?:\u5546\u54c1|\u30a2\u30a4\u30c6\u30e0):.-., ESC\u3067\u4e2d\u65ad\) .*"),
        feature_pattern=True, optional=True,
    )]
    if tail.endswith("\r\r"):
        continuations.append(Continuation(frozenset({ScreenKind.QUANTITY}), tail[:-1]))
        continuations.append(Continuation(frozenset({ScreenKind.CONFIRM}), "\r"))
    else:
        continuations.append(Continuation(frozenset({ScreenKind.CONFIRM}), tail))
    continuations.append(Continuation(frozenset({ScreenKind.STORE}), "\x1b"))
    return prefix, continuations


def _floor_pile_pickup_continuations(
    snapshot, key: str
) -> tuple[str, list[Continuation]] | None:
    """Split a composed pile pickup ``g`` + ``a``*n into observed answers.

    Every pile-pickup producer composes one ``a`` per item it saw on the
    board (policy ``_current_floor_item_key`` and its quest/identification
    siblings).  The game asks for each selection itself: py_pickup_multiple_
    items (inventory/player-inventory.cpp:124-151) counts the pickable items
    when ``g`` runs and re-opens the floor chooser once per pick, but stops
    early when choose_item finds nothing that still fits the pack ("もうザッ
    クには床にあるどのアイテムも入らない。") and never opens it for a lone
    item (py_pickup_single_item).  A posted-ahead ``a`` then reaches the
    command loop as "aim a wand" (io/input-key-processor.cpp:516).  So only
    ``g`` is the transaction; each ``a`` answers an observed floor chooser,
    an ``a`` whose chooser never comes is dropped, and a chooser beyond the
    items seen is closed with ESC, leaving the rest to the next decision.
    """
    if snapshot is None or snapshot.store is not None:
        # In the Home ``g`` is the store's "get an item" command.
        return None
    selective_chest_contents = re.fullmatch(r"g[a-z]+\x1b", key) is not None
    if re.fullmatch(r"ga{2,}", key) is None and not selective_chest_contents:
        return None
    chooser = dict(
        kinds=frozenset({ScreenKind.ITEM_SOURCE}),
        feature=FLOOR_PICKUP_PROMPT_PATTERN,
        exact_feature=True,
        optional=True,
        feature_pattern=True,
    )
    continuations = [
        Continuation(keys=letter, **chooser)
        for letter in (key[1:-1] if selective_chest_contents else key[1:])
    ]
    continuations.append(Continuation(keys="\x1b", **chooser))
    return key[0], continuations


def _chain_matches(chain: dict, key: str) -> bool:
    return staged_prompt_chain_matches(chain, key)


def _release_prompt_gated_tail(
    shadow_client,
    send,
    key: str,
    gates,
    *,
    file,
    deadline: float,
    poll_interval: float,
    prompt_japanese: bool,
    decision: dict | None,
) -> dict:
    """Release each identification segment only under its exact screen prompt."""
    posted = key[: gates[0][0]]
    released = 0
    for gate_index, (index, prompts) in enumerate(gates):
        next_index = gates[gate_index + 1][0] if gate_index + 1 < len(gates) else len(key)
        segment = key[index:next_index]
        prompt = prompts[0] if prompt_japanese else prompts[1]
        screen = shadow_client.request(
            "screen", term=0, attrs=False, deadline=deadline
        )
        lines = screen.get("lines", []) if screen is not None else []
        row0 = str(lines[0]) if lines else ""
        if screen is None or not row0.rstrip().endswith(prompt.rstrip()):
            return {
                "key": key,
                "outcome": "dropped",
                "released_through": released,
                "posted": posted,
                "drop_reason": "prompt-timeout",
                "escape_posted": False,
            }
        if not send(segment, in_store=False, decision=decision):
            return {
                "key": key,
                "outcome": "dropped",
                "released_through": released,
                "posted": posted,
                "drop_reason": "send-failed",
                "escape_posted": False,
            }
        posted += segment
        released += 1
    return {
        "key": key,
        "outcome": "released",
        "released_through": len(gates),
        "posted": key,
        "drop_reason": None,
        "escape_posted": False,
    }


def _send_prompt_gated_decision_key(
    send,
    snapshot_line: str,
    key: str,
    posted_line: str | None,
    posted_keys: set[str],
    chain: dict,
    *,
    shadow_client,
    file,
    deadline: float,
    poll_interval: float,
    prompt_japanese: bool,
    decision: dict | None,
    snapshot,
    posting_contract: PostingContract | None,
) -> tuple[bool, str | None, dict]:
    prefix = key[: chain["gates"][0][0]]
    if isinstance(send, _ExecutorInputPort):
        continuations = []
        for gate_index, (index, prompts) in enumerate(chain["gates"]):
            next_index = (
                chain["gates"][gate_index + 1][0]
                if gate_index + 1 < len(chain["gates"]) else len(key)
            )
            prompt = prompts[0] if prompt_japanese else prompts[1]
            # Identification chains already carry the authoritative prompt
            # tuple from policy_identification.  Its identity distinguishes
            # the target gate from device/source selection without guessing
            # from localized substrings.
            kind = (
                ScreenKind.ITEM_TARGET
                if prompts == IDENTIFY_ITEM_PROMPT
                else ScreenKind.ITEM_SOURCE
            )
            segment = key[index:next_index]
            if (decision is not None
                    and decision.get("reason") == "identify:full-equipped"
                    and kind is ScreenKind.ITEM_TARGET):
                # The macro describes the inventory-to-equipment route. The
                # executor chooses whether '/' is needed from the actual page.
                segment = segment.removeprefix("/")
            if (
                decision is not None
                and str(decision.get("reason", "")).startswith("identify:full")
                and kind is ScreenKind.ITEM_TARGET
            ):
                # The identify result viewer owns its own page/final answers;
                # never bundle the historical blind ESC dismissal tail with
                # the target selection.
                segment = segment[:1]
            if decision is not None and decision.get("reason") in (
                    CARRIED_IDENTIFY_OWNERS | {"identify:full-equipped"}):
                # The current screen is authoritative, including its language.
                # A resumed process may have a different prompt_japanese setting.
                prompt = prompts
            continuations.append(Continuation(frozenset({kind}), segment, prompt))
        sent = send.submit_operation(
            prefix, decision=decision, continuations=continuations
        )
        accepted = list(
            send.last_result.operation.accepted_segments
            if send.last_result is not None else ()
        )
        posted = "".join(accepted)
        released = max(0, len(accepted) - 1)
        # A source-proven command-ending effect may legitimately drop an
        # unused prompt tail.  Executor completion, not byte equality with the
        # planned chain, is the semantic release authority.
        logically_released = bool(
            sent and send.last_result is not None
            and send.last_result.outcome == "completed"
        )
        result = {
            "key": key,
            "outcome": "released" if logically_released else "dropped",
            "released_through": released,
            "posted": posted,
            "drop_reason": None if logically_released else "executor-barrier",
            "escape_posted": False,
        }
        if sent:
            posted_keys.add(posted)
            owner = str(chain["owner"])
            if posting_contract is not None and snapshot is not None:
                posting_contract.posted(snapshot, posted, owner)
                recorder = getattr(posting_contract, "flight_recorder", None)
                if recorder is not None:
                    recorder.note_successfully_posted_key(posted)
        return sent, posted_line, result
    sent, posted_line = _send_new_decision_key(
        send,
        snapshot_line,
        prefix,
        posted_line,
        posted_keys,
        in_store=False,
        decision=decision,
        snapshot=snapshot,
        posting_contract=posting_contract,
    )
    if not sent:
        return sent, posted_line, {
            "key": key,
            "outcome": "not-posted",
            "released_through": 0,
            "posted": "",
            "drop_reason": "prefix-refused",
            "escape_posted": False,
        }
    result = _release_prompt_gated_tail(
        shadow_client,
        send,
        key,
        chain["gates"],
        file=file,
        deadline=deadline,
        poll_interval=poll_interval,
        prompt_japanese=prompt_japanese,
        decision=decision,
    )
    posted_keys.add(result["posted"])
    owner = str(chain["owner"])
    if posting_contract is not None and snapshot is not None:
        posting_contract.posted(snapshot, result["posted"], owner)
        recorder = getattr(posting_contract, "flight_recorder", None)
        if recorder is not None:
            recorder.note_successfully_posted_key(result["posted"])
    return result["outcome"] == "released", posted_line, result


def _send_decision_key_with_prompt_chain(
    send,
    snapshot_line: str,
    key: str,
    posted_line: str | None,
    posted_keys: set[str],
    *,
    policy,
    shadow_client,
    file,
    deadline: float,
    poll_interval: float,
    prompt_japanese: bool,
    decision: dict,
    snapshot,
    posting_contract: PostingContract,
    in_store: bool,
    suppress: bool = False,
) -> tuple[bool, str | None, dict | None, dict | None]:
    chain = policy.peek_staged_prompt_chain()
    if chain is not None and shadow_client is not None and _chain_matches(chain, key):
        sent, posted_line, result = _send_prompt_gated_decision_key(
            send,
            snapshot_line,
            key,
            posted_line,
            posted_keys,
            chain,
            shadow_client=shadow_client,
            file=file,
            deadline=deadline,
            poll_interval=poll_interval,
            prompt_japanese=prompt_japanese,
            decision=decision,
            snapshot=snapshot,
            posting_contract=posting_contract,
        )
        return sent, posted_line, chain, result
    if chain is not None:
        return SendResult.DESIGNED_WAIT, posted_line, chain, {
            "key": key,
            "outcome": "not-posted",
            "released_through": 0,
            "posted": "",
            "drop_reason": (
                "key-replaced" if shadow_client is not None else "no-control-client"
            ),
            "escape_posted": False,
        }
    owned = getattr(policy, "quest_leave_confirmation_owned", None)
    sent, posted_line = _send_new_decision_key(
        send,
        snapshot_line,
        key,
        posted_line,
        posted_keys,
        in_store=in_store,
        suppress=suppress,
        decision=decision,
        snapshot=snapshot,
        posting_contract=posting_contract,
        quest_leave_owned=(
            snapshot is not None and callable(owned)
            and owned(snapshot, key) is True
        ),
    )
    return sent, posted_line, None, None


def _commit_prompt_chain_result(policy, decision_facts: dict, result: dict) -> None:
    committed = policy.commit_staged_prompt_chain(result)
    decision_facts["staged_prompt_chain"] = committed
    outcome = committed["outcome"]
    if outcome == "released":
        print("<identify:staged-tail-released>", flush=True)
    else:
        print(
            f"<identify:staged-tail-{outcome}:{committed['drop_reason']}>",
            flush=True,
        )


def _direction_desynchronized(before, key: str, after) -> bool:
    """Detect an adjacent move that differs from its plain direction command."""
    if before is None or key not in DIRECTION_KEYS:
        return False
    if before.floor_key != after.floor_key:
        return False
    start = before.player.position
    end = after.player.position
    dy, dx = end.y - start.y, end.x - start.x
    if (dy, dx) == (0, 0):
        return False
    # Larger displacements are teleports, not evidence about the direction key.
    if max(abs(dy), abs(dx)) != 1:
        return False
    return end != _movement_destination(start, key)


def _look_barrier_allows_decision(complete_lines: list[str]) -> bool:
    """Resume at an ordinary board after look, or make progress if look is lost."""
    decoded_lines = _decode_response_lines(complete_lines)
    eligible_lines, _, _ = _look_barrier_timed_release(
        complete_lines,
        False,
        LOOK_BARRIER_TIMEOUT_SECONDS,
        decoded_lines,
    )
    eligible_decoded_lines = (
        decoded_lines[-len(eligible_lines) :] if eligible_lines else []
    )
    return bool(
        _newest_snapshot_entry(
            eligible_lines, {}, decoded_lines=eligible_decoded_lines
        )
    )


def _look_barrier_release(
    complete_lines: list[str], look_seen: bool = False, decoded_lines=None
) -> tuple[list[str], bool]:
    """Return only lines eligible after the one-shot look consumption barrier."""
    if decoded_lines is None:
        decoded_lines = _decode_response_lines(complete_lines)
    last_look_index = None
    for index, data in enumerate(decoded_lines):
        try:
            response_type = data.get("type")
        except (AttributeError, TypeError):
            continue
        if response_type == "look":
            last_look_index = index
    if last_look_index is not None:
        look_seen = True
        return complete_lines[last_look_index + 1 :], look_seen
    if look_seen:
        return complete_lines, look_seen
    return [], look_seen


def _look_barrier_timed_release(
    complete_lines: list[str], look_seen: bool, elapsed: float, decoded_lines=None
) -> tuple[list[str], bool, bool]:
    """Apply the look payload barrier without promoting timeout to readiness."""
    eligible_lines, look_seen = _look_barrier_release(
        complete_lines, look_seen, decoded_lines
    )
    timed_out = not look_seen and elapsed >= LOOK_BARRIER_TIMEOUT_SECONDS
    return eligible_lines, look_seen, timed_out


def _movement_destination(position, key: str):
    """The exact adjacent cell a direction command steps to."""
    dy, dx = DIRECTION_DELTAS[key]
    return type(position)(position.y + dy, position.x + dx)


def _chest_movement_response_pending(
    pending: tuple[tuple[int, int, int], object, object, float] | None,
    snapshot,
    now: float,
) -> bool:
    """Wait until the requested destination, not merely another cell, is seen.

    A bot restart can inherit one already-posted direction from the previous
    process.  That stale direction may move the character after the new process
    sends its first route step.  Treating any position change as acknowledgement
    leaves every subsequent key one command behind and makes the character orbit
    a chest or floor item forever.
    """
    if pending is None:
        return False
    floor_key, _origin, destination, sent_at = pending
    return (
        snapshot.floor_key == floor_key
        and snapshot.player.position != destination
        and now - sent_at < CHEST_MOVE_RESPONSE_SECONDS
    )


def _stall_recovery_key(
    nudge_streak: int,
    last_player_level: int | None,
    last_snapshot_in_store: bool,
) -> tuple[str, str]:
    # input_executor owns visible level-up prompts and chooses from their
    # displayed values. A no-snapshot stall has no fair-play values to compare.
    return NUDGE_KEY, "<esc>"


def _send_stall_recovery_nudge(
    send, key: str, posted_keys: set[str], *, in_store: bool = False,
) -> bool:
    """Send one bounded command-loop recovery nudge."""
    sent = send(key)
    if sent:
        posted_keys.clear()
    return sent


def _stall_recovery_action(
    quiet_seconds: float, stall_timeout: float, *, in_store: bool,
    recovery_attempts: int = 0,
    send_failed: bool = False,
) -> str:
    """Choose the transport recovery without bypassing store ownership."""
    if quiet_seconds <= stall_timeout:
        return "wait"
    if in_store:
        if recovery_attempts == 0:
            return "store-escape"
        return "nudge" if send_failed else "wait"
    return "nudge"


def _build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    parser.add_argument("--state-file", type=Path, required=True)
    parser.add_argument(
        "--dump-interval-seconds",
        type=float,
        default=DUMP_INTERVAL_SECONDS,
        help="seconds between periodic character dumps and their paired game-save requests (0 disables)",
    )
    parser.add_argument(
        "--game-save-path",
        type=Path,
        default=LIVE_SAVE_PATH,
        help="path to the game's live save file for save archiving",
    )
    parser.add_argument("--character-dump-file", type=Path,
                        default=Path(__file__).resolve().parents[3] / "lib/user/bot-test.txt",
                        help="existing game character dump written by the periodic C command")
    parser.add_argument(
        "--control-port",
        type=int,
        default=os.environ.get("HENGBOT_CONTROL_PORT") or None,
        help="route input through the TCP control server",
    )
    parser.add_argument(
        "--tcp-shadow",
        action="store_true",
        help="enable per-decision TCP state shadow comparison (default: off)",
    )
    parser.add_argument(
        "--decision-log",
        type=Path,
        help="append structured policy decisions for an external live viewer",
    )
    parser.add_argument(
        "--slow-decision-sample",
        type=float,
        default=0.0,
        metavar="SECONDS",
        help="sample choose_key stacks every 10ms; log decisions exceeding SECONDS "
             "beside --decision-log (0 disables)",
    )
    parser.add_argument(
        "--capture-home-entry",
        action="store_true",
        help="capture diagnostic policy state around home entry",
    )
    parser.add_argument(
        "--capture-latch-onset",
        action="store_true",
        help="capture diagnostic policy state when a latch begins",
    )
    parser.add_argument(
        "--economy-log",
        type=Path,
        help="append confirmed income and expense events (defaults beside decision log)",
    )
    parser.add_argument(
        "--wait-log",
        type=Path,
        help="persist cumulative intentional wait timing (defaults beside decision log)",
    )
    parser.add_argument(
        "--monrace-definitions",
        type=Path,
        help="path to Hengband's lib/edit/MonraceDefinitions.jsonc",
    )
    parser.add_argument(
        "--outpost-map",
        type=Path,
        help="path to Hengband's lib/edit/towns/01_Outpost_Full.jsonc "
        "(auto-located near the state file if omitted)",
    )
    parser.add_argument(
        "--dungeon-definitions",
        type=Path,
        help="path to Hengband's lib/edit/DungeonDefinitions.jsonc "
        "(auto-located near the state file if omitted)",
    )
    parser.add_argument(
        "--quest-definitions",
        type=Path,
        help="path to the migrated JSONC quests directory",
    )
    parser.add_argument(
        "--quest-strategies",
        type=Path,
        help="path to strategy/quests (auto-located near the state file if omitted)",
    )
    parser.add_argument("--once", action="store_true")
    parser.add_argument(
        "--enforce-crossarea-fundraising", action="store_true",
        help="use the shared cross-area fundraising verdict and purpose (default: off)",
    )
    parser.add_argument(
        "--owner-retired-log-only", action="store_true",
        help=(
            "record town:blocked:owner-retired and reset the town owner "
            "budgets instead of stopping (user decision 2026-10-05, until the "
            "town progress definition is rebuilt; default: off)"
        ),
    )
    parser.add_argument(
        "--in-store-shop-ops", action="store_true",
        help=(
            "buy/sell on the observed page of an ordinary shop and skip shelf-"
            "proven fruitless stops (SOL-DESIGN-store-reentry-20261003 "
            "Phase 1; default: off, Phase 0 shadow only)"
        ),
    )
    parser.add_argument(
        "--min-action-seconds", type=float, default=0.0,
        help="minimum seconds between policy action posts (0 disables pacing)",
    )
    parser.add_argument("--poll-interval", type=float, default=0.02)
    parser.add_argument("--send-to-window", action="store_true")
    parser.add_argument("--window-title")
    parser.add_argument("--window-title-contains", action="store_true")
    parser.add_argument("--window-class", default="ANGBAND")
    parser.add_argument("--window-pid", type=int)
    parser.add_argument("--list-windows", action="store_true")
    _add_input_delay_arguments(parser)
    parser.add_argument(
        "--stall-timeout",
        type=float,
        default=1.5,
        help="seconds without a new snapshot before nudging a stuck prompt (0 disables)",
    )
    parser.add_argument(
        "--recorder-budget-bytes",
        type=int,
        default=DEFAULT_DISK_BUDGET_BYTES,
        help="combined jsonlog/ and incident-captures/ flight-recorder budget (default: 3 GiB)",
    )
    parser.add_argument(
        "--recorder-checkpoint-decisions",
        type=int,
        default=DEFAULT_CHECKPOINT_INTERVAL,
        help="write a policy-state checkpoint every N decisions (default: 100)",
    )
    parser.add_argument(
        "--recorder-log-rotate-bytes",
        type=int,
        default=DEFAULT_LOG_ROTATE_BYTES,
        help="rotate decision/economy JSONL after this many bytes (default: 128 MiB)",
    )
    parser.add_argument(
        "--recorder-log-generations",
        type=int,
        default=DEFAULT_LOG_GENERATIONS,
        help="retained rotated generations for decision/economy logs (default: 8)",
    )
    parser.add_argument(
        "--spectate-file",
        type=Path,
        help="write spectator JSON here (atomic, at most every 0.25 s) and "
             "append each posted decision to spectate-frames.jsonl (default: off)",
    )
    parser.add_argument(
        "--spectate-max-backlog", type=int, default=0,
        help="wait before actions when this many spectator frames are unplayed "
             "(0 disables; requires --spectate-file)",
    )
    return parser


def _record_tcp_shadow(args, jsonl_state: Mapping[str, object], sequence: int) -> None:
    """Run the downstream-only observation hook when explicitly enabled."""
    if getattr(args, "shadow_client", None) is None:
        return
    executor = getattr(args, "operation_executor", None)
    if executor is not None and executor.active is not None:
        return
    from hengbot.control_client import append_shadow_diff

    append_shadow_diff(
        args.shadow_client,
        jsonl_state,
        decision_sequence=sequence,
        path=(
            args.decision_log.with_name("tcp-shadow-diff.jsonl")
            if args.decision_log is not None
            else runtime_path("tcp-shadow-diff.jsonl")
        ),
        rotate_bytes=args.recorder_log_rotate_bytes,
        generations=args.recorder_log_generations,
    )


def _make_jsonl_barrier_drain(path: Path):
    """Return a production JSONL drain used only to bind barrier observations.

    It deliberately retains a torn final line for the next call.  The follow
    loop remains responsible for delivering ordered observation effects,
    including an observed emitter rollover (``take_rollover``).
    """
    try:
        offset = path.stat().st_size
    except (OSError, UnicodeError, ValueError, json.JSONDecodeError):
        offset = 0
    pending = ""
    handed_records: list[Mapping[str, object]] = []
    rolled_over = False
    # The newest board already written when this reader attached.  It is
    # never drained or handed to the follow loop (which primes from the same
    # row itself); the executor may bind only its store payload at its first
    # boundary, because a store screen that is already open emits no new row.
    store_record_at_attach: Mapping[str, object] | None = None
    try:
        attach_lines = list(_read_last_snapshot_line(path, end=offset)) if offset else []
    except OSError:
        attach_lines = []
    if attach_lines:
        try:
            attach_board = json.loads(attach_lines[0])
        except (TypeError, ValueError, json.JSONDecodeError):
            attach_board = None
        if isinstance(attach_board, Mapping) and isinstance(
                attach_board.get("store"), Mapping):
            store_record_at_attach = attach_board

    def drain():
        nonlocal offset, pending, rolled_over
        started = time.perf_counter()
        try:
            size = path.stat().st_size
            if size < offset:
                offset, pending, rolled_over = 0, "", True
            with path.open("r", encoding="utf-8", errors="replace") as stream:
                stream.seek(offset)
                chunk = stream.read()
                offset = stream.tell()
        except OSError:
            drain.last_timing = {"bytes": 0, "decode_ms": 0.0}
            return ()
        complete, pending = _split_complete_lines(pending + chunk)
        decode_started = time.perf_counter()
        decoded = [row for row in _decode_response_lines(complete)
                   if isinstance(row, Mapping)]
        drain.last_timing = {
            "bytes": len(chunk.encode("utf-8")),
            "decode_ms": (time.perf_counter() - decode_started) * 1000,
            "total_ms": (time.perf_counter() - started) * 1000,
        }
        handed_records.extend(decoded)
        return decoded

    def take_handed_records():
        records = list(handed_records)
        handed_records.clear()
        return records

    def take_rollover():
        nonlocal rolled_over
        observed, rolled_over = rolled_over, False
        return observed

    drain.take_handed_records = take_handed_records
    drain.take_rollover = take_rollover
    drain.consumed_offset = lambda: offset
    drain.store_record_at_attach = lambda: store_record_at_attach
    drain.last_timing = {"bytes": 0, "decode_ms": 0.0, "total_ms": 0.0}

    return drain


def _configure_in_store_shop_ops(policy, args) -> None:
    """Phase 1 switch and its restart-proof breaker (SOL-DESIGN-store-reentry 3.1).

    The breaker file sits beside the decision log.  Auto-resume restarts the
    bot with the same flags, so a tripped breaker is read back here and keeps
    in-store operations off until a human removes the file.
    """
    from hengbot.policy_constants import IN_STORE_BREAKER_FILE_NAME

    decision_log = getattr(args, "decision_log", None)
    path = (
        decision_log.with_name(IN_STORE_BREAKER_FILE_NAME)
        if decision_log is not None
        else runtime_path(IN_STORE_BREAKER_FILE_NAME)
    )
    enabled = bool(getattr(args, "in_store_shop_ops", False))
    policy._in_store_ops_enabled = enabled
    record = policy.load_in_store_breaker(path)
    print(
        f"hengbot startup in_store_shop_ops={enabled}"
        + (f" in_store_breaker={record.get('cause')} (remove {path} to re-enable)"
           if record is not None else ""),
        file=sys.stderr, flush=True,
    )


def _configure_policy_output_paths(policy, args) -> HomeEntryCapture | None:
    policy._character_dump_path = getattr(args, "character_dump_file", None)
    policy._departure_dump_enabled = (
        getattr(args, "dump_interval_seconds", DUMP_INTERVAL_SECONDS) != 0
    )
    if args.decision_log is None:
        return None
    home_entry_capture = (
        HomeEntryCapture(
            args.decision_log.with_name("home-entry-capture.jsonl"),
            DEFAULT_CAPTURE_LOG_ROTATE_BYTES,
            args.recorder_log_generations,
        )
        if args.capture_home_entry
        else None
    )
    policy._home_entry_capture = home_entry_capture
    policy._latch_capture_path = (
        args.decision_log.with_name("latch-onset.jsonl")
        if args.capture_latch_onset
        else None
    )
    policy._latch_capture_rotate_bytes = DEFAULT_CAPTURE_LOG_ROTATE_BYTES
    policy._latch_capture_generations = args.recorder_log_generations
    policy._loadout_report_path = args.decision_log.with_name("loadout-report.jsonl")
    # The remembered loadout searches (loadout_memory, the background search; owner 2026-11-24
    # and 2026-12-17), beside the life's records.
    policy._loadout_memory_path = args.decision_log.with_name(MEMORY_FILE)
    # The pieces sold without their *Identify* (best_case_gear, the background worker's answer).
    policy._best_case_gear_path = args.decision_log.with_name(best_case_gear.FILE)
    # The town visit's searches and wears (equipment_visit_journal, review 2026-11-22 E0).
    policy._equipment_journal_path = args.decision_log.with_name(equipment_visit_journal.FILE_NAME)
    # Which selector chose each shop purchase (purchase_source_journal, review 2026-11-23 (b)-6).
    policy._purchase_source_journal_path = args.decision_log.with_name(
        purchase_source_journal.FILE_NAME)
    # Each fixed quest's attempts and outcomes (quest_attempt_ledger, 2026-11-27).
    policy._quest_outcome_ledger_path = args.decision_log.with_name(quest_attempt_ledger.FILE_NAME)
    # The unseen attack this process saw, for the restarted one (Angband 30F
    # 2026-10-20 04:01: the restart walked seek-loot back onto the hit cell).
    policy._unseen_attack_path = args.decision_log.with_name("unseen-attack.json")
    # This town visit's purchases, for a restart inside the same visit.
    policy._town_visit_purchase_path = args.decision_log.with_name(
        "town-visit-purchases.json"
    )
    # This floor's breeder judgement, for a restart on the same floor.
    policy._breeder_floor_record_path = args.decision_log.with_name(
        "breeder-floor.json"
    )
    # This floor's weapon-warning cells, for a restart on the same floor
    # (warning_cell_record, n1-c life-200).
    policy._warning_cell_record_path = args.decision_log.with_name(
        "warning-cells.json"
    )
    # This Q25 floor visit's phase battle, for a restart on the same visit.
    policy._q25_battle_record_path = args.decision_log.with_name(
        "q25-battle.json"
    )
    # The room sweep's kills on this floor visit, for a restart on the same visit
    # (quest_sweep_record, n1-c life-217 2026-11-19).
    policy._sweep_kill_record_path = args.decision_log.with_name(
        "sweep-kills.json"
    )
    # Every floor plan's state on this floor, for a restart on the same floor
    # (quest_plan_record, owner 2026-11-23 「保存して続きから始める」).
    policy._quest_plan_record_path = args.decision_log.with_name(
        quest_plan_record.FILE_NAME
    )
    # The floor's map memory, for a restart on the same floor (map_memory_record, n1-c life-221).
    policy._map_memory_record_path = args.decision_log.with_name(
        map_memory_record.FILE_NAME
    )
    # A restarted process reads the absorbed-power lists it lacks first
    # (me_powers_refresh.resume_read_key, n1-c life-178 2026-11-09).
    policy._me_power_resume_reads = True
    # The decided recall-target switch, for every restart (n1-b life-362).
    policy._alternate_dungeon_record_path = args.decision_log.with_name(
        "alternate-dungeon.json"
    )
    # The conquest targets' budget, for every restart (conquest_budget, n1-c life-222).
    policy._conquest_ledger_record_path = args.decision_log.with_name(
        conquest_budget.FILE_NAME
    )
    # The anti-magic culprits the barrier message revealed, for every restart
    # (anti_magic_watch, n1-a life-546).
    policy._anti_magic_watch_record_path = args.decision_log.with_name(
        anti_magic_watch.FILE_NAME
    )
    # The life's summary, last decisions and terminal record (life_records, record only,
    # 2026-12-01); a new process reloads the summary.
    policy._life_summary_path = args.decision_log.with_name(life_records.SUMMARY_FILE)
    life_records.restore(policy)
    # The town end's open mining cycle, for a restart during the cycle.
    policy._town_end_mining_path = args.decision_log.with_name(
        "town-end-mining.json"
    )
    policy._character_calibration_path = args.decision_log.with_name(
        "character-calibration.json"
    )
    # Startup only, once: an old strip session that still owes gear needs
    # one manual recovery.  No decision or response dispatch rereads it.
    from hengbot.policy_calibration import refuse_legacy_calibration_debt
    refuse_legacy_calibration_debt(policy.__dict__, policy._character_calibration_path)
    policy._confirmed_loadout_path = args.decision_log.with_name(
        "confirmed-loadout.json"
    )
    return home_entry_capture


def _acquire_control_owner(port: int):
    """Claim this control endpoint without contacting or disturbing its holder."""
    if os.name != "nt":
        return object()
    if port in _CONTROL_OWNER_HANDLES:
        return _CONTROL_OWNER_HANDLES[port]
    import ctypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    kernel32.CreateMutexW.argtypes = (ctypes.c_void_p, ctypes.c_bool,
                                      ctypes.c_wchar_p)
    kernel32.CloseHandle.argtypes = (ctypes.c_void_p,)
    handle = kernel32.CreateMutexW(None, False, f"Local\\hengbot-control-{port}")
    if not handle or ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
        if handle:
            kernel32.CloseHandle(handle)
        return None
    atexit.register(kernel32.CloseHandle, handle)
    _CONTROL_OWNER_HANDLES[port] = handle
    return handle


def main(argv: list[str] | None = None) -> int:
    parser = _build_argument_parser()
    args = parser.parse_args(argv)
    input_delays = _input_delay_values(args)
    shadow_client = None
    if args.control_port is not None:
        from hengbot.control_client import ControlClient

        control_owner = _acquire_control_owner(args.control_port)
        if control_owner is None:
            print(
                f"<input-owner-busy> control_port={args.control_port} "
                "another bot process owns the causal input barrier",
                file=sys.stderr, flush=True,
            )
            # EX_TEMPFAIL: another live process owns the endpoint.  Keep exit
            # 3 reserved for causal-barrier/bootstrap failure.
            return 75

        def log_shadow_failure(message: str) -> None:
            print(message, file=sys.stderr, flush=True)
            if args.decision_log is not None:
                _append_capture_ledger(
                    args.decision_log,
                    {
                        "event": "tcp-shadow-adapter",
                        "message": message,
                        "turn": getattr(args, "shadow_turn", None),
                        "sequence": getattr(args, "shadow_sequence", None),
                    },
                    args.recorder_log_rotate_bytes,
                    args.recorder_log_generations,
                )

        shadow_client = ControlClient(
            args.control_port,
            request_budget=args.stall_timeout,
            log=log_shadow_failure,
        )
        atexit.register(shadow_client.close)
    args.shadow_client = shadow_client
    prompt_japanese = True
    if shadow_client is not None:
        info = shadow_client.request(
            "info", deadline=time.monotonic() + args.stall_timeout
        )
        if info is not None:
            prompt_japanese = bool(info.get("japanese", True))
    args.prompt_japanese = prompt_japanese

    if args.economy_log is None and args.decision_log is not None:
        args.economy_log = args.decision_log.with_name("bot-economy.jsonl")
    if args.wait_log is None and args.decision_log is not None:
        args.wait_log = args.decision_log.with_name("bot-waits.json")

    wait_telemetry = WaitTelemetry(args.wait_log if not args.once else None)
    if not args.once:
        wait_telemetry.flush()
    args.wait_telemetry = wait_telemetry

    # The instance's strategy profile (strategy_profile: strategy-profile.json beside the lives, or
    # HENGBOT_STRATEGY_PROFILE), logged once here and handed to the policy below.
    instance_profile = strategy_profile.for_run(args.decision_log)
    print(f"hengbot startup strategy_profile={json.dumps(instance_profile.summary(), ensure_ascii=False)}",
          file=sys.stderr, flush=True)

    if args.decision_log is not None and not args.once:
        rotate_log(
            args.decision_log,
            args.recorder_log_rotate_bytes,
            args.recorder_log_generations,
        )
        append_session_marker(
            args.decision_log,
            sys.argv if argv is None else argv,
            input_delays=input_delays,
            prompt_japanese=prompt_japanese,
            enforce_crossarea_fundraising=args.enforce_crossarea_fundraising,
            in_store_shop_ops=args.in_store_shop_ops,
            strategy_profile=instance_profile.summary(),
        )

    if args.list_windows:
        from hengbot.input_windows import list_windows

        for window in list_windows():
            line = f"{window.hwnd}\tpid={window.process_id}\tclass={window.class_name}\ttitle={window.title}"
            encoding = sys.stdout.encoding or "utf-8"
            print(line.encode(encoding, errors="replace").decode(encoding))
        return 0

    monrace_path = find_monrace_definitions(args.state_file, args.monrace_definitions)
    if monrace_path is None:
        print("MonraceDefinitions.jsonc was not found", file=sys.stderr)
        return 2
    else:
        try:
            monrace_knowledge = load_monrace_knowledge(monrace_path)
        except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            print(f"invalid monster definitions: {exc}", file=sys.stderr)
            return 2

    baseitem_costs: dict[tuple[int, int], int] = {}
    baseitem_path = monrace_path.with_name("BaseitemDefinitions.jsonc")
    if baseitem_path.is_file():
        try:
            baseitem_costs = load_baseitem_costs(baseitem_path)
        except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            print(f"could not load base-item definitions ({baseitem_path}): {exc}", file=sys.stderr)

    terrain_facts: dict[str, object] = {}
    terrain_path = find_terrain_definitions(args.state_file)
    if terrain_path is not None:
        try:
            terrain_facts = load_terrain_facts(terrain_path)
        except (OSError, TypeError, ValueError, json.JSONDecodeError) as exc:
            print(f"invalid terrain definitions: {exc}", file=sys.stderr)
            return 2

    tunnel_macros_ready = _bot_play_macros_ready(
        args.state_file, monrace_path, args.window_pid
    )

    posted_character_path = (
        args.decision_log.with_name("bot-posted-characters.jsonl")
        if args.decision_log is not None
        else None
    )
    # The static Outpost layout lets the bot route across a dark town to a store
    # (prior knowledge a returning player has). Optional: if it is not found the
    # bot still plays, just without night-town routing help.
    outpost_map: TownMap | None = None
    town_maps: dict[int, TownMap] = {}
    outpost_path = args.outpost_map or find_outpost_map(args.state_file)
    if outpost_path is not None:
        try:
            outpost_map = parse_town_map(outpost_path)
            town_maps[0] = outpost_map
        except (OSError, ValueError) as exc:
            print(f"could not load Outpost map ({outpost_path}): {exc}", file=sys.stderr)

    # Load every active normal town.  Cross-town errands use the inn in
    # Telmora, Morivant, and Angwil; the static maps keep those routes working
    # at night when the destination building is not currently lit.
    for town_index in range(2, 6):
        town_path = find_town_map(town_index, args.state_file)
        if town_path is None:
            continue
        try:
            town_maps[town_index - 1] = parse_town_map(town_path)
        except (OSError, ValueError) as exc:
            print(f"could not load town map ({town_path}): {exc}", file=sys.stderr)

    wilderness_map = None
    wilderness_path = find_wilderness_definition(args.state_file)
    if wilderness_path is not None:
        try:
            wilderness_map = load_wilderness_map(wilderness_path)
        except (OSError, ValueError) as exc:
            print(
                f"could not load wilderness map ({wilderness_path}): {exc}",
                file=sys.stderr,
            )

    # Static dungeon depth/level facts let the bot recall into a level-appropriate
    # dungeon instead of over-extending in one far past its recommended level.
    # Optional: without it the bot still plays, just never switches dungeons.
    dungeon_knowledge: dict[int, object] = {}
    dungeon_path = find_dungeon_definitions(args.state_file, args.dungeon_definitions)
    if dungeon_path is not None:
        try:
            dungeon_knowledge = load_dungeon_knowledge(dungeon_path)
        except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            print(
                f"could not load dungeon definitions ({dungeon_path}): {exc}",
                file=sys.stderr,
            )

    quest_knowledge: dict[int, object] = {}
    quest_path = find_quest_definitions(args.state_file, args.quest_definitions)
    if quest_path is not None:
        try:
            quest_knowledge = load_quest_knowledge(quest_path)
        except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            print(f"could not load quest definitions ({quest_path}): {exc}", file=sys.stderr)

    quest_strategies: dict[int, object] = {}
    strategy_path = find_quest_strategies(args.state_file, args.quest_strategies)
    if strategy_path is not None:
        quest_strategies = load_quest_strategies(strategy_path)

    policy = ConservativePolicy(
        town_map=outpost_map,
        town_maps=town_maps,
        wilderness_map=wilderness_map,
        dungeon_knowledge=dungeon_knowledge,
        monrace_knowledge=monrace_knowledge,
        **terrain_facts,
        quest_knowledge=quest_knowledge,
        quest_strategies=quest_strategies,
        exploration_ledger_path=runtime_path(EXPLORATION_LEDGER_PATH.name),
        baseitem_costs=baseitem_costs,
    )
    policy._instance_profile = instance_profile
    policy._crossarea_fundraising_enforced = args.enforce_crossarea_fundraising
    print(f"hengbot startup enforce_crossarea_fundraising={args.enforce_crossarea_fundraising}",
          file=sys.stderr, flush=True)
    _configure_in_store_shop_ops(policy, args)
    policy._prompt_gated_posting = shadow_client is not None
    policy._recorder_log_rotate_bytes = args.recorder_log_rotate_bytes
    policy._recorder_log_generations = args.recorder_log_generations
    posting_contract = PostingContract()
    home_entry_capture = _configure_policy_output_paths(policy, args)

    def accepted_segment(operation: Operation, segment: str) -> None:
        posting_contract.accepted(operation, segment)
        decision = {
            "sequence": operation.sequence,
            "reason": operation.owner,
            "key": operation.keys,
        }
        offset = sum(len(value) for value in operation.accepted_segments[:-1])
        for segment_index, char in enumerate(segment):
            _write_posted_character(
                posted_character_path, char, operation.keys,
                offset + segment_index, decision,
            )
            if home_entry_capture is not None and operation.sequence is not None:
                try:
                    home_entry_capture.record_posted_character(operation.sequence, char)
                except (KeyError, TypeError) as exc:
                    home_entry_capture.report_failure(
                        "record_posted_character", exc,
                        "decision.sequence/character",
                    )

    wm_post = None
    if args.send_to_window and shadow_client is not None:
        from hengbot.input_windows import send_key_to_window

        def wm_post(char: str) -> bool:
            try:
                send_key_to_window(
                    char, args.window_title,
                    contains=args.window_title_contains,
                    class_name=args.window_class,
                    process_id=args.window_pid,
                )
                return True
            except RuntimeError as exc:
                print(f"failed to send key: {exc}", file=sys.stderr)
                return False

    def work_receipt(receipt: dict) -> None:
        # Separate durable file: driver overrides and prompt tails can occur
        # after the decision row was written. Receipts never change actuation.
        if receipt.get('reason'):
            print(receipt['reason'], file=sys.stderr, flush=True)
        if args.decision_log is not None:
            path = args.decision_log.with_name('town-work-receipts.jsonl')
            try:
                with path.open('a', encoding='utf8') as stream:
                    stream.write(json.dumps(receipt, ensure_ascii=False) + '\n')
            except OSError as error:
                print(f'failed to write town work receipt: {error}', file=sys.stderr)

    executor = OperationExecutor(
        shadow_client, drain=_make_jsonl_barrier_drain(args.state_file),
        wm_post=wm_post, accepted=accepted_segment,
        work_receipt=work_receipt,
    )
    args.operation_executor = executor
    send = _ExecutorInputPort(
        executor,
        tunnel_macros_ready=tunnel_macros_ready,
        request_budget=args.stall_timeout,
        policy=policy,
        work_receipt=work_receipt,
    )

    live_actuation = shadow_client is not None or args.send_to_window
    if live_actuation:
        boundary = executor.observe_boundary(
            deadline=time.monotonic() + args.stall_timeout
        )
        if boundary.outcome != "ready":
            if boundary.reason:
                print(boundary.reason, file=sys.stderr, flush=True)
            return 3

    if args.once:
        once_lines = _read_last_line(args.state_file)
        if live_actuation and executor.ready_board is not None:
            once_lines = [json.dumps(executor.ready_board, ensure_ascii=False)]
        for line in once_lines:
            if not line.strip():
                continue
            try:
                jsonl_state = json.loads(line)
                snapshot = parse_snapshot(jsonl_state, monrace_knowledge)
            except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
                print(f"invalid snapshot: {exc}", file=sys.stderr)
                return 2
            policy.prime(snapshot)
            slow_decisions = SlowDecisionRecorder(
                getattr(args, "slow_decision_sample", 0), args.decision_log,
            )
            key = slow_decisions.choose_key(policy, snapshot)
            key = policy.validate_read_key(snapshot, key)
            decision_facts = _capture_decision_facts(snapshot, policy)
            _write_decision(
                args.decision_log, snapshot, key, policy.last_reason, policy,
                decision_facts=decision_facts,
            )
            if key is None:
                print(f"<no-key:{policy.last_reason}>", flush=True)
                return 0
            print(key, flush=True)
            if not live_actuation:
                # Replay/print-only mode is deliberately non-actuating and does
                # not fabricate an accepted or completed live operation.
                return 0
            decision = {
                "sequence": policy._decision_sequence,
                "turn": snapshot.turn,
                "reason": policy.last_reason,
                "key": key,
                "prompt_owner_handoff": policy.prompt_owner_handoff,
            }
            if not posting_contract.allow(
                snapshot,
                key,
                policy.last_reason,
                prompt_owner_handoff=policy.prompt_owner_handoff,
            ):
                _write_posting_contract_incident(
                    args.decision_log, snapshot, posting_contract.last_incident
                )
                return 3
            posting_contract.prepare(
                snapshot, key, policy.last_reason, policy._decision_sequence
            )
            if not send(
                key, in_store=snapshot.store is not None, decision=decision
            ):
                # A terminal transport outcome is an incident, not a successful
                # once-mode completion. The marker was emitted by send().
                posting_contract.cancel_prepared()
                return 3
            if send.last_result is not None and send.last_result.board is not None:
                posting_contract.settle(send.last_result.board)
            posting_contract.posted(snapshot, key, policy.last_reason)
            policy.confirm_key_posted(key)
            if args.tcp_shadow:
                args.shadow_turn = snapshot.turn
                args.shadow_sequence = policy._decision_sequence
                _record_tcp_shadow(args, jsonl_state, policy._decision_sequence)
            return 0
        return 1

    try:
        return _run_follow(
            args, policy, send, monrace_knowledge, home_entry_capture,
            posting_contract,
        )
    except MissingMonraceKnowledgeError as exc:
        # The definitions file we loaded does not match the running game (e.g. a
        # different lib/ was resolved). Fail fast but CLEANLY — a raw traceback
        # here would leave the game blocked with no hint of what to fix.
        print(
            f"monster definitions mismatch: {exc}; "
            "pass --monrace-definitions with the lib/edit the game actually loads",
            file=sys.stderr,
        )
        return 2
    except Exception:
        recorder = getattr(args, "flight_recorder", None)
        snapshot = getattr(args, "last_snapshot", None)
        if recorder is not None and snapshot is not None:
            _freeze_incident_safely(
                recorder, "unhandled-exception", policy, snapshot,
                args.decision_log, [getattr(policy, "last_reason", "unknown")],
            )
        raise
    finally:
        _record_life_exit(policy)


def _background_search(args):
    """The background loadout search of a live run (loadout_worker ``BackgroundLoadoutSearch``),
    beside the decision log; None without a decision log or with HENGBOT_BACKGROUND_SEARCH=0
    (the tests' default).  Its worker ends with this process (``close`` at exit, and the
    worker's own watch of its parent)."""
    if args.decision_log is None or not loadout_worker.enabled():
        return None

    def compose(policy, snapshot):
        with _PolicyObserverScope(policy):
            return loadout_worker.compose_jobs(policy, snapshot)

    search = loadout_worker.BackgroundLoadoutSearch(
        args.decision_log.parent, compose=compose)
    atexit.register(search.close)
    return search


def _run_follow(
    args, policy, send, monrace_knowledge, home_entry_capture=None,
    posting_contract: PostingContract | None = None,
    *, read_batch_ledger_path: Path | None = None,
    knowledge_ledger_path: Path | None = None,
) -> int:
    path = args.state_file
    slow_decisions = SlowDecisionRecorder(
        getattr(args, "slow_decision_sample", 0), args.decision_log,
    )
    memory_relief = MemoryRelief()
    wait_telemetry: WaitTelemetry = args.wait_telemetry
    recorder_root = (
        args.decision_log.parent if args.decision_log is not None else runtime_dir()
    )
    recorder = FlightRecorder(
        recorder_root,
        recorder_root.parent / "incident-captures",
        budget_bytes=args.recorder_budget_bytes,
        checkpoint_interval=args.recorder_checkpoint_decisions,
    )
    args.flight_recorder = recorder
    spectate_path = getattr(args, "spectate_file", None)
    spectator = SpectatorWriter(spectate_path) if spectate_path is not None else None
    save_archive = SaveArchiveCoordinator(
        live_save=args.game_save_path,
        log=lambda message: print(message, file=sys.stderr, flush=True)
    )
    # The next town visit's equipment search, computed while the character explores
    # (loadout_worker; owner 2026-11-24 and 2026-12-17).
    background_search = _background_search(args)
    recent_reasons: deque[str] = deque(maxlen=20)
    if posting_contract is None:
        posting_contract = PostingContract()
    posting_contract.flight_recorder = recorder
    batch_seq = 0
    pending_batch_row = None
    last_observed_home_page = None
    read_batch_ledger_path = read_batch_ledger_path or READ_BATCH_LEDGER_PATH
    knowledge_ledger_path = knowledge_ledger_path or KNOWLEDGE_RESPONSE_LEDGER_PATH
    shadow_client = getattr(args, "shadow_client", None)
    input_delays = _input_delay_values(args)
    prompt_japanese = getattr(args, "prompt_japanese", True)

    last_action_post_at = None

    def post_decision(*post_args, **post_kwargs):
        nonlocal last_action_post_at, decision_started_at, phase_started_at
        nonlocal last_activity
        # Pace whole policy operations, before response deadlines are created.
        # Executor continuations, prompt answers, and driver reads bypass this.
        # Capture the decision before intentional waiting so the compatibility
        # snapshot throttle sees the same decisions with and without pacing.
        if spectator is not None:
            spectator.observe(
                post_kwargs["snapshot"], post_args[2], policy.last_reason,
                getattr(policy, "_decision_sequence", None),
                executor.ready_screen_value if executor is not None else None,
                state_line=post_args[1],
                screen_client=executor.client if executor is not None else None,
                policy=policy, append_frame=True, defer_frame=True,
                threat=lambda: _spectator_threat(policy, post_kwargs["snapshot"]),
            )
        post_at = time.monotonic()
        remaining = (args.min_action_seconds - (post_at - last_action_post_at)
                     if last_action_post_at is not None else 0.0)
        maximum = getattr(args, "spectate_max_backlog", 0)
        backlog_full = (spectator is not None and spectator.backlog_full(maximum))
        if remaining > 0 or backlog_full:
            wait_started = time.perf_counter()
            faulthandler.cancel_dump_traceback_later()
            try:
                if remaining > 0:
                    time.sleep(remaining)
                while spectator is not None and spectator.backlog_full(maximum):
                    time.sleep(SPECTATE_BACKLOG_POLL_SECONDS)
            finally:
                waited = time.perf_counter() - wait_started
                decision_started_at += waited
                phase_started_at += waited
                last_activity += waited
                _arm_decision_watchdog()
        # Screen acquisition and all intentional waiting precede response budgets.
        post_at = time.monotonic()
        post_kwargs["deadline"] = post_at + args.stall_timeout
        previous_result = getattr(send, "last_result", None)
        result = _send_decision_key_with_prompt_chain(*post_args, **post_kwargs)
        if result[0]:
            last_action_post_at = post_at
        if spectator is not None:
            posted = bool(result[0])
            if isinstance(send, _ExecutorInputPort):
                current_result = send.last_result
                # A posted action can end in death or an executor stop. The
                # ACKed prefix still belongs in the viewer's frame stream.
                posted = posted or (current_result is not None
                                    and current_result is not previous_result
                                    and bool(current_result.operation.accepted_segments))
            if posted:
                spectator.commit_frame()
        return result

    def finish_pending_batch() -> None:
        nonlocal pending_batch_row
        if pending_batch_row is not None:
            _append_capture_ledger(
                read_batch_ledger_path,
                pending_batch_row,
                args.recorder_log_rotate_bytes,
                args.recorder_log_generations,
            )
            pending_batch_row = None

    def incident_stop(kind: str, snapshot) -> int:
        finish_pending_batch()
        if kind == "player-death":
            _record_life_end(policy, snapshot, "death")
        # The run ends here: the capture may share the visit's final journal.
        recorder.town_arrival.close_journal()
        _freeze_incident_safely(
            recorder,
            kind, policy, snapshot, args.decision_log, list(recent_reasons)
        )
        return 0

    while not path.exists():
        time.sleep(args.poll_interval)

    initial_snapshot = _newest_snapshot(
        list(_read_last_snapshot_line(path)), monrace_knowledge
    )
    try:
        recorder.record_snapshot_lines(_read_tail_lines(path, STARTUP_SEED_BYTES))
    except OSError as exc:
        print(f"flight recorder failed to seed snapshot history: {exc}", file=sys.stderr)
    if initial_snapshot is not None:
        policy.prime(initial_snapshot)
        args.last_snapshot = initial_snapshot
        if (
            initial_snapshot.store is not None
            and initial_snapshot.store.store_type == STORE_HOME
        ):
            last_observed_home_page = (initial_snapshot.store, initial_snapshot.turn)
    snapshot = initial_snapshot
    economy_ledger = EconomyLedger(args.economy_log)
    economy_ledger.rotate_bytes = args.recorder_log_rotate_bytes
    economy_ledger.generations = args.recorder_log_generations
    if initial_snapshot is not None:
        economy_ledger.prime(initial_snapshot)
    # errors="replace": a poll can catch the emitter mid-write inside a multibyte
    # character (Japanese monster names); a strict read would raise
    # UnicodeDecodeError and kill the loop. Replacement characters at a torn
    # boundary at worst spoil that one line, and drain-to-newest skips past it.
    with path.open("r", encoding="utf-8", errors="replace") as file:
        # The executor drain may have consumed rows written after it attached.
        # Those rows already participate in its authoritative board; response
        # rows are handed off below instead of being lost at a second EOF seek.
        file.seek(0, 2)
        pending = ""
        last_activity = time.monotonic()
        quiet_ok_until = 0.0  # suppress the nudge while a rest is expected to run
        nudge_streak = 0  # consecutive nudges with no snapshot in between
        recovery_send_failed = False
        last_player_level = initial_snapshot.player.level if initial_snapshot is not None else None
        # (floor_key, y, x) of the last LOOP_WINDOW decisions, for loop detection.
        recent_cells: deque[tuple] = deque(maxlen=MULTIPLIER_COMBAT_LOOP_WINDOW)
        multiplier_combat_grace = 0
        last_decision_line: str | None = None
        last_decision_reason: str | None = None
        repeating_reason_count = 0
        last_decision_at = 0.0
        posted_decision_line: str | None = None
        posted_decision_keys: set[str] = set()
        pending_action_wait: tuple[str, float] | None = None
        stalled_command_count = 0
        blocked_streak = 0
        town_blocked_durable_state = (
            policy._town_progress_fingerprint(initial_snapshot)
            if initial_snapshot is not None
            else None
        )
        town_residence_streak = 0
        residence_floor_key = None
        residence_best_reach = None
        starving_streak = 0
        starving_last_position = None
        cell_guard_last_board = None
        last_snapshot_floor_key = (
            initial_snapshot.floor_key if initial_snapshot is not None else None
        )
        last_command_signature: tuple | None = None
        pending_chest_movement: tuple[
            tuple[int, int, int], object, object, float
        ] | None = None
        pending_direction: tuple[object, str] | None = None
        look_barrier_pending: str | None = None
        look_barrier_seen = False
        look_barrier_started_at = 0.0
        # A new process holds no calibration of its own session (the file
        # record is bound to the process that wrote it), so the first dump is
        # due at once; waiting the interval left every short-lived restarted
        # process without an equipment optimization (live 2026-10-02 17:00).
        next_dump_at = time.monotonic()
        dump_cadence = CharacterDumpCadence(_periodic_interval(
            args.dump_interval_seconds, CHARACTER_DUMP_INTERVAL_SECONDS))
        next_me_refresh_at = next_dump_at
        next_spell_refresh_at = next_dump_at
        poll_wait_started_at = time.perf_counter()
        barrier_board_seen = None
        while True:
            finish_pending_batch()
            _arm_decision_watchdog()
            save_archive.poll(time.monotonic())
            if background_search is not None:
                background_search.poll()
            if poll_wait_started_at is None:
                poll_wait_started_at = time.perf_counter()
            read_started_at = time.perf_counter()
            chunk = file.read()
            executor = send.executor if isinstance(send, _ExecutorInputPort) else None
            if not chunk and executor is not None and executor.ready_board is not None \
                    and executor.barrier_sequence != barrier_board_seen:
                # Bootstrap has no causal JSONL write to wake the old file loop.
                chunk = "\n"
            read_finished_at = time.perf_counter()
            if chunk:
                batch_seq += 1
                decision_started_at = read_finished_at
                decision_timing = {
                    "read_ms": round(
                        (read_finished_at - read_started_at) * 1000, 3
                    ),
                    "batch_bytes": len(chunk),
                    "poll_wait_ms": round(
                        (read_started_at - poll_wait_started_at) * 1000, 3
                    ),
                    "record_snapshot_lines_ms": 0.0,
                    "decode_ms": 0.0,
                    "parse_snapshot_ms": 0.0,
                    "choose_key_ms": 0.0,
                    # Work between choose_key and send that the phases above
                    # do not cover: read validation and the emit-ownership
                    # verdict, the repeat/town-block iteration, the
                    # decision-row facts capture, and the stop checks.
                    "validate_emit_ms": 0.0,
                    "stall_checks_ms": 0.0,
                    "facts_ms": 0.0,
                    "pre_send_checks_ms": 0.0,
                    "send_ms": 0.0,
                    "shadow_ms": 0.0,
                }
                poll_wait_started_at = None
                last_activity = _last_activity_after_read(
                    last_activity, time.monotonic(), chunk
                )
                complete_lines, pending = _split_complete_lines(pending + chunk)
                phase_started_at = time.perf_counter()
                recorder.record_snapshot_lines(complete_lines)
                decision_timing["record_snapshot_lines_ms"] = round(
                    (time.perf_counter() - phase_started_at) * 1000, 3
                )
                phase_started_at = time.perf_counter()
                decoded_lines = _decode_response_lines(complete_lines)
                decision_timing["decode_ms"] = round(
                    (time.perf_counter() - phase_started_at) * 1000, 3
                )
                pending_batch_row = {
                    "time": datetime.now().isoformat(),
                    "batch_seq": batch_seq,
                    "line_count": len(complete_lines),
                    "line_turns": [
                        row.get("turn") if isinstance(row, dict) else None
                        for row in decoded_lines
                    ],
                    "line_types": [
                        row.get("type") if isinstance(row, dict) else None
                        for row in decoded_lines
                    ],
                    "decided": False,
                    "posted_key": None,
                }
                needs_ordered_snapshots = (
                    home_entry_capture is not None
                    and home_entry_capture.pending is not None
                )
                decoded_lines, all_ordered_snapshot_entries = (
                    _consume_response_sequence(
                        complete_lines, policy, send, monrace_knowledge,
                        decoded_lines=decoded_lines,
                        parse_snapshots=needs_ordered_snapshots,
                        knowledge_ledger_path=knowledge_ledger_path,
                    )
                )
                ordered_snapshot_entries = (
                    all_ordered_snapshot_entries
                    if needs_ordered_snapshots
                    else []
                )
                _observe_home_entry_capture(
                    home_entry_capture, ordered_snapshot_entries
                )
                if (
                    isinstance(send, _ExecutorInputPort)
                    and send.executor.active is not None
                ):
                    # Drain observations for the owning operation, but never
                    # turn a mid-operation JSONL record into a general decision.
                    pending_batch_row["input_owner"] = send.executor.active.owner
                    continue
                # Act ONLY on the newest complete snapshot in this batch. The game
                # emits a snapshot then blocks on request_command, so the file's
                # newest line is ALWAYS the current board the game is waiting on;
                # any older lines in the same read are prompts a fast monster raced
                # us past. The old code answered every line, posting one key per
                # stale board, so the key stream lagged the game by a step and
                # "step onto the monster" (an attack) degraded into a side-step —
                # a speed-118 archer shot a full-HP character to death while it
                # merely circled the archer, whose HP never dropped. Acting on the
                # newest line keeps batches from manufacturing stale commands.
                # It cannot heal a surplus key already in the Windows input queue:
                # that reaches a stable one-command-behind equilibrium. Direction
                # acknowledgements below detect that state and drain it through
                # the existing look channel. Byte-identical boards are decided
                # again so policy loop breakers advance, but their already-posted
                # keys are suppressed at the send boundary below.
                store_screen_verified = None
                if look_barrier_pending is not None:
                    (
                        eligible_lines,
                        look_barrier_seen,
                        look_barrier_timed_out,
                    ) = _look_barrier_timed_release(
                        complete_lines,
                        look_barrier_seen,
                        time.monotonic() - look_barrier_started_at,
                        decoded_lines,
                    )
                    eligible_decoded_lines = (
                        decoded_lines[-len(eligible_lines) :]
                        if eligible_lines
                        else []
                    )
                    entry = _newest_snapshot_entry(
                        eligible_lines,
                        monrace_knowledge,
                        decoded_lines=eligible_decoded_lines,
                        timing=decision_timing,
                    )
                    if entry is None:
                        continue
                    look_barrier_pending = None
                    look_barrier_seen = False
                    look_barrier_started_at = 0.0
                elif executor is not None and executor.ready_board is not None:
                    take_handed = getattr(executor.drain, "take_handed_records", None)
                    if take_handed is not None:
                        response_records = take_handed()
                        response_lines = [
                            json.dumps(row, ensure_ascii=False) + "\n"
                            for row in response_records]
                        recorder.town_arrival.note_inputs(response_lines)
                        recorder.deep_floor.note_inputs(response_lines)
                        _dispatch_response_lines(
                            response_lines,
                            policy, send, decoded_lines=response_records,
                            knowledge_ledger_path=knowledge_ledger_path,
                        )
                        # After the handed replies: one that survived the
                        # rollover has already settled its request.
                        if getattr(executor.drain, "take_rollover", lambda: False)():
                            _report_state_stream_rollover(policy)
                        consumed_offset = getattr(
                            executor.drain, "consumed_offset", lambda: file.tell()
                        )()
                        file.seek(consumed_offset)
                        pending = ""
                    decision_board = executor.ready_board
                    store_screen_verified = _decision_store_screen_verified(
                        executor, decision_board)
                    phase_started_at = time.perf_counter()
                    try:
                        barrier_snapshot = parse_snapshot(decision_board, monrace_knowledge)
                    except (KeyError, TypeError, ValueError) as exc:
                        print(f"invalid barrier state: {exc}", file=sys.stderr)
                        return 2
                    decision_timing["parse_snapshot_ms"] = round(
                        (time.perf_counter() - phase_started_at) * 1000, 3)
                    snapshot_line = json.dumps(decision_board, ensure_ascii=False,
                                               sort_keys=True, separators=(",", ":"))
                    entry = barrier_snapshot, snapshot_line
                    barrier_board_seen = executor.barrier_sequence
                else:
                    entry = _newest_snapshot_entry(
                        complete_lines,
                        monrace_knowledge,
                        decoded_lines=decoded_lines,
                        timing=decision_timing,
                    )
                if entry is not None:
                    snapshot, snapshot_line = entry
                    floor_changed = _floor_transition_needs_prompt_clear(
                        last_snapshot_floor_key, snapshot.floor_key
                    )
                    # A different store or floor proves the retained Home page
                    # is no longer the applicable context.  Merely leaving Home
                    # does not: atomic-withdraw composition happens on the next
                    # town snapshot, and observed_turn exposes the page's age.
                    last_observed_home_page = _retained_home_page(
                        last_observed_home_page,
                        snapshot,
                        floor_changed=floor_changed,
                    )
                    args.last_snapshot = snapshot
                    # A snapshot means the game is alive and awaiting a command.
                    nudge_streak = 0
                    recovery_send_failed = False
                    last_player_level = snapshot.player.level
                    now = time.monotonic()
                    last_activity = now
                    if executor is None and pending_direction is not None:
                        command_snapshot, command_key = pending_direction
                        pending_direction = None
                        if _direction_desynchronized(
                            command_snapshot, command_key, snapshot
                        ):
                            barrier_key = policy._look_probe_key(snapshot)
                            print("<input-desync:look-barrier>", flush=True)
                            if send(
                                barrier_key,
                                in_store=snapshot.store is not None,
                            ):
                                look_barrier_pending = "desync"
                                look_barrier_seen = False
                                look_barrier_started_at = time.monotonic()
                            else:
                                return incident_stop("stuck-prompt", snapshot)
                            last_activity = time.monotonic()
                            continue
                    if floor_changed:
                        # Hengband can print a level feeling / arrival message
                        # after emitting the first snapshot on a new floor. With
                        # quick_messages enabled, the first policy key dismisses
                        # it and the remainder of a multi-key command is then
                        # interpreted at the command loop (often opening a menu).
                        # Escape clears the message under either option setting
                        # and is harmless if no prompt is present.
                        floor_clear = send(NUDGE_KEY)
                        if not floor_clear:
                            return incident_stop(
                                "player-death"
                                if floor_clear is SendResult.PLAYER_DEATH
                                else "stuck-prompt", snapshot)
                        print("<floor-transition:esc>", flush=True)
                        last_snapshot_floor_key = snapshot.floor_key
                        if executor is not None:
                            # The Escape operation owns its own S -> T barrier.
                            # Re-enter through that fresh board; never select a
                            # second command from the pre-Escape snapshot.
                            continue
                    last_snapshot_floor_key = snapshot.floor_key
                    if executor is None and _chest_movement_response_pending(
                        pending_chest_movement, snapshot, now
                    ):
                        continue
                    pending_chest_movement = None
                    duplicate_ready = _duplicate_snapshot_ready(
                        snapshot_line,
                        last_decision_line,
                        last_decision_reason,
                    )
                    if not duplicate_ready:
                        continue
                    if pending_action_wait is not None:
                        wait_category, wait_started = pending_action_wait
                        wait_telemetry.record(
                            wait_category,
                            max(0.0, now - wait_started),
                            force_flush=True,
                        )
                        pending_action_wait = None
                    last_decision_line = snapshot_line
                    last_decision_at = now
                    next_dump_at = _request_due_dump(
                        policy, now, next_dump_at, args.dump_interval_seconds,
                        dump_cadence, snapshot.player.level,
                    )
                    next_me_refresh_at = _request_due_me_powers_refresh(
                        policy, spectator, now, next_me_refresh_at,
                        _periodic_interval(args.dump_interval_seconds,
                                           ME_POWERS_REFRESH_SECONDS),
                    )
                    next_spell_refresh_at = _request_due_realm_spells_refresh(
                        policy, spectator, now, next_spell_refresh_at,
                        _periodic_interval(args.dump_interval_seconds,
                                           REALM_SPELLS_REFRESH_SECONDS),
                    )
                    recorder.before_floor_change(policy, snapshot.floor_key)
                    store_leave_was_inflight = (
                        policy._store_leave_inflight is not None
                    )
                    phase_started_at = time.perf_counter()
                    visit_before = copy.copy(policy._store_visit)
                    policy.observe_store_screen(store_screen_verified)
                    recorder.before_decision(
                        policy, snapshot, snapshot_line, store_screen_verified)
                    arrival_ms = recorder.town_arrival.take_write_ms()
                    if arrival_ms is not None:
                        decision_timing["town_arrival_ms"] = arrival_ms
                    deep_floor_ms = recorder.deep_floor.take_write_ms()
                    if deep_floor_ms is not None:
                        decision_timing["deep_floor_ms"] = deep_floor_ms
                    chosen_key = slow_decisions.choose_key(policy, snapshot)
                    recorder.decided(policy, chosen_key)
                    if background_search is not None:
                        background_search.observe(policy, snapshot)
                    _record_atomic_home_page(
                        policy, snapshot, observed_store=last_observed_home_page,
                        path=knowledge_ledger_path,
                    )
                    decision_timing["choose_key_ms"] = round(
                        (time.perf_counter() - phase_started_at) * 1000, 3
                    )
                    relief = memory_relief.after_decision(
                        snapshot.floor_key, decision_timing["choose_key_ms"])
                    if relief is not None:
                        decision_timing.update(relief)
                    phase_started_at = time.perf_counter()
                    key = policy.validate_read_key(snapshot, chosen_key)
                    key = _handle_owner_retirement(args, snapshot, key, policy, visit_before)
                    if spectator is not None and not key:
                        spectator.observe(
                            snapshot, key, policy.last_reason,
                            getattr(policy, "_decision_sequence", None),
                            executor.ready_screen_value if executor is not None else None,
                            state_line=snapshot_line,
                            screen_client=executor.client if executor is not None else None,
                            policy=policy,
                            threat=lambda: _spectator_threat(policy, snapshot),
                        )
                    _add_phase_ms(
                        decision_timing, "validate_emit_ms", phase_started_at
                    )
                    # JSONL has already supplied the policy input and chosen
                    # command. TCP observations remain structurally downstream.
                    pending_batch_row["decided"] = True
                    if key is None or key == "":
                        decision_facts = _timed_decision_facts(
                            snapshot, policy, decision_timing
                        )
                        recorder.after_decision(policy, snapshot)
                        decision_timing["total_ms"] = round(
                            (time.perf_counter() - decision_started_at) * 1000, 3
                        )
                        _write_decision(
                            args.decision_log, snapshot, key, policy.last_reason,
                            policy, economy_ledger, timing=decision_timing,
                            decision_facts=decision_facts,
                        )
                        print(f"<no-key:{policy.last_reason}>", flush=True)
                        if _declaration_requires_no_send(key, policy.last_reason):
                            return incident_stop("declaration-invalid", snapshot)
                        if _policy_final_stop_required(policy):
                            # A named final stop sends nothing; it is not an
                            # empty decision to retry (#47 n1-c 10-31).
                            print(_policy_final_stop_banner(policy.last_reason), flush=True)
                            return incident_stop(
                                _policy_final_stop_kind(policy.last_reason), snapshot)
                        if town_blocked_carry.halted(policy.last_reason, key):
                            # A town:blocked:* reason carries only its halt (town_blocked_carry).
                            print(f"<{policy.last_reason}> {town_blocked_carry.STOP_MESSAGE}; "
                                  "stopping the bot for investigation", flush=True)
                            return incident_stop(policy.last_reason, snapshot)
                        no_key_streak = (
                            getattr(policy, "_cli_no_key_streak", 0) + 1
                        )
                        policy._cli_no_key_streak = no_key_streak
                        if no_key_streak >= 2:
                            print(
                                f"<no-key-exhausted> {no_key_streak} consecutive "
                                "decisions produced no command; stopping the bot",
                                flush=True,
                            )
                            return incident_stop("no-key-exhausted", snapshot)
                        poll_wait_started_at = time.perf_counter()
                        continue
                    policy._cli_no_key_streak = 0
                    phase_started_at = time.perf_counter()
                    suppress_unconfirmed_store_leave = (
                        store_leave_was_inflight
                        and policy._store_leave_inflight is not None
                    )
                    (
                        last_decision_reason,
                        repeating_reason_count,
                        town_stall_report,
                    ) = _advance_repeating_reason_iteration(
                        snapshot,
                        policy,
                        last_decision_reason,
                        repeating_reason_count,
                    )
                    # Diagnose on the existing 24-decision window before the
                    # 30-decision town-block fuse can stop any counted shape.
                    blocked_streak, town_blocked_durable_state = (
                        _advance_town_blocked_iteration(
                            policy,
                            snapshot,
                            blocked_streak,
                            town_blocked_durable_state,
                            key=key,
                            floor_changed=floor_changed,
                        )
                    )
                    # A named block report is emitted only after the existing
                    # extended no-progress cadence has matured.  At that point
                    # another WAIT cannot discover new work: make the report's
                    # ledger-backed terminal authoritative instead of letting
                    # an escape-budget exemption post WAIT indefinitely.
                    if _town_stall_report_terminates_named_block(
                        town_stall_report, policy.last_reason
                    ):
                        blocked_streak = TOWN_BLOCKED_STOP_LIMIT
                    stopping_town_stall_report = _stopping_town_stall_report(
                        snapshot,
                        policy,
                        repeating_reason_count,
                        blocked_streak,
                    )
                    if stopping_town_stall_report is not None:
                        town_stall_report = stopping_town_stall_report
                    _add_phase_ms(
                        decision_timing, "stall_checks_ms", phase_started_at
                    )
                    decision_facts = _timed_decision_facts(
                        snapshot, policy, decision_timing
                    )
                    phase_started_at = time.perf_counter()
                    if policy.last_reason == "periodic:game-save":
                        save_archive.before_post(snapshot, policy._decision_sequence)
                    recent_reasons.append(policy.last_reason)
                    command_signature = _command_state_signature(
                        snapshot,
                        policy.last_reason,
                        key,
                    )
                    stalled_command_count = _advance_stalled_command_count(
                        stalled_command_count,
                        signature=command_signature,
                        previous_signature=last_command_signature,
                    )
                    last_command_signature = command_signature
                    if stalled_command_count >= STALLED_COMMAND_STATE_LIMIT:
                        # The driver's own stop report, not a policy decision:
                        # it is deliberately not offered to the ownership
                        # ledger, whose evidence is the last decision the
                        # policy actually produced.
                        _write_decision(
                            args.decision_log,
                            snapshot,
                            "",
                            "loop-detected",
                            policy,
                            economy_ledger,
                            timing={
                                **decision_timing,
                                "total_ms": round(
                                    (time.perf_counter() - decision_started_at) * 1000,
                                    3,
                                ),
                            },
                            decision_facts=decision_facts,
                        )
                        print(
                            f"<loop-detected> floor={snapshot.floor_key} "
                            f"turn={snapshot.turn} command repeated without "
                            "consuming a turn or changing player state; stopping "
                            "the bot for investigation",
                            flush=True,
                        )
                        print(
                            f"stalled command loop at floor={snapshot.floor_key} "
                            f"turn={snapshot.turn}; stopping bot (game left running)",
                            file=sys.stderr,
                            flush=True,
                        )
                        return incident_stop("loop-detected", snapshot)
                    if _policy_final_stop_required(policy):
                        _write_decision(
                            args.decision_log, snapshot, key, policy.last_reason,
                            policy, economy_ledger, repeating_reason_count,
                            town_stall_report,
                            timing={
                                **decision_timing,
                                "total_ms": round(
                                    (time.perf_counter() - decision_started_at) * 1000,
                                    3,
                                ),
                            },
                            decision_facts=decision_facts,
                        )
                        print(
                            _policy_final_stop_banner(policy.last_reason),
                            flush=True,
                        )
                        return incident_stop(
                            _policy_final_stop_kind(policy.last_reason), snapshot)
                    recorder.after_decision(policy, snapshot)
                    starving_position_changed = (
                        starving_last_position is not None
                        and snapshot.player.position != starving_last_position
                    )
                    starving_last_position = snapshot.player.position
                    starving_streak = _advance_starving_streak(
                        starving_streak,
                        food_state=snapshot.player.food_state,
                        has_edible=policy.has_edible(snapshot),
                        reason=policy.last_reason,
                        position_changed=starving_position_changed,
                    )
                    if starving_streak >= STARVING_STOP_LIMIT:
                        print(
                            f"<loop-detected> floor={snapshot.floor_key} "
                            f"turn={snapshot.turn} starvation persisted without "
                            f"edible food for {starving_streak} decisions; stopping "
                            "the bot for investigation",
                            flush=True,
                        )
                        print(
                            f"starvation loop at floor={snapshot.floor_key} "
                            f"turn={snapshot.turn}; stopping bot (game left running)",
                            file=sys.stderr,
                            flush=True,
                        )
                        return incident_stop("loop-detected", snapshot)
                    # The policy's mode-independent navigation invariant found
                    # no coverage/goal/economy progress for hundreds of
                    # decisions AND could not leave the floor. This is the
                    # designed visible stop — cell-based guards cannot see a
                    # loop that keeps its cells varied.
                    if policy.last_reason == "livelock:exhausted":
                        print(
                            f"<loop-detected> floor={snapshot.floor_key} "
                            f"turn={snapshot.turn} navigation exhausted: no new "
                            "coverage, goal progress or combat for the policy's "
                            "no-progress budget and no escape route; stopping "
                            "the bot for investigation",
                            flush=True,
                        )
                        print(
                            f"navigation exhausted at floor={snapshot.floor_key} "
                            f"turn={snapshot.turn}; stopping bot (game left running)",
                            file=sys.stderr,
                            flush=True,
                        )
                        return incident_stop("livelock-exhausted", snapshot)
                    if policy.last_reason == "combat:fruitless":
                        print(
                            f"<loop-detected> floor={snapshot.floor_key} "
                            f"turn={snapshot.turn} combat produced no experience, "
                            "gold, hostile-count reduction, or unique HP progress "
                            "for the combat outcome window; stopping the bot for "
                            "investigation",
                            flush=True,
                        )
                        print(
                            f"fruitless combat at floor={snapshot.floor_key} "
                            f"turn={snapshot.turn}; stopping bot (game left running)",
                            file=sys.stderr,
                            flush=True,
                        )
                        return incident_stop("loop-detected", snapshot)
                    residence_advanced, residence_best_reach = _town_walk_advanced(
                        decision_reach(policy), residence_best_reach
                    )
                    town_residence_streak = _advance_town_residence_streak(
                        town_residence_streak,
                        residence_floor_key,
                        snapshot.floor_key,
                        residence_advanced,
                    )
                    residence_floor_key = snapshot.floor_key
                    if town_residence_streak >= TOWN_RESIDENCE_STOP_LIMIT:
                        print(
                            f"<loop-detected> floor={snapshot.floor_key} "
                            f"turn={snapshot.turn} town-residence reached "
                            f"{town_residence_streak} consecutive decisions "
                            "without a floor change; stopping the bot for "
                            "investigation",
                            flush=True,
                        )
                        return incident_stop("loop-detected", snapshot)
                    if suppress_unconfirmed_store_leave:
                        print("<store-leave-key:suppressed>", flush=True)
                    else:
                        print(key, flush=True)
                    _add_phase_ms(
                        decision_timing, "pre_send_checks_ms", phase_started_at
                    )
                    phase_started_at = time.perf_counter()
                    decision = {
                        "sequence": policy._decision_sequence,
                        "turn": snapshot.turn,
                        "reason": policy.last_reason,
                        "key": key,
                        "prompt_owner_handoff": policy.prompt_owner_handoff,
                    }
                    sent, posted_decision_line, chain, chain_result = (
                        (post_decision if args.min_action_seconds > 0 or spectator is not None
                         else _send_decision_key_with_prompt_chain)(
                        send,
                        snapshot_line,
                        key,
                        posted_decision_line,
                        posted_decision_keys,
                        policy=policy,
                        shadow_client=shadow_client,
                        file=file,
                        deadline=time.monotonic() + args.stall_timeout,
                        poll_interval=input_delays["input_item_prompt_delay"],
                        prompt_japanese=prompt_japanese,
                        in_store=snapshot.store is not None,
                        suppress=suppress_unconfirmed_store_leave,
                        decision=decision,
                        snapshot=snapshot,
                        posting_contract=posting_contract,
                        )
                    )
                    pending_batch_row["posted_key"] = (
                        chain_result["posted"] or None
                        if chain_result is not None
                        else key if sent else None
                    )
                    if chain is not None:
                        _commit_prompt_chain_result(
                            policy, decision_facts, chain_result
                        )
                    _merge_send_timing(decision_timing, send)
                    decision_timing["send_ms"] = round(
                        (time.perf_counter() - phase_started_at) * 1000, 3
                    )
                    if args.tcp_shadow:
                        phase_started_at = time.perf_counter()
                        args.shadow_turn = snapshot.turn
                        args.shadow_sequence = policy._decision_sequence
                        _record_tcp_shadow(
                            args, decoded_lines[complete_lines.index(snapshot_line)],
                            policy._decision_sequence,
                        )
                        decision_timing["shadow_ms"] = round(
                            (time.perf_counter() - phase_started_at) * 1000, 3
                        )
                    decision_timing["total_ms"] = round(
                        (time.perf_counter() - decision_started_at) * 1000, 3
                    )
                    poll_wait_started_at = time.perf_counter()
                    _write_decision(
                        args.decision_log, snapshot, key, policy.last_reason,
                        policy, economy_ledger, repeating_reason_count,
                        town_stall_report, timing=decision_timing,
                        decision_facts=decision_facts,
                    )
                    if posting_contract.last_incident is not None:
                        incident = posting_contract.last_incident
                        _write_posting_contract_incident(
                            args.decision_log,
                            snapshot,
                            incident,
                        )
                        _freeze_incident_safely(
                            recorder, str(incident["marker"]), policy, snapshot,
                            args.decision_log, list(recent_reasons),
                            owner_reason=str(incident.get(
                                "owner", incident.get("answer_owner", policy.last_reason)
                            )),
                            key=str(incident.get("key", key)),
                        )
                        policy.refuse_key_posting(
                            str(incident.get(
                                "owner",
                                incident.get("answer_owner", policy.last_reason),
                            )),
                            str(incident.get("key", key)),
                        )
                        phase_started_at = time.perf_counter()
                        key = slow_decisions.choose_key(policy, snapshot)
                        decision_timing["choose_key_ms"] += round(
                            (time.perf_counter() - phase_started_at) * 1000, 3
                        )
                        phase_started_at = time.perf_counter()
                        key = policy.validate_read_key(snapshot, key)
                        _add_phase_ms(
                            decision_timing, "validate_emit_ms", phase_started_at
                        )
                        if key is None:
                            decision_facts = _timed_decision_facts(
                                snapshot, policy, decision_timing
                            )
                            recorder.after_decision(policy, snapshot)
                            decision_timing["total_ms"] = round(
                                (time.perf_counter() - decision_started_at) * 1000, 3
                            )
                            _write_decision(
                                args.decision_log, snapshot, key, policy.last_reason,
                                policy, economy_ledger, timing=decision_timing,
                                decision_facts=decision_facts,
                            )
                            print(f"<no-key:{policy.last_reason}>", flush=True)
                            if _declaration_requires_no_send(
                                key, policy.last_reason):
                                return incident_stop("declaration-invalid", snapshot)
                            poll_wait_started_at = time.perf_counter()
                            continue
                        phase_started_at = time.perf_counter()
                        decision = {
                            "sequence": policy._decision_sequence,
                            "turn": snapshot.turn,
                            "reason": policy.last_reason,
                            "key": key,
                            "prompt_owner_handoff": policy.prompt_owner_handoff,
                        }
                        sent, posted_decision_line, chain, chain_result = (
                            (post_decision if args.min_action_seconds > 0 or spectator is not None
                             else _send_decision_key_with_prompt_chain)(
                            send,
                            snapshot_line,
                            key,
                            posted_decision_line,
                            posted_decision_keys,
                            policy=policy,
                            shadow_client=shadow_client,
                            file=file,
                            deadline=time.monotonic() + args.stall_timeout,
                            poll_interval=input_delays["input_item_prompt_delay"],
                            prompt_japanese=prompt_japanese,
                            in_store=snapshot.store is not None,
                            decision=decision,
                            snapshot=snapshot,
                            posting_contract=posting_contract,
                            )
                        )
                        pending_batch_row["posted_key"] = (
                            chain_result["posted"] or None
                            if chain_result is not None
                            else key if sent else None
                        )
                        decision_timing["send_ms"] = round(
                            decision_timing["send_ms"]
                            + (time.perf_counter() - phase_started_at) * 1000,
                            3,
                        )
                        decision_timing["total_ms"] = round(
                            (time.perf_counter() - decision_started_at) * 1000, 3
                        )
                        poll_wait_started_at = time.perf_counter()
                        decision_facts = _timed_decision_facts(
                            snapshot, policy, decision_timing
                        )
                        if chain is not None:
                            _commit_prompt_chain_result(
                                policy, decision_facts, chain_result
                            )
                        _merge_send_timing(decision_timing, send)
                        _write_decision(
                            args.decision_log, snapshot, key, policy.last_reason,
                            policy, economy_ledger, timing=decision_timing,
                            decision_facts=decision_facts,
                        )
                    if not sent:
                        if (
                            chain is not None
                            and chain_result is not None
                            and chain_result.get("drop_reason") == "key-replaced"
                        ):
                            # The policy releases a chain whose command its
                            # exit rewrote, so a staged chain that does not
                            # match the key reaching the sender was replaced
                            # after the decision.  Nothing was posted and an
                            # idle game emits no new board: waiting here only
                            # ends later as a misattributed stuck-prompt.
                            print(
                                "<staged-chain-key-replaced> the staged "
                                f"{chain.get('owner')} chain "
                                f"{str(chain.get('key', ''))!r} does not gate "
                                f"the emitted key {key!r} "
                                f"({policy.last_reason}); nothing was posted",
                                file=sys.stderr, flush=True,
                            )
                            return incident_stop(
                                "staged-chain-key-replaced", snapshot
                            )
                        if sent is SendResult.DESIGNED_WAIT:
                            continue
                        if sent is not SendResult.PLAYER_DEATH and _record_in_store_terminal(
                            args.decision_log, snapshot, policy, send,
                            policy.last_reason, key,
                        ):
                            continue
                        return incident_stop(
                            "player-death" if sent is SendResult.PLAYER_DEATH
                            else "stuck-prompt", snapshot)
                    if sent:
                        if (
                            isinstance(send, _ExecutorInputPort)
                            and send.last_result is not None
                        ):
                            policy.reconcile_input_operation(
                                send.last_result.operation.owner,
                                send.last_result.operation.business_outcome,
                            )
                        policy.confirm_key_posted(key)
                        if policy.last_reason == "periodic:game-save":
                            save_archive.posted(time.monotonic())
                    last_activity = time.monotonic()
                    if executor is None and sent and key in DIRECTION_KEYS:
                        pending_direction = (snapshot, key)
                    if (
                        executor is None
                        and
                        sent
                        and _movement_command_needs_ack(key, policy.last_reason)
                    ):
                        pending_chest_movement = (
                            snapshot.floor_key,
                            snapshot.player.position,
                            _movement_destination(snapshot.player.position, key),
                            last_activity,
                        )
                    action_wait_category = _intentional_action_wait_category(
                        key, policy.last_reason
                    )
                    if sent and action_wait_category is not None:
                        pending_action_wait = (action_wait_category, last_activity)
                    quiet_ok_until = last_activity + _command_response_grace(
                        key, policy.last_reason
                    )
                    # A rest runs many turns emitting no snapshot; give it room so
                    # the stall nudge does not immediately disturb it.
                    if key.startswith("R"):
                        quiet_ok_until = max(
                            quiet_ok_until, last_activity + REST_STALL_GRACE
                        )
                    # A latched town block is stationary BY DESIGN, but standing
                    # on a store door interleaves store snapshots that reset the
                    # cell-based guard below — the visible stop would never fire.
                    # Count the blocked decisions directly (in-store leaves do
                    # not break the streak).  Filler actions such as restock
                    # waits and wandering do not erase blocked evidence either:
                    # only observed town-workflow progress resets the fuse.
                    if blocked_streak >= TOWN_BLOCKED_STOP_LIMIT:
                        print(
                            f"<loop-detected> floor={snapshot.floor_key} "
                            f"turn={snapshot.turn} town blocked "
                            f"({policy.last_reason}) for {blocked_streak} "
                            "decisions; stopping the bot for investigation",
                            flush=True,
                        )
                        return incident_stop("loop-detected", snapshot)
                    # Loop detection: confined to a few tiles on one floor for a
                    # long stretch means the policy is stuck oscillating. Stop so
                    # the cause can be investigated rather than looping forever.
                    # Shopping legitimately pins us to the store tile for many
                    # decisions (one per item bought), so it must not count.
                    if snapshot.store is not None:
                        recent_cells.clear()
                        multiplier_combat_grace = 0
                        continue
                    # Searching a dead-end for a secret door, fighting/drinking in
                    # place during combat, and deliberately waiting out a Word of
                    # Recall countdown all hold position but are NOT exploration
                    # oscillations — don't let them trip the guard (it is meant to
                    # catch a stuck sweep, not abandon a long fight or stop the bot
                    # in the middle of a safe recall home). Recall takes ~15-35
                    # turns of standing still, easily enough to trip a ≤4-cell
                    # window on its own.
                    previous_board = cell_guard_last_board
                    cell_guard_last_board = snapshot
                    window_entry = _cell_window_entry(
                        snapshot, policy.last_reason, previous_board, key, policy)
                    if window_entry == CELL_WINDOW_HOLD:
                        # Loot worked through on this cell (loot_progress ``advanced``): not
                        # counted, and the window is kept, so a pick-up/drop cycle still fills it.
                        continue
                    if window_entry == CELL_WINDOW_CLEAR:
                        # Exempt actions break positional continuity.  Keeping
                        # old route cells across hundreds of intentional hold or
                        # combat decisions makes them look like the latest
                        # consecutive window when movement eventually resumes.
                        recent_cells.clear()
                        if policy.last_reason == "melee" and multiplier_combat_grace:
                            multiplier_combat_grace = MULTIPLIER_COMBAT_GRACE
                        continue
                    if _uses_multiplier_combat_grace(policy.last_reason):
                        multiplier_combat_grace = MULTIPLIER_COMBAT_GRACE
                    elif multiplier_combat_grace:
                        multiplier_combat_grace -= 1
                    pos = snapshot.player.position
                    recent_cells.append((snapshot.floor_key, pos.y, pos.x))
                    loop_window = (
                        MULTIPLIER_COMBAT_LOOP_WINDOW
                        if multiplier_combat_grace
                        else LOOP_WINDOW
                    )
                    if _loop_stop_due(recent_cells, loop_window, policy, snapshot):
                        # The driver's own stop report; see the stalled-command
                        # write above for why the ledger is not offered it.
                        _write_decision(
                            args.decision_log,
                            snapshot,
                            "",
                            "loop-detected",
                            policy,
                            economy_ledger,
                            timing={
                                **decision_timing,
                                "total_ms": round(
                                    (time.perf_counter() - decision_started_at) * 1000,
                                    3,
                                ),
                            },
                            decision_facts=decision_facts,
                        )
                        loop_cells = list(recent_cells)[-loop_window:]
                        cells = sorted({(c[1], c[2]) for c in loop_cells})
                        print(
                            f"<loop-detected> floor={snapshot.floor_key} turn={snapshot.turn} "
                            f"confined to {cells} over {loop_window} decisions; stopping the bot "
                            f"for investigation",
                            flush=True,
                        )
                        print(
                            f"loop detected at floor={snapshot.floor_key} cells={cells}; "
                            f"stopping bot (game left running)",
                            file=sys.stderr,
                            flush=True,
                        )
                        return incident_stop("loop-detected", snapshot)
                continue

            # The emitter truncates the JSONL at game start and when it reaches
            # its size limit. Rewind after either shrink so the reader is not
            # stranded beyond the new EOF.
            if _rewind_if_truncated(file, args.state_file):
                _report_state_stream_rollover(policy)
                pending = ""
                nudge_streak = 0
                recovery_send_failed = False
                continue

            # No new snapshot. If the game has gone quiet for too long it is
            # probably blocked on a message/"-more-" prompt that emits no
            # snapshot; nudge it with Escape to get back to the command loop.
            now = time.monotonic()
            recovery_action = _stall_recovery_action(
                now - last_activity,
                args.stall_timeout,
                in_store=snapshot is not None and snapshot.store is not None,
                recovery_attempts=nudge_streak,
                send_failed=recovery_send_failed,
            )
            if (
                getattr(policy, "_cli_no_key_streak", 0) > 0
                and args.stall_timeout > 0
                and now - last_activity > args.stall_timeout
            ):
                print(
                    "<no-key-exhausted> no new snapshot arrived within "
                    f"{args.stall_timeout:g}s after a decision produced no "
                    "command; stopping the bot",
                    flush=True,
                )
                return incident_stop("no-key-exhausted", snapshot)
            if (
                executor is not None
                and args.stall_timeout > 0
                and now >= quiet_ok_until
                and recovery_action != "wait"
            ):
                print(
                    "<stuck-prompt> no progress and window recovery is disabled",
                    file=sys.stderr, flush=True,
                )
                return incident_stop("stuck-prompt", snapshot)
            if (
                executor is None
                and args.send_to_window
                and args.stall_timeout > 0
                and now >= quiet_ok_until
                and recovery_action != "wait"
            ):
                recovery_key, recovery_marker = _stall_recovery_key(
                    nudge_streak,
                    last_player_level,
                    snapshot is not None and snapshot.store is not None,
                )
                recovery_sent = _send_stall_recovery_nudge(
                    send,
                    recovery_key,
                    posted_decision_keys,
                    in_store=False,
                )
                recovery_send_failed = not recovery_sent
                if not recovery_sent:
                    return incident_stop("stuck-prompt", snapshot)
                if recovery_sent:
                    print(
                        "<instrument:store-one-shot-abort-escape>"
                        if recovery_action == "store-escape"
                        else recovery_marker,
                        flush=True,
                    )
                last_activity = now
                # A refused store recovery never reaches this branch.  Outside
                # a store, both a successful post and a vanished-window send
                # failure are bounded recovery attempts; the latter must still
                # arm terminal dead-window detection.
                nudge_streak += 1
                # Nudges that never bring back a snapshot mean a screen outside
                # the command loop. That is DEATH only if the game process is
                # actually winding down — a store/sale prompt chain that ate the
                # nudges looks identical from here, and concluding <dead> on it
                # abandoned a healthy character twice (game alive, HP full). So:
                # blast the exit keys, then look at the PROCESS. Gone -> death,
                # exit. Still alive -> the blast doubled as prompt clearing;
                # resync and keep playing.
                if (
                    nudge_streak >= TERMINAL_NUDGE_LIMIT
                    and args.send_to_window
                ):
                    if nudge_streak == TERMINAL_NUDGE_LIMIT:
                        # Never type through an unclassified terminal screen:
                        # in the original keyset `n` repeats the last command.
                        return incident_stop(
                            _silent_game_incident(args.window_pid), snapshot
                        )
                    if _modal_recovery_action(nudge_streak) == "esc-look":
                        # This recovery must not consume or invalidate policy's
                        # floor-look state.  A store can interpret `l` as a menu
                        # command, so only Escape is modal-safe there.
                        probe = NUDGE_KEY if snapshot is not None and snapshot.store is not None else NUDGE_KEY + "l" + NUDGE_KEY
                        if not send(probe, in_store=False, decision={
                            "sequence": None,
                            "turn": getattr(snapshot, "turn", None),
                            "reason": "recovery:stuck-prompt-probe",
                            "key": probe,
                        }):
                            return incident_stop("stuck-prompt", snapshot)
                        print("<stuck-prompt:esc-look-probe>", flush=True)
                        time.sleep(args.poll_interval)
                        continue
                    print(
                        "<stuck-prompt:modal-recovery-exhausted> ESC/look "
                        "probes produced no batch; stopping bot "
                        "(game left running)",
                        file=sys.stderr,
                        flush=True,
                    )
                    if _silent_game_incident(args.window_pid) == "player-death":
                        print("<dead>", flush=True)
                        return incident_stop("player-death", snapshot)
                    return incident_stop("stuck-prompt", snapshot)

            time.sleep(args.poll_interval)


def _game_process_alive(pid) -> bool:
    """Whether the game process still exists. Unknown pid -> False, preserving
    the old conclude-death behavior when there is nothing to check."""
    if not pid:
        return False
    if not sys.platform.startswith("win"):
        try:
            os.kill(int(pid), 0)
        except OSError:
            return False
        return True
    import ctypes

    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    STILL_ACTIVE = 259
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.OpenProcess(
        PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid)
    )
    if not handle:
        return False
    try:
        code = ctypes.c_ulong()
        if not kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
            return False
        return code.value == STILL_ACTIVE
    finally:
        kernel32.CloseHandle(handle)


def _loop_stop_due(recent_cells, window: int, policy, snapshot) -> bool:
    """The confined-walk stop (``_is_looping``), except inside a ping-pong guard's window: the
    guard owns that alternation and escalates the same pair again to the livelock leave
    (pingpong_guard ``holds_loop_stop``); and except while a Word of Recall read on this floor
    is still within its longest delay (recall_wait_reach ``countdown_running``): the escalation's
    own leave is that Recall, and the floor ends with it."""
    return (_is_looping(recent_cells, window=window)
            and not pingpong_guard.holds_loop_stop(policy, snapshot)
            and not recall_wait_reach.countdown_running(policy, snapshot))


def _is_looping(recent_cells, *, window: int = LOOP_WINDOW) -> bool:
    """True for a confined single-floor oscillation or rapid two-floor ping-pong.

    Needs a full window so a genuinely small room or a brief back-and-forth while
    routing does not trip it. A normal floor change happens once; a stair loop
    alternates between two floors on nearly every decision.
    """
    if len(recent_cells) < window:
        return False
    recent_cells = list(recent_cells)[-window:]
    floors = {c[0] for c in recent_cells}
    if len(floors) == 1:
        cells = {(c[1], c[2]) for c in recent_cells}
        return len(cells) <= LOOP_MAX_DISTINCT
    if len(floors) != 2:
        return False

    states = set(recent_cells)
    floor_transitions = sum(
        previous[0] != current[0]
        for previous, current in zip(recent_cells, list(recent_cells)[1:])
    )
    return (
        len(states) <= LOOP_MAX_DISTINCT
        and floor_transitions >= window // 2
    )


def _newest_snapshot(
    complete_lines: list[str], monrace_knowledge=None
):
    """Return the most recent parseable snapshot in a read batch, or ``None``.

    Only the newest snapshot matters: older lines in the same read are stale
    command prompts a fast monster raced past (or exact duplicates it emitted for
    one turn), and answering each would post one key per stale board — desyncing
    our key stream from the game by a step. Parsing walks newest-first and stops
    at the first good line; a malformed tail line simply falls through to the one
    before it.
    """
    entry = _newest_snapshot_entry(complete_lines, monrace_knowledge)
    return entry[0] if entry is not None else None


def _snapshot_entries_in_order(
    complete_lines: list[str], monrace_knowledge=None, *, decoded_lines=None
) -> list:
    """Parse ordinary board snapshots in file order without deciding on them."""
    if decoded_lines is None:
        decoded_lines = _decode_response_lines(complete_lines)
    snapshots = []
    for line, data in zip(complete_lines, decoded_lines):
        if not line.strip():
            continue
        if isinstance(data, Exception):
            print(f"invalid snapshot: {data}", file=sys.stderr)
            continue
        try:
            if data.get("type") in NON_BOARD_SNAPSHOT_TYPES:
                continue
            snapshots.append(parse_snapshot(data, monrace_knowledge))
        except MissingMonraceKnowledgeError:
            raise
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            print(f"invalid snapshot: {exc}", file=sys.stderr)
    return snapshots


def _observe_home_entry_capture(home_entry_capture, ordered_snapshots) -> None:
    """Give the capture the first real Snapshot parsed in this CLI read."""
    if home_entry_capture is None or not ordered_snapshots:
        return
    try:
        home_entry_capture.observe_snapshot(ordered_snapshots[0])
    except Exception as exc:
        # Capture must never alter command selection or delivery.
        home_entry_capture.report_failure(
            "observe_snapshot", exc, "next snapshot"
        )


def _retained_home_page(previous, snapshot, *, floor_changed: bool):
    """Retain replay evidence until a transition makes its context unknowable."""
    if floor_changed:
        previous = None
    if snapshot.store is None:
        return previous
    if snapshot.store.store_type == STORE_HOME:
        return snapshot.store, snapshot.turn
    return None


def _newest_snapshot_entry(
    complete_lines: list[str], monrace_knowledge=None, *, decoded_lines=None,
    timing=None,
):
    """Return the newest parseable snapshot together with its exact JSONL line."""
    if decoded_lines is None:
        decoded_lines = _decode_response_lines(complete_lines)
    for line, data in reversed(list(zip(complete_lines, decoded_lines))):
        if not line.strip():
            continue
        if isinstance(data, Exception):
            print(f"invalid snapshot: {data}", file=sys.stderr)
            continue
        try:
            if data.get("type") in NON_BOARD_SNAPSHOT_TYPES:
                continue
            parse_started_at = time.perf_counter()
            snapshot = parse_snapshot(data, monrace_knowledge)
            if timing is not None:
                timing["parse_snapshot_ms"] = round(
                    (time.perf_counter() - parse_started_at) * 1000, 3
                )
                timing["snapshot_bytes"] = len(line.encode("utf-8"))
                timing["nearby_grids"] = len(snapshot.grids)
            return snapshot, line
        except MissingMonraceKnowledgeError:
            raise
        except (LookupError, TypeError, ValueError, json.JSONDecodeError) as exc:
            print(f"invalid snapshot: {exc}", file=sys.stderr)
    return None


def _decode_response_lines(complete_lines):
    """Decode each complete JSONL line once for all consumers in one read."""
    decoded_lines = []
    for line in complete_lines:
        if not line.strip():
            decoded_lines.append(None)
            continue
        try:
            decoded_lines.append(json.loads(line))
        except (TypeError, ValueError, json.JSONDecodeError) as exc:
            decoded_lines.append(exc)
    return decoded_lines


def _decoded_board_in_town(data) -> bool:
    """Read town status from a decoded board line like ``Snapshot.in_town``."""
    floor = data.get("floor") or {}
    if "in_town" in floor:
        return bool(floor["in_town"])
    return (
        int(floor.get("dungeon_id", 0)) == 0
        and int(floor.get("level", 0)) == 0
    )


def _append_capture_ledger(
    path: Path, row: Mapping, rotate_bytes=DEFAULT_LOG_ROTATE_BYTES,
    generations=DEFAULT_LOG_GENERATIONS,
) -> None:
    """Append one bounded instrumentation row without affecting play."""
    try:
        rotate_log(path, rotate_bytes, generations)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")))
            stream.write("\n")
    except (OSError, TypeError, ValueError) as exc:
        print(f"capture ledger failed to append {path}: {exc}", file=sys.stderr)


def _capture_item_rows(items, *, page_size=None, page_top=0, limit=256):
    """Project a bounded, replay-oriented view of Home item addresses."""
    size = page_size if isinstance(page_size, int) and page_size > 0 else None
    top = page_top if isinstance(page_top, int) and page_top >= 0 else 0
    rows = []
    for offset, item in enumerate(tuple(items)[:limit]):
        absolute = top + offset
        page_pos = absolute % size if size is not None else None
        composer_letter = None
        if page_pos is not None:
            composer_letter = (
                chr(ord("a") + page_pos)
                if page_pos < 26
                else chr(ord("A") + page_pos - 26)
            )
        rows.append({
            "letter": getattr(item, "letter", getattr(item, "slot", None)),
            "name": getattr(item, "name", None),
            "page": absolute // size if size is not None else None,
            "index": absolute,
            "composer_letter": composer_letter,
        })
    return rows


def _record_atomic_home_page(policy, snapshot, *, observed_store=None, path=None):
    reason = getattr(policy, "last_reason", "")
    if not reason.startswith("home:atomic-withdraw"):
        return
    observed_turn = None
    if isinstance(observed_store, tuple):
        store, observed_turn = observed_store
    else:
        store = observed_store or getattr(snapshot, "store", None)
        if store is getattr(snapshot, "store", None) and store is not None:
            observed_turn = getattr(snapshot, "turn", None)
    items = getattr(store, "items", ()) if store is not None else ()
    _append_capture_ledger(
        path or KNOWLEDGE_RESPONSE_LEDGER_PATH,
        {
            "time": datetime.now().isoformat(),
            "turn": getattr(snapshot, "turn", None),
            "observed_turn": observed_turn,
            "category": "home-atomic-withdraw-page",
            "reason": reason,
            "page_top": getattr(store, "page_top", None),
            "page_size": getattr(store, "page_size", None),
            "items": _capture_item_rows(
                items,
                page_size=getattr(store, "page_size", None),
                page_top=getattr(store, "page_top", 0),
            ),
        },
        getattr(policy, "_recorder_log_rotate_bytes", DEFAULT_LOG_ROTATE_BYTES),
        getattr(policy, "_recorder_log_generations", DEFAULT_LOG_GENERATIONS),
    )


def _dispatch_response_lines(
    complete_lines, policy, send, *, decoded_lines=None,
    knowledge_ledger_path: Path | None = None,
) -> int:
    """Consume requested menu responses without treating them as board states."""
    if decoded_lines is None:
        decoded_lines = _decode_response_lines(complete_lines)
    consumed = 0
    for line, data in zip(complete_lines, decoded_lines):
        if not line.strip():
            continue
        try:
            response_type = data.get("type")
        except (AttributeError, TypeError):
            continue
        if response_type not in NON_BOARD_SNAPSHOT_TYPES:
            observe_visit = getattr(policy, "observe_town_visit_epoch", None)
            if observe_visit is not None:
                observe_visit(
                    _decoded_board_in_town(data), int(data.get("turn", 0))
                )
            continue
        consumed += 1
        knowledge = data.get("knowledge")
        inflight_at_arrival = bool(
            getattr(policy, "_home_knowledge_scan_inflight", False)
        )
        request_epoch = getattr(policy, "_home_knowledge_scan_epoch", None)
        visit_epoch = getattr(policy, "_town_visit_epoch", None)
        outstanding_at_arrival = (
            request_epoch is not None and request_epoch == visit_epoch
        )
        is_home9 = (
            response_type == "knowledge"
            and isinstance(knowledge, dict)
            and knowledge.get("category") == "home"
            and knowledge.get("menu_key") == "9"
        )
        requested_home_knowledge = (
            is_home9
            and inflight_at_arrival
            and (outstanding_at_arrival or request_epoch is None)
        )
        if response_type == "knowledge" and isinstance(knowledge, dict):
            knowledge_items = knowledge.get("items", ())
            parsed_knowledge_items = tuple(
                _parse_items(knowledge_items, protocol=snapshot_protocol_version(data))
            )
            _append_capture_ledger(
                knowledge_ledger_path or KNOWLEDGE_RESPONSE_LEDGER_PATH,
                {
                    "time": datetime.now().isoformat(),
                    "turn": data.get("turn"),
                    "category": knowledge.get("category"),
                    "menu_key": knowledge.get("menu_key"),
                    "item_count": len(knowledge_items) if isinstance(
                        knowledge_items, (list, tuple)
                    ) else 0,
                    "accepted": requested_home_knowledge,
                    "inflight_at_arrival": inflight_at_arrival,
                    "outstanding_at_arrival": outstanding_at_arrival,
                    "request_epoch": request_epoch,
                    "visit_epoch_at_arrival": visit_epoch,
                    "settled": is_home9 and outstanding_at_arrival,
                    "items": _capture_item_rows(
                        parsed_knowledge_items,
                        page_size=getattr(policy, "_home_page_size", None),
                    ) if knowledge.get("category") == "home" else [],
                },
                getattr(policy, "_recorder_log_rotate_bytes", DEFAULT_LOG_ROTATE_BYTES),
                getattr(policy, "_recorder_log_generations", DEFAULT_LOG_GENERATIONS),
            )
        if requested_home_knowledge:
            policy.consume_home_knowledge(parsed_knowledge_items)
        elif (
            response_type == "knowledge"
            and isinstance(knowledge, dict)
            and knowledge.get("category") == "skill_exp"
            and knowledge.get("menu_key") == "f"
            and getattr(policy, "_skill_exp_request_inflight", False)
        ):
            policy.consume_skill_knowledge(data)
        elif response_type == "character":
            character = data.get("character")
            if isinstance(character, dict) and hasattr(
                policy, "observe_character_snapshot"
            ):
                # Keep the response epoch with the equipped C observation.
                policy.observe_character_snapshot(character, envelope=data)
        elif response_type == "look" and getattr(policy, "_look_probe_inflight", False):
            policy.consume_look(data)
        elif response_type == "spell_list" and isinstance(data, Mapping):
            # The list a cast, study or browse drew (realm_spells, owner 2026-11-26).
            from hengbot import realm_spells
            realm_spells.observe_list(policy, dict(data))
        if is_home9 and outstanding_at_arrival:
            settle = getattr(policy, "settle_home_knowledge_request", None)
            if settle is not None:
                settle()
    return consumed


def _consume_response_sequence(
    complete_lines, policy, send, monrace_knowledge=None, *, decoded_lines=None,
    parse_snapshots=True, batch_ledger=None, knowledge_ledger_path=None,
    batch_callback=None,
):
    """Deliver every JSONL record through the live response consumption path."""
    if batch_ledger is not None:
        if isinstance(batch_ledger, (str, Path)):
            batch_rows = [
                json.loads(line)
                for line in Path(batch_ledger).read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
        else:
            batch_rows = list(batch_ledger)
        offset = 0
        all_decoded = []
        all_snapshots = []
        for batch in batch_rows:
            count = int(batch["line_count"])
            group = complete_lines[offset : offset + count]
            offset += count
            group_decoded, group_snapshots = _consume_response_sequence(
                group, policy, send, monrace_knowledge,
                parse_snapshots=parse_snapshots,
                knowledge_ledger_path=knowledge_ledger_path,
            )
            all_decoded.extend(group_decoded)
            all_snapshots.extend(group_snapshots)
            if batch_callback is not None:
                batch_callback(group_decoded, group_snapshots)
        if offset != len(complete_lines):
            raise ValueError("batch ledger line counts do not cover the response sequence")
        return all_decoded, all_snapshots
    if decoded_lines is None:
        decoded_lines = _decode_response_lines(complete_lines)
    _dispatch_response_lines(
        complete_lines, policy, send, decoded_lines=decoded_lines,
        knowledge_ledger_path=knowledge_ledger_path,
    )
    snapshots = (
        _snapshot_entries_in_order(
            complete_lines, monrace_knowledge, decoded_lines=decoded_lines
        )
        if parse_snapshots else []
    )
    return decoded_lines, snapshots


def _read_last_line(path: Path) -> Iterable[str]:
    if not path.exists():
        return []

    with path.open("rb") as file:
        file.seek(0, 2)
        position = file.tell()
        chunks: list[bytes] = []
        newline_count = 0

        while position > 0 and newline_count < 2:
            chunk_size = min(64 * 1024, position)
            position -= chunk_size
            file.seek(position)
            chunk = file.read(chunk_size)
            chunks.append(chunk)
            newline_count += chunk.count(b"\n")

    data = b"".join(reversed(chunks))
    lines = data.splitlines()
    if data and not data.endswith(b"\n"):
        lines = lines[:-1]
    if not lines:
        return []
    return [lines[-1].decode("utf-8", errors="replace")]


# The state log is never rotated by the game. Seeding the flight recorder from
# the whole file made every bot restart load it into memory (267 MB after four
# hours on the 1 GB soak machine, issue #48); the newest rows are enough.
STARTUP_SEED_BYTES = 8 * 1024 * 1024


def _read_tail_lines(path: Path, max_bytes: int) -> list[str]:
    """Complete lines from the last ``max_bytes`` of ``path``."""
    with path.open("rb") as file:
        file.seek(0, 2)
        size = file.tell()
        file.seek(max(0, size - max_bytes))
        data = file.read()
    if size > max_bytes:
        data = data[data.find(b"\n") + 1:] if b"\n" in data else b""
    return data.decode("utf-8", errors="replace").splitlines()


def _read_last_snapshot_line(path: Path, *, end: int | None = None) -> Iterable[str]:
    """Find the newest complete player board, skipping trailing response rows.

    ``end`` bounds the search to the bytes written before that offset.
    """
    if not path.exists():
        return []
    with path.open("rb") as file:
        file.seek(0, 2)
        position = file.tell() if end is None else min(end, file.tell())
        suffix = b""
        while position > 0:
            size = min(64 * 1024, position)
            position -= size
            file.seek(position)
            block = file.read(size)
            joined = block + suffix
            lines = joined.splitlines()
            # Retain only the leading partial row for the next earlier block.
            suffix = b"" if position == 0 else lines[0]
            candidates = lines if position == 0 else lines[1:]
            for raw in reversed(candidates):
                try:
                    value = json.loads(raw.decode("utf-8"))
                except (UnicodeError, ValueError, json.JSONDecodeError):
                    continue
                if isinstance(value, Mapping) and isinstance(value.get("player"), Mapping) \
                        and isinstance(value.get("floor"), Mapping):
                    return [raw.decode("utf-8")]
    return []


def _split_complete_lines(data: str) -> tuple[list[str], str]:
    parts = data.split("\n")
    complete_lines = [part + "\n" for part in parts[:-1]]
    return complete_lines, parts[-1]


def _deduplicate_consecutive(lines: Iterable[str]) -> Iterable[str]:
    previous: str | None = None
    for line in lines:
        snapshot = line.strip()
        if snapshot and snapshot == previous:
            continue
        previous = snapshot
        yield line
