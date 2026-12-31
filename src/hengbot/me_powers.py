"""The Magic-Eater's absorbed utility powers as one table (owner 2026-10-31, #47).

Owner: 「魔道具術師の二段階目で取り込んだ魔法道具の使用ロジックを作る。それぞれ効果を
確認して使用ルールを提案。」 -> on the proposal: 「案はこれで良い。今後条件を追加する
可能性があること、取り込み魔法道具は今後も増えることに留意して保守性を維持するように
作って。」 (memory me-stage2-power-usage-decision-20261031).

Effects (the game's source; ``do_cmd_magic_eater`` calls ``staff_effect`` with
powerful=false, cmd-item/cmd-magiceat.cpp:577):
 - 周辺感知 (sval 9): map_area(DETECT_RAD_MAP 30), terrain only, no secret doors
   (spell-kind/spells-floor.cpp:153-199).
 - ドア/階段感知 (13): detect_doors + detect_stairs (30), discloses secret doors.
 - 邪悪存在感知 (15): detect_monsters_evil (30); the marked monsters go to the
   existing detected-threat rungs (no new retreat rule).  It is also cast before the floor's other
   utility powers (traps, map, light) on a cell no fresh monster detection covers
   (``undetected-before-utility``, n1-e life-006 2026-12-09: a teleport's landing cast three of
   them before it looked for monsters).
 - トラップ感知 (12): detect_traps (30, known): CAVE_IN_DETECT within range - 1
   (spells-detection.cpp:73-77).  The area is not on the board, so it is
   remembered here from the use points (trap-detect-rod-only, 2026-10-23).
   Owner 2026-11-22 (asked 「取り込んだトラップ感知を、害の無い敵（眠っている弱い敵など）が見えている
   時にも唱えますか？」, answered 「害の無い敵の横でも唱える」): ``beside_harmless``, as the mapping.
   n1-c life-220 (Angband 49F, 2026-11-22 10:24): five sleeping ogres in view of the arrival stair
   held it back, and deep_fall_guard left the floor by the up stairs instead.
 - 光 (8): lite_area(2d8, radius 2) and lite_room; nothing in a DARKNESS
   dungeon (spell-kind/spells-lite.cpp:331-348).
 - トラップ解除 (rod 14, wand 4): disarm_trap(dir) (cmd-zaprod.cpp:168,
   cmd-zapwand.cpp:118; spell-kind/spells-beam.cpp:50), a PROJECT_THRU beam
   of KILL_TRAP (effect/effect-feature.cpp:156): removes the traps on its
   line, discloses secret doors and unlocks doors; on a chest it removes the
   trap and the lock (effect/effect-item.cpp:201).
 - トラップ/ドア破壊 (wand 5): destroy_door(dir) (spells-beam.cpp:38), KILL_DOOR
   (effect-feature.cpp:191): destroys the traps and the doors on its line.
   Both are aimed (get_aim_dir, cmd-magiceat.cpp:543,563).  Owner 2026-11-01
   「魔道具術師が罠を解除するとき、トラップ解除やトラップ/ドア破壊を取り込み済なら
   使用する」: they are asked with the trap the bot would disarm (the walk's
   trap step, policy_navigation._step_toward, or the chest pipeline's disarm
   phase) and the disarm command stays the fallback.
 - テレポート・アウェイ (rod 13, wand 3): teleport_monster(dir, MAX_PLAYER_SIGHT
   * 5) (cmd-zaprod.cpp:160, cmd-zapwand.cpp:110; spell-kind/spells-teleport.cpp:91),
   a PROJECT_BEAM of AWAY_ALL along the aimed line up to the projection range
   (project_hook): every monster on it is teleported away unless it resists
   (effect/effect-monster-evil.cpp:7-30 effect_monster_away_resist: only a
   RES_TELE race resists, always when it is also UNIQUE or RES_ALL, else when
   its level beats randint1(100)).  Owner 2026-11-01 (#47 D57) 「勝てない敵が
   射程内にいればいつでも使って良い」: aimed at a visible hostile the
   engagement judgement (``_engagement_is_winnable`` on that monster, with the
   damage per action me_ranged_first would deal beside it) says cannot be
   beaten, whether or not a scroll could be read, but a left target the beam sends away less
   often than ``me_capability.RELIABLE_MIN_SUCCESS`` (RES_TELE by its level) gives way to the
   leave's readable Teleportation (``_resisted_scroll_first``, n1-d life-002 2026-12-07), as a
   stunned cast gives way to a surer scroll (``_stunned_scroll_first``).  ``threat_key`` asks the
   THREAT occasion once per visible hostile, nearest first, from the dungeon
   ladder after the emergency consumables.  Owner 2026-11-02 「テレポート
   アウェイがあるなら初手でフォルンをどかす。」: the QUEST_OPENING occasion is
   asked with a quest plan's opening target (quest_opening_away).  Owner 2026-11-22 「撃つ」
   (the 11-01 words take a monster known only by detection with a line of fire): on a 50F+
   floor whose *Destruction* is spent, while the Recall is awaited, the SENSED_THREAT occasion
   is asked with each awake detected hostile (``sensed_threat_key``), aimed at its cell
   (``@y,x``: the executor moves the target cursor there in the free mode; project_hook adds
   PROJECT_THRU, so the beam runs the line through the cell, spells-launcher.cpp:262-267, and
   AWAY_ALL takes any monster on it, seen or not).
 - 全感知 (rod 6): detect_all(detect_rad) (cmd-item/cmd-zaprod.cpp:107,
   spell-kind/spells-detection.cpp:622): traps, doors, stairs, gold, objects,
   invisible and normal monsters, a superset of detect_monsters_evil.  Owner
   2026-11-01 「全感知のロッドの使い方について　邪悪感知を使うタイミングで全感知が
   使用可能なら代わりに使用する。安全なら強力発動で使う。」: the Detect Evil row
   names it ``preferred`` (cast in the row's place whenever it is usable), and
   its row's ``powerful`` "when-safe" casts it through Powerful Activation
   (me_powerful_activation; rod_effect's powerful radius is DETECT_RAD * 3 / 2,
   cmd-zaprod.cpp:50, for the same charge, cmd-magiceat.cpp:488).
 - Hunting (owner 2026-11-02 「ランダムクエスト討伐対象やガーディアンを討伐するとき、
   対象が邪悪なら邪悪感知を用いて探す」, 「全感知を使うケースは対象が邪悪であることに
   拘らない」): the "hunt-target-unseen" trigger of both rows asks hunt_target
   for the hunted race shown nowhere; a row casts only when its effect reveals
   that race (hunt_target.REVEALS), so Detect Evil searches for an EVIL target
   and the rod for any.  hunt_target.route_key then walks to the shown cell.
 - スピード (staff 22): set_acceleration, 16-45 turns (speed_dose).  Owner 2026-11-04
   「魔道具術師　取り込んだスピードが残10回以上なら、特にピンチでなくても戦闘時加速する」
   「成功率8割以上のときに限定して」: ``fight_key`` asks the FIGHT occasion in place of a
   decided attack on an awake hostile (attack_answer), after every survival rung.
 - 50F+ (PLAN-50F section 4, owner 2026-11-11 for C6 「2 3 5を入れる」): 4.3 the Detect Evil row
   (and its preferred rod) is cast again once the player stands DEEP_REDETECT_WALK from the
   floor's latest landed monster detection (``deep-explore-redetect``); 4.4 (lighting a dark
   room only while no strong sleeper was in the light's reach) is replaced by the owner's
   2026-11-22 「50F以降は使わない」: on 50F+ the Light row answers neither the dark room nor the
   zero light radius (the light-sensitive neighbour, an attack, keeps it);
   4.9 the Speed row is also cast on the floor rung once per floor visit while not hasted
   (``deep-arrival-unhasted``).
 - 50F+ (owner 2026-11-26 「50F以降は全感知のロッドを持つ」, deep_detection_rod): the absorbed rod is
   also cast before every step out of the trap-detected area (``deep-undetected-step``); with no use
   of it the Detect Traps staff is (its detect_traps clears CAVE_UNSAFE as the rod's does: n1-c
   life-224 rested 1360 game turns for the rod on 95F with 44 Detect Traps charges, 2026-11-28).
Every detection and mapping radius is a third in a DARKNESS dungeon.  A failed
cast (「呪文をうまく唱えられなかった！」) takes a turn and keeps the charge.

One row of ``POWERS`` per power: its kind/sval (the key is ``m`` + kind +
I2A(sval)), the effect, the named triggers, a priority, optional preferred
powers (served in the row's place, at its triggers, whenever usable), an
optional fallback (served when the row's own power has no charge), named
requirements and an optional ``POWERFUL`` condition (when it holds the power
is cast through Powerful Activation, ``U`` + kind + I2A(sval)).  A
trigger is a small named predicate in ``TRIGGERS`` with the decision
occasions that ask it (``power_key`` is called from the dungeon ladder with
one occasion: the floor rung after the survival rungs, the dark-locomotion
rung, the rest rung and the secret-wall search rung; the trap occasion
comes with the trap to aim at).  Adding a power is one
row; adding a condition is one predicate and its name in a row.

Common rules (approved): never while a hostile is visible or the character
was just hit (a row marked ``beside_harmless`` is also cast while every
visible hostile is harmless by the combat ladder's danger judgement, owner
2026-11-01 「脅威でなければ感知する」; the disarming rows likewise, owner
2026-11-01 「脅威でなければ使う」; a row marked ``against_hostile`` is cast
at a hostile, so neither rule applies to it), never with 0 charges (``me_capability.charges``: the last list the
game displayed, else the absorption record), a utility row never below
``me_capability.RELIABLE_MIN_SUCCESS`` on this board (``settles``), never in town or the wilderness, and a failed use is
retried for the same trigger at the same place on the same floor until
``FAILURES_PER_PLACE`` failures (owner 2026-10-31 「最大5回まで同じ場所で試す」).
Stage 1 (Identify, Treasure Location) keeps its owners in me_staff_sequence
and policy_fundraising.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field, replace
from functools import cached_property
from typing import Callable

from hengbot import safety_watch, wall_digger_sound
from hengbot.class_roles import casts_realm_spells
from hengbot.magic_eater_devices import PLAYER_CLASS_MAGIC_EATER, power_command_refused
from hengbot.me_device_attacks import observe_lists
from hengbot.me_staff_sequence import (
    POWER_NAMES, SV_STAFF_DETECT_DOOR, SV_STAFF_DETECT_EVIL, SV_STAFF_DETECT_TRAP,
    SV_STAFF_LITE, SV_STAFF_MAPPING,
)
from hengbot import attack_answer, hunt_target, me_capability, me_power_success, me_ranged_first
from hengbot.anaguma_geometry import interior
from hengbot.me_device_policy import devices
from hengbot.model import (
    SV_ROD_DETECTION, SV_ROD_DISARMING, SV_ROD_MAPPING, SV_ROD_TELEPORT_AWAY, SV_STAFF_SPEED, SV_WAND_DISARMING,
    SV_WAND_TELEPORT_AWAY,
    SV_WAND_TRAP_DOOR_DEST, TVAL_ROD, TVAL_WAND, Position, game_distance,
)
from hengbot.policy_constants import DEEP_FLOOR_DEPTH, DIRECTION_KEYS, MONSTER_SPELL_MAX_RANGE
from hengbot.projection_path import projection_path
from hengbot.protocol import PROTOCOL_LEGACY, PROTOCOL_SCREEN_PARITY


REASON = "me-power"
MEMORY = "_me_power_floor"
# The row kinds of a caster's realm spells (realm_spells ``ROW_KINDS``: "spell" the Sorcery's,
# "chaos-spell" the Chaos realm's, supervisor 2026-12-14): their success is the shown list's.
SPELL_ROW_KINDS = frozenset({"spell", "chaos-spell"})
# Decision occasions (the ladder rungs that ask the table).
FLOOR = "floor"
DARK = "dark"
REST = "rest"
SECRET_SEARCH = "secret-search"
TRAP = "trap"            # asked with the trap the bot would disarm
TRAP_CELL = "trap-cell"  # asked by quest25_battle for a map trap cell not yet settled
THREAT = "threat"        # asked with each visible hostile (threat_key)
# Asked with each awake hostile known only by detection while the Recall is awaited on a 50F+
# floor whose *Destruction* is spent (sensed_threat_key, owner 2026-11-22 「撃つ」).
SENSED_THREAT = "sensed-threat"
QUEST_OPENING = "quest-opening"  # asked with a quest plan's opening target (quest_opening_away)
FIGHT = "fight"          # asked in place of a decided attack (fight_key)
# Asked by a quest plan missing the cells of remaining enemies (quest_detect_remaining, owner
# 2026-11-20 「残りの敵を探す時は感知を使うこと」).
QUEST_REMAINING = "quest-remaining"
SEALED = "sealed"        # asked by area_mapping in a sealed pocket
LOOT_ENCLOSURE = "loot-enclosure"  # asked by area_mapping for loot in unmapped surroundings
MAP_AREA = "map-area"    # the effect whose area mapped_area reads
# Asked by deep_t1_verdict before a leave read only from remembered T1s' assumed approach
# (``REDETECT_REASON``, coordinator 2026-12-08): the Rod of Detection's cast, the fresh board decides.
DEEP_T1_REDETECT = "deep-t1-redetect"
# Asked by threat_tiers ``remembered_approach_key`` on the *Destruction* cell its walk reached,
# the monster it went to not shown (supervisor 2026-12-31, n1-c life-259).
APPROACH_UNSEEN = "approach-target-unseen"

DETECT_RAD = 30          # spell/spells-util.h DETECT_RAD_DEFAULT / DETECT_RAD_MAP
LITE_RADIUS = 2          # cmd-usestaff.cpp lite_area(..., 2)
F_LIT_STANDARD = 0       # terrain-definition.h: a glowing grid in view
# A room's edge cell has five floor neighbours; a dungeon tunnel is one cell
# wide (an open space, not a corridor, is what lite_room can light).
OPEN_SPACE_NEIGHBOURS = 5
# Failed casts of one power for one trigger at one place before it is given
# up there (owner 2026-10-31 「最大5回まで同じ場所で試す」).
FAILURES_PER_PLACE = 5
# Owner 2026-11-04 「残10回以上」: the Speed row's charges.
FIGHT_SPEED_MIN_CHARGES = 10
# cmd-usestaff.cpp set_acceleration(randint1(30) + 15), one tick per 10 game turns:
# the shortest haste, for the boards whose speed field cannot show it (at +0 it is
# blank, _player_hasted).
HASTE_MIN_GAME_TURNS = 160
# PLAN-50F (deep-dive 2026-11-10/11, section 4), owner 2026-11-11 for its C6 「2 3 5を入れる」:
# items 2 (4.3 detection cadence), 3 (4.4 lighting rooms) and 5 (4.9 speed), each "only on
# 50F+" (the plan's floors where 「50F以降は敵が強い」): policy_constants.DEEP_FLOOR_DEPTH.
# 4.3 「Re-detect after walking 25 cells from the last detection (half of DETECT_RAD 30 +
# margin)」: game distance from the latest landed monster detection of the floor visit.
DEEP_REDETECT_WALK = 25
_NEIGHBOURS = tuple((dy, dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dy or dx)

# cmd-magiceat.cpp: the kind question ([A] staff, [B] wand, [C] rod) and the
# power letter, I2A(sval) below 26, then '0' + sval - 26.
KIND_LETTER = {"staff": "A", "wand": "B", "rod": "C"}


def encode_letter(sval: int) -> str:
    return chr(ord("a") + sval) if sval < 26 else str(sval - 26)


def decode_letter(letter: str) -> int:
    return ord(letter) - ord("a") if letter.isalpha() else int(letter) + 26


def kind_of(letter: str) -> str:
    return next(kind for kind, each in KIND_LETTER.items() if each == letter)


@dataclass(frozen=True)
class Power:
    kind: str
    sval: int
    names: tuple[str, str]       # the list's baseitem name (ja, en)
    effect: str
    radius: int
    priority: int
    triggers: tuple[str, ...]
    fallback: tuple | None = None  # (kind, sval) served when this has no charge
    preferred: tuple = ()          # (kind, sval) served in this row's place when usable
    powerful: str | None = None    # a POWERFUL condition: then cast by Powerful Activation
    requires: tuple[str, ...] = ()
    darkness_scaled: bool = True  # radius / 3 in a DARKNESS dungeon
    aimed: bool = False           # me_device_attacks_input asks no direction
    beside_harmless: bool = False  # also while the visible hostiles are not a threat
    against_hostile: bool = False  # cast at a hostile: the hostile/hit rules do not apply

    @property
    def ident(self) -> tuple:
        # (kind, sval): staff 15 (Detect Evil) is not wand 15 (Magic Missile).
        return (self.kind, self.sval)

    @property
    def letter(self) -> str:
        return encode_letter(self.sval)

    @property
    def key(self) -> str:
        return "m" + KIND_LETTER[self.kind] + self.letter


POWERS = (
    # Owner 2026-11-01 「邪悪感知を使うタイミングで全感知が使用可能なら代わりに使用する。
    # 安全なら強力発動で使う。」: the rod serves the Detect Evil row's triggers.
    # Owner 2026-11-02 「対象が邪悪であることに拘らない」: the rod's own trigger
    # searches for any hunted race; the Detect Evil row's only for an EVIL one.
    # n1-e life-006 (``UNDETECTED_BEFORE_UTILITY``): also before a floor utility cast on a cell no
    # fresh monster detection covers.
    Power("staff", SV_STAFF_DETECT_EVIL, POWER_NAMES[SV_STAFF_DETECT_EVIL],
          "detect-evil", DETECT_RAD, 10,
          ("new-floor", "before-rest", "hunt-target-unseen", "deep-explore-redetect",
           "quest-remaining-unseen", "undetected-before-utility", APPROACH_UNSEEN),
          preferred=(("rod", SV_ROD_DETECTION),)),
    Power("rod", SV_ROD_DETECTION, devices()[(TVAL_ROD, SV_ROD_DETECTION)].names,
          "detect-all", DETECT_RAD, 10, ("hunt-target-unseen", "quest-remaining-unseen",
                                         "deep-undetected-step", wall_digger_sound.DETECT_TRIGGER,
                                         "deep-monsters-undetected",
                                         DEEP_T1_REDETECT, APPROACH_UNSEEN),
          powerful="when-safe"),
    # Owner 2026-11-22 「害の無い敵の横でも唱える」 (as the mapping's 「脅威でなければ感知する」).
    Power("staff", SV_STAFF_DETECT_TRAP, POWER_NAMES[SV_STAFF_DETECT_TRAP],
          "detect-traps", DETECT_RAD, 20, ("new-floor", "left-detected-trap-area", "trap-cell-unsettled",
                                           "deep-undetected-step"),
          beside_harmless=True),
    Power("staff", SV_STAFF_MAPPING, POWER_NAMES[SV_STAFF_MAPPING],
          MAP_AREA, DETECT_RAD, 30,
          ("after-destruction", "new-floor", "stairs-needed-and-unknown", "sealed-pocket",
           "loot-unreachable", "loot-enclosure"),
          fallback=("staff", SV_STAFF_DETECT_DOOR), beside_harmless=True),
    # The same effect (cmd-zaprod.cpp:102), asked only where the owner named 周辺感知.
    Power("rod", SV_ROD_MAPPING, me_capability.names("rod", SV_ROD_MAPPING),
          MAP_AREA, DETECT_RAD, 31, ("after-destruction", "sealed-pocket", "loot-enclosure"),
          beside_harmless=True),
    Power("staff", SV_STAFF_DETECT_DOOR, POWER_NAMES[SV_STAFF_DETECT_DOOR],
          "detect-doors-stairs", DETECT_RAD, 40, ("before-secret-search",)),
    Power("staff", SV_STAFF_LITE, POWER_NAMES[SV_STAFF_LITE],
          "lite-area", LITE_RADIUS, 50,
          ("light-radius-zero", "dark-room", "light-sensitive-adjacent"),
          requires=("not-darkness-dungeon",), darkness_scaled=False),
    # The Disarming powers keep the doors, so they come first; the rod
    # is ready again sooner than the wand (both refill, me_device_attacks' regenmagic
    # note), so it comes before the wand.  Owner 2026-11-01 「脅威でなければ
    # 使う」: beside harmless visible hostiles, as the mapping.
    Power("rod", SV_ROD_DISARMING, devices()[(TVAL_ROD, SV_ROD_DISARMING)].names,
          "disarm-trap", 0, 60, ("trap-to-disarm",), darkness_scaled=False, aimed=True,
          beside_harmless=True),
    Power("wand", SV_WAND_DISARMING, devices()[(TVAL_WAND, SV_WAND_DISARMING)].names,
          "disarm-trap", 0, 61, ("trap-to-disarm",), darkness_scaled=False, aimed=True,
          beside_harmless=True),
    Power("wand", SV_WAND_TRAP_DOOR_DEST, devices()[(TVAL_WAND, SV_WAND_TRAP_DOOR_DEST)].names,
          "destroy-trap-door", 0, 62, ("trap-to-disarm",), darkness_scaled=False, aimed=True,
          beside_harmless=True),
    # The rod is ready again sooner than the wand (both refill, me_device_attacks'
    # regenmagic note), so it comes before the wand.
    Power("rod", SV_ROD_TELEPORT_AWAY, devices()[(TVAL_ROD, SV_ROD_TELEPORT_AWAY)].names,
          "teleport-away", 0, 70, ("unbeatable-in-range", "sensed-t1-in-line", "quest-opening-target"),
          powerful="given-up-target", darkness_scaled=False,
          aimed=True, against_hostile=True),
    Power("wand", SV_WAND_TELEPORT_AWAY, devices()[(TVAL_WAND, SV_WAND_TELEPORT_AWAY)].names,
          "teleport-away", 0, 71, ("unbeatable-in-range", "sensed-t1-in-line", "quest-opening-target"),
          powerful="given-up-target", darkness_scaled=False,
          aimed=True, against_hostile=True),
    Power("staff", SV_STAFF_SPEED, me_capability.names("staff", SV_STAFF_SPEED),
          "speed", 0, 80, ("fight-unhasted", "deep-arrival-unhasted"),
          requires=("fight-speed-charges", "speed-reliable"),
          darkness_scaled=False, against_hostile=True),
)
BY_KEY = {power.ident: power for power in POWERS}


def _used_row(ident) -> Power:
    """The row of a remembered use: a power of this table, else a caster's spell row
    (realm_spells, kind "spell"), whose uses share the floor memory."""
    row = BY_KEY.get(tuple(ident))
    if row is None:
        from hengbot import realm_spells  # import cycle (realm_spells reads this module)
        row = realm_spells.row_of(ident)
    return row


@dataclass(frozen=True)
class Use:
    served: tuple      # (kind, sval) of the row whose trigger fired
    used: tuple        # (kind, sval) cast: the row's own power or its fallback
    trigger: str
    position: Position
    turn: int
    reason: str = ""
    key: str = ""                   # the posted key (an aimed power's ends in its direction)
    target: Position | None = None  # what an aimed power was aimed at
    map_forgotten: bool = False     # a *Destruction* wiped what this mapping showed


@dataclass
class FloorMemory:
    """What the powers did on the current floor visit (reset on a floor change)."""
    floor: tuple
    turn: int
    uses: list = field(default_factory=list)
    failed: Counter = field(default_factory=Counter)  # (used ident, trigger, position) -> failures
    pending: Use | None = None


@dataclass(frozen=True)
class Context:
    policy: object
    snapshot: object
    occasion: str
    memory: FloorMemory
    target: Position | None = None  # the trap of the TRAP occasion, the hostile of THREAT

    @property
    def position(self) -> Position:
        return self.snapshot.player.position

    def distance(self, other: Position) -> int:
        return game_distance(self.position, other)

    def uses_of(self, power: Power) -> list:
        """Uses that served this row or cast this power."""
        return [use for use in self.memory.uses if power.ident in (use.served, use.used)]

    def darkness(self) -> bool | None:
        info = getattr(self.policy, "_dungeon_knowledge", {}).get(self.snapshot.floor_key[0])
        return None if info is None else "DARKNESS" in info.flags

    def radius(self, power: Power, *, unknown_is_dark: bool = False) -> int:
        """The power's radius here; ``unknown_is_dark`` takes the DARKNESS third
        when the dungeon is not in the knowledge (the smaller area is the safe
        reading of what a cast covered)."""
        darkness = self.darkness()
        if power.darkness_scaled and (darkness or (unknown_is_dark and darkness is None)):
            return power.radius // 3
        return power.radius

    @property
    def aim(self) -> str | None:
        """The direction key of a beam that reaches ``target``, else None; for SENSED_THREAT
        the target cell (``@y,x``) when a projection reaches it, and for THREAT that cell when no
        direction's straight line reaches the target.

        n1-b life-454 (Mountain 30F, 2026-12-13 13:10): 腐敗ビホルダー (T1, 2700 HP) stood at
        (32,136) and (33,132)/(33,130) off every 8-way line from the player; the direction-only
        aim read None, the THREAT Teleport Away never asked, and the ladder shot it with the
        absorbed powers instead.  The target cursor's cell aim is the one SENSED_THREAT has sent
        since 2026-11-22 (``beam_cell``, the beam runs through the aimed cell)."""
        if self.target is None:
            return None
        if self.occasion not in (SENSED_THREAT, THREAT):
            return beam_direction(self.policy, self.snapshot, self.position, self.target)
        if self.occasion == THREAT and (direction := beam_direction(
                self.policy, self.snapshot, self.position, self.target)) is not None:
            return direction
        cell = beam_cell(self.policy, self.snapshot, self.position, self.target)
        return None if cell is None else f"@{cell.y},{cell.x}"

    @cached_property
    def target_hostile(self):
        """The visible hostile on ``target`` (for SENSED_THREAT the detected one), else None."""
        shown = (self.snapshot.detected_monsters if self.occasion == SENSED_THREAT
                 else self.policy._physical_hostiles(self.snapshot))
        return next((monster for monster in shown
                     if monster.hostile and monster.position == self.target), None)

    @cached_property
    def hostile_visible(self) -> bool:
        return bool(self.policy._physical_hostiles(self.snapshot))

    @cached_property
    def threat_visible(self) -> bool:
        return visible_threat(self.policy, self.snapshot)


def beam_cell(policy, snapshot, origin: Position, target: Position) -> Position | None:
    """The cell to aim a beam at (the target cursor's free mode) so that it passes ``target``,
    the nearest such cell to ``target`` first, else None.

    project_hook adds PROJECT_THRU (spell-kind/spells-launcher.cpp:262-267): the beam runs the
    line from the player through the aimed cell up to get_max_range().  The line toward the
    target itself may meet a wall the target's own line to the player passes (the path is not
    symmetric): n1-c life-219 (2026-11-22 05:56:12) 『マダム・デビ』 at (34,27) breathed at the
    player at (37,17) along (35,22)-(36,21), while the player's line to (34,27) stops at the
    wall (36,22); aimed at (34,26) it passes her.  A known grid that stops the player's
    projection ends the beam (policy._stops_player_projection, glass too, as beam_direction);
    an unknown grid does not, as the monster's own line reads it (line_of_fire ``danger``):
    telepathy shows it through grids never seen.

    Only a cell the target cursor can stand on is aimed at: decide_change_panel clamps the free
    cursor to 1..height-2 and 1..width-2 (target/target-setter.cpp:562-564), and the key's
    ``@y,x`` admits no negative row (me_device_attacks_input ``_KEY``).  n1-b lives 457 and 458
    (2026-12-14 05:02/05:59, 迷宮 16F/17F, 22 rows): from (12,2) the nearest passing cell
    toward the threat was (-2,3) off the map; the admission refused ``mBd@-2,3``, and the
    restart posted it again.  The floor edge is anaguma_geometry ``interior``'s."""
    cells = [Position(y, x)
             for y in range(origin.y - MONSTER_SPELL_MAX_RANGE, origin.y + MONSTER_SPELL_MAX_RANGE + 1)
             for x in range(origin.x - MONSTER_SPELL_MAX_RANGE, origin.x + MONSTER_SPELL_MAX_RANGE + 1)
             if (y, x) != (origin.y, origin.x) and y >= 1 and x >= 1
             and interior(snapshot, Position(y, x))]
    cells.sort(key=lambda cell: (max(abs(cell.y - target.y), abs(cell.x - target.x)),
                                 cell.y, cell.x))
    for cell in cells:
        if target in projection_path(
                origin, cell, MONSTER_SPELL_MAX_RANGE,
                lambda position: policy._stops_player_projection(snapshot, position), through=True):
            return cell
    return None


