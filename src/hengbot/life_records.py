"""The life's own records: a rolling summary, the last decisions and the terminal record.

Record only: nothing here is read on the decision path, and no key depends on it.

Why (supervisor 2026-12-01, the owner's request to raise the Magic-Eater's win rate and time
efficiency): a measurement of 21 finished lives could not answer the questions that decide the next
fixes from what is kept.  The decision log rotates at 134 MB x 8 and holds about 2.5 hours; the
soak runner's heartbeats (linux_soak.py ``log("heartbeat")``) carry only the level, depth, dungeon
and game turn.  Unknown were: the HP of the winners on first entering 80F, which gate row held a
character at 49F or at 95F for 16 hours, the last decisions before a death, the round trips and the
dive lengths per depth band.

Three files beside the decision log (the life's ``jsonlog/``):

- ``life-summary.json`` (``SUMMARY_FILE``): per depth band (``BANDS``) the decisions, game turns,
  wall-clock seconds, floor arrivals, experience gained and kill lines; the first entry into each
  band (time, level, HP, permanent speed); the Word of Recall reads by the reason of the decision
  that read them; the town visits; the *Destruction* uses and how they ended; the process starts
  and exits; the Angband 50F+ exposure and its dangerous boards by speed and level
  (``deep_exposure``, its own module).  Its ``current`` block is the heartbeat's enrichment: HP, speeds, gold, the unmet rows
  of the next floor's depth gate, the alternate dungeon and its lease, the finale's unmet rows,
  and the decisions' wall time of the last 30 minutes, town and dungeon apart (``decision_ms``,
  decision_time_window).
  Rewritten atomically every ``interval`` seconds of decisions (cli passes the game save's period,
  ``DUMP_INTERVAL_SECONDS``) and at exit; a new process reloads it (``restore``).
- ``last-decisions.jsonl`` (``RING_FILE``): the last ``RING_ROWS`` decisions in a compact row,
  rewritten at the same moments, so they outlive the big log's rotation and a killed process.
- ``life-end.json`` (``END_FILE``): written once, on the death (cli ``incident_stop``
  ``player-death``) or the victory (the game's message, monster-death.cpp:314), with the last
  ``END_TIMELINE_ROWS`` decisions' HP and a copy of the summary.
- ``finale-fights.jsonl`` (finale_fight_record ``FILE``): one line per fight on Angband 99F/100F
  (supervisor 2026-12-05, the melee finale design's stage S0), appended when the fight ends;
  the open fight is kept in the summary (``finale_fights``).
- ``arrivals.jsonl`` (arrival_record ``FILE``): one line per arrival on a 50F+ floor of any
  dungeon, appended when the floor is left; the open floor is kept in the summary (``arrivals``).
  A floor left by Recall also names the return's trigger and the Recall's reader (``rt`` /
  ``rd``, supervisor 2026-12-14).  The build (``b``) and the floor's counters of an 80F+
  decision change (deep_floor_tally: wall seconds, powered casts, steps over walked cells, rings
  and amulets, good droppers; its open state is the summary's ``floor_tally``) are on the line
  since 2026-12-15 (owner 「80F以降の判断の更新は効果を測定できるようにして」), and every line is
  copied to the slot's ``deep-metrics/`` (deep_metrics_copy), which outlives the life.
  ``speed-items.jsonl`` (speed_item_record ``FILE``): one line per change of the speed items held;
  the last held set is kept in the summary (``speed_items``).  ``gate-holds.jsonl``
  (gate_hold_record ``FILE``, 2026-12-20): one line per hold by the max HP row of 80F (and the
  exception's pass); the open hold is kept in the summary (``gate_holds``).  The town visits' time by reason
  family, the finale's supply wait and the Restore Mana bought per visit are the summary's
  ``town_time`` (town_visit_record).  Supervisor 2026-12-10, the late-game measurement.  A failure
  of these three is counted (``record_errors``) and never stops the others.

*Destruction* (``destruction``): ``uses`` the decisions that used it (destruction_use's
``Memory.pending``); ``landed`` the flash on a later board of the floor; ``failed`` a later game
turn on the floor without the flash -- an overstatement (a 151-decision sample: 5 real failures
against the counter's ~30%), since a use whose flash was not on the next board (a prompt, the
board after the messages were read) counts there too; ``cast_failed`` (2026-12-10) the game's
failure message itself (destruction_use ``CAST_FAILED``) on a board while the use is unsettled,
the true failures; ``unsettled`` the floor left before either.

Every update is O(1) per decision (counters and a bounded ring); every table is bounded
(``REASON_CAP`` reasons per table, six bands, ``RING_ROWS`` rows).
"""
from __future__ import annotations

