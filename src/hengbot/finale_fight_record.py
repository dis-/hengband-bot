"""One record per finale fight: the measurement of the 99F/100F battles (record only).

Why (supervisor 2026-12-05, stage S0 of the melee finale design,
jsonlog/n1a-melee-finale-design-1205.md section 8): the owner asked (2026-12-05, verbatim)
「n1-a そろそろ近接戦闘での99F 100Fの戦術を決め、必要なステータスや物資を逆算する時期」, and the
design's counts (the *Healing* per fight, the HP line, the summons per fight) come from a Monte
Carlo copy of the game's formulas that leaves out the summoned monsters' attacks.  Nothing the
bot keeps measures a real fight: the life summary counts decisions per depth band only, and the
decision log rotates in about 2.5 hours.  This module writes what the next fight -- the
Magic-Eater's today, the melee one after stage S4 -- actually cost, so the simulation can be
checked against it.

A fight is one visit to a finale floor (Angband 99F with Oberon, 100F with the Serpent of Chaos:
angband_finale ``FINALE``) whose quest was not done when the visit began; a new floor id (the
stairs' regeneration, a teleport level) is a new visit.  It ends when the board leaves that
floor, when the quest is done (the target killed), or on the life's death (life_records
``write_end``).  The closed record is one line of ``finale-fights.jsonl`` beside the life
summary (``FILE``); the open fight is kept in the summary (``as_record``) so a restart goes on.

What one record holds (``Fight.record``):

* ``damage_per_player_turn``: mean, p95 and max of the HP lost per player turn -- the drop of the
  HP between one board and the next whose game turn advanced (a heal between two boards hides
  the damage of that turn; the Magic-Eater's Powerful Activation pays its cost in HP and counts
  here, me_powerful_activation ``cost``);
* ``potions``: the *Healing*, Healing and Life the pack lost on the floor (a potion the cold
  shattered counts too: the pack's count is all the board shows);
* ``summons``: the summon lines of the messages (summon_response ``summons_of``);
* ``uses``: the Teleportation scrolls the pack lost, the *Destruction* uses
  (destruction_use's pending use, as life_records counts them) and the decisions whose reason
  names a banishment;
* ``stat_drains``: the boards on which a stat the sheet marks drained fell below the previous
  board's value (the Serpent's BITE LOSE_ALL, MonraceDefinitions id 862); ``restores``: the
  Mushrooms of Restoring and Restore <stat> potions the pack lost (coordinator 2026-12-05: the
  S3 table's provisional mushroom counts are re-measured from these);
* ``game_turns`` / ``player_turns``: the floor's game turns and the boards whose game turn
  advanced;
* ``target_hp``: the target's health in the game's health-bar steps (tenths of its HP,
  monster-status display's ten stars), one ``[game turn, tenths]`` row per change;
* ``int``, ``con``, ``speed``, ``rocket_success``: the figures on the board the fight opens on
  (``START_FIGURES``; null when the board does not give one);
* ``rockets``: the powered Rockets ``fired`` (decisions whose key is Powerful Activation of the
  absorbed Wand of Rockets, me_powerful_activation ``racial_key``) and ``failed`` (the next fresh
  board's 「呪文をうまく唱えられなかった！」, cmd-magiceat.cpp:503; coordinator 2026-12-16, the INT
  line of the finale's gate);
* ``spells``: the Mana Storms ``cast`` (decisions of the reason angband_finale_battle
  ``_storm_key`` gives), ``failed`` (the next fresh board's 「呪文をうまく唱えられなかった！」,
  cmd-spell.cpp:1078) and the Potions of Restore Mana drunk (``restore_mana``, the pack's stack
  falling); ``max_mp``: the max MP on the board the fight opens on (coordinator 2026-12-16, stage b
  part 6);
* ``holds``: the decisions whose reason is the battle's hold (angband_finale_battle
  ``HOLD_REASON``, its stationary stop included), to compare the hold per finale across builds;
* ``style``: how the character fights it (finale_style: ``device``, ``melee``, ``spell``);
* ``abort``: why it ended -- ``killed``, ``death``, ``recall:<the battle's recall cases>``
  (angband_finale_battle ``Battle.recall_why``) or ``left-floor:<the last decision's reason>``.

Nothing here is read on the decision path, and no key depends on it.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from hengbot.model import (
    DUNGEON_ANGBAND, RESTORE_POTION_SVAL_BY_STAT, STAT_NAMES, SV_POTION_HEALING, SV_POTION_LIFE,
    SV_POTION_RESTORE_MANA, SV_POTION_STAR_HEALING, SV_SCROLL_TELEPORT, TVAL_FOOD, TVAL_POTION,
    TVAL_SCROLL,
)

FILE = "finale-fights.jsonl"
VERSION = 1
# lib/edit/quests 008_Oberon.jsonc (KILL_LEVEL 99, monster 860) and 009_SerpentOfChaos.jsonc
# (level 100, monster 862): the same table as angband_finale ``FINALE`` (asserted by the test).
TARGETS = {99: (8, 860), 100: (9, 862)}
# policy_constants QUEST_STATUS_COMPLETED, REWARDED, FINISHED (angband_finale ``DONE_STATUSES``).
DONE_STATUSES = frozenset({2, 3, 4})
POTIONS = {"star_healing": (TVAL_POTION, SV_POTION_STAR_HEALING),
           "healing": (TVAL_POTION, SV_POTION_HEALING),
           "life": (TVAL_POTION, SV_POTION_LIFE)}
TELEPORT = (TVAL_SCROLL, SV_SCROLL_TELEPORT)
# sv-food-types.h SV_FOOD_RESTORING (angband_finale ``RESTORING``) and the six Restore potions.
RESTORES = {"mushroom": (TVAL_FOOD, 19),
            **{f"potion_{stat}": (TVAL_POTION, sval) for stat, sval in RESTORE_POTION_SVAL_BY_STAT.items()}}
# The bounds of one record: a Serpent fight of the design's estimate is about 150 player turns
# (section 2); the lists keep a long fight's first rows and the counters go on.
DAMAGE_ROWS = 4000
HP_ROWS = 400
REASON_CHARS = 120
BANISH_WORDS = ("banish",)
# Powerful Activation of the absorbed Wand of Rockets (me_powerful_activation
# ``racial_key("wand", 29)``: U, the wand question's B, the list letter of sval 29) and the
# failure line of an absorbed power (cmd-item/cmd-magiceat.cpp:503).
ROCKET = ("wand", 29)
ROCKET_KEY = "UB3"
ROCKET_FAILED = ("呪文をうまく唱えられなかった！", "You failed to get the magic off!")
# angband_finale_battle ``_storm_key``'s reason (spell_finale STORM_REASON) and the Chaos realm's
# failure line (cmd-spell.cpp:1078 「{}をうまく唱えられなかった！」 with 呪文 / spell).
STORM_REASON = "angband-finale:mana-storm"
STORM_FAILED = ("呪文をうまく唱えられなかった！", "You failed to get the spell off!")
RESTORE_MANA = (TVAL_POTION, SV_POTION_RESTORE_MANA)
# angband_finale_battle ``HOLD_REASON`` (not imported: nothing here is on the decision path); its
# stationary stop ``stationary:exhausted:angband-finale:hold`` ends with it and counts too.
HOLD_REASON = "angband-finale:hold"
NO_SPELLS = {"cast": 0, "failed": 0, "restore_mana": 0}
HEALTH_STEPS = 10


def _carried(snapshot, kind) -> int:
    return sum(item.count for item in snapshot.inventory
               if (item.tval, item.sval) == kind and getattr(item, "aware", True))


def _quest_done(snapshot, depth: int) -> bool:
    entry = TARGETS.get(depth)
    quest = None if entry is None else (getattr(snapshot, "quests", None) or {}).get(entry[0])
    return quest is not None and quest.status in DONE_STATUSES


def finale_floor(snapshot) -> int | None:
    """The depth of the finale floor ``snapshot`` stands on, else None."""
    if snapshot.in_town or snapshot.floor_key[0] != DUNGEON_ANGBAND:
        return None
    return snapshot.dungeon_level if snapshot.dungeon_level in TARGETS else None


def _target(snapshot, race: int):
    for monster in (*snapshot.visible_monsters, *snapshot.detected_monsters):
        if getattr(monster, "race_id", None) == race:
            return monster
    return None


def health_step(hp: int, max_hp: int) -> int:
    """The health bar's stars of a monster at ``hp`` of ``max_hp`` (0 to 10): the game's
    display (``pct < 10 -> 1``, ``pct >= 90 -> 10``, else ``pct / 10 + 1``) over a living one."""
    if max_hp <= 0 or hp <= 0:
        return 0
    percent = 100 * hp // max_hp
    if percent >= 90:
        return HEALTH_STEPS
    return 1 if percent < 10 else percent // 10 + 1


def _p95(values: list) -> int | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, math.ceil(0.95 * len(ordered)) - 1)]


# The figures at the fight's start (coordinator 2026-12-16, the owner's 「決戦の知力の要求を下げるのは
# 良いが、その結果勝率がどうなるか、決戦及び準備時間がどう変化するかは記録すること」): the displayed INT
# and CON as the finale's gate reads them (the sheet's ``stat_top``, 18/120 = 138), the permanent
# speed and the Rockets' success the bot computes (me_power_success); null when not read.
START_FIGURES = ("int", "con", "speed", "rocket_success")


def start_figures(policy, snapshot) -> dict:
    """``START_FIGURES`` on the board the fight opens on; a value the board does not give is None."""
    from hengbot import finale_style, me_device_attacks, me_power_success
    from hengbot.speed_valuation import permanent_player_speed
    player = snapshot.player
    top = dict(zip(STAT_NAMES, player.stat_top or ()))
    success = None
    power = me_device_attacks.POWERS.get(ROCKET)
    if policy is not None and power is not None and finale_style.device(snapshot):
        success = me_power_success.success_percent(policy, snapshot, power.kind, power.level)
    return {"int": top.get("int"), "con": top.get("con"),
            "speed": permanent_player_speed(snapshot), "rocket_success": success}


class Fight:
    """One open fight (persisted in the life summary while it lasts)."""

    def __init__(self, snapshot, depth: int, policy=None) -> None:
        from hengbot import finale_style  # the S1 seam
        quest, race = TARGETS[depth]
        player = snapshot.player
        self.depth, self.quest, self.race = depth, quest, race
        self.style = finale_style.finale_style(snapshot)
        self.floor = list(snapshot.floor_key)
        self.start_turn = self.last_turn = snapshot.turn
        self.hp_start = player.hp
        self.max_hp = player.max_hp
        self.prev_hp = player.hp
        self.player_turns = 0
        self.damage: list = []
        self.damage_total = 0
        self.damage_max = 0
        self.damage_turns = 0
        self.potions = {name: 0 for name in POTIONS}
        self.carried = {name: _carried(snapshot, kind) for name, kind in POTIONS.items()}
        self.teleport_carried = _carried(snapshot, TELEPORT)
        self.summons = 0
        self.uses = {"banish": 0, "destruction": 0, "teleport": 0}
        self.target_hp: list = []
        self.target_seen = 0
        self.stat_drains = 0
        self.stat_use = list(player.stat_use)
        self.restores = {name: 0 for name in RESTORES}
        self.restore_carried = {name: _carried(snapshot, kind) for name, kind in RESTORES.items()}
        self.rockets = {"fired": 0, "failed": 0}
        self.spells = dict(NO_SPELLS)
        self.spell_pending = False
        self.restore_mana_carried = _carried(snapshot, RESTORE_MANA)
        self.max_mp = player.max_mp
        self.start = start_figures(policy, snapshot)
        self.rocket_pending = False
        self.last_reason = ""

    def as_record(self) -> dict:
        return dict(self.__dict__)

    @classmethod
    def from_record(cls, stored: dict) -> "Fight":
        fight = cls.__new__(cls)
        fight.__dict__.update(stored)
        return fight

    def note(self, snapshot, reason: str, fresh: bool, key: str = "") -> None:
        """One decision on the fight's floor (``fresh``: a board not decided on before; ``key``
        the decision's keys)."""
        from hengbot import summon_response  # import cycle
        player = snapshot.player
        if snapshot.turn > self.last_turn:
            self.player_turns += 1
            lost = max(0, self.prev_hp - player.hp)
            self.damage_turns += 1
            self.damage_total += lost
            self.damage_max = max(self.damage_max, lost)
            if len(self.damage) < DAMAGE_ROWS:
                self.damage.append(lost)
        self.prev_hp = player.hp
        self.last_turn = max(self.last_turn, snapshot.turn)
        for name, kind in POTIONS.items():
            now = _carried(snapshot, kind)
            if now < self.carried[name]:
                self.potions[name] += self.carried[name] - now
            self.carried[name] = now
        self._note_stats(snapshot)
        teleport = _carried(snapshot, TELEPORT)
        if teleport < self.teleport_carried:
            self.uses["teleport"] += self.teleport_carried - teleport
        self.teleport_carried = teleport
        if fresh:
            self.summons += sum(len(summon_response.summons_of(message))
                                for message in snapshot.messages)
        target = _target(snapshot, self.race)
        if target is not None:
            self.target_seen += 1
            step = health_step(target.hp, target.max_hp)
            if (not self.target_hp or self.target_hp[-1][1] != step) and len(self.target_hp) < HP_ROWS:
                self.target_hp.append([snapshot.turn, step])
        text = str(reason or "")
        self._note_rocket(snapshot, key, fresh)
        self._note_spell(snapshot, text, fresh)
        if any(word in text.casefold() for word in BANISH_WORDS):
            self.uses["banish"] += 1
        if text.endswith(HOLD_REASON):
            self.holds = getattr(self, "holds", 0) + 1
        self.last_reason = text[:REASON_CHARS]

    def _note_rocket(self, snapshot, key: str, fresh: bool) -> None:
        """A powered Rocket's outcome is the next fresh board's: a failure line, else a cast.  A
        record opened before these counters starts them here."""
        rockets = getattr(self, "rockets", None) or {"fired": 0, "failed": 0}
        if fresh and getattr(self, "rocket_pending", False):
            lines = [str(message) for message in snapshot.messages]
            if any(failed in line for line in lines for failed in ROCKET_FAILED):
                rockets["failed"] += 1
            self.rocket_pending = False
        if str(key or "").startswith(ROCKET_KEY):
            rockets["fired"] += 1
            self.rocket_pending = True
        self.rockets = rockets

    def _note_spell(self, snapshot, reason: str, fresh: bool) -> None:
        """A Mana Storm's outcome is the next fresh board's: a failure line, else a cast; the
        Restore Mana drunk is the pack's stack falling.  A record opened before these counters
        starts them here."""
        spells = getattr(self, "spells", None) or dict(NO_SPELLS)
        if fresh and getattr(self, "spell_pending", False):
            lines = [str(message) for message in snapshot.messages]
            if any(failed in line for line in lines for failed in STORM_FAILED):
                spells["failed"] += 1
            self.spell_pending = False
        if reason == STORM_REASON:
            spells["cast"] += 1
            self.spell_pending = True
        now = _carried(snapshot, RESTORE_MANA)
        before = getattr(self, "restore_mana_carried", now)
        if now < before:
            spells["restore_mana"] += before - now
        self.restore_mana_carried = now
        self.spells = spells

    def _note_stats(self, snapshot) -> None:
        """A drain event: a stat the sheet marks drained below the previous board's value; the
        restores: the pack's Restoring mushrooms and Restore potions falling.  A record opened
        before these counters starts them here."""
        player = snapshot.player
        before = getattr(self, "stat_use", None) or []
        drained = set(player.drained_stats)
        if len(before) == len(player.stat_use) == len(STAT_NAMES) and any(
                name in drained and now < was
                for name, now, was in zip(STAT_NAMES, player.stat_use, before)):
            self.stat_drains = getattr(self, "stat_drains", 0) + 1
        self.stat_use = list(player.stat_use)
        restores = getattr(self, "restores", None) or {name: 0 for name in RESTORES}
        carried = getattr(self, "restore_carried", None) or {}
        for name, kind in RESTORES.items():
            now = _carried(snapshot, kind)
            if name in carried and now < carried[name]:
                restores[name] = restores.get(name, 0) + carried[name] - now
            carried[name] = now
        self.restores, self.restore_carried = restores, carried

    def record(self, abort: str, end_hp: int | None) -> dict:
        """The closed fight's line."""
        turns = self.damage_turns
        return {
            "version": VERSION, "depth": self.depth, "quest": self.quest, "target": self.race,
            "style": getattr(self, "style", None),
            "floor": self.floor, "start_turn": self.start_turn, "end_turn": self.last_turn,
            "game_turns": self.last_turn - self.start_turn, "player_turns": self.player_turns,
            "hp_start": self.hp_start, "hp_end": end_hp, "max_hp": self.max_hp,
            "damage_per_player_turn": {
                "mean": round(self.damage_total / turns, 1) if turns else None,
                "p95": _p95(self.damage), "max": self.damage_max if turns else None,
                "turns": turns},
            "potions": dict(self.potions), "summons": self.summons, "uses": dict(self.uses),
            "stat_drains": getattr(self, "stat_drains", 0),
            "rockets": dict(getattr(self, "rockets", None) or {"fired": 0, "failed": 0}),
            "spells": dict(getattr(self, "spells", None) or NO_SPELLS),
            "max_mp": getattr(self, "max_mp", None),
            **{name: (getattr(self, "start", None) or {}).get(name) for name in START_FIGURES},
            "restores": dict(getattr(self, "restores", None) or {}),
            "holds": getattr(self, "holds", 0),
            "target_seen_boards": self.target_seen, "target_hp": list(self.target_hp),
            "abort": abort,
        }