def beam_direction(policy, snapshot, origin: Position, target: Position) -> str | None:
    """The direction key whose beam reaches ``target``, else None.

    project_hook aims one grid away in the direction with PROJECT_THRU
    (spell-kind/spells-launcher.cpp:262-267, floor/geometry.h:203-210), so the
    beam runs the straight line up to get_max_range(); a known grid that stops
    the player's projection ends it (policy._stops_player_projection: a glass wall
    too).
    """
    dy, dx = target.y - origin.y, target.x - origin.x
    if (dy, dx) == (0, 0) or not (dy == 0 or dx == 0 or abs(dy) == abs(dx)):
        return None
    step = ((dy > 0) - (dy < 0), (dx > 0) - (dx < 0))
    path = projection_path(
        origin, Position(origin.y + step[0], origin.x + step[1]), MONSTER_SPELL_MAX_RANGE,
        lambda position: policy._stops_player_projection(snapshot, position), through=True)
    return DIRECTION_KEYS[step] if target in path else None


# -- triggers: one named predicate each ---------------------------------------

def _new_floor(ctx, power):
    return not ctx.uses_of(power)


def _needed_stairs(ctx):
    """'up' while returning on foot, 'down' while descending, else None."""
    policy, snapshot = ctx.policy, ctx.snapshot
    if policy._returning_to_town:
        if snapshot.player.recalling or policy._dungeon_recall_units(snapshot) > 0:
            return None
        return "up"
    return None if policy._descent_is_blocked(snapshot) else "down"