import json
import os
import re
import time
from collections import deque
from pathlib import Path

from hengbot.arrival_record import Arrivals, pickups
from hengbot.decision_time_window import DecisionTimeWindow
from hengbot.deep_exposure import DeepExposure
from hengbot.deep_floor_tally import FloorTally
from hengbot.finale_fight_record import FinaleFights
from hengbot.gate_hold_record import GateHolds
from hengbot.speed_item_record import SpeedItems
from hengbot.staff_loss_record import StaffLosses
from hengbot.town_visit_record import TownTime
from hengbot.game_messages import KILL_LINES, KILL_LINES_EN, shows

PATH = "_life_summary_path"   # policy attribute: life-summary.json (cli: beside the decision log)
STATE = "_life_summary"       # policy attribute: the LifeSummary

SUMMARY_FILE = "life-summary.json"
RING_FILE = "last-decisions.jsonl"
END_FILE = "life-end.json"
VERSION = 1

# The depth bands of the 2026-12-01 measurement (.scratch-me-winrate-1201 lives.py ``band``):
# (deepest level of the band, name); a board in town or on the surface is "town".
TOWN = "town"
BANDS = ((29, "1-29"), (49, "30-49"), (79, "50-79"), (98, "80-98"), (None, "99-100"))
BAND_NAMES = (TOWN,) + tuple(name for _deepest, name in BANDS)

# The supervisor's order 2026-12-01: the last 300 decisions survive the rotation, the terminal
# record carries the last 50.
RING_ROWS = 300
END_TIMELINE_ROWS = 50
# linux_soak.py counts a gap of over 300 s between its ticks as a suspended runner, not as bot
# time; a longer gap between two decisions is not counted as wall-clock time either.
WALL_GAP_CAP_SECONDS = 300
# The reason tables (recall reads, exits) keep this many names; the rest are counted as OTHER.
REASON_CAP = 64
OTHER = "(other)"
KEY_CHARS = 40
REASON_CHARS = 120
# The death's last messages kept in life-end.json.
END_MESSAGES = 12
# monster-death.cpp:314 (the final quest's kill): msg_print(_("あなたはゲームをコンプリートしました。",
# "You have won the game!")).
WIN_MESSAGES = ("あなたはゲームをコンプリートしました。", "You have won the game!")


def band_of(snapshot) -> str:
    """The depth band of ``snapshot``: TOWN on a town or surface board, else by the level."""
    depth = snapshot.dungeon_level
    if snapshot.in_town or depth <= 0:
        return TOWN
    for deepest, name in BANDS:
        if deepest is None or depth <= deepest:
            return name
    return BANDS[-1][1]


def _band_row() -> dict:
    return {"decisions": 0, "game_turns": 0, "wall_seconds": 0.0, "arrivals": 0,
            "exp": 0, "kills": 0}


def _count(table: dict, name: str, times: int = 1) -> None:
    if name not in table and len(table) >= REASON_CAP:
        name = OTHER
    table[name] = table.get(name, 0) + times


def kill_lines(messages) -> int:
    """The kill lines among ``messages`` (game_messages: the player's kill and the died message),
    a repeated line's ``<xN>`` counted N times."""
    from hengbot.game_messages import killed as _killed  # the one parser of a kill line
    total = 0
    for message in messages:
        killed = _killed(message)
        if killed is not None:
            total += killed[1]
    return total


