from __future__ import annotations

import dataclasses
import enum
import gzip
import json
import os
import shutil
import subprocess
import sys
import time
import uuid
from collections import Counter, deque
from pathlib import Path
from typing import Any


# User 2026-10-03: 10 GB allowed until the ownership (S3.3) work is resolved;
# then logs are tidied back to the 5 GB total.
DEFAULT_DISK_BUDGET_BYTES = 10 * 1024**3
DEFAULT_CHECKPOINT_INTERVAL = 100
DEFAULT_LOG_ROTATE_BYTES = 128 * 1024**2
DEFAULT_LOG_GENERATIONS = 8
DEFAULT_CAPTURE_LOG_ROTATE_BYTES = 5 * 1024**3
# A reader (the decision viewer, an editor) may hold the live log without
# delete sharing for a moment; the rename is retried on a sharing violation.
LOG_ROTATE_REPLACE_ATTEMPTS = 3
LOG_ROTATE_RETRY_SECONDS = 0.05
DEFAULT_SNAPSHOT_GENERATION_BYTES = 64 * 1024**2
INCIDENT_DECISION_TAIL_BYTES = 16 * 1024**2
INCIDENT_SNAPSHOT_BYTES = 256 * 1024**2
WINDOWS_ILLEGAL_COMPONENT_CHARS = '<>:"/\\|?*'


def safe_filename_component(value: object, *, fallback: str = "unknown") -> str:
    """Return one portable filename component for diagnostic-derived text."""
    translated = "".join(
        "-" if character in WINDOWS_ILLEGAL_COMPONENT_CHARS or ord(character) < 32
        else character
        for character in str(value)
    ).strip().rstrip(". ")
    return translated or fallback


def _warn(operation: str, exc: OSError) -> None:
    print(f"flight recorder failed to {operation}: {exc}", file=sys.stderr)


def _position(value: Any) -> list[int] | Any:
    if hasattr(value, "y") and hasattr(value, "x"):
        return [value.y, value.x]
    return value


def jsonable(value: Any) -> Any:
    """Convert policy internals to stable JSON without invoking gameplay code."""
    value = _position(value)
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, enum.Enum):
        return jsonable(value.value)
    if dataclasses.is_dataclass(value):
        return {
            field.name: jsonable(getattr(value, field.name))
            for field in dataclasses.fields(value)
        }
    if isinstance(value, Counter):
        return [
            {"key": jsonable(key), "count": count}
            for key, count in sorted(value.items(), key=lambda item: repr(item[0]))
        ]
    if isinstance(value, dict):
        return {
            str(jsonable(key)): jsonable(item)
            for key, item in sorted(value.items(), key=lambda item: repr(item[0]))
        }
    if isinstance(value, (set, frozenset)):
        return [jsonable(item) for item in sorted(value, key=repr)]
    if isinstance(value, (list, tuple, deque)):
        return [jsonable(item) for item in value]
    if hasattr(value, "__dict__"):
        return {
            key: jsonable(item)
            for key, item in vars(value).items()
            if not callable(item) and not key.startswith("__")
        }
    return repr(value)


def _positions(values: Any) -> list[list[int]]:
    return sorted((_position(value) for value in (values or ())))


def map_memory_summary(policy) -> dict[str, Any]:
    known = getattr(policy, "_remembered_known_t", set())
    marked = getattr(policy, "_remembered_marked_t", known)
    visits = getattr(policy, "_visit_counts", {})
    frontiers = 0
    # Calling _is_frontier requires a snapshot and can affect cost. The
    # remembered marked topology gives a cheap, conservative open-edge count
    # with the same display-memory axis as the policy predicate.
    floor = getattr(policy, "_remembered_floor_t", set())
    for y, x in floor:
        if any(
            (y + dy, x + dx) not in marked
            for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1))
        ):
            frontiers += 1
    return {
        "known_cells": {"known": len(known), "marked": len(marked)},
        "visited_cells": sum(1 for count in visits.values() if count > 0),
        "open_frontiers": frontiers,
        "down_stairs": _positions(getattr(policy, "_remembered_downstairs", set())),
        "up_stairs": _positions(getattr(policy, "_remembered_upstairs", set())),
        **avoid_summary(policy),
    }


AVOID_LIMIT = 64  # cells listed a set; the counts are whole