class FinaleFights:
    """The life's open fight and the closed lines not written yet."""

    def __init__(self) -> None:
        self.open: Fight | None = None
        self.closed: list = []   # this process only: written by life_records ``observe``
        self.count = 0           # fights closed this life

    def as_record(self) -> dict:
        return {"version": VERSION, "count": self.count,
                "open": None if self.open is None else self.open.as_record()}

    @classmethod
    def from_record(cls, stored) -> "FinaleFights":
        fights = cls()
        if not isinstance(stored, dict) or int(stored.get("version", 0)) != VERSION:
            return fights
        fights.count = int(stored.get("count", 0))
        if isinstance(stored.get("open"), dict):
            try:
                fights.open = Fight.from_record(stored["open"])
            except (TypeError, KeyError, ValueError):
                fights.open = None
        return fights

    def _close(self, abort: str, end_hp: int | None) -> None:
        if self.open is None:
            return
        self.closed.append(self.open.record(abort, end_hp))
        self.count += 1
        self.open = None

    def note(self, policy, snapshot, reason: str, fresh: bool, key: str = "") -> None:
        """One decision: open, go on with or close the fight of this board."""
        depth = finale_floor(snapshot)
        fight = self.open
        if fight is not None and list(snapshot.floor_key) != fight.floor:
            if _quest_done(snapshot, fight.depth):
                self._close("killed", snapshot.player.hp)
            else:
                self._close(self._left_why(policy, fight), snapshot.player.hp)
            fight = None
        if depth is None:
            return
        if fight is None:
            if _quest_done(snapshot, depth):
                return  # nothing to fight on this visit (angband_finale_battle ``done_on_arrival``)
            fight = self.open = Fight(snapshot, depth, policy)
        fight.note(snapshot, reason, fresh, key)
        if _quest_done(snapshot, depth):
            self._close("killed", snapshot.player.hp)

    def note_destruction(self) -> None:
        """A *Destruction* use this decision made (life_records ``note_use``)."""
        if self.open is not None:
            self.open.uses["destruction"] += 1

    def die(self, snapshot) -> None:
        """The life ended on the fight (life_records ``write_end``)."""
        hp = getattr(getattr(snapshot, "player", None), "hp", None)
        self._close("death", hp)

    @staticmethod
    def _left_why(policy, fight: Fight) -> str:
        from hengbot import angband_finale_battle  # import cycle
        held = getattr(policy, angband_finale_battle.MEMORY, None)
        why = tuple(getattr(held, "recall_why", ()) or ())
        if why and list(getattr(held, "floor", None) or ()) == fight.floor:
            return "recall:" + "+".join(why)
        return "left-floor:" + (fight.last_reason or "")

    def write(self, summary_path) -> None:
        """Append the closed lines to ``FILE`` beside the life summary."""
        if not self.closed:
            return
        path = Path(summary_path).with_name(FILE)
        lines = "".join(json.dumps(line, ensure_ascii=False) + "\n" for line in self.closed)
        try:
            with path.open("a", encoding="utf-8") as file:
                file.write(lines)
        except OSError:
            return  # kept for the next decision's write
        self.closed = []