# The Staff of *Destruction* ledger of the life (owner 2026-12-01 「破壊の杖を何本失ったか数えて」):
# the game's lines naming the staff -- bought (store-purchase.cpp 「…を $Nで購入しました。」), picked
# up, destroyed in the pack by fire or acid (inventory-damage.cpp:66 「…が壊れてしまった！」),
# sold (「…を $Nで売却しました。」), stolen (monster-eating.cpp:145 「…を盗まれた！」).  A line counts
# the staves it names (「N本の」, a stack's 「一個」 one).  Each count is per line, as the game
# prints it; n1-a life-546's ledger was counted from these lines by hand.
STAFF_NAMES = ("*破壊*の杖", "Staff of *Destruction*", "Staves of *Destruction*")
STAFF_COUNTS = ("bought", "bought_gold", "picked", "destroyed", "sold", "sold_gold", "stolen")
_STAFF_LINES = (("bought", ("購入しました", "You bought")), ("sold", ("売却しました", "You sold")),
                ("destroyed", ("壊れてしまった", "destroyed!")), ("stolen", ("盗まれた", "stolen!")),
                ("picked", ("を拾った",)))
_GOLD = re.compile(r"\$\s?(\d+)")
_UNITS = re.compile(r"(\d+)本の")
_STACK = re.compile(r"\((\d+)x ")


def count_staff_lines(table: dict, messages) -> None:
    """Add the staff lines of ``messages`` (one board's) to ``table`` (``STAFF_COUNTS``)."""
    for message in messages:
        if not any(name in message for name in STAFF_NAMES):
            continue
        for name, marks in _STAFF_LINES:
            if any(mark in message for mark in marks):
                units = _UNITS.search(message)
                if name == "destroyed":
                    # 「全部」 the whole stack (its 「(Nx …)」), else one (「一個」, 「何個か」 at least one).
                    units = _STACK.search(message) if ("全部" in message or "All of" in message) else None
                table[name] += int(units.group(1)) if units else 1
                gold = _GOLD.search(message)
                if gold and name in ("bought", "sold"):
                    table[name + "_gold"] += int(gold.group(1))
                break


def _iso(now: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(now))