def avoid_summary(policy) -> dict[str, Any]:
    """The routes' vetoes and who left each, and the enclosure ladder's last asker
    (retreat_enclosure.trace).  n1-b life-413 (Angband 12F, 2026-11-21) dug out of a corridor
    whose exits were open; neither stop capture held the vetoes, so the asker could not be read."""
    from hengbot import left_cells, retreat_enclosure

    owned = getattr(policy, "_engagement_owned_avoid_cells", set()) or set()
    avoid = getattr(policy, "_engagement_avoid_cells", set()) or set()

    def listed(cells) -> list:
        return [[cell.y, cell.x, sorted(left_cells.who_left(policy, cell))]
                for cell in sorted(cells, key=lambda cell: (cell.y, cell.x))[:AVOID_LIMIT]]

    return {
        "avoid_cells": {"owned": len(owned), "routes": len(avoid), "owned_cells": listed(owned),
                        "other_cells": listed(set(avoid) - set(owned))},
        "enclosure_trace": retreat_enclosure.trace(policy),
        "frontier_writeoffs": _writeoffs(policy),
    }


def _writeoffs(policy) -> dict[str, Any]:
    """The floor's written-off frontiers and wall-read unknown grids with their causes, the
    latest AVOID_LIMIT by game turn (exploration_ledger ``writeoffs``)."""
    ledger = getattr(policy, "_exploration_ledger", None)
    writeoffs = getattr(ledger, "writeoffs", None) or {}
    latest = sorted(writeoffs.items(), key=lambda item: (-item[1][1], item[0]))[:AVOID_LIMIT]
    return {"count": len(writeoffs),
            "latest": [[y, x, cause, turn] for (y, x), (cause, turn) in latest]}