def _stairs_known(ctx, needed):
    """A stair the navigation owner would still walk to (its own predicate)."""
    policy, snapshot = ctx.policy, ctx.snapshot
    if needed == "down":
        return bool(policy._usable_downstairs(snapshot))
    return any(policy._is_upstairs_target(snapshot, g) for g in snapshot.grids.values())


def _stairs_needed_and_unknown(ctx, power):
    # Again only DETECT_RAD from every earlier use (the area it mapped).
    radius = ctx.radius(power)
    if any(ctx.distance(use.position) < radius for use in ctx.uses_of(power)):
        return False
    needed = _needed_stairs(ctx)
    return needed is not None and not _stairs_known(ctx, needed)


def _outside_mapped_area(ctx, power):
    """The player stands outside every live map of this floor visit (mapped_area.floor_discs: the
    casts, the devices, the scroll) while the floor is still being explored: the map is cast again
    where the last one ends (owner 2026-11-27 「魔法の地図は探索効率を大幅に向上させるので
    うまく使うと良いだろう」).  Not while Word of Recall counts down or the explore has stalled
    (explored_floor.stalled: the map stopped growing)."""
    from hengbot import explored_floor, mapped_area  # import cycle

    if ctx.snapshot.player.recalling or explored_floor.stalled(ctx.policy, ctx.snapshot):
        return False
    return not any(ctx.distance(centre) < radius
                   for centre, radius in mapped_area.floor_discs(ctx.policy, ctx.snapshot))


def _loot_unreachable(ctx, power):
    """Owner 2026-11-13 「経路が見つからない時に周辺感知を使う」: the loot walk found loot it saw with
    no known way to it on the last boards (loot_frontier), and no earlier use mapped here."""
    from hengbot import loot_frontier

    radius = ctx.radius(power)
    if any(ctx.distance(use.position) < radius for use in ctx.uses_of(power)):
        return False
    return loot_frontier.unreachable_recently(ctx.policy, ctx.snapshot, LOOT_UNREACHABLE_GAME_TURNS)


# The loot walk's note stays fresh for one player turn at normal speed and a few boards beyond.
LOOT_UNREACHABLE_GAME_TURNS = 30


def _before_rest(ctx, power):
    return not any(use.position == ctx.position for use in ctx.uses_of(power))


def _before_secret_search(ctx, power):
    radius = ctx.radius(power)
    return all(ctx.distance(use.position) >= radius for use in ctx.uses_of(power))


def _left_detected_trap_area(ctx, power):
    # CAVE_IN_DETECT is set within range - 1 of each use: on its edge the
    # next step can leave the area.
    edge = ctx.radius(power) - 1
    uses = ctx.uses_of(power)
    return bool(uses) and all(ctx.distance(use.position) >= edge for use in uses)


def _light_radius_zero(ctx, power):
    return not _deep_floor(ctx) and ctx.policy._is_dark(ctx.snapshot)


def _floor_cell(grid):
    return (grid is not None and grid.known and grid.passable
            and not grid.wall and not grid.is_door)