class LifeSummary:
    """The counters of one life (persisted) and the last board's facts (this process only)."""

    def __init__(self) -> None:
        self.bands = {name: _band_row() for name in BAND_NAMES}
        self.first_entry: dict = {}
        self.recall_reads = {"up": {}, "down": {}}
        self.town_visits = 0
        self.destruction = {"uses": 0, "landed": 0, "failed": 0, "unsettled": 0,
                            "cast_failed": 0}
        self.staff = {name: 0 for name in STAFF_COUNTS}
        self.staff_losses = StaffLosses()
        self.process_starts = 0
        self.exits: dict = {}
        self.last_exit: dict | None = None
        self.ended: dict | None = None
        self.current: dict = {}
        self.deep = DeepExposure()
        self.finale = FinaleFights()
        self.arrivals = Arrivals()
        self.floor_tally = FloorTally()
        self.speed_items = SpeedItems()
        self.gate_holds = GateHolds()
        self.town_time = TownTime()
        self.record_errors: dict = {}
        self.ring: deque = deque(maxlen=RING_ROWS)
        # This process only.
        self.last: dict | None = None
        self.last_board: tuple | None = None
        self.last_messages: tuple = ()
        self.outstanding: tuple | None = None
        self.seen_pending: tuple | None = None
        self.failed_seen: tuple | None = None
        self.next_flush = 0.0
        self.decision_times = DecisionTimeWindow()

    def __setstate__(self, state: dict) -> None:
        """A summary pickled before the window existed (a recorded policy) gets an empty one;
        a running bot builds its summary in ``restore`` and never unpickles it."""
        self.__dict__.update(state)
        if "decision_times" not in state:
            self.decision_times = DecisionTimeWindow()
        if "gate_holds" not in state:
            self.gate_holds = GateHolds()

    # -- the persisted part -------------------------------------------------------------------
    def as_record(self) -> dict:
        return {"version": VERSION, "bands": self.bands, "first_entry": self.first_entry,
                "recall_reads": self.recall_reads, "town_visits": self.town_visits,
                "destruction": self.destruction, "destruction_staff": self.staff,
                "destruction_staff_losses": self.staff_losses.as_record(),
                "process_starts": self.process_starts,
                "exits": self.exits, "last_exit": self.last_exit, "ended": self.ended,
                "current": self.current, "deep_exposure": self.deep.as_record(),
                "finale_fights": self.finale.as_record(),
                "arrivals": self.arrivals.as_record(), "speed_items": self.speed_items.as_record(),
                "gate_holds": self.gate_holds.as_record(),
                "town_time": self.town_time.as_record(), "record_errors": self.record_errors,
                "floor_tally": self.floor_tally.as_record()}

    @classmethod
    def from_record(cls, stored: dict) -> "LifeSummary":
        life = cls()
        if int(stored.get("version", 0)) != VERSION:
            return life
        for name, row in (stored.get("bands") or {}).items():
            if name in life.bands:
                life.bands[name].update({key: row[key] for key in life.bands[name] if key in row})
        life.first_entry = dict(stored.get("first_entry") or {})
        for side in life.recall_reads:
            life.recall_reads[side] = dict((stored.get("recall_reads") or {}).get(side) or {})
        life.town_visits = int(stored.get("town_visits", 0))
        life.destruction.update(stored.get("destruction") or {})
        life.staff.update({key: int(value) for key, value in
                           (stored.get("destruction_staff") or {}).items() if key in life.staff})
        life.staff_losses = StaffLosses.from_record(stored.get("destruction_staff_losses"))
        life.process_starts = int(stored.get("process_starts", 0))
        life.exits = dict(stored.get("exits") or {})
        life.last_exit = stored.get("last_exit")
        life.ended = stored.get("ended")
        life.current = dict(stored.get("current") or {})
        life.deep = DeepExposure.from_record(stored.get("deep_exposure"))
        life.finale = FinaleFights.from_record(stored.get("finale_fights"))
        life.arrivals = Arrivals.from_record(stored.get("arrivals"))
        life.speed_items = SpeedItems.from_record(stored.get("speed_items"))
        life.gate_holds = GateHolds.from_record(stored.get("gate_holds"))
        life.town_time = TownTime.from_record(stored.get("town_time"))
        life.floor_tally = FloorTally.from_record(stored.get("floor_tally"))
        life.record_errors = {str(name): int(count) for name, count in
                              (stored.get("record_errors") or {}).items()}
        return life

    # -- one decision -------------------------------------------------------------------------
    def note(self, policy, snapshot, key: str, reason: str, facts: dict | None, now: float) -> None:
        band = band_of(snapshot)
        here = self.bands[band]
        player = snapshot.player
        messages = tuple(snapshot.messages)
        board = (snapshot.turn, snapshot.floor_key, messages)
        # The same board decided again (a repeated decision on one board) counts its lines once.
        fresh = board != self.last_board
        self.last_board = board
        if messages:
            self.last_messages = messages
        here["decisions"] += 1
        last = self.last
        if last is not None:
            before = self.bands[last["band"]]
            turns = snapshot.turn - last["turn"]
            if turns > 0:
                before["game_turns"] += turns
            wall = now - last["wall"]
            if 0 < wall <= WALL_GAP_CAP_SECONDS:
                before["wall_seconds"] = round(before["wall_seconds"] + wall, 3)
            gained = player.exp - last["exp"]
            if gained > 0:
                before["exp"] += gained
            if snapshot.floor_key != last["floor"]:
                if band != TOWN:
                    here["arrivals"] += 1
                elif not last["in_town"] and snapshot.in_town:
                    self.town_visits += 1
            if player.recalling and not last["recalling"]:
                _count(self.recall_reads["down" if last["in_town"] else "up"], last["reason"])
        if fresh:
            here["kills"] += kill_lines(messages)
        if band not in self.first_entry:
            from hengbot.speed_valuation import permanent_player_speed
            self.first_entry[band] = {
                "time": _iso(now), "turn": snapshot.turn, "level": player.level,
                "hp": player.hp, "max_hp": player.max_hp,
                "speed_permanent": permanent_player_speed(snapshot)}
        if fresh:
            self._settle_destruction(policy, snapshot)
            count_staff_lines(self.staff, messages)
        self.last = {"band": band, "turn": snapshot.turn, "wall": now, "exp": player.exp,
                     "floor": snapshot.floor_key, "in_town": snapshot.in_town,
                     "recalling": player.recalling, "reason": str(reason)[:REASON_CHARS]}
        self.ring.append(_ring_row(snapshot, key, reason, facts, now))
        self.deep.note(snapshot, reason, facts)
        self.finale.note(policy, snapshot, reason, fresh, key)
        self._guarded("arrivals", self.arrivals.note, snapshot, key, reason, facts, now, fresh)
        self._guarded("arrivals", self.arrivals.note_return, policy, snapshot, reason)
        self._guarded("floor_tally", self.floor_tally.tally_board, policy, snapshot, fresh, now,
                      self.arrivals, pickups(messages) if fresh else 0)
        self._guarded("arrivals", self._note_hunted, policy, snapshot)
        self._guarded("arrivals", self._note_loot, policy, snapshot, reason, fresh)
        self._guarded("speed_items", self.speed_items.note, snapshot, now)
        self._guarded("gate_holds", self.gate_holds.note, policy, snapshot, now)
        self._guarded("staff_losses", self.staff_losses.note, snapshot, key, reason, now)
        self._guarded("town_time", self.town_time.note, policy, snapshot, reason, now,
                      WALL_GAP_CAP_SECONDS)

    def _note_hunted(self, policy, snapshot) -> None:
        """The open floor's hunted items (hunted_fetch ``report``) into its arrival line."""
        from hengbot import hunted_fetch  # read only: the record never steers a decision
        self.arrivals.note_hunted(hunted_fetch.report(policy, snapshot))
        from hengbot import drop_seek  # read only, as above
        self.arrivals.note_drop_seek(drop_seek.seek_report(policy, snapshot))
        from hengbot import dropper_spare  # read only, as above
        self.arrivals.note_dropper_spare(dropper_spare.report(policy, snapshot))

    def _guarded(self, name: str, call, *args) -> None:
        """The 2026-12-10 records: a failure is counted, never raised into the decision writer."""
        try:
            call(*args)
        except Exception:  # noqa: BLE001 -- a record never stops the decision writer
            self.record_errors[name] = self.record_errors.get(name, 0) + 1

    def _settle_destruction(self, policy, snapshot) -> None:
        """Count a *Destruction* use (destruction_use's ``Memory.pending``, set by the decision
        that used it) and how it ended on the next board, as destruction_use.observe reads it:
        the flash (``FLASH``) landed it, a later turn on the same floor without it failed it."""
        from hengbot import destruction_use
        outstanding = self.outstanding
        if outstanding is not None:
            floor, turn = outstanding[0], outstanding[1]
            if (outstanding is not self.failed_seen
                    and shows(snapshot.messages, destruction_use.CAST_FAILED)):
                self.destruction["cast_failed"] = self.destruction.get("cast_failed", 0) + 1
                self.failed_seen = outstanding  # one failure per use
            if snapshot.floor_key != floor:
                self.destruction["unsettled"] += 1
                self.outstanding = None
                self._guarded("arrivals", self.arrivals.settle_circle, snapshot, False)
            elif shows(snapshot.messages, destruction_use.FLASH):
                self.destruction["landed"] += 1
                self.outstanding = None
                self._guarded("arrivals", self.arrivals.settle_circle, snapshot, True)
            elif snapshot.turn != turn:
                self.destruction["failed"] += 1
                self.outstanding = None
                self._guarded("arrivals", self.arrivals.settle_circle, snapshot, False)

    def _note_loot(self, policy, snapshot, reason: str, fresh: bool) -> None:
        """The arrival line's item tally (arrival_record ``note_loot``), from destruction_loot's
        record of the deferred use (``record``)."""
        from hengbot import destruction_loot
        record = destruction_loot.record(policy, snapshot) or {}
        deferred_pick = (reason == destruction_loot.PICKUP_REASON
                         and record.get("deferred") == snapshot.turn)
        self.arrivals.note_loot(snapshot, fresh, deferred_pick, record.get("cancel_turn"))

    def note_use(self, policy, snapshot=None) -> None:
        """After the decision: a new ``Memory.pending`` is a use this decision made; with
        ``snapshot`` (its board) the piles in its sure radius await the flash (arrival_record
        ``note_circle``)."""
        from hengbot import destruction_use
        memory = getattr(policy, destruction_use.MEMORY, None)
        pending = getattr(memory, "pending", None)
        if pending is not None and pending != self.seen_pending:
            self.destruction["uses"] += 1
            self.finale.note_destruction()
            self._guarded("arrivals", self.arrivals.note_destruction)
            self._guarded("floor_tally", self.floor_tally.tally_cast, policy, pending,
                          self.arrivals)
            if snapshot is not None:
                radius = (destruction_use.POWERED_RADIUS if getattr(memory, "powerful", False)
                          else destruction_use.GUARANTEED_RADIUS)
                self._guarded("arrivals", self.arrivals.note_circle, snapshot, pending[2], radius)
            self.outstanding = pending
        self.seen_pending = pending