def policy_state(policy, snapshot=None) -> dict[str, Any]:
    """Serialize volatile policy evidence shared by checkpoints and incidents."""
    terrain_names = (
        "_remembered_known_t",
        "_remembered_marked_t",
        "_remembered_floor_t",
        "_remembered_wall_t",
        "_remembered_door_t",
        "_remembered_rubble_t",
        "_remembered_downstairs",
        "_remembered_upstairs",
        "_remembered_entrances",
    )
    required_names = (
        "_supply_stockout_cycles",
        "_supply_stockout_gold_target",
        "_town_end_mining_cycle",
        "_town_blocked_reason",
        "_visit_counts",
        "_explore_goal_identity",
        "_explore_path",
        "_explore_path_outcome",
        "_nav_ledger",
        "_escape_state",
        "_unseen_retreat_target",
        "_unseen_retreat_direction",
        "_unseen_retreat_floor",
        "_unseen_choke_position",
        "_unseen_choke_started_turn",
        "_unseen_attack_evidence",
        "_unseen_hit_pending_floor",
        "_unseen_hit_pending_blind",
        "_unseen_retreat_blind_only",
        "_teleport_read_watch",
        "_recent_since_teleport",
        # The breeder breakthrough latch ("state 2"), restored after a
        # restart from breeder_floor_record.
        "_breeder_breakthrough_floor",
        "_breeder_engagement_floor",
        "_breeder_engagement_start_count",
        "_breeder_engagement_start_turn",
        "_breeder_engagement_actions",
        "_breeder_engagement_race",
        "_breeder_engagement_killed",
        "_breeder_engagement_kills",
        "_breeder_attack_sent",
        # The anticipatory detected-threat episode: its hold and the covered
        # cell a started retreat committed to.  Their omission is why the
        # 2026-09-23 loot/choke alternation had to be re-derived by replay
        # instead of read out of the capture.
        "_detected_threat_hold",
        "_detected_threat_route",
        "_engagement_avoid_cells",
        # The threat tiers' decided side per monster (threat_tiers.decided).
        "_threat_tier_memory",
        # The rest slot's ESP tier decided first on the floor (esp_tier_hold).
        "_esp_tier_hold",
        "_enclosure_teleport_read",
        "_paralyzer_avoid_cells",
        "_remembered_paralyzers",
        "_loot_defer_blocker",
        # Which deferrals the navigation ledger owns, and which of them a calm
        # return already re-armed.  Without the split, a capture cannot say why
        # a visible item was skipped while the bot walked out of the floor.
        "_nav_ledger_deferred_loot",
        "_loot_ledger_rearmed",
        "_home_pending_item",
        "_home_pending_quantity",
        "_home_visit",
        "_probed_frontiers",
        "_unenterable_explore_goals",
        "_window_edge_goals",
        "_descent_target_goal",
        "_descent_blocked",
        "_descent_block_countdown",
        "_descent_refusal_reason",
        "_remembered_downstairs",
        "_cross_town_shopping",
        "_cross_town_shopping_funds",
        "_shop_selector_diagnostics",
        "_identification_source_reservation",
        "_home_scan_source",
        "_home_scan_item_count",
        # Equipment quarantine sets: without these the 2026-08-02 20:06
        # no-valid-loadout stop could not be diagnosed post-hoc.  The ownership
        # list is included because its omission prevented the 2026-09-11
        # equip/takeoff loop from being pinned from the incident capture.
        "_equipment_transaction_owned_items",
        # The town visit's loadout searches, wears and take-offs, and a slot's round trip
        # (equipment_visit_journal, owner 2026-11-22 「往復が起きたら停止して直す」).
        "_equipment_visit_journal",
        # The errand plan includes its per-visit completion/block ledgers.  Its
        # omission prevented the 2026-09-11 boxed-breakout stall from being
        # pinned from the incident capture.
        "_town_errand_plan",
        "_equipment_transaction_failed_items",
        "_deferred_home_items",
        "_retried_deferred_home_items",
        "_equipment_quarantine_readmitted_ids",
        "_equipment_quarantine_second_chance_ids",
        "_equipment_quarantine_burned_ids",
        "_home_knowledge_current",
        "_home_knowledge_valid_before",
        "_home_page_size",
        # The Magic-Eater device lists the policy holds (kind -> (game turn, rows)), so a stop
        # capture replays the battle with the charges the live policy read (2026-12-18).
        "_me_device_lists",
        # The class-16 staff sequence: its stage, remaining staffs and the
        # completed stages' turns (owner 2026-10-31).
        "_me_staff_sequence",
        # The class-16 utility powers' uses on this floor (me_powers, #47).
        "_me_power_floor",
        # The Q2 Stone to Mud recharge trip to Morivant (owner 2026-10-31).
        "_q2_tower_recharge",
        # The stun and inputs of the board each absorbed-device list was shown on, and the inn's
        # night before a quest that counted the absorbed powers full (owner 2026-11-14).
        "_me_device_list_boards",
        "_me_inn_refill_stay",
        # The armour smith's attempts and trip of this stay in town (owner 2026-11-04).
        "_armor_smith_stay",
        # The Stone to Mud wands' Tower recharge of this stay in town (owner 2026-11-10).
        "_wand_recharge_stay",
        # The Anaguma pocket's plan (owner 2026-11-10).
        "_anaguma_plan",
        # The Zul trip: the global-map walk to the mutation cure (owner 2026-11-07).
        "_zul_trip",
        # The arena's trip, judgement and standing of this stay (owner 2026-11-05).
        "_arena_stay",
        "_arena_defeated",
        # The Q34 -> kit -> Q1 route's named stop detail (#47 n1-c 10-31).
        "_opening_q1_failure",
        # The Q1 carries lowered to what the gold buys (owner 2026-10-31).
        "_quest_carry_lowered",
        # The cells the walks keep off that a floor plan's own route search reads (left_cells, the
        # warning's refusals): with the navigators below, why a plan's walk found no path
        # (n1-b life-460, Quest 33, 2026-12-18).
        "_left_cells",
        "_warning_refused_cells",
    )
    # Include every simple mode/latch/counter as cheap insurance against a field
    # omitted from a hand-maintained diagnostic list.
    # Per-decision caches hold whole Snapshot objects; serialising them made a Level-8 town checkpoint
    # 48 MB and its encoding exhausted the 1 GB soak machine (2026-10-16 00:09). They are cleared at
    # every public decision, so the onset capture's exclusion list applies here too.
    from hengbot.latch_onset_capture import _CAPTURE_STATE_NAMES
    from hengbot.town_visit import hold_bindings, legacy_bindings
    simple = {}
    # The town visit's fields are listed under their former policy names.
    state = vars(policy)
    visit = state.get("_town_visit")
    if visit is not None:
        state = {**state, **legacy_bindings(visit)}
    state = {**state, **hold_bindings(state)}
    for name, value in state.items():
        if name.startswith("_latch_capture_") or name in _CAPTURE_STATE_NAMES:
            continue
        if (
            any(token in name for token in ("mode", "latch", "quest", "town", "fundrais", "return"))
            and (
                value is None
                or isinstance(value, (str, int, float, bool, enum.Enum))
                or isinstance(value, (set, frozenset, list, tuple, dict))
            )
        ):
            simple[name] = jsonable(value)
    return {
        "format": 1,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "floor": jsonable(snapshot.floor_key) if snapshot is not None else None,
        "terrain": {
            name.removeprefix("_remembered_"): jsonable(getattr(policy, name, set()))
            for name in terrain_names
        },
        "state": {
            name: jsonable(getattr(policy, name, None)) for name in required_names
        },
        "modes_and_latches": simple,
        "quest_navigators": quest_navigator_summary(policy),
    }