def _dark_room(ctx, power):
    """An open space whose floor beyond the light radius is not lit.

    The board carries no CAVE_ROOM; protocol 3 prints a glowing floor in
    view as F_LIT_STANDARD (view/display-map.cpp:169-183), so a lit room
    shows its floor beyond the player's light and a dark one does not.

    Owner 2026-11-22 (n1-c life-219, Angband 80F: the dark-room light woke 『マダム・デビ』, whose
    breaths took 180, 300 and 298 before the death; asked 「深層ではライトエリアを使わないように
    指定したはずだが？」, answered 「50F以降は使わない」): never on a DEEP_FLOOR_DEPTH floor.  Until
    then PLAN-50F 4.4 (owner 2026-11-11 C6 「3」) lit a deep dark room unless a strong sleeper was
    in the light's reach, and its strength was the melee judgment alone
    (``_material_melee_fight`` of the sleepers within the light's reach), which an insulting
    breather passed.  The room light wakes every asleep monster on a grid it lights: SMART
    always, STUPID 1 in 10, others 1 in 4 (spell-kind/spells-lite.cpp cave_temp_room_lite).
    """
    if _deep_floor(ctx):
        return False
    snapshot = ctx.snapshot
    radius = snapshot.light_radius
    if (not isinstance(radius, int) or radius < 1 or ctx.policy._is_dark(snapshot)
            or any(ctx.distance(use.position) <= power.radius for use in ctx.uses_of(power))):
        return False
    here = ctx.position
    open_cells = sum(_floor_cell(snapshot.grid_at(Position(here.y + dy, here.x + dx)))
                     for dy, dx in _NEIGHBOURS)
    if open_cells < OPEN_SPACE_NEIGHBOURS:
        return False
    ring = [Position(here.y + dy, here.x + dx)
            for dy in range(-radius - 1, radius + 2) for dx in range(-radius - 1, radius + 2)
            if game_distance(here, Position(here.y + dy, here.x + dx)) == radius + 1]
    grids = [snapshot.grid_at(cell) for cell in ring]
    if any(_floor_cell(grid) and grid.map_lighting == F_LIT_STANDARD for grid in grids):
        return False
    if not any(grid is None or not grid.known for grid in grids):
        return False
    return True


def _aimed_once(ctx, trigger) -> bool:
    """The target is on a beam's line and no power was aimed at it for
    ``trigger`` on this floor."""
    return ctx.aim is not None and not any(
        use.trigger == trigger and use.target == ctx.target for use in ctx.memory.uses)


def _trap_to_disarm(ctx, power):
    """Once per trap (a use that took its turn and left the trap leaves it to
    the disarm command)."""
    return _aimed_once(ctx, "trap-to-disarm")


def _quest_opening_target(ctx, power):
    """Once per quest plan's opening target on this floor visit (the target
    need not be in sight: the beam follows the aimed line)."""
    return _aimed_once(ctx, "quest-opening-target")


def _light_sensitive_adjacent(ctx, power):
    """A detected (not visible) hostile beside the player that light hurts."""
    races = ctx.policy._monrace_knowledge
    return any(
        monster.hostile and ctx.position.distance_to(monster.position) <= 1
        and "HURT_LITE" in getattr(races.get(monster.race_id), "flags", ())
        for monster in ctx.snapshot.detected_monsters)


def teleport_resist_chance(knowledge) -> float:
    """The chance the Teleport Away's beam leaves a monster of this race where it stands
    (effect_monster_away_resist, effect/effect-monster-evil.cpp:7-20, reads
    judge_teleport_resistance, monster/monster-info.cpp:206-223): 0 without RES_TELE (or with no
    race knowledge); 1 for a RES_TELE race that is UNIQUE or RES_ALL
    (MonraceDefinition::is_teleport_immune, system/monrace/monrace-definition.cpp:185-192); else
    it resists when ``level > randint1(100)``, (level - 1) / 100."""
    flags = getattr(knowledge, "flags", frozenset())
    if "RES_TELE" not in flags:
        return 0.0
    if flags & {"UNIQUE", "RES_ALL"}:
        return 1.0
    return min(max(getattr(knowledge, "level", 0) - 1, 0), 100) / 100


def _resists_teleport_surely(ctx, monster) -> bool:
    """effect_monster_away_resist: a RES_TELE race that is UNIQUE or RES_ALL."""
    return teleport_resist_chance(ctx.policy._monrace_knowledge.get(monster.race_id)) >= 1.0


def _cast_radius(ctx, use) -> int:
    """The radius an earlier use detected: rod_effect's powerful detect_rad is
    DETECT_RAD_DEFAULT * 3 / 2 (cmd-item/cmd-zaprod.cpp:50)."""
    radius = ctx.radius(_used_row(use.used))
    return radius * 3 // 2 if use.reason.endswith(POWERFUL_SUFFIX) else radius


# Owner 2026-11-02 「一定の時間ごとに使い直す」, 「1,000ゲームターン」: the hunted
# target moves, so the search is also cast again this long after the latest
# use that could have revealed it, wherever the player stands.
HUNT_REDETECT_GAME_TURNS = 1000


def _hunt_target_unseen(ctx, power):
    """The hunted random-quest target or guardian is shown nowhere, this row's
    effect reveals its race, and every earlier use that would have revealed it
    is at least its radius away (again only after moving the detection radius,
    as the mapping row) or the latest of them is HUNT_REDETECT_GAME_TURNS old
    (owner 2026-11-02, hunt_target), or a cast stop of the 99F/100F search asks it now
    (quest_target_search ``cast_stop_due``, 2026-12-27)."""
    from hengbot import quest_target_search  # import cycle
    policy = ctx.policy
    race = hunt_target.unseen_race(policy, ctx.snapshot)
    if race is None:
        return False
    flags = hunt_target.race_flags(policy, race)
    if not hunt_target.REVEALS[power.effect](flags):
        return False
    return (redetect_due(ctx.snapshot, ctx.snapshot.player.position, _revealing_uses(ctx, flags))
            or quest_target_search.cast_stop_due(policy, ctx.snapshot))


def _approach_target_unseen(ctx, power):
    """A monster the approach to *Destruction* went to is in the use's reach from this cell but not
    shown (threat_tiers ``approach_unseen``), this row's effect reveals its race, and no use that
    reveals it landed on this cell since the approach last saw one of its targets: a detection
    lasts one board, so the one that started the walk does not show the target where it ends."""
    from hengbot import threat_tiers  # import cycle
    seen, races = threat_tiers.approach_unseen(ctx.policy, ctx.snapshot)
    for race in races:
        flags = hunt_target.race_flags(ctx.policy, race)
        if hunt_target.REVEALS[power.effect](flags) and not any(
                position == ctx.position and turn > seen
                for position, _radius, turn in _revealing_uses(ctx, flags)):
            return True
    return False