def _ring_row(snapshot, key: str, reason: str, facts: dict | None, now: float) -> dict:
    player = snapshot.player
    row = {"w": int(now), "t": snapshot.turn, "f": list(snapshot.floor_key),
           "p": [player.position.y, player.position.x], "hp": player.hp, "mhp": player.max_hp,
           "r": str(reason)[:REASON_CHARS], "k": str(key)[:KEY_CHARS],
           "v": sum(1 for monster in snapshot.visible_monsters if monster.hostile),
           "s": len(snapshot.detected_monsters)}
    tiers = (facts or {}).get("threat_tiers") or {}
    if tiers.get("tier") is not None:
        row["tier"] = tiers["tier"]
    if tiers.get("instant_death"):
        row["id"] = True
    return row


# -- the policy's entry points (cli) ------------------------------------------------------------

def state(policy) -> LifeSummary | None:
    return getattr(policy, STATE, None)


def observe(policy, snapshot, key: str, reason: str, facts: dict | None, now: float,
            interval: float, timing: dict | None = None) -> bool:
    """One written decision.  True when the records are due to be written (every ``interval``
    seconds); the caller then computes ``current`` and calls ``flush``.  ``timing`` is the
    decision log row's (decision_time_window)."""
    if getattr(policy, PATH, None) is None:
        return False
    life = state(policy)
    if life is None:
        life = LifeSummary()
        setattr(policy, STATE, life)
    life.decision_times.note(now, snapshot.in_town, timing)
    life.note(policy, snapshot, key, reason, facts, now)
    life.note_use(policy, snapshot)
    life.finale.write(getattr(policy, PATH))
    life.arrivals.write(getattr(policy, PATH))
    life.speed_items.write(getattr(policy, PATH))
    life.gate_holds.write(getattr(policy, PATH))
    if life.ended is None and shows(snapshot.messages, WIN_MESSAGES):
        write_end(policy, snapshot, "winner", now)
    if now >= life.next_flush:
        life.next_flush = now + max(1.0, float(interval))
        return True
    return False