def quest_navigator_summary(policy) -> dict[str, Any]:
    """Every quest floor navigator's own state, by quest: the dataclass fields that
    ``modes_and_latches`` lists are four; the room sweep's stage, round, wait turns, chosen and spent
    waits, the split's kills and the walk's end are instance attributes (QuestFloorNavigator class
    defaults rebound per floor).  The battlefield (the quest's fixed map, in the quest knowledge) is
    left out.  n1-b life-460 (Quest 33, 2026-12-18): the capture could not say why the room sweep
    gave no step, as none of these was recorded."""
    navigators = getattr(policy, "_quest_navigators", None) or {}
    return {
        str(quest_id): {
            name: jsonable(value) for name, value in sorted(vars(navigator).items())
            if name != "battlefield" and not callable(value) and not name.startswith("__")
        }
        for quest_id, navigator in sorted(navigators.items())
    }


def render_remembered_map(policy, snapshot=None) -> str:
    layers = (
        ("#", getattr(policy, "_remembered_wall_t", set())),
        ("+", getattr(policy, "_remembered_door_t", set())),
        (":", getattr(policy, "_remembered_rubble_t", set())),
        (".", getattr(policy, "_remembered_floor_t", set())),
    )
    cells: dict[tuple[int, int], str] = {}
    for glyph, positions in layers:
        for item in positions:
            cells[tuple(_position(item))] = glyph
    for item in getattr(policy, "_remembered_upstairs", set()):
        cells[tuple(_position(item))] = "<"
    for item in getattr(policy, "_remembered_downstairs", set()):
        cells[tuple(_position(item))] = ">"
    for item in getattr(policy, "_remembered_entrances", set()):
        cells.setdefault(tuple(_position(item)), "E")
    if snapshot is not None:
        cells[tuple(_position(snapshot.player.position))] = "@"
    if not cells:
        return "(no remembered cells)\n"
    ys = [cell[0] for cell in cells]
    xs = [cell[1] for cell in cells]
    return "\n".join(
        "".join(cells.get((y, x), " ") for x in range(min(xs), max(xs) + 1))
        for y in range(min(ys), max(ys) + 1)
    ) + "\n"


def _replace_retrying_sharing_violation(source: Path, target: Path) -> None:
    """``os.replace`` retried while another process holds ``source`` open.

    On Windows a handle opened without FILE_SHARE_DELETE makes the rename fail
    with WinError 32 (PermissionError).  The rename is atomic, so a retry can
    neither lose nor duplicate lines; the final failure propagates.
    """
    for attempt in range(1, LOG_ROTATE_REPLACE_ATTEMPTS + 1):
        try:
            os.replace(source, target)
            return
        except PermissionError:
            if attempt == LOG_ROTATE_REPLACE_ATTEMPTS:
                raise
            time.sleep(LOG_ROTATE_RETRY_SECONDS)


def rotate_log(path: Path | None, max_bytes: int, generations: int) -> None:
    if path is None or max_bytes <= 0:
        return
    try:
        if not path.exists() or path.stat().st_size < max_bytes:
            return
        for generation in range(max(1, generations) - 1, 0, -1):
            older = path.with_name(f"{path.name}.{generation}")
            newer = path.with_name(f"{path.name}.{generation + 1}")
            if older.exists():
                if generation + 1 >= generations:
                    older.unlink()
                else:
                    _replace_retrying_sharing_violation(older, newer)
        _replace_retrying_sharing_violation(path, path.with_name(f"{path.name}.1"))
    except OSError as exc:
        _warn(f"rotate {path}", exc)