def _quest_remaining_unseen(ctx, power):
    """A quest plan misses the cells of a remaining race this row's effect reveals (owner 2026-11-20
    「残りの敵を探す時は感知を使うこと」, quest_detect_remaining), and the cast adds to what the fresh
    detections cover at the radius of the power that serves the row (Powerful Activation's when it is
    so cast)."""
    from hengbot import quest_detect_remaining

    used = _serving(ctx, power, "quest-remaining-unseen")
    if used is None:
        return False
    radius = ctx.radius(used)
    return quest_detect_remaining.trigger_due(ctx, power, radius * 3 // 2 if _powerful(ctx, used) else radius)


def _revealing_uses(ctx, flags) -> list:
    """(position, radius, turn) of every landed use that would have shown such a race."""
    return [(use.position, _cast_radius(ctx, use), use.turn) for use in ctx.memory.uses
            if (reveals := hunt_target.REVEALS.get(_used_row(use.used).effect)) and reveals(flags)]


def revealing_radius(policy, snapshot, flags) -> int:
    """The largest plain radius of an absorbed power with a charge whose cast can show such a
    race (its powerful reach depends on the moment, so it is not counted), else 0."""
    ctx = Context(policy, snapshot, FLOOR, None)
    return max((ctx.radius(power, unknown_is_dark=True) for power in POWERS
                if (reveals := hunt_target.REVEALS.get(power.effect)) and reveals(flags)
                and _charges(ctx, power) > 0), default=0)


def revealing_casts(policy, snapshot, flags) -> list:
    """``_revealing_uses`` of this floor visit, for a search outside the rows."""
    memory = getattr(policy, MEMORY, None)
    if memory is None or memory.floor != snapshot.floor_key:
        return []
    return _revealing_uses(Context(policy, snapshot, FLOOR, memory), flags)


def redetect_due(snapshot, position, casts) -> bool:
    """The search spacing: every earlier cast is its radius away, or the latest is old."""
    if not casts or snapshot.turn - max(turn for _, _, turn in casts) >= HUNT_REDETECT_GAME_TURNS:
        return True
    return all(game_distance(position, centre) >= radius for centre, radius, _ in casts)


def _area_mapping():
    # area_mapping imports this module (the rows, the hostile rule).
    from hengbot import area_mapping

    return area_mapping


def _after_destruction(ctx, power):
    return _area_mapping().due_after_destruction(ctx)


def _sealed_pocket(ctx, power):
    """area_mapping asks only when the map is wanted."""
    return True


def _status_rung_first(policy, snapshot, monster) -> bool:
    """Owner 2026-11-12 (「巻物の手当てを先にする」: 「09-18 の決まりの巻物の手当てを今までどおり
    先にし、テレポート・アウェイはその後。life-346 の死に方を繰り返さない。」): a monster the 09-18
    rungs leave by scroll -- an awake paralyser in contact, by blow or by spell in sight
    (``policy._paralyzer_prevention_key``, paralyzer_contact), or a confusion / paralysis attacker
    of the status-threat rung (``_unresisted_melee_status_threats`` with its floor latch) -- is
    left to them when it reads T1 alone only by the fear / blindness exclusion (``t2_withheld``,
    owner 2026-11-11), not sent away from here."""
    from hengbot import paralyzer_contact, threat_tiers
    if monster.asleep or not threat_tiers.tiered(policy, snapshot, [monster]).t2_withheld:
        return False
    if policy._paralyzing_monsters(snapshot, [monster]) and (
            paralyzer_contact.in_contact(policy, snapshot, monster)
            or paralyzer_contact.spell_contact(policy, snapshot, monster)):
        return True
    latch = getattr(policy, "_status_threat_latch", None)
    latched = latch[1] if latch is not None and latch[0] == snapshot.floor_key else frozenset()
    return bool(policy._unresisted_melee_status_threats(snapshot, [monster], latched=latched))


# A stunned player (timed-effect/player-stun.cpp, by ``stun_rank``, PlayerStunRank 0-5): the
# Magic-Eater's failure chance adds get_magic_chance_penalty (:135-153) before its cap of 95
# (cmd-magiceat.cpp:484-487; me_power_success owns it); a scroll's read fails on
# get_item_chance_penalty (:162-178, object-use/item-use-checker.cpp check_stun,
# read-execution.cpp:94).
STUN_MAGIC_PENALTY = me_power_success.STUN_MAGIC_PENALTY
STUN_ITEM_PENALTY = (0, 0, 0, 5, 10, 100)
MAX_FAILURE = me_power_success.MAX_FAILURE
_stun_rank = me_power_success.stun_rank


def _base_level(ident) -> int | None:
    """The BaseitemDefinitions level of a power the bot knows it of (the attack powers and
    the survival powers), else None."""
    from hengbot.me_device_attacks import POWERS
    from hengbot.me_loadout_offense import SURVIVAL_POWERS

    ident = tuple(ident)
    if ident in POWERS:
        return POWERS[ident].level
    survival = SURVIVAL_POWERS.get(ident)
    return survival[1] if survival is not None else None


def stunned_success(policy, snapshot, ident) -> int | None:
    """The power's success percent under the board's current stun (me_power_success: the game's
    rate, else the displayed row less the stun it was shown under); None without a displayed
    row, which is what says the power is absorbed."""
    if tuple(ident)[0] in SPELL_ROW_KINDS:
        # A caster's spell (realm_spells): its shown fail under this board's stun.
        from hengbot import realm_spells  # import cycle
        return realm_spells.success(policy, snapshot, ident[1])
    row = me_capability.observed_row(policy, *ident)
    if row is None:
        return None
    return me_power_success.success_percent(policy, snapshot, ident[0], _base_level(ident), row=row)


def unstunned_success(policy, snapshot, ident) -> int:
    """The power's success percent with no stun (me_power_success: the game's rate, else the
    displayed row less the stun it was shown under); 0 without a displayed row."""
    if tuple(ident)[0] in SPELL_ROW_KINDS:
        from hengbot import realm_spells  # import cycle
        return realm_spells.success(policy, snapshot, ident[1], stunned=False) or 0
    row = me_capability.observed_row(policy, *ident)
    if row is None:
        return 0
    rate = me_power_success.success_percent(policy, snapshot, ident[0], _base_level(ident),
                                            row=row, stun=0)
    return int(row.get("success") or 0) if rate is None else rate


def _stunned_scroll_first(ctx, power) -> bool:
    """Stunned, a readable Teleportation scroll is surer than the power: the THREAT power gives
    way and the leave reads the scroll (n1-b life-377, 80F 2026-11-12 13:46: stunned by a
    plasma bolt, the absorbed Teleport Away cast at 97% displayed failed and 混沌の王族
    killed the player; the scroll the sensed leave named was in the pack)."""
    snapshot = ctx.snapshot
    if not snapshot.player.stunned:
        return False
    if ctx.policy._escape_scroll(snapshot, teleport_only=True) is None:
        return False
    success = stunned_success(ctx.policy, snapshot, power.ident)
    return success is None or 100 - STUN_ITEM_PENALTY[_stun_rank(snapshot.player)] > success


def _resisted_scroll_first(ctx, monster) -> bool:
    """The tiers leave ``monster`` and the Teleportation the leave reads is surer than the beam:
    the beam sends it away (``teleport_resist_chance``) less often than the bot's reliable line
    (me_capability ``RELIABLE_MIN_SUCCESS``), a Teleportation scroll can be read
    (policy ``_escape_scroll``, teleport only: none beside a teleport follower) and the
    self-teleport may be read on this board (deep_teleport ``allows``: on 50F+ only on the 即死
    board, owner 2026-11-14).  The THREAT power gives way, as for the stun
    (``_stunned_scroll_first``), and the leave reads the scroll.

    n1-d life-002 (鉄獄 49F, 2026-12-07 16:52, decisions 15487-15488): the absorbed Teleport Away
    was aimed twice at ナイトクローラー (race 744, RES_TELE, level 54: resists 53%) beside the
    player; the game answered 「ナイトクローラーには耐性がある！」 both times while its stings
    drained CON (max HP 620 to 593) and a second one closed in.  13 Teleportation scrolls were
    carried and the tiers' leave of it was decided (T1)."""
    from hengbot import deep_teleport  # import cycle
    policy, snapshot = ctx.policy, ctx.snapshot
    sends_away = 1.0 - teleport_resist_chance(policy._monrace_knowledge.get(monster.race_id))
    if sends_away * 100 >= me_capability.RELIABLE_MIN_SUCCESS:
        return False
    if policy._escape_scroll(snapshot, teleport_only=True) is None:
        return False
    return deep_teleport.allows(policy, snapshot)


def _unbeatable_in_range(ctx, power):
    """A visible hostile on a beam's line that this character cannot beat.

    Threat tiers plan step 6 (inventory 2.4): where the tiers act, it is a monster the tiers
    leave, T1 or a T2 that is not a selected target (``threat_tiers.leave_due`` on it alone);
    elsewhere, and where the tiers do not decide (T3, past the cost cap), today's winnability.
    Not while stunned with a surer Teleportation scroll to read (``_stunned_scroll_first``), nor
    at a left monster that resists the beam too often while the leave's scroll can be read
    (``_resisted_scroll_first``), nor on a faster confuser in contact that the confuser leave
    teleports away from (confuser_contact ``leaves``), nor at a monster the free attacks beat on
    its own (the raw reading T3) that the engagement's decided side alone holds at the leave."""
    monster, policy = ctx.target_hostile, ctx.policy
    if monster is None or ctx.aim is None or _resists_teleport_surely(ctx, monster):
        return False
    if _stunned_scroll_first(ctx, power):
        return False
    from hengbot import confuser_contact, threat_tiers  # import cycle
    if confuser_contact.leaves(policy, ctx.snapshot, monster):
        return False  # the confuser leave's own teleport (owner 2026-11-12, 11-14)
    leave = threat_tiers.leave_due(policy, ctx.snapshot, [monster])
    if leave and threat_tiers.alone_t3(policy, ctx.snapshot, monster):
        # Held at the leave only by the engagement's decided side (``threat_tiers.decided``,
        # 「境に余裕を持たせる」): on its own the free attacks beat it, so it is not what cannot be
        # beaten, the owner's 2026-11-16 「飛ばした敵が単独で T1 の時だけ」 reading of a sent-away
        # monster (sent_away_t1 ``_t1``: the raw reading alone).  n1-b life-454 (Mountain 30F,
        # 2026-12-13 13440065): the summoned ミイラ (race 390, its 1-turn prediction 0, raw T3)
        # read T1 from the group of 腐敗ビホルダー, which had gone out of view, and the absorbed
        # Teleport Away was spent on it.
        return False
    if leave and _status_rung_first(policy, ctx.snapshot, monster):
        return False
    # Also where the tiers do not decide (None: past the cost cap) and the winnability below
    # answers: n1-b life-454 (13440046, 腐敗ビホルダー's reading capped) would else beam a 56%
    # resister before the leave's Recall and scroll.
    if leave is not False and _resisted_scroll_first(ctx, monster):
        return False
    if leave is not None:
        return leave
    return not policy._engagement_is_winnable(
        ctx.snapshot, [monster],
        damage_against=lambda each: me_ranged_first.best_expected(policy, ctx.snapshot, each))


def _sensed_unbeatable_in_fire(ctx, power):
    """Owner 2026-11-22 「撃つ」: the SENSED_THREAT target (an awake hostile known only by
    detection) cannot be beaten alone (threat_tiers ``alone_t1``, judged from contact as the
    sensed T1 rules read one), has a line of fire to the player (line_of_fire ``danger``), the
    player's beam reaches its cell (``aim``), and it does not surely resist (RES_TELE with
    UNIQUE or RES_ALL).  n1-c life-219 (Angband 80F, 2026-11-22 05:56:12, decisions 14437-14443):
    the *Destruction* spent, the Recall awaited, 『マダム・デビ』 awake 10 off behind the
    telepathy alone; the bot waited ('5') through her confusion, nether and chaos breaths and
    died to 混沌 after the Teleportation."""
    from hengbot import line_of_fire, threat_tiers  # import cycle

    monster = ctx.target_hostile
    return (monster is not None and not monster.asleep and ctx.aim is not None
            and not _resists_teleport_surely(ctx, monster)
            and line_of_fire.danger(ctx.policy, ctx.snapshot, monster)
            and threat_tiers.alone_t1(ctx.policy, ctx.snapshot, monster, contact=True))


def _deep_floor(ctx) -> bool:
    return ctx.snapshot.dungeon_level >= DEEP_FLOOR_DEPTH


# The effects whose cast shows the monsters around it (the Detect Evil row and its preferred rod).
MONSTER_DETECTIONS = frozenset({"detect-evil", "detect-all", "detect-monsters"})


def _deep_explore_redetect(ctx, power):
    """PLAN-50F 4.3 (owner 2026-11-11 C6 「2」): on 50F+, the floor's monster detection again once
    the player stands DEEP_REDETECT_WALK from the latest landed one.  The arrival cast is the
    new-floor trigger's; a Recall already read ends the visit, so it does not re-detect."""
    if not _deep_floor(ctx) or ctx.snapshot.player.recalling:
        return False
    casts = [use for use in ctx.memory.uses if _used_row(use.used).effect in MONSTER_DETECTIONS]
    if not casts:
        return False
    latest = max(casts, key=lambda use: use.turn)
    return ctx.distance(latest.position) >= DEEP_REDETECT_WALK


# The effects whose cast shows every monster kind (spells-detection.cpp detect_all :622-647 runs
# detect_monsters_invis and detect_monsters_normal; detect_monsters_normal :353 shows every visible
# kind): not Detect Evil (detect_monsters_evil :443, the EVIL flag only).
ALL_MONSTER_DETECTIONS = frozenset({"detect-all", "detect-monsters"})


def all_monster_detection_due(policy, snapshot, landed=()) -> bool:
    """On 50F+ (not while Recall counts down): no all-monster detection (``ALL_MONSTER_DETECTIONS``,
    an absorbed power or a caster's spell of this floor memory, or one of ``landed``: the positions
    of other landed ones, deep_detection_rod's carried rod) landed on this floor visit within
    ``DEEP_REDETECT_WALK`` of the player.

    Supervisor 2026-11-29 (owner 「危険なモンスターを事前に破壊で排除できなかったことに問題があると
    思う。」): n1-b life-423 arrived on Angband 90F with its absorbed Rod of Detection charging; the
    new-floor detection fell back to Detect Evil, which does not show せっかくだから『コンバット越前』
    (GOOD, L85, +60, born awake); it was first known by telepathy at 16 cells, one board before its
    rockets.  Of the 63 races native to 80F+ (MonraceDefinitions.jsonc), 57 read T1 from contact
    on that board and 15 of them are not EVIL (9 GOOD; 3 of the 15 have no mind for telepathy)."""
    if (snapshot.in_town or snapshot.dungeon_level < DEEP_FLOOR_DEPTH
            or snapshot.player.recalling):
        return False
    here = snapshot.player.position
    memory = getattr(policy, MEMORY, None)
    uses = memory.uses if memory is not None and memory.floor == snapshot.floor_key else ()
    places = [use.position for use in uses if _used_row(use.used).effect in ALL_MONSTER_DETECTIONS]
    places.extend(landed)
    return not any(game_distance(place, here) < DEEP_REDETECT_WALK for place in places)


def latest_all_monster_detection(policy, snapshot, landed_turns=()) -> int | None:
    """The game turn of the floor visit's latest landed all-monster detection
    (``ALL_MONSTER_DETECTIONS`` of this floor memory, and ``landed_turns``: deep_detection_rod's
    carried rod), None without one."""
    memory = getattr(policy, MEMORY, None)
    uses = memory.uses if memory is not None and memory.floor == snapshot.floor_key else ()
    turns = [use.turn for use in uses if _used_row(use.used).effect in ALL_MONSTER_DETECTIONS]
    turns.extend(landed_turns)
    return max(turns, default=None)


def digger_detection_due(policy, snapshot, landed_turns=()) -> bool:
    """Not while Recall counts down: a wall-digging sound (wall_digger_sound keeps the 50F+ ones only)
    heard after the floor's latest all-monster detection with no awake hostile shown (wall_digger_sound ``unanswered``,
    coordinator 2026-12-19, n1-b life-461 88F: 『破壊スル者』, EMPTY_MIND and not EVIL, dug unseen
    while the bot explored within DEEP_REDETECT_WALK of a detection 710 game turns old)."""
    if snapshot.player.recalling:
        return False
    return wall_digger_sound.unanswered(
        policy, snapshot, latest_all_monster_detection(policy, snapshot, landed_turns))


UNDETECTED_BEFORE_UTILITY = "undetected-before-utility"
# The floor triggers that answer a hostile the board already shows (the light at a detected
# light-sensitive neighbour): no stand-still utility cast to look around before.
HOSTILE_ANSWER_TRIGGERS = frozenset({"light-sensitive-adjacent"})


def monster_detection_covers(ctx) -> bool:
    """A landed monster detection of this floor visit (``MONSTER_DETECTIONS``: the Detect Evil row,
    the rod, a caster's Detect Monsters) still covers the player's cell: cast within its radius
    (``_cast_radius``) less than HUNT_REDETECT_GAME_TURNS ago (the hunt's 「一定の時間ごとに使い直す」,
    owner 2026-11-02: what it showed has moved since).  Each cast is weighed by its own age: an old
    cast near the cell is not freshened by a newer one elsewhere (``redetect_due`` reads the hunt's
    spacing, where the newest cast decides)."""
    return any(ctx.distance(use.position) < _cast_radius(ctx, use)
               and ctx.snapshot.turn - use.turn < HUNT_REDETECT_GAME_TURNS
               for use in ctx.memory.uses if _used_row(use.used).effect in MONSTER_DETECTIONS)


def floor_utility_due(ctx) -> bool:
    """A utility row of this character's table (not ``against_hostile``, not a monster detection)
    is due on ``ctx.occasion`` and would be served now: the cast ``power_key`` would make in its
    place (its hostile rule, its serving power, its trigger)."""
    if casts_realm_spells(ctx.snapshot.player.class_id):
        from hengbot import realm_spells  # import cycle
        rows, serving = realm_spells._rows(), realm_spells._serving
    else:
        rows, serving = POWERS, _serving
    for row in rows:
        if row.against_hostile or row.effect in MONSTER_DETECTIONS or not _hostiles_allow(ctx, row):
            continue
        for name in row.triggers:
            trigger = TRIGGERS[name]
            if name in HOSTILE_ANSWER_TRIGGERS or ctx.occasion not in trigger.occasions:
                continue
            if serving(ctx, row, name) is not None and trigger.due(ctx, row):
                return True
    return False


def _undetected_before_utility(ctx, power):
    """The monster detection before the floor's other utility casts (traps, map, light) on a cell no
    fresh monster detection covers (``monster_detection_covers``): each of them stands still a turn,
    and the light wakes the sleepers it reaches (spells-lite.cpp cave_temp_room_lite).

    n1-e life-006 (Mountain 42F, 2026-12-09 00:26, bot-7f18df9a8): after the escape's Teleportation
    (1556545, HP 236/457) the landing (43,102) cast Detect Traps (``left-detected-trap-area``),
    Magic Mapping (``stairs-needed-and-unknown``) and Light (``dark-room``) before Detect Evil came
    for the rest (``before-rest``); the floor's last monster detection was the arrival's 1875 game
    turns before, 12 cells away.  The next board was HP 15: a flock of 大鷲 and 『グワイヒア』 had
    grabbed and dropped the player among ドラウグル・スカージ and their kin.  What the detection shows
    goes to the existing threat rungs (no new rule)."""
    return (not monster_detection_covers(ctx) and not _detection_given_up_here(ctx)
            and floor_utility_due(ctx))


def _detection_given_up_here(ctx) -> bool:
    """A monster detection already failed FAILURES_PER_PLACE times at this place for some trigger
    (owner 2026-10-31 「最大5回まで同じ場所で試す」): this trigger does not start another five."""
    return any(count >= FAILURES_PER_PLACE for (used, _trigger, place), count in ctx.memory.failed.items()
               if place == ctx.position and _used_row(used).effect in MONSTER_DETECTIONS)


def _deep_monsters_undetected(ctx, power):
    """``all_monster_detection_due`` on this board: the rod row's cast in place of the Detect Evil
    fallback's (deep_detection_rod waits for the rod's recharge when it has no use)."""
    from hengbot import deep_detection_rod  # import cycle

    return all_monster_detection_due(ctx.policy, ctx.snapshot,
                                     deep_detection_rod.landed_places(ctx.policy, ctx.snapshot))


def _deep_digger_heard(ctx, power):
    """``digger_detection_due`` on this board: the rod row's cast (deep_detection_rod waits for the
    rod's recharge when it has no use)."""
    from hengbot import deep_detection_rod  # import cycle

    return digger_detection_due(ctx.policy, ctx.snapshot,
                                deep_detection_rod.landed_turns(ctx.policy, ctx.snapshot))


def _deep_undetected_step(ctx, power):
    """Owner 2026-11-26 「50F以降は全感知のロッドを持つ」 (deep_detection_rod): on 50F+, a walkable
    neighbour not trap-detected yet (the board's ``unsafe_rows``): the arrival and every step out
    of the area the last detection covered."""
    from hengbot import deep_detection_rod  # import cycle (door_detect_cover reads this module)

    return _deep_floor(ctx) and deep_detection_rod.undetected_step(ctx.policy, ctx.snapshot)


def _deep_arrival_unhasted(ctx, power):
    """PLAN-50F 4.9 (owner 2026-11-11 C6 「5」): on 50F+ the floor visit starts hasted, 「the first
    moves of a floor decide whether a pack reaches the character」.  Once per floor visit: not
    hasted (the speed field) and no cast of this row landed on the floor.  The row's 11-04
    requirements hold here too (at least FIGHT_SPEED_MIN_CHARGES charges, a reliable cast); no
    potion is drunk for it (the plan asks the absorbed Speed only)."""
    return (_deep_floor(ctx) and not ctx.policy._player_hasted(ctx.snapshot)
            and not ctx.uses_of(power))


def _fight_unhasted(ctx, power):
    """Not hasted (the speed field), and no landed cast's shortest haste still runs."""
    return not ctx.policy._player_hasted(ctx.snapshot) and all(
        ctx.snapshot.turn - use.turn >= HASTE_MIN_GAME_TURNS for use in ctx.uses_of(power))


@dataclass(frozen=True)
class Trigger:
    name: str
    occasions: frozenset
    due: Callable
    takes_fallback: bool = True  # False: only the row's own effect answers it


TRIGGERS = {trigger.name: trigger for trigger in (
    Trigger("new-floor", frozenset({FLOOR}), _new_floor),
    Trigger("stairs-needed-and-unknown", frozenset({FLOOR}), _stairs_needed_and_unknown),
    # Owner 2026-11-13 named 周辺感知: its Door/Stairs fallback does not map.
    Trigger("loot-unreachable", frozenset({FLOOR}), _loot_unreachable, takes_fallback=False),
    Trigger("before-rest", frozenset({REST}), _before_rest),
    Trigger(UNDETECTED_BEFORE_UTILITY, frozenset({FLOOR}), _undetected_before_utility),
    Trigger("before-secret-search", frozenset({SECRET_SEARCH}), _before_secret_search),
    Trigger("left-detected-trap-area", frozenset({FLOOR}), _left_detected_trap_area),
    Trigger("light-radius-zero", frozenset({DARK}), _light_radius_zero),
    Trigger("dark-room", frozenset({FLOOR}), _dark_room),
    Trigger("light-sensitive-adjacent", frozenset({FLOOR, DARK}), _light_sensitive_adjacent),
    Trigger("trap-to-disarm", frozenset({TRAP}), _trap_to_disarm),
    # Owner 2026-11-09 「罠探知があるなら使用することで確定」: the caller asks once per cell.
    Trigger("trap-cell-unsettled", frozenset({TRAP_CELL}), lambda ctx, power: True),
    Trigger("unbeatable-in-range", frozenset({THREAT}), _unbeatable_in_range),
    Trigger("sensed-t1-in-line", frozenset({SENSED_THREAT}), _sensed_unbeatable_in_fire),
    Trigger("quest-opening-target", frozenset({QUEST_OPENING}), _quest_opening_target),
    Trigger("hunt-target-unseen", frozenset({FLOOR}), _hunt_target_unseen),
    Trigger("quest-remaining-unseen", frozenset({QUEST_REMAINING}), _quest_remaining_unseen),
    Trigger("deep-explore-redetect", frozenset({FLOOR}), _deep_explore_redetect),
    Trigger("deep-undetected-step", frozenset({FLOOR}), _deep_undetected_step, takes_fallback=False),
    Trigger(wall_digger_sound.DETECT_TRIGGER, frozenset({FLOOR}), _deep_digger_heard,
            takes_fallback=False),
    Trigger("deep-monsters-undetected", frozenset({FLOOR}), _deep_monsters_undetected,
            takes_fallback=False),
    Trigger(DEEP_T1_REDETECT, frozenset({DEEP_T1_REDETECT}), lambda ctx, power: True,
            takes_fallback=False),
    Trigger(APPROACH_UNSEEN, frozenset({APPROACH_UNSEEN}), _approach_target_unseen),
    Trigger("fight-unhasted", frozenset({FIGHT}), _fight_unhasted),
    Trigger("deep-arrival-unhasted", frozenset({FLOOR}), _deep_arrival_unhasted),
    # Owner 2026-11-05 named 周辺感知: its Door/Stairs fallback does not map.
    Trigger("after-destruction", frozenset({FLOOR}), _after_destruction, takes_fallback=False),
    Trigger("sealed-pocket", frozenset({SEALED}), _sealed_pocket, takes_fallback=False),
    # Owner 2026-11-18 「周辺感知があれば使用して入口を探す。」: sealed_loot asks once an enclosure.
    Trigger("loot-enclosure", frozenset({LOOT_ENCLOSURE}), _sealed_pocket, takes_fallback=False),
    # Owner 2026-11-27 「魔法の地図は探索効率を大幅に向上させる」: a caster's Magic Mapping row only.
    Trigger("outside-mapped-area", frozenset({FLOOR}), _outside_mapped_area, takes_fallback=False),
)}

REQUIREMENTS = {
    # Never in a DARKNESS dungeon (lite_area does nothing); unknown is not proof.
    "not-darkness-dungeon": lambda ctx: ctx.darkness() is False,
    "fight-speed-charges": lambda ctx: me_capability.charges(
        ctx.policy, ctx.snapshot, "staff", SV_STAFF_SPEED) >= FIGHT_SPEED_MIN_CHARGES,
    "speed-reliable": lambda ctx: me_capability.reliable(
        ctx.policy, ctx.snapshot, ("staff", SV_STAFF_SPEED)),
}


def _activation():
    # me_powerful_activation imports this module (kind letters, retry bound).
    from hengbot import me_powerful_activation

    return me_powerful_activation


@safety_watch.watched("me_powers._when_safe")  # record only (owner 2026-11-15 Q9)
def _when_safe(ctx) -> bool:
    """「安全なら」: no visible hostile, not just hit, and the HP cost leaves the
    character above the ladder's low-HP rungs (me_powerful_activation.pays_safely)."""
    return (not ctx.hostile_visible and not getattr(ctx.policy, "_took_damage", False)
            and _activation().pays_safely(ctx.policy, ctx.snapshot))


def _given_up_target(ctx) -> bool:
    """Owner 2026-11-22 (the n1-b life-415 question, verbatim answer 「近づかず、強力発動も駆使して
    排除する」): the Teleport Away aimed at the quest target the Recall is decided away from
    (destruction_use ``target_given_up``) is cast through Powerful Activation while its HP cost
    is paid safely (me_powerful_activation.pays_safely): wand_effect / rod_effect send it
    MAX_PLAYER_SIGHT * 8 instead of * 5 (cmd-item/cmd-zapwand.cpp:110-115,
    cmd-zaprod.cpp:160-165; teleport_away places it at least half that far,
    spells-teleport.cpp:122).  A QUESTOR is no bar: only RESIST_TELEPORT resists
    (effect-monster-evil.cpp:7-30)."""
    from hengbot import destruction_use  # import cycle

    monster = ctx.target_hostile
    return (monster is not None and destruction_use.target_given_up(ctx.policy, ctx.snapshot)
            and monster.race_id == destruction_use.walk_spared_race(ctx.policy, ctx.snapshot)
            and _activation().pays_safely(ctx.policy, ctx.snapshot))


POWERFUL = {"when-safe": _when_safe, "given-up-target": _given_up_target}
POWERFUL_SUFFIX = ":powerful"


def _powerful(ctx, power) -> bool:
    return power.powerful is not None and POWERFUL[power.powerful](ctx)


# -- charges, gates and the producer ------------------------------------------

def _charges(ctx, power) -> int:
    return me_capability.charges(ctx.policy, ctx.snapshot, *power.ident)


@safety_watch.watched("me_powers._gate")  # record only (owner 2026-11-15 Q9)
def _gate(policy, snapshot) -> bool:
    player = snapshot.player
    return (
        (player.class_id == PLAYER_CLASS_MAGIC_EATER or casts_realm_spells(player.class_id))
        and getattr(snapshot, "protocol_version", PROTOCOL_LEGACY) >= PROTOCOL_SCREEN_PARITY
        and not snapshot.in_town and not snapshot.on_open_wilderness
        and snapshot.dungeon_level > 0 and snapshot.store is None
        and not (player.blind or player.confused or player.hallucinated or player.paralyzed
                 or power_command_refused(snapshot))
    )


def visible_threat(policy, snapshot) -> bool:
    """A visible hostile the combat ladder judges dangerous: an unresisted
    confusion/paralysis attacker (status-threat rung), a reason to flee
    (flee rung) or a material threat (threat:reposition rung)."""
    hostiles = policy._physical_hostiles(snapshot)
    return bool(hostiles) and bool(
        policy._unresisted_melee_status_threats(snapshot, hostiles)
        or policy._should_flee(snapshot, hostiles, policy._physical_adjacent_hostiles(snapshot))
        or policy._is_material_threat(snapshot, hostiles))


@safety_watch.watched("me_powers._hostiles_allow")  # record only (owner 2026-11-15 Q9)
def _hostiles_allow(ctx, power) -> bool:
    if power.against_hostile:
        return True
    if getattr(ctx.policy, "_took_damage", False):
        return False
    return not ctx.hostile_visible or (power.beside_harmless and not ctx.threat_visible)


@safety_watch.watched("me_powers.utility_device_permitted")  # record only (owner 2026-11-15 Q9)
def utility_device_permitted(policy, snapshot) -> bool:
    """The mapping row's hostile rule, for a carried device of the same effect."""
    return not getattr(policy, "_took_damage", False) and (
        not policy._physical_hostiles(snapshot) or not visible_threat(policy, snapshot))


def observe(policy, snapshot) -> None:
    """Every decision: remember the displayed lists, settle the previous use."""
    observe_lists(policy, snapshot)
    # A caster's spells (realm_spells) share the floor memory and its settlement.
    if (snapshot.player.class_id != PLAYER_CLASS_MAGIC_EATER
            and not casts_realm_spells(snapshot.player.class_id)):
        setattr(policy, MEMORY, None)
        return
    memory = getattr(policy, MEMORY, None)
    if memory is None or memory.floor != snapshot.floor_key or snapshot.turn < memory.turn:
        setattr(policy, MEMORY, FloorMemory(snapshot.floor_key, snapshot.turn))
        return
    pending = memory.pending
    if pending is not None:
        if snapshot.completed_operation_owner == pending.reason:
            refusal = (snapshot.completed_operation_receipt or {}).get("refusal")
            place = (pending.used, pending.trigger, pending.position)
            if pending.used[0] in SPELL_ROW_KINDS and snapshot.turn == pending.turn:
                # A realm cast that took no game time cast nothing: every cast and every failed
                # cast takes the turn, and a spell the game refuses or cancels costs neither a
                # turn nor mana (cmd-action/cmd-spell.cpp:1121-1125), so the same key would be
                # refused again on this board whichever trigger asks it.  The place is spent for
                # that spell at once, for every trigger (n1-a life-546 2026-12-01 90F:
                # 「この魔法は地上でしか使えない！」 16 times at one turn).
                for name in TRIGGERS:
                    spent = (pending.used, name, pending.position)
                    memory.failed[spent] = max(memory.failed[spent], FAILURES_PER_PLACE)
            elif isinstance(refusal, str) and refusal.startswith("failed"):
                memory.failed[place] += 1
            elif snapshot.turn > pending.turn:
                memory.uses.append(pending)
            # Same turn, no refusal: the list closed the prompt (no charge).
            memory.pending = None
        elif snapshot.turn != pending.turn:
            memory.pending = None
    memory.turn = snapshot.turn


def _usable(ctx, power, trigger) -> bool:
    return (all(REQUIREMENTS[name](ctx) for name in power.requires)
            and ctx.memory.failed[(power.ident, trigger, ctx.position)] < FAILURES_PER_PLACE
            and _charges(ctx, power) > 0
            and settles(ctx.policy, ctx.snapshot, power))


def settles(policy, snapshot, power) -> bool:
    """A utility row's cast (not ``against_hostile``: detection, mapping, light, disarming) is sent
    only when the game would carry it out at ``me_capability.RELIABLE_MIN_SUCCESS`` or better on this
    board (``stunned_success``: the game's rate under the board's INT, level, worn items and stun,
    cmd-item/cmd-magiceat.cpp:482-496).  A failed use costs the turn and no charge
    (cmd-magiceat.cpp:498-510 「呪文をうまく唱えられなかった！」), so below the line the place's
    FAILURES_PER_PLACE retries are a turn each that seldom settles the need: n1-d life-001 (Angband
    30F, 2026-12-05 09:17), its INT drained to 6 (stat index 3, adj_mag_fail 99: every power at the
    cap of 95% failure), cast Detect Evil, Detect Traps, Magic Mapping and Light 5 times each at
    every cell it stepped to (63 casts, 59 of the 62 answered failed) until the loop guard stopped
    it.  The caster's rows hold the same line (realm_spells ``_row_usable``).  A row ``against_hostile`` keeps its own
    gates (the Speed row's ``speed-reliable``, the stunned Teleport Away's scroll first); a power
    without a displayed row (its rate unknown) is not held back."""
    if power.against_hostile:
        return True
    rate = stunned_success(policy, snapshot, power.ident)
    return rate is None or rate >= me_capability.RELIABLE_MIN_SUCCESS


def _serving(ctx, power, trigger):
    """A usable preferred power, else the row's own power, or its fallback
    when the row has no charge."""
    preferred = next((BY_KEY[ident] for ident in power.preferred
                      if _usable(ctx, BY_KEY[ident], trigger)), None)
    if preferred is not None:
        return preferred
    if _charges(ctx, power) > 0:
        return power if _usable(ctx, power, trigger) else None
    if not TRIGGERS[trigger].takes_fallback:
        return None
    fallback = BY_KEY.get(power.fallback) if power.fallback is not None else None
    return fallback if fallback is not None and _usable(ctx, fallback, trigger) else None


def power_key(policy, snapshot, occasion: str, target: Position | None = None, *,
              only: str | None = None) -> str | None:
    """``m`` + kind + power (+ direction) of the first due power for
    ``occasion``, else None; ``target`` is what an aimed power is aimed at.  ``only``: that
    trigger alone (the 99F/100F battle's map after its *Destruction*, angband_finale_battle)."""
    if not _gate(policy, snapshot):
        return None
    memory = getattr(policy, MEMORY, None)
    if memory is None or memory.floor != snapshot.floor_key:
        return None
    ctx = Context(policy, snapshot, occasion, memory, target)
    if casts_realm_spells(snapshot.player.class_id):
        # A caster's spells answer the same occasions and triggers (realm_spells).
        from hengbot import realm_spells  # import cycle
        return realm_spells.spell_key(ctx, only=only)
    for power in sorted(POWERS, key=lambda each: each.priority):
        if not _hostiles_allow(ctx, power):
            continue
        for name in power.triggers:
            trigger = TRIGGERS[name]
            if occasion not in trigger.occasions or (only is not None and name != only):
                continue
            # The charge check is cheap; a trigger may weigh a fight.
            used = _serving(ctx, power, name)
            if used is None or not trigger.due(ctx, power):
                continue
            if name in DESTRUCTION_FIRST_TRIGGERS and (
                    destroyed := _destruction_first(ctx)) is not None:
                return destroyed
            powerful = _powerful(ctx, used)
            reason = f"{REASON}:{name}:{used.effect}" + (POWERFUL_SUFFIX if powerful else "")
            if powerful and used.aimed:
                # The aimed cast's HP cost, as an absorbed attack's (me_device_attacks.powered).
                _activation().note_attack(policy, snapshot, used.kind, used.sval, reason)
            key = ((_activation().racial_key(*used.ident) if powerful else used.key)
                   + (ctx.aim if used.aimed else ""))
            policy.last_reason = reason
            policy._offer_execution(
                key, producer="detectors", work_id=f"{REASON}:{used.effect}",
                next_step="magic-eater.power.send", arguments=(used.kind, used.sval, name),
                expected_effect=used.effect,
            )
            memory.pending = Use(power.ident, used.ident, name, ctx.position, snapshot.turn,
                                 reason, key, target)
            return key
    return None


# Owner 2026-11-16 (the n1-c life-216 question 「勝てない敵が射程内にいて *破壊* も使える時、今は
# テレポート・アウェイを先に撃っています。どちらを先にしますか？」, answer 「常に *破壊* を先」),
# widened 2026-11-17 (Q4 「テレポート・アウェイの全場面に広げる」, but the quest plans): every
# trigger of a Teleport Away row offers its target to *Destruction* first, but the quest plan's.
QUEST_PLAN_TRIGGERS = frozenset({"quest-opening-target"})
DESTRUCTION_FIRST_TRIGGERS = frozenset(
    name for power in POWERS if power.effect == "teleport-away" for name in power.triggers
) - QUEST_PLAN_TRIGGERS


def _destruction_first(ctx) -> str | None:
    """*Destruction* in place of the due Teleport Away, else None and the Teleport Away is cast.

    The target the trigger leaves is the one set *Destruction* is asked to leave
    (destruction_use ``key`` ``leaving``): its gates stay the earlier owner rules (clear-headed,
    a floor the game destroys, no damaged quest target or guardian within WORST_RADIUS, a reliable
    means with a charge, the target within GUARANTEED_RADIUS).  A failed or untaken use's
    fallback is this ask's to consume: the next board casts the Teleport Away.
    n1-c life-216 (2026-11-16 17:01-19:44): 198 Teleport Away casts at unbeatable targets, 193
    of them with the absorbed *Destruction* usable on the same target."""
    from hengbot import destruction_use

    return destruction_use.before_teleport_away(ctx.policy, ctx.snapshot, ctx.target_hostile)


def detection_ready(policy, snapshot) -> bool:
    """``power_key`` asked with DEEP_T1_REDETECT would cast the absorbed Rod of Detection now (its
    checks without its side effects: deep_t1_verdict's re-detection reads it before asking)."""
    if not _gate(policy, snapshot) or casts_realm_spells(snapshot.player.class_id):
        return False  # a caster's occasions answer from realm_spells, which has no such row
    memory = getattr(policy, MEMORY, None)
    if memory is None or memory.floor != snapshot.floor_key:
        return False
    ctx = Context(policy, snapshot, DEEP_T1_REDETECT, memory)
    return any(_hostiles_allow(ctx, power) and _serving(ctx, power, DEEP_T1_REDETECT) is not None
               for power in POWERS if DEEP_T1_REDETECT in power.triggers)


def quest_remaining_radius(policy, snapshot, shows) -> int | None:
    """The widest radius ``power_key`` would cast a detection for the QUEST_REMAINING occasion at now
    (each row's serving power whose effect ``shows`` (effect -> bool), through Powerful Activation when
    it would be so cast), 0 with none; None for a caster (realm_spells answers its occasions).  Its
    checks without its side effects: quest_detect_remaining's walk to the next cast's cell reads it."""
    if casts_realm_spells(snapshot.player.class_id):
        return None
    if not _gate(policy, snapshot):
        return 0
    memory = getattr(policy, MEMORY, None)
    if memory is None or memory.floor != snapshot.floor_key:
        return 0
    ctx = Context(policy, snapshot, QUEST_REMAINING, memory)
    widest = 0
    for power in POWERS:
        if "quest-remaining-unseen" not in power.triggers or not _hostiles_allow(ctx, power):
            continue
        used = _serving(ctx, power, "quest-remaining-unseen")
        if used is None or not shows(used.effect):
            continue
        radius = ctx.radius(used)
        widest = max(widest, radius * 3 // 2 if _powerful(ctx, used) else radius)
    return widest


def threat_key(policy, snapshot) -> str | None:
    """The THREAT occasion aimed at each visible hostile, nearest first."""
    for monster in sorted(policy._physical_hostiles(snapshot), key=lambda each: each.distance):
        if (key := power_key(policy, snapshot, THREAT, monster.position)) is not None:
            return key
    return None


def sensed_threat_key(policy, snapshot) -> str | None:
    """The SENSED_THREAT occasion aimed at each awake hostile known only by detection, nearest
    first, on a 50F+ floor whose *Destruction* is spent (destruction_use ``means_spent``) while
    the Recall is awaited; else None (owner 2026-11-22 「撃つ」, ``_sensed_unbeatable_in_fire``)."""
    from hengbot import destruction_use  # import cycle

    sensed = [monster for monster in snapshot.detected_monsters
              if monster.hostile and not monster.asleep]
    if not snapshot.player.recalling or not destruction_use.means_spent(policy, snapshot):
        # Owner 2026-11-22 (n1-b life-415, 「近づかず、強力発動も駆使して排除する」): on a floor given up
        # for its quest target (destruction_use ``target_given_up``) the target is asked as well.
        if not destruction_use.target_given_up(policy, snapshot):
            return None
        race = destruction_use.walk_spared_race(policy, snapshot)
        sensed = [monster for monster in sensed if monster.race_id == race]
    here = snapshot.player.position
    for monster in sorted(sensed, key=lambda each: game_distance(here, each.position)):
        if (key := power_key(policy, snapshot, SENSED_THREAT, monster.position)) is not None:
            return key
    return None


def fight_key(policy, snapshot, key: str | None) -> str | None:
    """The FIGHT occasion's power in place of a decided attack, else ``key``."""
    if (key is None or not _gate(policy, snapshot)
            or not attack_answer.attacks_awake_hostile(policy, snapshot, key)):
        return key
    return power_key(policy, snapshot, FIGHT) or key


def mapped_areas(policy, snapshot) -> tuple:
    """(centre, radius) of every map-area this floor visit cast (the
    mapped_area module's source; a failed or refused cast is not a use)."""
    memory = getattr(policy, MEMORY, None)
    if memory is None or memory.floor != snapshot.floor_key:
        return ()
    ctx = Context(policy, snapshot, FLOOR, memory)
    return tuple(
        (use.position, ctx.radius(_used_row(use.used), unknown_is_dark=True))
        for use in memory.uses if _used_row(use.used).effect == MAP_AREA and not use.map_forgotten)


# The effects that run detect_doors (spells-detection.cpp: detect_feat_flag discloses every hidden
# door in range; detect_all calls detect_doors), for door_detect_cover.
DOOR_DETECTIONS = frozenset({"detect-doors-stairs", "detect-all", "detect-doors-traps"})


def door_detections(policy, snapshot) -> tuple:
    """(centre, radius, turn) of every landed door detection this floor visit cast: its plain
    radius in an unknown dungeon read as DARKNESS (the smaller area), Powerful Activation's 3/2
    (cmd-usestaff.cpp:60, cmd-zaprod.cpp:50)."""
    memory = getattr(policy, MEMORY, None)
    if memory is None or memory.floor != snapshot.floor_key:
        return ()
    ctx = Context(policy, snapshot, FLOOR, memory)
    found = []
    for use in memory.uses:
        power = _used_row(use.used)
        if power.effect not in DOOR_DETECTIONS:
            continue
        radius = ctx.radius(power, unknown_is_dark=True)
        if use.reason.endswith(POWERFUL_SUFFIX):
            radius = radius * 3 // 2
        found.append((use.position, radius, use.turn))
    return tuple(found)


# The effects that run detect_traps (detect_all calls it), for door_detect_cover's trap record.
TRAP_DETECTIONS = frozenset({"detect-traps", "detect-all", "detect-doors-traps"})


def trap_detections(policy, snapshot) -> tuple:
    """(centre, radius, turn) of every landed trap detection this floor visit cast, read as
    ``door_detections`` (detect_feat_flag clears CAVE_UNSAFE within the whole range)."""
    memory = getattr(policy, MEMORY, None)
    if memory is None or memory.floor != snapshot.floor_key:
        return ()
    ctx = Context(policy, snapshot, FLOOR, memory)
    found = []
    for use in memory.uses:
        power = _used_row(use.used)
        if power.effect not in TRAP_DETECTIONS:
            continue
        radius = ctx.radius(power, unknown_is_dark=True)
        if use.reason.endswith(POWERFUL_SUFFIX):
            radius = radius * 3 // 2
        found.append((use.position, radius, use.turn))
    return tuple(found)


def map_radius(policy, snapshot) -> int:
    """What a mapping cast here covers, the smaller reading in an unknown dungeon."""
    return Context(policy, snapshot, FLOOR, None).radius(
        BY_KEY[("staff", SV_STAFF_MAPPING)], unknown_is_dark=True)


def map_charged(policy, snapshot) -> bool:
    """An absorbed mapping power has a charge (a caster: its Magic Mapping can be cast)."""
    if casts_realm_spells(snapshot.player.class_id):
        from hengbot import realm_spells  # import cycle
        return realm_spells.castable(policy, snapshot, realm_spells.MAGIC_MAPPING,
                                     realm_spells.RELIABLE_MIN_SUCCESS)
    return any(power.effect == MAP_AREA and me_capability.charges(policy, snapshot, *power.ident) > 0
               for power in POWERS)


def mapped_since(policy, snapshot, turn: int) -> bool:
    """A mapping landed on this floor at or after game turn ``turn``."""
    memory = getattr(policy, MEMORY, None)
    return (memory is not None and memory.floor == snapshot.floor_key
            and any(_used_row(use.used).effect == MAP_AREA and use.turn >= turn for use in memory.uses))


def forget_maps(policy, snapshot, centre: Position, radius: int) -> None:
    """Mappings that met a destroyed circle stop reading as a map; the row keeps them
    as uses, so its own triggers do not fire again for them."""
    memory = getattr(policy, MEMORY, None)
    if memory is None or memory.floor != snapshot.floor_key:
        return
    reach = map_radius(policy, snapshot) + radius
    memory.uses = [
        replace(use, map_forgotten=True)
        if _used_row(use.used).effect == MAP_AREA and game_distance(centre, use.position) <= reach
        else use
        for use in memory.uses]


def menu_owned_label(owner) -> bool:
    """Whether the Magic-Eater menu compilers (me_menu_uses) refuse every key but their own
    composed one under the label ``owner``: an absorbed attack's (me_device_attacks_input, its
    Powerful Activation's in me_powerful_activation_input), a utility power's (``me-power:...``),
    a quest's absorbed-power substitute's and the absorption's or the absorbed Magic Missile's
    (magic_eater_input)."""
    from hengbot.magic_eater import ABSORB_REASON, MISSILE_REASON
    from hengbot.me_absorbed_substitutes import owns as substitute_owns
    from hengbot.me_device_attacks import DEVICE_REASON, POWERFUL_REASON
    return isinstance(owner, str) and (
        owner in {DEVICE_REASON, POWERFUL_REASON, ABSORB_REASON, MISSILE_REASON}
        or owner.startswith(REASON + ":") or substitute_owns(owner))


# The detections the walked distance alone makes due (``_deep_explore_redetect``,
# ``_left_detected_trap_area``).
WALK_DUE_TRIGGERS = frozenset({"deep-explore-redetect", "left-detected-trap-area"})


def walk_due_cast(reason: str) -> bool:
    """``reason`` is a detection the walked distance alone made due: the upkeep of whatever walk
    goes on, a stuck one too, no progress of its own.  What it shows is the next decision's to use
    (a fight, a walk to an item, the explore), and that one is the progress.  The stuck count holds
    over it (policy_observation ``_stuck_answer``)."""
    label, _, rest = reason.partition(":")
    return label == REASON and rest.partition(":")[0] in WALK_DUE_TRIGGERS


def drop_standing_label(policy) -> None:
    """At a public decision's start, a menu-owned label (``menu_owned_label``) the previous
    decision left names none of this decision's keys: its producer sets it again with each key
    it composes.  n1-c life-221 2026-11-24 16:56 walked ``7`` toward the Armoury under the
    previous decision's ``ranged:magic-eater-device`` (the rod had killed its target) and the
    device compiler refused the step at admission (owner halt ``stuck-prompt``).  An absorbed
    Recall's label leaves its rung's bare reason, as the scroll read there leaves it
    (relocation_means ``recall_rung``)."""
    from hengbot import relocation_means  # import cycle
    if menu_owned_label(policy.last_reason):
        policy.last_reason = relocation_means.recall_rung(policy) or ""


def decision_reason(policy, key) -> str | None:
    """The power's reason when ``key`` is the pending power key, else None.

    The trap occasion is asked inside the walk (policy_navigation._step_toward)
    and a caller may name its decision after the walk returned; the executor
    answers the power's prompts only under the power's own reason
    (me_device_attacks_input.compile_device).
    """
    memory = getattr(policy, MEMORY, None)
    pending = None if memory is None else memory.pending
    return pending.reason if pending is not None and key and key == pending.key else None
