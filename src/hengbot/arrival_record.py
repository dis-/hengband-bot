"""One line per arrival on a 50F+ dungeon floor, kept for the whole life.  Record only.

Nothing here is read on the decision path, and no key depends on it: life_records (the
recorder) feeds it after each written decision, and ``scripts/arrival_report.py`` reads the
file off the server.  tests/test_arrival_record.py checks that no decision module imports it.

Why (supervisor 2026-12-10, the late-game measurement): of 31 Magic-Eater lives that reached
Angband 80F, 13 died on 80-90F, 7 of them within 5 game minutes of arriving, all at Lv<=42, while
the winners survived 2,117 arrivals in the same condition.  What separates a fatal arrival from a
survived one could not be measured: deep_exposure keeps counters per bucket and the detail of
the deaths only, and the decision log rotates in about 20 minutes on those floors.

``FILE`` (``arrivals.jsonl`` beside the life summary) gets one line per floor, appended when the
floor is left (or the life ends on it).  The open floor is kept in the life summary
(``as_record``), so a restart goes on with it: the summary is written every game save period
(cli ``DUMP_INTERVAL_SECONDS``) and at the process's exit, so a killed process loses at most that
period of the open floor's counters, never the line.  A first board after a restart on another
floor than the stored one closes the stored line with ``end`` ``"gap"`` and opens the new floor
with ``how`` ``"unknown"``.

The line (short keys: ~15,000 arrivals per life stay under ``SIZE_BUDGET_BYTES``):

- ``t`` / ``w``: the arrival's game turn and wall-clock time (epoch seconds); ``dg`` / ``d``:
  dungeon id and depth; ``how``: ``TRANSITIONS`` (how the previous floor was left);
- ``lv``, ``hp``, ``mhp``; ``sp`` the permanent speed (+N, speed_valuation), ``cs`` the board's
  speed (+N, a timed haste included); ``ab``: the ``KEY_ABILITIES`` the character lacks
  (``resist_`` left off); ``bar``:
  the status bar (the timed buffs) of the first board;
- ``h``: the first decision's hostiles -- ``v`` seen, ``s`` sensed (telepathy/detection), ``ml``
  their highest level, ``aw`` any awake, ``nd`` the nearest distance, ``t1`` the engagement read
  T1 and ``id`` 即死 (threat_tiers ``facts``), ``idf`` the 50F+ teleport's 即死 and ``lof`` the
  engagement's monsters with a line of fire (deep_exposure ``board_facts``);
- ``fd``: the first ``FIRST_DECISIONS`` decisions as [reason, key, HP after the board];
- at the leave: ``lt`` the last game turn, ``gt`` the game turns spent, ``dec`` the decisions,
  ``end`` (``TRANSITIONS`` or ``death``), ``lr`` the leave's reason (the floor's last decision),
  ``mh`` the lowest HP ratio seen, ``k`` kill lines, ``pk`` pick-up lines, ``esc`` the escapes by
  kind (deep_exposure ``escape_kind``; ``destruction`` the *Destruction* uses, life_records
  ``note_use``).
- only on a line whose ``end`` is ``"recall"`` (supervisor 2026-12-14, n1-d life-009 returned to
  town about every second 80-90F floor, 642 of 1252 floors entered by Recall, and the rotated
  decision log lost each return's cause):
  ``rt`` the town return (policy ``_returning_to_town``): ``tr`` its trigger
  (``_last_return_trigger``), read on the decision that raised the latch -- the trigger outlives
  its return (return_start), so it is read at the latch's rise only and dropped when the latch
  falls, never at the floor's end; ``rd`` the Recall read (``player.recalling``): ``r`` the reason
  of the decision before the first board that shows the Recall active (the decision that read
  it, whichever path: the return's ``return:...``, ``deep-t1:recall-wait``, ``stuck:deep-recall``
  ...).  Each has ``t`` the game turn of that board (the wait is ``lt`` - ``t``), ``fs`` the free
  pack slots (town_pack_budget ``free_slots``) and ``du`` the *Destruction* uses held (policy
  ``_total_destruction_uses``, the count the 50F+ uses table is compared with; null when it could
  not be read), and ``of`` 1 when it began on an earlier floor (kept while the latch or the
  Recall stayed up).  ``rd`` also has (coordinator 2026-12-20, deep-recall-capture-1220, the
  stuck Recalls measured in C:/hengband-backups/pdca/deep-recall-stuck-1220) ``lf`` the game
  turns since the bot's own *Destruction* flash, ``mc`` the Stone to Mud uses held, ``dg`` the
  tunnelling skill and, when the stuck ladder read it, ``sk`` its facts (deep_teleport
  ``exit_facts``: ``st`` / ``fr`` the known stairs and frontiers, ``why`` each rung's empty answer);
  ``_way_out``.  A Recall read without the latch has ``rd`` and no ``rt``.
- the floors (2026-12-20, ``recorded_floor``): every 50F+ floor, and Angband's from ``ANGBAND_FROM``
  (40F; the level row of Angband 45-49F, level_gate); a line opened by a Recall from town has
  ``pd`` the reason of the town decision that read it and ``pt`` the trigger of the last town
  return before it (the previous departure's), so the round trips and their causes can be counted.
- ``b`` (owner 2026-12-15 「80F以降の判断の更新は効果を測定できるようにして」): the build that
  opened the line (deep_metrics_copy ``BUILD``, the events.jsonl ``build``).  The floor's own
  counters of the same date (``ws``, ``dp``, ``sv`` / ``sn``, ``jw``, ``gd``) are deep_floor_tally's.
  Every written line is also appended to the slot's copy
  (deep_metrics_copy ``append_slot_copy``), which
  outlives the life directory; ``scripts/deep_metrics.py`` reads both.
- only on a floor where a hunted item was known (supervisor 2026-12-15, hunted_fetch: the Ring of
  Speed while the speed row is missed): ``hf`` -- ``kn`` the hunted piles known on the visit,
  ``fe`` fetched, ``ab`` known and not fetched (abandoned once the line is closed), ``why`` the
  reason the fetch's last ask declined (hunted_fetch's gate: ``instant-death``, ``t1-in-fire``,
  ``t1-threatens``, ``t1-nearer``, ``leave-t1-moves``; ``budget``, ``no-route``, ``no-walk``,
  ``block:<loot block reason>``), "" when it was walking or a rung above it left the floor
  (``lr`` names that rung); from hunted-fetch-abandon-1222 on, the fates of the abandoned ones:
  ``er`` erased by the bot's own *Destruction* (``ep`` of them by the powered use, ``eb`` with a
  monster of the last board within 4 of the pile), ``vn`` gone from the found items otherwise.
  From that build ``fe`` needs the pickup (the pack's count of the kind rose, or the game's pickup
  line) on the pile's cell, and a later level of the same depth starts the counts afresh
  (floor_visit_memory ``VISIT_MEMORIES``; until then a level entered by Recall carried the last
  one's piles).  Only where a non-urgent *Destruction* was held for one (hunted-item-own-cast-0101,
  hunted_fetch ``before_cast``): ``cs`` the piles held for, ``cf`` of them fetched, ``ce`` of them
  erased after all, ``ch`` / ``cm`` the decisions held by a fetch step / a step off, ``cw`` why the
  visit's holds ended (the gate's reasons, ``bound``, ``no-route``, ``no-cell``).
- ``ds`` (supervisor 2026-12-16, drop_seek: the walk to a good dropper known by detection), on every
  line from that build, zeros too: ``st`` walks started, ``re`` reached (in view or beside the
  player), ``ki`` the started ones killed, ``ab`` abandoned, ``why`` {reason: count} of the
  abandons (``unfit``, ``gone``, ``not-there``, ``no-route``, ``no-walk``, ``no-progress``, ``budget``,
  ``returning``, hunted_fetch's gate reasons).  A target still walked to when the line closes is
  in ``st`` and in no other count.  From dropper-walk-loss-0101 (2027-01-01) on: ``rs`` the times a
  walk paused on an ``unfit`` board started again (``unfit`` counts the ones that did not), ``rx``
  the shots fired at a board the summoner retreat would have answered (drop_seek ``fight_first``).
- ``fs`` (fit-dropper-spared-1222, dropper_spare: a non-urgent *Destruction* that would erase a good
  dropper the bot would fight), only once not empty: ``s`` scenes, ``m`` decisions answered by a
  step to a cell that spares the dropper, ``h`` decisions the use was held for the fight (in view)
  or drop_seek's walk to it, ``e`` {reason: count} of the ends (``kill``, ``bound``, ``clear``,
  ``no-walk``, ``undue``, hunted_fetch's gate reasons, ``inactive``, ``finale``).  A scene open
  when the line closes is in ``s`` and in no end.
- ``lo`` (2026-12-15, owner 2026-12-14/15 「アイテムの回収率を高めなければならない」): the floor items
  -- ``s`` seen (each found pile's largest count, grid_map ``found_items``), ``e`` erased by the
  bot's own *Destruction* (the piles within the sure radius of a use on the board it was made,
  13 or the powered 18, that the flash board no longer shows), ``p`` picked up on the board after
  a pickup the deferred use waited for (destruction_loot ``deferred``), ``c`` the deferrals
  urgency ended (destruction_loot ``URGENT_CAUSE``).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from hengbot import deep_metrics_copy, game_messages
from hengbot.deep_admission import DEEP_FLOOR_DEPTH
from hengbot.model import DUNGEON_ANGBAND

FILE = "arrivals.jsonl"
# Angband's floors recorded below DEEP_FLOOR_DEPTH (supervisor 2026-12-20, the level row of
# Angband 45-49F, level_gate): 40-44F against 45-49F, round trips per hour and the hazard.
ANGBAND_FROM = 40
VERSION = 1
FIRST_DECISIONS = 3
REASON_CHARS = 60
KEY_CHARS = 8
BAR_ITEMS = 8
# The supervisor's order 2026-12-10: ~15,000 arrivals per life under ~10 MB.  Measured
# 2026-12-10 on the two recorded deep landings (tests/test_late_game_records_recorded.py): 552 and
# 608 bytes a line, so 15,000 lines are about 9 MB.  Past the budget a line drops ``HEAVY``.
SIZE_BUDGET_BYTES = 10_000_000
HEAVY = ("fd", "bar", "ab")
# The abilities whose absence the line names (the emitter's ability names, model.PlayerState
# ``abilities``; ``oppose_elements`` the running opposition).
KEY_ABILITIES = ("free_action", "see_invisible", "telepathy", "reflect", "hold_exp",
                 "resist_pois", "resist_conf", "resist_blind", "resist_neth", "resist_chaos",
                 "resist_disen", "resist_sound", "resist_shard", "resist_nexus", "resist_dark",
                 "resist_lite", "resist_time", "resist_fear")
TRANSITIONS = ("recall", "stairs_down", "stairs_up", "trapdoor", "teleport_level", "other",
               "unknown", "gap")
DEATH = "death"
# trap.cpp:307 msg_print(_("落とし戸に落ちた！", "You have fallen through a trap door!")).
TRAPDOOR_MESSAGES = ("落とし戸に落ちた！", "You have fallen through a trap door!")
TELEPORT_LEVEL_WORD = "teleport-level"
# player-inventory.cpp print_pickup_message: 「…(x)を拾った。」, 「…拾って、…(x)を持っている。」,
# plain_pickup 「…(x)を持っている。」, English "You have … (x).".
_PICKUP = re.compile(r"\([a-w]\)(を拾った|を持っている)。$|^You have .+ \([a-w]\)\.$")


def deep_floor(snapshot) -> bool:
    """A dungeon floor at ``DEEP_FLOOR_DEPTH`` or deeper (every dungeon)."""
    return (not snapshot.in_town and snapshot.floor_key[0] != 0
            and snapshot.dungeon_level >= DEEP_FLOOR_DEPTH)


def recorded_floor(snapshot) -> bool:
    """A floor this record opens a line for: ``deep_floor``, or an Angband floor of
    ``ANGBAND_FROM`` or deeper (2026-12-20)."""
    return deep_floor(snapshot) or (
        not snapshot.in_town and snapshot.floor_key[0] == DUNGEON_ANGBAND
        and snapshot.dungeon_level >= ANGBAND_FROM)


def pickups(messages) -> int:
    return sum(1 for message in messages if _PICKUP.search(message))


def transition(prev: dict, snapshot) -> str:
    """How the floor of ``prev`` (the last board's facts) was left for ``snapshot``'s."""
    if game_messages.shows(snapshot.messages, TRAPDOOR_MESSAGES):
        return "trapdoor"
    if TELEPORT_LEVEL_WORD in (prev.get("r") or ""):
        return "teleport_level"
    if prev.get("rc") and (snapshot.in_town or prev.get("town")
                           or snapshot.floor_key[0] != prev["f"][0]):
        return "recall"
    if snapshot.floor_key[0] == prev["f"][0] and not prev.get("town") and not snapshot.in_town:
        step = snapshot.dungeon_level - prev["f"][1]
        if step > 0:
            return "stairs_down"
        if step < 0:
            return "stairs_up"
    return "other"


def _speeds(snapshot) -> tuple:
    from hengbot.speed_valuation import BASE_SPEED, permanent_player_speed
    return permanent_player_speed(snapshot) - BASE_SPEED, snapshot.player.speed - BASE_SPEED


def _hostiles(snapshot, facts: dict | None) -> dict:
    seen = [monster for monster in snapshot.visible_monsters if monster.hostile]
    sensed = [monster for monster in snapshot.detected_monsters if monster.hostile]
    both = seen + sensed
    tiers = (facts or {}).get("threat_tiers") or {}
    from hengbot.deep_exposure import FACTS
    board = (facts or {}).get(FACTS) or {}
    row = {"v": len(seen), "s": len(sensed),
           "ml": max((monster.level for monster in both), default=0),
           "aw": any(not monster.asleep for monster in both),
           "nd": min((monster.distance for monster in both), default=None),
           "t1": tiers.get("tier") == "T1", "id": bool(tiers.get("instant_death"))}
    if "instant_death" in board:
        row["idf"] = bool(board["instant_death"])
    if "in_fire" in board:
        row["lof"] = board["in_fire"]
    return row


def _new_watch() -> dict:
    return {"l": False, "c": False, "r": ""}


def _new_loot() -> dict:
    """The open floor's item tally (``lo``): ``piles`` "y,x" -> the largest count seen, ``circle``
    the piles in the sure radius of the use awaiting its flash, ``pick`` a deferred pickup awaiting
    its board, ``cancel`` the last cancellation's game turn counted."""
    return {"piles": {}, "circle": None, "pick": False, "cancel": None}


def _piles(snapshot, centre=None, radius=None) -> dict:
    """The board's found piles ("y,x" -> count), within ``radius`` of ``centre`` when given."""
    from hengbot.model import Position, game_distance
    piles = {}
    for row in snapshot.found_items or ():
        if len(row) < 3:
            continue
        if centre is not None and game_distance(centre, Position(row[0], row[1])) > radius:
            continue
        piles[f"{row[0]},{row[1]}"] = max(1, int(row[2]))
    return piles


def _way_out(record, policy, snapshot) -> dict:
    """The Recall's way-out facts (coordinator 2026-12-20, deep-recall-capture-1220): ``lf`` the
    game turns since the bot's own *Destruction* flash (null when none was seen this process),
    ``mc`` the Stone to Mud uses held (sealed_pocket ``melt_charges``: the charged wands and the
    absorbed power), ``dg`` the tunnelling skill (the board's ``skill_dig``), and ``sk`` the stuck
    ladder's facts when it read this Recall (deep_teleport ``exit_facts``: the goals, each rung's
    empty answer)."""
    from hengbot import deep_teleport, sealed_pocket
    out = {"lf": None if record.last_flash is None else snapshot.turn - record.last_flash,
           "dg": snapshot.player.digging_skill}
    try:
        out["mc"] = int(sealed_pocket.melt_charges(policy, snapshot))
    except Exception:  # noqa: BLE001 -- a record never stops the decision writer
        out["mc"] = None
    facts = deep_teleport.exit_facts(policy)
    line = record.open
    if facts is not None and line is not None and facts["t"] >= line["t"]:
        out["sk"] = {key: value for key, value in facts.items() if key != "t"}
    return out


def _moment(policy, snapshot) -> dict:
    """The board where a return or a Recall began: turn, floor, free slots, *Destruction* uses."""
    from hengbot.town_pack_budget import free_slots
    uses = None
    total = getattr(policy, "_total_destruction_uses", None)
    if callable(total):
        try:
            uses = int(total(snapshot))
        except Exception:  # noqa: BLE001 -- a record never stops the decision writer
            uses = None
    return {"t": snapshot.turn, "f": list(snapshot.floor_key), "fs": free_slots(snapshot),
            "du": uses}


class Arrivals:
    """The life's arrivals: the open floor and the last board's facts (persisted), the closed
    lines not written yet (this process only)."""

    def __init__(self) -> None:
        self.count = 0            # 50F+ arrivals opened this life
        self.open: dict | None = None
        self.prev: dict | None = None
        self.last: dict | None = None   # the last closed line's summary (the heartbeat's)
        self.errors = 0
        # The town return's watch (``note_return``): the last decision's latch (``l``), Recall
        # (``c``) and reason (``r``), and the open captures ``rt`` / ``rd`` (persisted).
        self.watch: dict = _new_watch()
        # The game turn of the bot's last own *Destruction* flash (``settle_circle``), for the
        # ``rd`` ``lf`` of the next Recall (not persisted: a restart reads it as unknown).
        self.last_flash: int | None = None
        self.loot: dict = _new_loot()   # the open floor's item tally (``lo``, persisted)
        # This process only.
        self.closed: list = []
        self.restarted = False
        self.last_escape: tuple | None = None

    def as_record(self) -> dict:
        return {"version": VERSION, "count": self.count, "open": self.open, "prev": self.prev,
                "last": self.last, "errors": self.errors, "watch": self.watch, "loot": self.loot}

    @classmethod
    def from_record(cls, stored) -> "Arrivals":
        arrivals = cls()
        if not isinstance(stored, dict) or int(stored.get("version", 0)) != VERSION:
            return arrivals
        arrivals.count = int(stored.get("count", 0))
        arrivals.open = stored.get("open") if isinstance(stored.get("open"), dict) else None
        arrivals.prev = stored.get("prev") if isinstance(stored.get("prev"), dict) else None
        arrivals.last = stored.get("last") if isinstance(stored.get("last"), dict) else None
        arrivals.errors = int(stored.get("errors", 0))
        if isinstance(stored.get("watch"), dict):
            arrivals.watch = {**_new_watch(), **stored["watch"]}
        if isinstance(stored.get("loot"), dict):
            arrivals.loot = {**_new_loot(), **stored["loot"]}
        arrivals.restarted = True
        return arrivals

    # -- one decision -----------------------------------------------------------------------
    def note(self, snapshot, key: str, reason: str, facts: dict | None, now: float,
             fresh: bool) -> None:
        prev = self.prev
        moved = prev is None or list(snapshot.floor_key) != prev["f"]
        if moved:
            # A restart's first board on another floor: how it got there is not known.
            how = "unknown" if prev is None or self.restarted else transition(prev, snapshot)
            if self.open is not None:
                self._close("gap" if self.restarted else how, (prev or {}).get("r"))
            if recorded_floor(snapshot):
                self._open(snapshot, how, facts, now)
        self.restarted = False
        line = self.open
        if line is not None:
            self._go_on(line, snapshot, key, reason, fresh)
        self.prev = {"f": list(snapshot.floor_key), "town": bool(snapshot.in_town),
                     "rc": bool(snapshot.player.recalling), "r": str(reason or "")[:REASON_CHARS]}

    def _open(self, snapshot, how: str, facts: dict | None, now: float) -> None:
        player = snapshot.player
        permanent, current = _speeds(snapshot)
        from hengbot.ability_sources import held_abilities
        abilities = held_abilities(player)
        self.count += 1
        self.open = {"t": snapshot.turn, "w": int(now), "dg": snapshot.floor_key[0],
                     "d": snapshot.dungeon_level, "how": how, "lv": player.level,
                     "hp": player.hp, "mhp": player.max_hp, "sp": permanent, "cs": current,
                     "ab": [name.removeprefix("resist_") for name in KEY_ABILITIES
                            if name not in abilities],
                     "bar": list(player.status_bar or ())[:BAR_ITEMS],
                     "h": _hostiles(snapshot, facts), "fd": [], "lt": snapshot.turn, "dec": 0,
                     "mh": 1.0, "k": 0, "pk": 0, "esc": {},
                     "lo": {"s": 0, "e": 0, "p": 0, "c": 0}}
        self.open["b"] = deep_metrics_copy.BUILD
        if how == "recall":
            # The previous departure (2026-12-20): the trigger of the last town return (``pt``)
            # and the reason of the decision that read the Recall down (``pd``).
            read = self.watch.get("rd")
            if isinstance(read, dict) and read.get("r"):
                self.open["pd"] = read["r"]
            if self.watch.get("tr"):
                self.open["pt"] = self.watch["tr"]
        self.loot = _new_loot()

    def _go_on(self, line: dict, snapshot, key: str, reason: str, fresh: bool) -> None:
        from hengbot import deep_exposure
        from hengbot.life_records import kill_lines
        player = snapshot.player
        line["dec"] += 1
        line["lt"] = max(line["lt"], snapshot.turn)
        if len(line["fd"]) < FIRST_DECISIONS:
            line["fd"].append([str(reason or "")[:REASON_CHARS], str(key or "")[:KEY_CHARS],
                               player.hp])
        if player.max_hp > 0:
            line["mh"] = min(line["mh"], round(player.hp / player.max_hp, 3))
        if fresh:
            line["k"] += kill_lines(snapshot.messages)
            line["pk"] += pickups(snapshot.messages)
        kind = deep_exposure.escape_kind(reason)
        if kind not in (None, "destruction") and (snapshot.turn, reason) != self.last_escape:
            line["esc"][kind] = line["esc"].get(kind, 0) + 1
            self.last_escape = (snapshot.turn, reason)

    def note_destruction(self) -> None:
        """A *Destruction* use this decision made (life_records ``note_use``)."""
        if self.open is not None:
            self.open["esc"]["destruction"] = self.open["esc"].get("destruction", 0) + 1

    def note_loot(self, snapshot, fresh: bool, deferred_pick: bool, cancel_turn) -> None:
        """After ``note`` on the same decision: the open floor's ``lo`` -- the piles seen, the
        pickups of the board after a deferred pickup (``deferred_pick`` the decision's, life_records
        reads destruction_loot ``record``), a new cancellation (``cancel_turn``)."""
        line = self.open
        if line is None:
            return
        tally = line.setdefault("lo", {"s": 0, "e": 0, "p": 0, "c": 0})
        piles = self.loot["piles"]
        for name, count in _piles(snapshot).items():
            piles[name] = max(piles.get(name, 0), count)
        tally["s"] = sum(piles.values())
        if fresh and self.loot["pick"]:
            tally["p"] += pickups(snapshot.messages)
        self.loot["pick"] = bool(deferred_pick)
        if cancel_turn is not None and cancel_turn != self.loot["cancel"]:
            tally["c"] += 1
            self.loot["cancel"] = cancel_turn

    def note_circle(self, snapshot, centre, radius: int) -> None:
        """A *Destruction* use made on this board (life_records ``note_use``): the piles within
        its sure ``radius`` of ``centre`` await its flash."""
        if self.open is not None:
            self.loot["circle"] = _piles(snapshot, centre, radius)

    def settle_circle(self, snapshot, landed: bool) -> None:
        """The use's next board (life_records ``_settle_destruction``): landed, the awaited piles
        the flash board no longer shows are erased (``lo`` ``e``); either way the wait ends."""
        circle, self.loot["circle"] = self.loot.get("circle"), None
        if landed:
            self.last_flash = snapshot.turn
        line = self.open
        if not landed or not circle or line is None:
            return
        shown = _piles(snapshot)
        tally = line.setdefault("lo", {"s": 0, "e": 0, "p": 0, "c": 0})
        tally["e"] += sum(count for name, count in circle.items() if name not in shown)

    def note_return(self, policy, snapshot, reason: str) -> None:
        """After ``note`` on the same decision: catch the town return's latch and the Recall as
        they rise (the module's ``rt`` / ``rd``), drop them when they fall.  Reads only."""
        watch = self.watch
        latched = bool(getattr(policy, "_returning_to_town", False))
        recalling = bool(snapshot.player.recalling)
        if not latched:
            watch.pop("rt", None)
        elif not watch["l"]:
            trigger = getattr(policy, "_last_return_trigger", None)
            watch["rt"] = {"tr": str(trigger or "")[:REASON_CHARS], **_moment(policy, snapshot)}
            # Kept past the latch's fall: the next arrival's ``pt`` (2026-12-20).
            watch["tr"] = watch["rt"]["tr"]
        if not recalling:
            watch.pop("rd", None)
        elif not watch["c"]:
            watch["rd"] = {"r": watch["r"], **_moment(policy, snapshot),
                           **_way_out(self, policy, snapshot)}
        watch["l"], watch["c"] = latched, recalling
        watch["r"] = str(reason or "")[:REASON_CHARS]

    def note_hunted(self, counts: dict | None) -> None:
        """After ``note`` on the same decision: the open floor's hunted items (``hf``, hunted_fetch
        ``report``), kept as the last decision on the floor left them."""
        if self.open is not None and counts:
            self.open["hf"] = dict(counts)

    def note_drop_seek(self, counts: dict | None) -> None:
        """After ``note`` on the same decision: the open floor's walks to detected good droppers
        (``ds``, drop_seek ``seek_report``), zeros too, as the last decision on the floor left them."""
        if self.open is not None and counts is not None:
            self.open["ds"] = dict(counts)

    def note_dropper_spare(self, counts: dict | None) -> None:
        """After ``note`` on the same decision: the open floor's non-urgent *Destruction* uses moved or
        held for a good dropper (``fs``, dropper_spare ``report``: scenes, moved and held decisions,
        the ends by reason), written once not empty (fit-dropper-spared-1222)."""
        if self.open is not None and counts:
            self.open["fs"] = dict(counts)

    def _close(self, end: str, leave_reason: str | None) -> None:
        line = self.open
        if line is None:
            return
        line["gt"] = line["lt"] - line["t"]
        line["end"] = end
        line["lr"] = str(leave_reason or "")[:REASON_CHARS]
        if end == "recall":
            floor = (self.prev or {}).get("f")
            for name in ("rt", "rd"):
                caught = self.watch.get(name)
                if caught:
                    line[name] = {key: value for key, value in caught.items() if key != "f"}
                    if caught.get("f") != floor:
                        line[name]["of"] = 1
        self.closed.append(line)
        self.last = summary(line)
        self.open = None

    def die(self, snapshot) -> None:
        """The life ended (life_records ``write_end``): the open floor's line ends in death."""
        if self.open is not None and snapshot is not None:
            self.open["lt"] = max(self.open["lt"], snapshot.turn)
            hp = snapshot.player.hp
            if snapshot.player.max_hp > 0:
                self.open["mh"] = min(self.open["mh"], round(max(hp, 0) / snapshot.player.max_hp, 3))
        self._close(DEATH, (self.prev or {}).get("r"))

    def write(self, summary_path) -> None:
        """Append the closed lines to ``FILE`` beside the life summary."""
        if not self.closed:
            return
        path = Path(summary_path).with_name(FILE)
        try:
            over = path.stat().st_size >= SIZE_BUDGET_BYTES
        except OSError:
            over = False
        # Past the budget the lines go on without their longest fields (``HEAVY``).
        text = "".join(json.dumps({name: value for name, value in line.items()
                                   if not (over and name in HEAVY)},
                                  ensure_ascii=False, separators=(",", ":")) + "\n"
                       for line in self.closed)
        try:
            with path.open("a", encoding="utf-8") as file:
                file.write(text)
        except OSError:
            return  # kept for the next decision's write
        self.closed = []
        deep_metrics_copy.append_slot_copy(summary_path, FILE, text)

    def heartbeat(self) -> dict:
        """The heartbeat's block (life_records ``current``)."""
        return {"count": self.count, "open": None if self.open is None else summary(self.open),
                "last": self.last, "errors": self.errors}


def summary(line: dict) -> dict:
    """A short copy of a line: where, how, who, and how it ended."""
    return {name: line[name] for name in ("t", "dg", "d", "how", "lv", "mhp", "sp", "cs", "gt",
                                          "end", "mh") if name in line}
