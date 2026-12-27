"""Equipped calibration observations and refusal of historical strip debt."""
from __future__ import annotations
import json
from pathlib import Path
from hengbot import equipment_target
from hengbot.model import Snapshot, InventoryItem, RESTORE_POTION_SVAL_BY_STAT
from hengbot.warrior_optimization import CharacterCalibration, load_character_calibration


# File timestamps come from a coarser clock than ``time.time_ns``.
DUMP_MTIME_TOLERANCE_NS = 100_000_000


_PROCESS_SESSION_ID: str | None = None

# ``CalibrationMixin._calibration_acquisition``'s answer for a calibration no dump can give.
UNACQUIRABLE = "calibration-unacquirable:"
# Its answer while the last dump, read at this very board, gave no calibration.
ANSWERED = "calibration-refused:"
# character_sheet ``temporary_bonuses``: the refusal of a dump whose board showed a timed effect
# the sheet cannot subtract; it runs out with game time (``_calibration_reask_after_timed_effect``).
TIMED_EFFECT_REFUSAL = "unknown-timed-effect:"


def process_calibration_session_id() -> str:
    """The calibration session identity of this bot process."""
    global _PROCESS_SESSION_ID
    if _PROCESS_SESSION_ID is None:
        import uuid
        _PROCESS_SESSION_ID = uuid.uuid4().hex
    return _PROCESS_SESSION_ID


# What a re-derived calibration may change without changing what it describes:
# the observation's own record (its turn, the dump's hash, the response
# sequence and the session that observed it).
CALIBRATION_OBSERVATION_FIELDS = ("observed_turn", "evidence_hash", "response_sequence", "session_id")


def same_calibration_constants(previous: CharacterCalibration | None,
                               current: CharacterCalibration | None) -> bool:
    """Whether two calibrations hold the same character constants."""
    if previous is None or current is None:
        return False
    blank = {name: CharacterCalibration.__dataclass_fields__[name].default
             for name in CALIBRATION_OBSERVATION_FIELDS}
    from dataclasses import replace
    return replace(previous, **blank) == replace(current, **blank)


def written_character_dump(configured: Path, started_ns: int) -> Path:
    """The dump file the game wrote for the posted ``C`` ``f``: ``configured``, or the sheet the
    game wrote beside it when ``configured`` was not written (supervisor 2026-11-28).

    The macro accepts the game's default file name, ``<base_name>.txt`` (cmd-draw.cpp:99), so the
    configured path is right only while it names the character.  n1-b life-419 (the zombie
    bot_play3 character) was continued from 2026-11-26 19:52 with ``--character-dump-file
    .../bot_klackon.txt`` (the slot's class override for its next character): the game wrote
    bot_play3.txt, every dump read ``dump-unreadable:FileNotFoundError``, the equipment search
    answered ``calibration-required`` for 34 hours, and a second スピードの指輪 (+9) stayed at Home.

    When ``configured`` is missing, the newest ``*.txt`` of its directory written since the dump
    was posted (``started_ns`` less the clock tolerance) that reads as a character sheet is the
    dump; the caller validates it as it validates ``configured`` (the sheet's character, the
    sequence).  Without one, ``configured`` (the reader then fails as before).

    ``configured`` that exists but was not written since the dump was posted is no answer either
    (coordinator 2026-12-23): linux_soak.py ``new_life`` creates the configured file empty, so a
    wrong name exists from the start.  n1-b life-467 (the first Warrior-Mage, 2026-12-23 14:22) ran
    with ``bot_mindflayer.txt`` (the slot's class override) while the template character
    bot_rogue2 made the game write bot_rogue2.txt: every dump read the empty file,
    ``visible-base-missing`` on all 29,674 decisions, so the equipment search never ran and the
    character wore a Short Sword and nothing else for three hours."""
    floor = started_ns - DUMP_MTIME_TOLERANCE_NS
    try:
        if configured.stat().st_mtime_ns >= floor:
            return configured
    except OSError:
        pass
    from hengbot.character_sheet import CharacterSheetUnavailable, parse_character_sheet
    try:
        written = sorted(
            (path for path in configured.parent.glob("*.txt")
             if path.is_file() and path.stat().st_mtime_ns >= floor),
            key=lambda path: path.stat().st_mtime_ns, reverse=True)
    except OSError:
        return configured
    for path in written:
        try:
            parse_character_sheet(path.read_bytes())
        except (OSError, ValueError, KeyError, TypeError, CharacterSheetUnavailable):
            continue
        return path
    return configured