def current(policy, snapshot, now: float) -> dict:
    """The heartbeat's enrichment on ``snapshot``, read from the answers the decisions use:
    the next floor's unmet depth-gate rows (``_missing_required_abilities``, the stairs' and the
    no-depth-progress count's answer through ``_descent_ability_refused``), the alternate dungeon
    and its lease (alternate_lease), and the finale's unmet rows (angband_finale's readiness of
    the last town board, ``Memory.report``) for a character that has one (angband_finale
    ``has_report``: the preparation started, or the melee or Mana Storm finale reported).
    cli calls it inside its observer scope."""
    from hengbot import alternate_lease, angband_finale
    from hengbot.speed_valuation import permanent_player_speed
    player = snapshot.player
    if snapshot.in_town or snapshot.dungeon_level <= 0:
        next_depth = int(snapshot.recall_depth or 0) + 1
    else:
        next_depth = snapshot.dungeon_level + 1
    block = {"time": _iso(now), "turn": snapshot.turn, "level": player.level,
             "hp": player.hp, "max_hp": player.max_hp, "speed": player.speed,
             "speed_permanent": permanent_player_speed(snapshot), "gold": player.gold,
             "dungeon": snapshot.floor_key[0], "depth": snapshot.dungeon_level,
             "next_gate": {"depth": next_depth,
                           "unmet": sorted(policy._missing_required_abilities(snapshot, next_depth))}}
    angband = angband_gate(policy, snapshot)
    if angband is not None:
        block["angband_gate"] = angband
    alternate = getattr(policy, "_alternate_dungeon", None)
    if alternate is not None:
        reason = getattr(policy, "_alternate_dungeon_reason", None)
        leased = reason in alternate_lease.LEASED_REASONS
        block["alternate"] = {
            "dungeon": alternate, "reason": reason,
            "lease": alternate_lease.length(getattr(policy, "_alternate_lease", 0)) if leased else None,
            "dives": int(getattr(policy, "_alternate_dives", 0) or 0) if leased else None}
    if angband_finale.has_report(snapshot):
        block["finale_unmet"] = finale_unmet(policy)
        best = finale_owned_best(policy)
        if best is not None:
            block["finale_owned_best"] = best
    life = state(policy)
    if life is not None:
        # The late-game records (2026-12-10): the 50F+ arrivals and the true *Destruction*
        # failures, so the soak runner's heartbeat (linux_soak ``_life_current``) shows them.
        arrivals = life.arrivals.heartbeat()
        block["arrivals_50plus"] = arrivals["count"]
        block["last_arrival"] = arrivals["open"] or arrivals["last"]
        block["destruction_cast_failed"] = life.destruction.get("cast_failed", 0)
        # The decisions' wall time over the heartbeat's period (decision_time_window, 2026-12-17).
        block["decision_ms"] = life.decision_times.report(now)
    return block