def session_start_record(
    argv: list[str],
    *,
    input_delays: dict[str, float] | None = None,
    prompt_japanese: bool | None = None,
) -> dict:
    """Build the session-start record: one description of one bot process."""
    commit = None
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            timeout=1,
            check=False,
        ).stdout.strip() or None
    except (OSError, subprocess.TimeoutExpired):
        pass
    record = {
        "time": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "kind": "session-start",
        "argv": argv,
        "git_commit": commit,
    }
    if input_delays is not None:
        record["input_delays"] = input_delays
    if prompt_japanese is not None:
        record["prompt_japanese"] = prompt_japanese
    return record


def append_session_marker(
    path: Path | None,
    argv: list[str],
    *,
    input_delays: dict[str, float] | None = None,
    prompt_japanese: bool | None = None,
    enforce_crossarea_fundraising: bool | None = None,
    in_store_shop_ops: bool | None = None,
    strategy_profile: dict | None = None,
) -> dict | None:
    """Write the session-start record and return it, so a second ledger of
    the same session records the same start rather than describing its own."""
    if path is None:
        return None
    record = session_start_record(
        argv, input_delays=input_delays, prompt_japanese=prompt_japanese
    )
    if enforce_crossarea_fundraising is not None:
        record["enforce_crossarea_fundraising"] = enforce_crossarea_fundraising
    if in_store_shop_ops is not None:
        record["in_store_shop_ops"] = in_store_shop_ops
    if strategy_profile is not None:
        record["strategy_profile"] = strategy_profile
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as file:
            json.dump(record, file, ensure_ascii=False)
            file.write("\n")
    except OSError as exc:
        _warn("append session marker", exc)
    return record