class LegacyCalibrationDebtError(RuntimeError):
    """Manual recovery is required before attaching an old stripped session."""


def legacy_calibration_file_debt(path: Path | None) -> tuple[str, ...]:
    """Physical strip debt recorded in the persisted calibration file.

    Never raises: an unreadable or absent file owes nothing.
    """
    if path is None:
        return ()
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ()
    if isinstance(data, dict) and data.get("redress_obligation"):
        return ("redress_obligation",)
    return ()


def refuse_legacy_calibration_debt(state, path: Path | None = None):
    """Startup only: refuse to attach to a session that still owes stripped gear.

    The CLI calls this once while configuring a fresh policy.  Decisions,
    response dispatch and checkpoint restores never call it: a restored
    checkpoint's strip state is dropped by the shared upgrade instead.
    """
    names = [name for name in (
        "_calibration_phase", "_calibration_suspended_phase",
        "_calibration_stripped_unrestored", "_calibration_restore_signatures",
        "_calibration_restore_items", "_calibration_restore_move_identities",
        "_calibration_restore_item_ids", "_calibration_session_target",
    ) if state.get(name)]
    names.extend(legacy_calibration_file_debt(path))
    if names:
        raise LegacyCalibrationDebtError("legacy-calibration-debt:" + ",".join(names)
                                         + "; manual equipment/supply recovery required")