def angband_gate(policy, snapshot) -> dict | None:
    """The heartbeat's Angband gate: Angband's recall landing and the depth-gate rows it misses
    (``_missing_required_abilities`` with the carried and Home pieces, the town's destination
    reading: angband_hold ``depth_gated``, alternate_lease ``angband_qualifies``), beside
    ``next_gate`` (the depth the character is diverted to).  None before Angband's recall opens.

    n1-a life-546 lost its last Staff of *Destruction* on 2026-12-06 and dived the Mountain 43-47F
    for five days; ``next_gate`` showed the Mountain's ``{"depth": 46, "unmet": []}`` throughout,
    and the refused Angband 50F+ (``destruction``) was in no heartbeat (owner 2026-12-11)."""
    from hengbot.model import DUNGEON_ANGBAND
    if not snapshot.angband_recall_unlocked:
        return None
    landing = int(policy._dungeon_entry_depth(snapshot, DUNGEON_ANGBAND, via_recall=True) or 0)
    return {"depth": landing,
            "unmet": sorted(policy._missing_required_abilities(snapshot, landing, owned=True))}


def finale_unmet(policy) -> list:
    """The unmet rows of the finale's readiness on the last town board (short strings)."""
    from hengbot import angband_finale
    report = getattr(getattr(policy, angband_finale.MEMORY, None), "report", None) or {}
    rows = []
    for side in ("owned", "carried"):
        for name, row in (report.get(side) or {}).items():
            if not row.get("ready"):
                rows.append(f"{side}:{name} {row.get('measured')}/{row.get('required')}")
    for side in ("equipment_owned", "equipment_worn"):
        for name in (report.get(side) or {}).get("missing") or ():
            rows.append(f"{side}:{name}")
    for name, row in (report.get("spell") or {}).items():
        # The Mana Storm finale (spell_finale): "spell:mana_storm" until it is learned, the
        # casts per full MP and the failure with their figures.
        if not row.get("ready"):
            figures = (f" {row.get('measured')}/{row.get('required')}" if "measured" in row else "")
            rows.append(f"spell:{name}{figures}")
    battle = report.get("battle_loop")
    if battle is not None and not battle.get("ready"):
        rows.append(f"battle_loop:{battle.get('reason')}")  # the melee finale (melee_finale)
    return rows