class FlightRecorder:
    def __init__(
        self,
        root: Path,
        incident_root: Path,
        *,
        budget_bytes: int = DEFAULT_DISK_BUDGET_BYTES,
        checkpoint_interval: int = DEFAULT_CHECKPOINT_INTERVAL,
        snapshot_generation_bytes: int = DEFAULT_SNAPSHOT_GENERATION_BYTES,
    ) -> None:
        self.root = root
        self.incident_root = incident_root
        self.budget_bytes = budget_bytes
        self.checkpoint_interval = max(1, checkpoint_interval)
        self.snapshot_generation_bytes = snapshot_generation_bytes
        self.snapshot_dir = root / "snapshots"
        self.checkpoint_dir = root / "checkpoints"
        self.snapshot_path = self.snapshot_dir / "snapshots-current.jsonl.gz"
        from hengbot.town_arrival_checkpoint import DIRECTORY, TownArrivalRecorder
        self.town_arrival = TownArrivalRecorder(root / DIRECTORY)
        # The same recorder over the Angband 80F+ floors left by a stuck exit (deep_floor_checkpoint).
        from hengbot import deep_floor_checkpoint
        self.deep_floor = deep_floor_checkpoint.DeepFloorRecorder(
            root / deep_floor_checkpoint.DIRECTORY)
        self.decisions = 0
        self.last_floor = None
        self._snapshot_bytes_since_prune = 0
        self._captured_episodes: dict[str, Path] = {}

    def note_successfully_posted_key(self, key: str) -> None:
        """Keep the historical notification hook without re-arming a stop kind."""

    def note_observed_effect(self, owner_reason: str, key: str) -> None:
        """Keep the historical notification hook without re-arming a stop kind."""

    def record_snapshot_lines(self, lines: list[str]) -> None:
        if not lines:
            return
        # Every recorded batch is delivered to the policy next.
        self.town_arrival.note_inputs(lines)
        self.deep_floor.note_inputs(lines)
        try:
            self.snapshot_dir.mkdir(parents=True, exist_ok=True)
            rotated = False
            if (
                self.snapshot_path.exists()
                and self.snapshot_path.stat().st_size >= self.snapshot_generation_bytes
            ):
                stamp = time.strftime("%Y%m%d-%H%M%S")
                os.replace(
                    self.snapshot_path,
                    self.snapshot_dir / f"snapshots-{stamp}-{uuid.uuid4().hex[:6]}.jsonl.gz",
                )
                rotated = True
            size_before = (
                self.snapshot_path.stat().st_size
                if self.snapshot_path.exists()
                else 0
            )
            # A 5.09 MB production snapshot took 110.2 ms at level 9 and 13.1 ms at level 1.
            with gzip.open(
                self.snapshot_path, "at", encoding="utf-8", compresslevel=1
            ) as file:
                for line in lines:
                    file.write(line.rstrip("\r\n") + "\n")
            self._snapshot_bytes_since_prune += (
                self.snapshot_path.stat().st_size - size_before
            )
            prune_cadence = min(self.budget_bytes, self.snapshot_generation_bytes)
            if rotated or self._snapshot_bytes_since_prune >= prune_cadence:
                self.prune_budget()
                self._snapshot_bytes_since_prune = 0
        except OSError as exc:
            _warn("record snapshots", exc)

    def before_decision(
        self, policy, snapshot, line: str, store_screen_verified=None,
    ) -> None:
        """The board ``line`` is about to be decided (town-arrival checkpoint)."""
        self.town_arrival.before_decision(policy, snapshot, line, store_screen_verified)
        self.deep_floor.before_decision(policy, snapshot, line, store_screen_verified)

    def decided(self, policy, key) -> None:
        """``choose_key`` returned ``key`` on that board."""
        self.town_arrival.decided(policy, key)
        self.deep_floor.decided(policy, key)

    def after_decision(self, policy, snapshot) -> None:
        self.decisions += 1
        changed_floor = self.last_floor is not None and snapshot.floor_key != self.last_floor
        if changed_floor or self.decisions % self.checkpoint_interval == 0:
            self.checkpoint(policy, snapshot)
        self.last_floor = snapshot.floor_key

    def before_floor_change(self, policy, next_floor) -> None:
        """Preserve the old map before policy observation clears it."""
        if self.last_floor is not None and next_floor != self.last_floor:
            self._write_map(policy, self.last_floor)

    def checkpoint(self, policy, snapshot) -> None:
        try:
            self.checkpoint_dir.mkdir(parents=True, exist_ok=True)
            target = self.checkpoint_dir / "policy-state.json"
            temporary = target.with_suffix(".tmp")
            temporary.write_text(
                json.dumps(policy_state(policy, snapshot), ensure_ascii=False),
                encoding="utf-8",
            )
            os.replace(temporary, target)
        except OSError as exc:
            _warn("write checkpoint", exc)

    def _write_map(self, policy, floor) -> None:
        try:
            self.checkpoint_dir.mkdir(parents=True, exist_ok=True)
            name = "-".join(safe_filename_component(part) for part in floor)
            (self.checkpoint_dir / f"map-left-{name}.txt").write_text(
                render_remembered_map(policy), encoding="utf-8"
            )
        except OSError as exc:
            _warn("write floor map", exc)

    def freeze(
        self, kind: str, policy, snapshot, decision_log: Path | None,
        reasons: list[str], *, owner_reason: str = "", key: str = "",
    ) -> Path | None:
        if kind in self._captured_episodes:
            return self._captured_episodes[kind]
        stamp = time.strftime("%Y%m%d-%H%M%S")
        safe_kind = safe_filename_component(kind, fallback="incident")
        final = self.incident_root / f"{stamp}-{safe_kind}"
        unique = uuid.uuid4().hex
        if final.exists():
            final = self.incident_root / f"{final.name}-{unique}"
        temporary = self.incident_root / f".{final.name}-{unique}.tmp"
        linked: list[str] = []
        copied: list[str] = []
        omitted: list[str] = []
        captured_sizes: dict[str, int] = {}
        try:
            temporary.mkdir(parents=True)
            tail = b""
            if decision_log is not None and decision_log.exists():
                with decision_log.open("rb") as file:
                    file.seek(max(0, decision_log.stat().st_size - INCIDENT_DECISION_TAIL_BYTES))
                    tail = file.read()
            (temporary / "decision-tail.jsonl").write_bytes(tail)
            captured = temporary / "snapshots"
            captured.mkdir()
            snapshot_dir_exists = self.snapshot_dir.exists()
            if snapshot_dir_exists:
                remaining = INCIDENT_SNAPSHOT_BYTES
                sources = sorted(
                    self.snapshot_dir.glob("*.gz"),
                    key=lambda path: path.stat().st_mtime_ns,
                    reverse=True,
                )
                for index, source in enumerate(sources):
                    size = source.stat().st_size
                    if index and size > remaining:
                        omitted.append(source.name)
                        continue
                    target = captured / source.name
                    if source == self.snapshot_path:
                        with source.open("rb") as source_file:
                            source_file.seek(max(
                                0, size - INCIDENT_DECISION_TAIL_BYTES
                            ))
                            target.write_bytes(source_file.read())
                        copied.append(source.name)
                    else:
                        try:
                            os.link(source, target)
                            linked.append(source.name)
                        except OSError:
                            shutil.copy2(source, target)
                            copied.append(source.name)
                    captured_sizes[source.name] = size
                    remaining -= size
                    if remaining <= 0:
                        break
            (temporary / "policy-state.json").write_text(
                json.dumps(policy_state(policy, snapshot), ensure_ascii=False),
                encoding="utf-8",
            )
            (temporary / "remembered-map.txt").write_text(
                render_remembered_map(policy, snapshot), encoding="utf-8"
            )
            from hengbot.town_arrival_checkpoint import copy_latest_into
            town_arrival = copy_latest_into(
                self.town_arrival.root, temporary, tail,
                growing=self.town_arrival.growing_visit())
            meta = {
                "kind": kind,
                "time": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                "turn": snapshot.turn,
                "floor": jsonable(snapshot.floor_key),
                "position": jsonable(snapshot.player.position),
                "last_reasons": reasons[-20:],
                # The newest town-arrival checkpoint copied to town-arrival/
                # (tests/replay_town_arrival.py replays it), or None.
                "town_arrival": town_arrival,
            }
            (temporary / "meta.json").write_text(
                json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            (temporary / "README.md").write_text(
                f"# Automatic incident capture\n\nStop kind: `{kind}`; turn: {snapshot.turn}; "
                f"floor: `{snapshot.floor_key}`.\n\n"
                f"Snapshot ring coverage is capped at {INCIDENT_SNAPSHOT_BYTES} bytes; "
                f"the live generation tail is capped at "
                f"{INCIDENT_DECISION_TAIL_BYTES} bytes. "
                f"Captured generation sizes: {captured_sizes}. "
                f"Hard-linked generations: {linked}. Copied generations: {copied}. "
                f"Omitted generations: {omitted}.\n",
                encoding="utf-8",
            )
            self.incident_root.mkdir(parents=True, exist_ok=True)
            replace_attempts = []
            replace_error = None
            replace_diagnostic_error = None
            for attempt in range(1, 4):
                try:
                    os.replace(temporary, final)
                    replace_attempts.append({"attempt": attempt, "outcome": "success"})
                    replace_error = None
                    break
                except OSError as exc:
                    replace_error = exc
                    replace_diagnostic_error = exc
                    replace_attempts.append({
                        "attempt": attempt,
                        "outcome": "error",
                        "exception": repr(exc),
                        "errno": exc.errno,
                        "winerror": getattr(exc, "winerror", None),
                    })
                    if attempt < 3:
                        time.sleep(0.05)
            if replace_error is not None:
                raise replace_error
            if len(replace_attempts) > 1:
                self._write_freeze_diagnostics(
                    final, temporary, final, replace_diagnostic_error,
                    replace_attempts,
                    linked, copied, omitted,
                )
            self._captured_episodes[kind] = final
            return final
        except OSError as exc:
            _warn("freeze incident", exc)
            attempts = locals().get("replace_attempts", [])
            failed = self.incident_root / f"{final.name}.failed-{time.strftime('%Y%m%d-%H%M%S')}"
            retained = temporary
            try:
                os.rename(temporary, failed)
                retained = failed
            except OSError:
                pass
            self._write_freeze_diagnostics(
                retained, temporary, final, exc, attempts, linked, copied, omitted,
            )
            return None

    def _write_freeze_diagnostics(
        self, retained: Path, source: Path, destination: Path, exc,
        attempts: list[dict[str, Any]], linked: list[str], copied: list[str],
        omitted: list[str],
    ) -> None:
        try:
            entries = []
            if retained.is_dir():
                for path in sorted(retained.rglob("*")):
                    relative = str(path.relative_to(retained))
                    entry = {
                        "path": relative,
                        "size": path.stat().st_size,
                        "type": "directory" if path.is_dir() else "file",
                    }
                    if path.is_file():
                        entry["disposition"] = (
                            "linked" if path.name in linked else
                            "copied" if path.name in copied else
                            "omitted" if path.name in omitted else "created"
                        )
                        try:
                            descriptor = os.open(path, os.O_RDWR)
                        except OSError as probe_error:
                            entry["lock_probe"] = {
                                "outcome": "error",
                                "exception": repr(probe_error),
                            }
                        else:
                            os.close(descriptor)
                            entry["lock_probe"] = {"outcome": "success"}
                    entries.append(entry)
            try:
                os.replace(retained, retained)
            except OSError as probe_error:
                directory_probe = {"outcome": "error", "exception": repr(probe_error)}
            else:
                directory_probe = {"outcome": "success"}
            report = {
                "exception": repr(exc),
                "errno": getattr(exc, "errno", None),
                "winerror": getattr(exc, "winerror", None),
                "source": str(source),
                "destination": str(destination),
                "destination_exists": destination.exists(),
                "retained": str(retained),
                "replace_attempts": attempts,
                "linked": linked,
                "copied": copied,
                "omitted": omitted,
                "directory_lock_probe": directory_probe,
                "entries": entries,
            }
            diagnostic = retained.with_name(f"{retained.name}.freeze-diagnostics.json")
            diagnostic.write_text(
                json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            print(
                f"flight recorder freeze diagnostics: {diagnostic}", file=sys.stderr
            )
        except OSError as diagnostic_error:
            _warn("write freeze diagnostics", diagnostic_error)

    def prune_budget(self) -> None:
        """Age rotated snapshots and finalized incidents within the shared budget."""
        try:
            incident_dirs = sorted(
                (
                    path for path in self.incident_root.iterdir()
                    if path.is_dir() and not path.name.startswith(".")
                ),
                key=lambda path: path.stat().st_mtime_ns,
            ) if self.incident_root.exists() else []
            def current_files() -> list[Path]:
                root_files = [path for path in self.root.rglob("*") if path.is_file()]
                capture_files = [
                    path for path in self.incident_root.rglob("*") if path.is_file()
                ] if self.incident_root.exists() else []
                return root_files + capture_files

            incident_kinds: dict[Path, str] = {}
            for directory in incident_dirs:
                try:
                    meta = json.loads((directory / "meta.json").read_text(encoding="utf-8"))
                    incident_kinds[directory] = str(meta["kind"])
                except (OSError, ValueError, KeyError, TypeError):
                    # Unknown legacy captures cannot prove that another copy exists.
                    incident_kinds[directory] = str(directory)
            newest_by_kind = {
                kind: max(
                    (path for path in incident_dirs if incident_kinds[path] == kind),
                    key=lambda path: path.stat().st_mtime_ns,
                )
                for kind in set(incident_kinds.values())
            }
            candidates = [
                (path.stat().st_mtime_ns, "file", path)
                for path in self.snapshot_dir.glob("snapshots-*.jsonl.gz")
                if path != self.snapshot_path
            ]
            candidates.extend(
                (path.stat().st_mtime_ns, "file", path)
                for path in self.root.iterdir()
                if path.is_file()
                and ".jsonl." in path.name
                and path.name.rpartition(".")[2].isdigit()
            )
            candidates.extend(
                (path.stat().st_mtime_ns, "directory", path)
                for path in incident_dirs
                if newest_by_kind[incident_kinds[path]] != path
            )

            remaining_paths: dict[Path, tuple[tuple[int, int], int]] = {}
            identity_paths: dict[tuple[int, int], set[Path]] = {}
            identity_sizes: dict[tuple[int, int], int] = {}
            for path in current_files():
                stat = path.stat()
                identity = (stat.st_dev, stat.st_ino)
                remaining_paths[path] = (identity, stat.st_size)
                identity_paths.setdefault(identity, set()).add(path)
                identity_sizes[identity] = stat.st_size
            total = sum(identity_sizes.values())
            for _, candidate_type, path in sorted(candidates, key=lambda item: item[0]):
                if total <= self.budget_bytes:
                    break
                removed = [
                    child for child in remaining_paths
                    if child == path or candidate_type == "directory" and path in child.parents
                ]
                if candidate_type == "directory":
                    shutil.rmtree(path)
                else:
                    path.unlink()
                for child in removed:
                    identity, _ = remaining_paths.pop(child)
                    identity_paths[identity].remove(child)
                    if not identity_paths[identity]:
                        total -= identity_sizes[identity]

            if total > self.budget_bytes:
                contributors = sorted(
                    (
                        (size, str(path))
                        for path, (_, size) in remaining_paths.items()
                    ),
                    reverse=True,
                )[:3]
                summary = ", ".join(
                    f"{path}={size}" for size, path in contributors
                ) or "none"
                print(
                    "flight recorder budget remains over target: "
                    f"total={total} budget={self.budget_bytes} "
                    f"largest_non_evictable=[{summary}]",
                    file=sys.stderr,
                )

        except OSError as exc:
            _warn("prune snapshot history", exc)