class CalibrationMixin:
    def _prepare_character_sheet_dump(self):
        import time
        path = self._character_dump_path
        self._calibration_dump_prepared = {"baseline": None, "started_ns": time.time_ns()}
        if path is None:
            return
        try:
            import hashlib
            raw = path.read_bytes()
            baseline = (path.stat().st_mtime_ns, hashlib.sha256(raw).hexdigest())
        except OSError:
            baseline = None
        self._calibration_dump_prepared["baseline"] = baseline

    def _consume_equipped_character_sheet(self, character, envelope):
        """Hold the correlated C response until its posted dump completes.

        The game emits the character JSON on entering ``C``, before it accepts
        ``f`` and writes the dump file (``cmd-draw.cpp``), so the file cannot be
        read here.  The response and its request are retained and read once,
        at the posted operation's completion boundary: the next decision
        (``_complete_character_dump``).
        """
        pending = self._calibration_dump_pending
        if pending is None or envelope is None or self._character_dump_path is None:
            return
        self._calibration_dump_response = (pending, character, dict(envelope))

    def _complete_character_dump(self, board=None):
        """Read and validate the stable dump once after the posted macro ended.

        ``board`` is the decision board that follows the C macro.  The
        retained C response is a protocol-3 ``character`` snapshot, which is
        not a board (``parse_snapshot`` rejects it), so the equipment and
        player facts come from that board (live 2026-10-02 14:48-15:00 crash).
        """
        retained = self._calibration_dump_response
        if retained is None:
            return
        pending, character, envelope = retained
        self._calibration_dump_response = None
        if self._calibration_dump_pending is pending:
            self._calibration_dump_pending = None
        self._publish_character_dump(pending, character, envelope, board)

    def _publish_character_dump(self, pending, character, envelope, board=None):
        from hengbot.character_sheet import (CharacterSheetUnavailable, parse_character_sheet,
                                            derive_equipped_calibration)
        from hengbot.model import parse_snapshot
        from hengbot.protocol import ProtocolSchemaError, snapshot_protocol_version
        from hengbot.warrior_optimization import save_character_calibration
        read_at = None if board is None else self._calibration_inputs(board, envelope)
        try:
            if pending.get("started_ns") is None:
                raise CharacterSheetUnavailable("unprepared-character-dump")
            dump = written_character_dump(Path(self._character_dump_path), pending["started_ns"])
            before = dump.stat().st_mtime_ns
            raw = dump.read_bytes()
            sheet = parse_character_sheet(raw)
            current = (dump.stat().st_mtime_ns, sheet.content_hash)
            if before != current[0]:
                raise CharacterSheetUnavailable("dump-file-changing")
            # A file system timestamp can trail the clock read at preparation
            # by a coarse tick; an unchanged baseline is the primary proof.
            if (pending["baseline"] == current
                    or current[0] < pending["started_ns"] - DUMP_MTIME_TOLERANCE_NS):
                raise CharacterSheetUnavailable("stale-dump-file")
            sequence = envelope.get("sequence", envelope.get("seq"))
            if sequence is None or (pending["sequence"] is not None
                                    and int(sequence) <= int(pending["sequence"])):
                raise CharacterSheetUnavailable("uncorrelated-character-response")
            # choose_key completes the dump before it fills the protocol-3
            # ~f skill_exp into its board, so fill it here as well (live
            # 2026-10-02: the raw board made every dump skill-exp-unknown).
            snapshot = self._with_cached_skill_exp(
                board if board is not None
                else parse_snapshot(envelope, self._monrace_knowledge))
            bars = envelope.get("player", {}).get("status_bar", [])
            if "status_bar" not in envelope.get("player", {}):
                raise CharacterSheetUnavailable("timed-effect-observation-missing")
            effects = frozenset(row["key"] for row in bars)
            calibration = derive_equipped_calibration(
                sheet, snapshot, character, effects=effects, sequence=sequence,
                protocol_version=snapshot_protocol_version(envelope),
                session_id=self._calibration_session_id,
            )
        except (OSError, ValueError, KeyError, TypeError, ProtocolSchemaError) as exc:
            self._character_calibration = None
            reason = (str(exc) if isinstance(exc, CharacterSheetUnavailable) else
                      "dump-unreadable:" + type(exc).__name__ if isinstance(exc, OSError) else
                      "character-response-unavailable:" + type(exc).__name__)
            self._calibration_unavailable_reason = reason
            self._calibration_rejection = (pending, reason)
            self._calibration_answered_board = read_at
            equipment_target.invalidate_loadout_search(self)
            return
        self._calibration_answered_board = read_at
        previous = self._character_calibration
        self._character_calibration = calibration
        self._character_calibration_loaded = True
        self._calibration_unavailable_reason = None
        self._calibration_rejection = None
        if not same_calibration_constants(previous, calibration):
            # The optimizer memo's signature leaves the calibration out: only
            # new constants drop it.  The periodic dump re-derives the same
            # ones every few dozen decisions, and dropping the memo there
            # re-ran the whole search (n1-b life-368 2026-11-11, decisions
            # 18166 and 18206, 30 s each on the viewing server).
            equipment_target.invalidate_loadout_search(self)
        self._confirmed_loadout = None
        self._confirmed_loadout_loaded = True
        if self._character_calibration_path is not None:
            save_character_calibration(self._character_calibration_path, calibration)

    def _validated_character_calibration(self, snapshot: Snapshot) -> CharacterCalibration | None:
        if not self._character_calibration_loaded:
            if self._character_calibration is None and self._character_calibration_path is not None:
                value = load_character_calibration(self._character_calibration_path)
                # An old strip record is comparison evidence, never v2 input.
                self._character_calibration = (value if value and value.schema_version == 2
                                               and value.session_id == self._calibration_session_id else None)
            self._character_calibration_loaded = True
        calibration = self._character_calibration
        if calibration is None:
            return None
        if calibration.intrinsic_capabilities:
            # Preserve capabilities without fabricating TR IDs. This initial
            # evaluator envelope does not model nether immunity yet.
            self._calibration_unavailable_reason = "unsupported-intrinsic-capability:" + ",".join(
                sorted(calibration.intrinsic_capabilities))
            return None
        reason = calibration.stale_reason(snapshot.player, self._current_pinned_identities(snapshot),
                                          mutation_signature=self._mutation_signature)
        # The displayed stats and max HP are the worn board's.  A projected
        # loadout (``_transaction_retain_identities`` takes the displaced
        # slots off a copy of the board) keeps them, so comparing them with
        # its gear proves nothing about the character, and dropping the
        # calibration there re-posted the dump every decision while the
        # dump's board re-derived it (n1-a life-502 2026-11-09, 12x C-f).
        observed = getattr(self, "_calibration_observed_equipment", None)
        board = observed is None or tuple(snapshot.equipment) == observed
        if not board:
            return calibration if reason is None else None
        if reason is None and calibration.schema_version == 2:
            from hengbot.warrior_equipment_evaluator import modify_stat_value
            from hengbot.character_sheet import temporary_bonuses, CharacterSheetUnavailable
            from hengbot.warrior_loadout_evaluator import constitution_hp_bonus
            effects = frozenset(snapshot.player.status_bar or ())
            hp_bonus = 0
            try:
                hp_bonus, _ = temporary_bonuses(effects)
            except CharacterSheetUnavailable as exc:
                reason = str(exc)
            for index in (0, 3, 4):
                equipment = sum(item.pval for item in snapshot.equipment if index in item.known_flags)
                predicted = modify_stat_value(calibration.natural_stats[index],
                                             calibration.intrinsic_adjustments[index] + equipment
                                             + (4 if "tsuyoshi" in effects and index in (0, 4) else 0))
                shown = snapshot.player.stat_use[index]
                if (predicted < 238 if shown >= 238 else predicted != shown):
                    reason = "visible-current-changed"
                    break
            else:
                # The calibration's own HP inverse, forward: a max-HP reroll
                # (new-life potion, polymorph, chaos) changes nothing else.
                # ``predicted`` is the CON (index 4) the loop ended on.
                if reason is None and (calibration.base_hp
                                       + constitution_hp_bonus(predicted, snapshot.player.level)
                                       + hp_bonus != snapshot.player.max_hp):
                    reason = "visible-max-hp-changed"
        if reason is not None:
            self._character_calibration = None
            self._calibration_unavailable_reason = reason
            equipment_target.invalidate_loadout_search(self)
            if not self._calibration_dump_answered(snapshot):
                # The character changed since the last dump: that dump's answer is spent, whatever
                # board comes back later.
                self._calibration_answered_board = None
                self.request_character_dump()
            return None
        return calibration

    def _calibration_inputs(self, snapshot: Snapshot, envelope: dict | None = None) -> tuple:
        """What a dump's calibration (character_sheet ``derive_equipped_calibration``) is derived
        from or refused for, off the board: the same inputs give the same answer.  HP, gold,
        position and turn are none of them.  ``envelope``: the C response the dump was read with,
        whose timed effects the derivation reads instead of the board's."""
        from hengbot.equipment_optimizer import equipment_identity
        player = self.with_known_skill_exp(snapshot).player
        effects = (player.status_bar or () if envelope is None else
                   [row["key"] for row in envelope.get("player", {}).get("status_bar") or ()])
        return (
            player.race_id, player.class_id, player.personality_id, player.mimic_form, player.level,
            player.max_hp, player.ac, player.printed_stat_cur_key, tuple(player.stat_use),
            player.shield_skill, self._mutation_signature, tuple(sorted(effects)),
            tuple((item.slot, item.known, item.is_cursed, equipment_identity(item))
                  for item in snapshot.equipment),
        )

    def _calibration_dump_answered(self, snapshot: Snapshot) -> bool:
        """Whether the last dump was read with this board's inputs (``_calibration_inputs``), so
        another one gives the answer already held: the one bound on the requests the calibration
        makes for itself.  The cadence (cli CharacterDumpCadence) asks regardless.

        n1-a life-550 (2026-12-27 14:22:24-14:22:29, back from Angband 99F with the ring of Speed
        and the amulet of Intelligence it wore forgotten): every dump was refused as
        ``equipment-stat-modifiers-unknown`` and the finale's check step asked again on the same
        board, 12 dumps at game turn 24958278 in place of the walk to the Home whose staff
        identifies them, until loop-detected."""
        answered = getattr(self, "_calibration_answered_board", None)
        return answered is not None and answered == self._calibration_inputs(snapshot)

    def _calibration_reask_after_timed_effect(self, snapshot: Snapshot) -> None:
        """A dump refused for a timed effect is asked again once the board shows none
        (``_calibration_acquisition``: requested only when the bar holds no effect the sheet
        cannot subtract and no dump is on the way).

        The cadence's dump (every 1800 s) was the only other asker, and the finale preparation
        asked only for itself: n1-a life-550 (2026-12-21 11:44:40-11:44:49, back from Angband 94F
        without its only confusion resistance) kept ``unknown-timed-effect:resist_acid,...`` from a
        dump refused in the dungeon (compose_skipped 49 times since 09:48), the town search answered
        ``calibration-required`` on an empty status bar and searched nothing, and the depth gate
        stopped the visit on ``depth-gate:destination-94:missing-resist_conf``."""
        if (self._character_calibration is None
                and (self._calibration_unavailable_reason or "").startswith(TIMED_EFFECT_REFUSAL)):
            self._calibration_acquisition(snapshot)

    def _calibration_acquisition(self, snapshot: Snapshot) -> str | None:
        """The calibration's next step for a reader that cannot go on without it (finale_prep's
        check step, whose search policy_equipment answers ``calibration-required`` without one).

        None when the calibration is held or its dump is on the way (requested, posted or
        answered and not yet read): the periodic dump key takes the next safe filler.  Else the
        dump is requested here (None), or the reason no dump answers it now:

        * ``timed-effect:<effects>``: the board shows a timed effect the sheet cannot subtract
          (character_sheet ``temporary_bonuses``), so a dump now is refused as
          ``unknown-timed-effect`` (the effect runs out with game time);
        * ``calibration-refused:<why>``: the last dump was read at this very board and gave none
          (``_calibration_dump_answered``); the next change of what it reads (a worn piece
          identified or changed, a stat, the maximum HP, an effect) lets the next call ask;
        * ``calibration-unacquirable:<why>``: no dump file is configured, or the held calibration carries an
          intrinsic capability the evaluator does not model.

        The cadence's dump (cli CharacterDumpCadence, every 1800 s) was the only other source: n1-c
        life-235 (2026-12-11 23:05:00, back from 99F with the Potions of Resistance's timed
        resistances on the board) spent it on a dump refused as
        ``unknown-timed-effect:resist_acid,resist_elec,resist_fire,resist_pois``; the effects ran out
        within the visit, nothing asked again, and the check step waited for a search that never
        ran until town:blocked:repetition (23:06:05)."""
        from hengbot.character_sheet import CharacterSheetUnavailable, temporary_bonuses
        calibration = self._character_calibration
        if calibration is not None:
            if calibration.intrinsic_capabilities:
                return UNACQUIRABLE + "unsupported-intrinsic-capability"
            return None
        if self._character_dump_path is None:
            return UNACQUIRABLE + "no-dump-file"
        if (self._periodic_dump_requested or self._calibration_dump_pending is not None
                or self._calibration_dump_response is not None):
            return None
        try:
            temporary_bonuses(frozenset(snapshot.player.status_bar or ()))
        except CharacterSheetUnavailable as exc:
            return "timed-effect:" + str(exc).rpartition(":")[2]
        if self._calibration_dump_answered(snapshot):
            return ANSWERED + str(self._calibration_unavailable_reason)
        self.request_character_dump()
        return None

    def _home_stat_restore_candidate(
        self, snapshot: Snapshot
    ) -> InventoryItem | None:
        """Return a currently addressable Home potion for a drained stat."""
        if (
            not self._home_knowledge_current
            or not self._home_available_for_probe(snapshot)
        ):
            return None
        addressable = self._home_knowledge_items[
            : self._home_knowledge_valid_before
        ]
        for stat in snapshot.player.drained_stats:
            sval = RESTORE_POTION_SVAL_BY_STAT.get(stat)
            candidate = next(
                (
                    item
                    for item in addressable
                    if item.is_potion
                    and item.aware
                    and item.sval == sval
                    and item.count > 0
                    and self._item_signature(item) not in self._deferred_home_items
                ),
                None,
            )
            if candidate is not None:
                return candidate
        return None


    def _queue_home_stat_restore(self, snapshot: Snapshot) -> None:
        """Give an addressable Home restore potion to the existing executor."""
        if (
            self._home_pending_item is not None
            or self._home_atomic_withdraw_pending is not None
        ):
            return
        candidate = self._home_stat_restore_candidate(snapshot)
        if candidate is None:
            return
        signature = self._item_signature(candidate)
        self._home_pending_item = signature
        self._requeue_home_withdrawal(signature)
        self._home_pending_quantity = 1
        self._home_pending_quantities[signature] = 1
        self._home_withdrawal_queued = True