def finale_owned_best(policy) -> dict | None:
    """Record only (coordinator 2026-12-16, finale-int-gate-1216): the owned finale set's INT,
    Rockets' success and score as the last town board's readiness holds them (angband_finale
    ``readiness``), so the hours at 95F can be read against the INT line afterwards."""
    from hengbot import angband_finale
    report = getattr(getattr(policy, angband_finale.MEMORY, None), "report", None) or {}
    return (report.get("equipment_owned") or {}).get("best")


def _atomic_write(path: Path, text: str) -> None:
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, path)


def flush(policy, current_block: dict | None = None) -> None:
    """Write life-summary.json and last-decisions.jsonl (atomically)."""
    path = getattr(policy, PATH, None)
    life = state(policy)
    if path is None or life is None:
        return
    if current_block is not None:
        life.current = current_block
    path = Path(path)
    _atomic_write(path, json.dumps(life.as_record(), ensure_ascii=False) + "\n")
    _atomic_write(path.with_name(RING_FILE),
                  "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in life.ring))


def write_end(policy, snapshot, outcome: str, now: float) -> None:
    """The terminal record (once a life): ``outcome`` (death or winner) and its board."""
    path = getattr(policy, PATH, None)
    life = state(policy)
    if path is None or life is None or life.ended is not None:
        return
    player = snapshot.player if snapshot is not None else None
    if outcome == "death":
        life._guarded("arrivals", life.arrivals.die, snapshot)
        life.arrivals.write(path)
        life.deep.note_death(snapshot)
        life.finale.die(snapshot)
        life.finale.write(path)
    life.ended = {"outcome": outcome, "time": _iso(now),
                  "turn": getattr(snapshot, "turn", None)}
    timeline = [{name: row[name] for name in ("t", "hp", "mhp", "r", "k", "v", "s", "tier", "id")
                 if name in row} for row in list(life.ring)[-END_TIMELINE_ROWS:]]
    messages = tuple(getattr(snapshot, "messages", ()) or ()) or life.last_messages
    record = {"outcome": outcome, "time": _iso(now),
              "level": getattr(player, "level", None),
              "hp": getattr(player, "hp", None), "max_hp": getattr(player, "max_hp", None),
              "dungeon": snapshot.floor_key[0] if snapshot is not None else None,
              "depth": snapshot.dungeon_level if snapshot is not None else None,
              "turn": getattr(snapshot, "turn", None),
              # The game names no killer on the board: the death board's last messages.
              "last_messages": list(messages[-END_MESSAGES:]),
              "timeline": timeline, "summary": life.as_record()}
    _atomic_write(Path(path).with_name(END_FILE), json.dumps(record, ensure_ascii=False) + "\n")
    flush(policy)


def restore(policy) -> None:
    """A new process: reload the life's summary and its last decisions, and count the start."""
    path = getattr(policy, PATH, None)
    if path is None:
        return
    path = Path(path)
    life = None
    try:
        life = LifeSummary.from_record(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError, AttributeError, KeyError):
        life = LifeSummary()
    try:
        lines = path.with_name(RING_FILE).read_text(encoding="utf-8").splitlines()
        for line in lines[-RING_ROWS:]:
            try:
                life.ring.append(json.loads(line))
            except ValueError:
                continue
    except OSError:
        pass
    life.process_starts += 1
    setattr(policy, STATE, life)


def at_exit(policy, reason: str | None, now: float) -> None:
    """The process ends: count its exit (the last decision's reason) and write the records."""
    life = state(policy)
    if life is None or getattr(policy, PATH, None) is None:
        return
    name = str(reason or "unknown")[:REASON_CHARS]
    _count(life.exits, name)
    life.last_exit = {"time": _iso(now), "reason": name,
                      "turn": (life.last or {}).get("turn")}
    flush(policy)
