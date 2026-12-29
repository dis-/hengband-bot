from __future__ import annotations

import re
from dataclasses import dataclass, field
from itertools import chain
from typing import Any, Iterator, Mapping

from hengbot import hidden_race
from hengbot.monrace_knowledge import MonraceKnowledge
from hengbot.protocol import (
    BOARD_SNAPSHOT_TYPES,
    NON_BOARD_SNAPSHOT_TYPES,
    PROTOCOL_LEGACY,
    PROTOCOL_SCREEN_PARITY,
    ProtocolSchemaError,
    grid_lighting,
    require,
    require_int,
    snapshot_protocol_version,
    v3_item_charging,
    v3_item_fuel,
    v3_player_skills,
    v3_weapon_proficiency,
)


ARENA_FLOOR_KEY = (-1, 0, 0)  # no dungeon has this id; floor.inside_arena's own key


class MissingMonraceKnowledgeError(ValueError):
    pass


_GRID_FLAG_NAMES = (
    "mark", "cave_known", "lite", "view", "room", "unsafe", "glow", "mnlt", "mndk"
)
_GRID_TERRAIN_NAMES = (
    "building",
    "can_dig",
    "door",
    "down_stairs",
    "entrance",
    "floor",
    "has_gold",
    "los",
    "move",
    "permanent",
    "quest_enter",
    "quest_exit",
    "stairs",
    "store",
    "trap",
    "tunnel",
    "up_stairs",
    "wall",
)
# The Pattern (TerrainDefinitions.jsonc PATTERN_START, PATTERN_1-4, PATTERN_END, PATTERN_OLD,
# PATTERN_EXIT, PATTERN_CORRUPTED).  The board sends its MOVE flag, but pattern_seq
# (floor/pattern-walk.cpp) refuses a step onto it from outside, with no turn passing, except onto
# the start, which asks to walk it whole, and the exit.  The bot does not walk the Pattern.
PATTERN_TERRAIN_IDS = frozenset(range(65, 74))
_GRID_SIDECAR_NAMES = {
    "m": "monster_index",
    "o": "object_count",
    "t": "object_tvals",
    "s": "store_number",
    "e": "entrance_dungeon_id",
    "q": "quest_id",
    "b": "building_type",
    "p": "building_special",
}


def _decode_grid_map(
    grid_map: Mapping[str, Any], protocol: int = PROTOCOL_LEGACY
) -> list[dict[str, Any]]:
    sidecars = {
        (int(cell["y"]), int(cell["x"])): cell
        for cell in grid_map.get("cells", [])
    }
    grids: list[dict[str, Any]] = []
    for y, x0, length, _palette_index, record in _grid_map_runs(grid_map, protocol):
        for x in range(x0, x0 + length):
            grids.append(_grid_record_at(record, y, x, sidecars.get((y, x), {})))
    return grids


def _grid_record_at(
    record: Mapping[str, Any], y: int, x: int,
    cell: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """A run's shared record at one cell, with that cell's sidecar fields."""
    grid_data: dict[str, Any] = {
        "y": y,
        "x": x,
        "terrain_id": int(record["terrain_id"]),
        "known": record["known"],
        "flags": record["flags"],
        "terrain": record["terrain"],
        "monster_index": 0,
        "object_count": 0,
        "object_tvals": [],
        "visibility_flags_present": record["visibility_flags_present"],
        "lighting": record["lighting"],
    }
    if cell:
        for encoded, decoded in _GRID_SIDECAR_NAMES.items():
            if encoded in cell:
                grid_data[decoded] = cell[encoded]
    return grid_data


def _grid_map_runs(
    grid_map: Mapping[str, Any], protocol: int
) -> Iterator[tuple[int, int, int, int, dict[str, Any]]]:
    """Each run's (y, x0, length, palette index, record without y/x/sidecar).

    A record depends only on its palette entry, so runs sharing an index share
    one record (a large floor has ~6,000 runs over a few dozen entries).
    """
    palette = grid_map.get("palette", [])
    visibility_flags_present = "found_items" in grid_map
    records: dict[int, dict[str, Any]] = {}
    for y_value, x0_value, length_value, palette_index_value in grid_map.get("runs", []):
        y = int(y_value)
        x0 = int(x0_value)
        length = int(length_value)
        palette_index = int(palette_index_value)
        record = records.get(palette_index)
        if record is None:
            record = _palette_record(
                palette[palette_index], protocol, visibility_flags_present
            )
            records[palette_index] = record
        yield y, x0, length, palette_index, record


def _palette_record(
    entry: Any, protocol: int, visibility_flags_present: bool
) -> dict[str, Any]:
    terrain_id, flag_bits, terrain_bits, known_value = entry
    if protocol >= PROTOCOL_SCREEN_PARITY:
        # Protocol 3: slot 1 is a display symbol index (0/1/2). Newer
        # emitters merge identical symbols; it is not actual lighting.
        # Never decode as CAVE bits; that would read a lit
        # tile as ``mark`` and a dark one as ``cave_known``.  Protocol 2
        # always sent 0 here, so every CAVE flag stays false as before.
        lighting: int | None = grid_lighting(flag_bits)
        flags = {name: False for name in _GRID_FLAG_NAMES}
    else:
        lighting = None
        flags = {
            name: bool(int(flag_bits) & (1 << index))
            for index, name in enumerate(_GRID_FLAG_NAMES)
        }
    terrain = {
        name: bool(int(terrain_bits) & (1 << index))
        for index, name in enumerate(_GRID_TERRAIN_NAMES)
    }
    # grid_map only contains map-visible terrain.  Hengband's display gate
    # requires CAVE_MARK for REMEMBER terrain, and every tunnel-action
    # terrain in TerrainDefinitions.jsonc is REMEMBER, so an emitted cell
    # carrying the TUNNEL terrain bit is necessarily marked.
    if terrain["tunnel"]:
        flags["mark"] = True
    return {
        # Converted per cell (_grid_record_at): an empty run converts nothing.
        "terrain_id": terrain_id,
        "known": bool(known_value),
        "flags": flags,
        "terrain": terrain,
        "visibility_flags_present": visibility_flags_present,
        "lighting": lighting,
    }


# order=True: positions sort by row, then column. Without it, sorted() on two or more quest building /
# entrance / reward positions raised TypeError and crashed the bot (Linux soak 2026-10-16 14:06).
@dataclass(frozen=True, order=True)
class Position:
    y: int
    x: int

    def distance_to(self, other: "Position") -> int:
        return max(abs(self.y - other.y), abs(self.x - other.x))


def game_distance(a: Position, b: Position) -> int:
    """Grid::calc_distance (system/grid-type-definition.cpp:19-38)."""
    dy, dx = abs(a.y - b.y), abs(a.x - b.x)
    distance = max(dy, dx) + min(dy, dx) // 2
    if dy == 0 or dx == 0:
        return distance
    squared = dy * dy + dx * dx
    while True:
        # C++ integer division truncates toward zero (Python's // floors).
        numerator = squared - distance * distance
        error = abs(numerator) // (2 * distance) * (1 if numerator >= 0 else -1)
        if error == 0:
            return distance
        distance += error


@dataclass(frozen=True)
class AbilitySources(Mapping[str, frozenset[str]]):
    """Canonical immutable mapping of ability names to their active sources."""

    # Dataclass preserves these explicit dunders; removing them breaks mapping
    # equality and the hashability required by frozen PlayerState values.

    entries: tuple[tuple[str, frozenset[str]], ...] = ()

    def __init__(self, values: Mapping[str, frozenset[str]] | None = None):
        object.__setattr__(
            self,
            "entries",
            tuple(sorted((name, frozenset(sources)) for name, sources in (values or {}).items())),
        )

    def __getitem__(self, key: str) -> frozenset[str]:
        for name, sources in self.entries:
            if name == key:
                return sources
        raise KeyError(key)

    def __iter__(self) -> Iterator[str]:
        return (name for name, _sources in self.entries)

    def __len__(self) -> int:
        return len(self.entries)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Mapping):
            return NotImplemented
        return dict(self.items()) == dict(other.items())

    def __hash__(self) -> int:
        return hash(self.entries)


# Item categories (tval), from src/object/tval-types.h.
TVAL_BOTTLE = 2  # empty bottles ('!'), left behind by quaffed potions — pure junk
TVAL_CHEST = 7  # chests ('&') — trapped/locked loot containers
TVAL_WHISTLE = 4
TVAL_SPIKE = 5
TVAL_FIGURINE = 8
TVAL_STATUE = 9
TVAL_CAPTURE = 11
TVAL_SHOT = 16
TVAL_ARROW = 17
TVAL_BOLT = 18
TVAL_BOW = 19
TVAL_DIGGING = 20
TVAL_HAFTED = 21  # maces/hammers ('\')
SV_HAFTED_WIZSTAFF = 21
TVAL_POLEARM = 22  # spears/axes ('/')
TVAL_SWORD = 23  # edged weapons ('|')
# sv-bow-types.h launcher subtypes (ammo matching)
SV_BOW_SLING = 2
SV_BOW_SHORT = 12
SV_BOW_LONG = 13
SV_BOW_LIGHT_XBOW = 23
SV_BOW_HEAVY_XBOW = 24
TVAL_BOOTS = 30
TVAL_GLOVES = 31
TVAL_HELM = 32
TVAL_CROWN = 33
TVAL_SHIELD = 34
TVAL_CLOAK = 35
TVAL_SOFT_ARMOR = 36
TVAL_HARD_ARMOR = 37
TVAL_DRAG_ARMOR = 38
TVAL_LITE = 39
TVAL_AMULET = 40
TVAL_RING = 45
TVAL_CARD = 50
TVAL_STAFF = 55
TVAL_WAND = 65
TVAL_ROD = 66
TVAL_SCROLL = 70
TVAL_FLASK = 77
TVAL_POTION = 75
TVAL_FOOD = 80
TVAL_LIFE_BOOK = 90
TVAL_SORCERY_BOOK = 91
TVAL_NATURE_BOOK = 92
TVAL_CHAOS_BOOK = 93
TVAL_DEATH_BOOK = 94
TVAL_TRUMP_BOOK = 95
TVAL_ARCANE_BOOK = 96
TVAL_CRAFT_BOOK = 97
TVAL_DEMON_BOOK = 98
TVAL_CRUSADE_BOOK = 99
TVAL_MUSIC_BOOK = 105
TVAL_HISSATSU_BOOK = 106
TVAL_HEX_BOOK = 107
TVAL_GOLD = 127  # gold ('$'); walking onto it collects it

# These base items receive a random resistance even when they are neither ego
# items nor artifacts.  Normal identification does not reveal that resistance.
SV_DRAGON_SHIELD = 6
SV_DRAGON_HELM = 7
SV_PAIR_OF_DRAGON_GREAVE = 4
SV_SET_OF_DRAGON_GLOVES = 3
RANDOM_RESIST_DRAGON_PROTECTORS = frozenset(
    {
        (TVAL_SHIELD, SV_DRAGON_SHIELD),
        (TVAL_HELM, SV_DRAGON_HELM),
        (TVAL_BOOTS, SV_PAIR_OF_DRAGON_GREAVE),
        (TVAL_GLOVES, SV_SET_OF_DRAGON_GLOVES),
    }
)
SPELLBOOK_TVALS = frozenset(range(TVAL_LIFE_BOOK, TVAL_CRUSADE_BOOK + 1)) | {
    TVAL_MUSIC_BOOK,
    TVAL_HISSATSU_BOOK,
    TVAL_HEX_BOOK,
}

# Light svals (sv-lite-types.h); oil (sv-other-types.h). Torch radius 1, lantern
# radius 2 — the lantern is the upgrade we shop for.
SV_LITE_TORCH = 0
SV_LITE_LANTERN = 1
SV_LITE_FEANOR = 2
SV_POTION_SLEEP = 11
SV_POTION_SPEED = 29
SV_POTION_RESISTANCE = 60
SV_POTION_HEROISM = 32  # sv-potion-types.h; quaff-effects.cpp:118 heroism(25)
SV_SCROLL_DETECT_INVISIBLE = 30
SV_SCROLL_DETECT_TRAP = 28
SV_SCROLL_LIGHT = 24
SV_SCROLL_MAPPING = 25
SV_SCROLL_DETECT_ITEM = 27
SV_SCROLL_DETECT_DOOR = 29
SV_SCROLL_BLESSING = 33
SV_FLASK_OIL = 0
SV_SCROLL_PHASE_DOOR = 8
SV_SCROLL_WORD_OF_RECALL = 11
SV_SCROLL_IDENTIFY = 12
SV_SCROLL_STAR_IDENTIFY = 13
SV_SCROLL_REMOVE_CURSE = 14
SV_SCROLL_STAR_REMOVE_CURSE = 15
SV_SCROLL_ENCHANT_WEAPON_TO_HIT = 17
SV_SCROLL_ENCHANT_WEAPON_TO_DAM = 18
SV_SCROLL_DETECT_TREASURE = 26
SV_SCROLL_TELEPORT = 9
SV_SCROLL_TELEPORT_LEVEL = 10
SV_SCROLL_HOLY_CHANT = 34
SV_SCROLL_STAR_DESTRUCTION = 41
SV_POTION_CURE_CRITICAL = 36
SV_POTION_HEALING = 37
SV_POTION_STAR_HEALING = 38
SV_POTION_LIFE = 39
SV_POTION_CURING = 61         # sv-definition/sv-potion-types.h (true_healing)
SV_POTION_RESIST_COLD = 31
# Restore-stat potions (sv-potion-types.h), sold by the Alchemist. Each undoes the
# drain on one ability; the character screen shows which stat is drained.
STAT_NAMES = ("str", "int", "wis", "dex", "con", "chr")
# Experience potions (sv-potion-types.h).  Restore Life Levels (the Temple's
# regular stock) undoes an experience drain; the Potion of Experience grants
# experience and is drunk once no drain is left for it to merely refill.
SV_POTION_RESTORE_MANA = 40
SV_POTION_RESTORE_EXP = 41
SV_POTION_EXPERIENCE = 59
SV_POTION_RESTORE_STR = 42
SV_POTION_ENLIGHTENMENT = 56
SV_POTION_RESTORE_INT = 43
SV_POTION_RESTORE_WIS = 44
SV_POTION_RESTORE_DEX = 45
SV_POTION_RESTORE_CON = 46
SV_POTION_RESTORE_CHR = 47
RESTORE_POTION_SVAL_BY_STAT = {
    "str": SV_POTION_RESTORE_STR,
    "int": SV_POTION_RESTORE_INT,
    "wis": SV_POTION_RESTORE_WIS,
    "dex": SV_POTION_RESTORE_DEX,
    "con": SV_POTION_RESTORE_CON,
    "chr": SV_POTION_RESTORE_CHR,
}
# Permanent stat-GAIN potions (sv-potion-types.h): Potion of Strength/…/Charisma
# each raise one ability, Augmentation raises them all. One-shot upgrades with no
# downside — the bot drinks them on sight.
SV_POTION_INC_STR = 48
SV_POTION_INC_INT = 49
SV_POTION_INC_WIS = 50
SV_POTION_INC_DEX = 51
SV_POTION_INC_CON = 52
SV_POTION_INC_CHR = 53
SV_POTION_AUGMENTATION = 55
STAT_GAIN_POTION_SVALS = frozenset(
    {
        SV_POTION_INC_STR,
        SV_POTION_INC_INT,
        SV_POTION_INC_WIS,
        SV_POTION_INC_DEX,
        SV_POTION_INC_CON,
        SV_POTION_INC_CHR,
        SV_POTION_AUGMENTATION,
    }
)
# sv-potion-types.h: the potions whose quaff opens the self-knowledge viewer
# (object-use/quaff/quaff-effects.cpp: self_knowledge after *Enlightenment*'s
# wiz_lite, detections and identify_pack).
SV_POTION_STAR_ENLIGHTENMENT = 57
SV_POTION_SELF_KNOWLEDGE = 58
SELF_KNOWLEDGE_POTION_SVALS = frozenset({SV_POTION_STAR_ENLIGHTENMENT, SV_POTION_SELF_KNOWLEDGE})
SV_STAFF_IDENTIFY = 5         # sv-definition/sv-staff-types.h
SV_STAFF_REMOVE_CURSE = 6
SV_STAFF_LITE = 8
SV_STAFF_MAPPING = 9
SV_STAFF_TELEPORTATION = 4   # sv-definition/sv-staff-types.h
SV_STAFF_DETECT_GOLD = 10
SV_STAFF_DETECT_TRAP = 12
SV_STAFF_DETECT_DOOR = 13
SV_STAFF_DETECT_EVIL = 15
SV_STAFF_CURE_LIGHT = 16
SV_STAFF_CURING = 17         # sv-definition/sv-staff-types.h
SV_STAFF_HEALING = 18        # sv-definition/sv-staff-types.h
SV_STAFF_SPEED = 22
SV_STAFF_DESTRUCTION = 29
SV_WAND_TELEPORT_AWAY = 3
SV_WAND_DISARMING = 4       # sv-definition/sv-wand-types.h
SV_WAND_TRAP_DOOR_DEST = 5
SV_WAND_STONE_TO_MUD = 6
SV_ROD_DETECT_DOOR = 1       # sv-definition/sv-rod-types.h
SV_ROD_IDENTIFY = 2
# cmd-item/cmd-zaprod.cpp SV_ROD_RECALL: recall_player(randint0(21) + 15), the
# Word of Recall scroll's call (choose_dungeon on the surface); pval 60 is its
# recharge (BaseitemDefinitions id 354).
SV_ROD_RECALL = 3
SV_ROD_MAPPING = 5           # sv-definition/sv-rod-types.h
SV_ROD_DETECTION = 6         # sv-definition/sv-rod-types.h
SV_ROD_CURING = 8            # sv-definition/sv-rod-types.h
SV_ROD_HEALING = 9           # sv-definition/sv-rod-types.h
SV_ROD_TELEPORT_AWAY = 13     # sv-definition/sv-rod-types.h
SV_ROD_DISARMING = 14       # sv-definition/sv-rod-types.h
SV_ROD_LITE = 15
SV_DIGGING_SHOVEL = 1
SV_DIGGING_PICK = 4

# Store indices (system/enums/store-sale-type.h): the General Store sells the
# lantern, torches, oil and food.
STORE_GENERAL = 0
STORE_ARMOURY = 1
STORE_WEAPON = 2  # the Weapon Smith buys/sells melee weapons and ammo
STORE_TEMPLE = 3
STORE_ALCHEMIST = 4
STORE_MAGIC = 5
STORE_BLACK = 6
# store/sell-order.cpp store_sell: store_check_num found no free slot (the store's stock limit,
# store.cpp check_free_space): the sale did not happen, and its tail keys reach the store's
# command loop (「そのコマンドは店の中では使えません。」).
STORE_FULL_SALE_MESSAGES = frozenset({
    "すいませんが、店にはもう置く場所がありません。",
    "I have not the room in my store to keep it.",
})
STORE_HOME = 7
# The Bookstore and the Museum (system/enums/store-sale-type.h BOOK = 8, MUSEUM = 9): a town's
# map names them by their terrain (lib/edit/TerrainDefinitions.jsonc BOOKSTORE symbol '9',
# MUSEUM '0'), so a grid's store_number can be either.
STORE_BOOK = 8
STORE_MUSEUM = 9

DUNGEON_ANGBAND = 1
DUNGEON_YEEK_CAVE = 2
DUNGEON_CHAMELEON_CAVE = 18
PLAYER_CLASS_WARRIOR = 0


@dataclass(frozen=True)
class PlayerState:
    position: Position
    hp: int
    max_hp: int
    mp: int
    max_mp: int
    level: int
    food_state: str = "unknown"
    speed: int = 110
    exp: int = 0
    gold: int = 0
    recalling: bool = False
    food_type: int = 0  # PlayerRaceFoodType: 0 RATION .. 4 MANA (eats device charges) .. 5 CORPSE
    blind: bool = False
    confused: bool = False
    afraid: bool = False
    poisoned: bool = False
    stunned: bool = False
    cut: bool = False
    paralyzed: bool = False
    hallucinated: bool = False
    class_id: int = -1
    race_id: int = -1
    personality_id: int = -1
    mimic_form: int = 0
    ac: int = 0
    main_hand_blows: int = 0
    sub_hand_blows: int = 0
    main_hand_to_h: int | None = 0
    sub_hand_to_h: int | None = 0
    main_hand_to_d: int | None = 0
    sub_hand_to_d: int | None = 0
    # Inferred independently on every board from the emitter's new key.
    melee_displayed_totals: bool = False
    mutation_blows: int | None = None  # old emitter does not display this count
    drained_stats: tuple[str, ...] = ()  # ability names below their max (e.g. "str", "con")
    # Ability names whose max is the character's maximum (the sheet's '!' mark,
    # bot-json-output.cpp at_racial_max: stat_max == stat_max_max).
    stats_at_max: tuple[str, ...] = ()
    abilities: frozenset[str] = frozenset()  # resistances / telepathy / free_action the char HAS
    # Present only for the per-source emitter format.  Keys with no active
    # source are retained so an all-false map remains distinguishable from the
    # legacy flat boolean format.
    ability_sources: Mapping[str, frozenset[str]] = field(default_factory=AbilitySources)
    immunities: frozenset[str] = frozenset()  # elements whose damage cannot touch the player
    # Six natural values, before equipment pval.  None under protocol 3,
    # which no longer exports the raw value (not printed, not derivable).
    stat_cur: tuple[int, ...] | None = ()
    stat_max: tuple[int, ...] = ()
    stat_use: tuple[int, ...] = ()  # six currently modified values
    stat_index: tuple[int, ...] = ()  # indices used by Hengband's adjustment tables
    # Protocol 3: the character sheet's undrained total ("top"); () before.
    stat_top: tuple[int, ...] = ()
    melee_skill: int = 0
    shooting_skill: int = 0
    # Protocol 3: the character sheet's shooting value, skill_thb + (to_h_b + bow to_h) *
    # BTH_PLUS_ADJ (status-first-page.cpp:294); None before it.
    shooting_rating: int | None = None
    saving_skill: int = 0
    device_skill: int = 0
    stealth_skill: int = 0
    digging_skill: int | None = None  # protocol 3's skill_dig; None when not reported
    search_skill: int | None = None  # protocol 3's skill_srh; None when not reported
    # skill_exp of two-weapon combat and shield: None under protocol 3, whose
    # board does not print them (only the ~f skill list does).
    two_weapon_skill: int | None = 0
    shield_skill: int | None = 0
    # Protocol-3 screen values (None when the emitter predates them).
    max_exp: int | None = None
    exp_drained: bool | None = None
    max_level: int | None = None
    level_drained: bool | None = None
    # The exp total that reaches the next level (bot-json-output.cpp
    # calc_exp_to_advance: player_exp[lev-1] * expfact / 100); None at the
    # top level (the screen shows "*****") or from an older emitter.
    exp_to_advance: int | None = None
    status_bar: tuple[str, ...] | None = None
    cut_rank: int | None = None
    stun_rank: int | None = None
    # (value, text, color, riding) of the speed field.
    speed_display: tuple[int, str, str, bool] | None = None
    # The screen's 「学習」 indicator (bot-json-output.cpp make_study_indicator_json: new_spells
    # above 0 for a book reader); None from an emitter without the key.
    can_study: bool | None = None

    @property
    def printed_stat_cur_key(self) -> tuple[int, ...]:
        """Protocol-3 stand-in for ``stat_cur``: the printed max per stat,
        negated when the stat is drained.

        The raw value is not printed; for an undrained stat it equals the max,
        and a drained one is marked.  A further drain of an already drained
        stat is not visible and does not change this key.
        """
        drained = frozenset(self.drained_stats)
        return tuple(
            -int(value) if name in drained else int(value)
            for name, value in zip(STAT_NAMES, self.stat_max)
        )

    @property
    def hp_ratio(self) -> float:
        if self.max_hp <= 0:
            return 0.0
        return self.hp / self.max_hp

    @property
    def hungry(self) -> bool:
        return self.food_state in {"hungry", "weak", "fainting"}

    @property
    def fainting(self) -> bool:
        return self.food_state == "fainting"


# The game's {空} / {empty} feeling, first in the braces (flavor-describer.cpp describe_inscription).
_EMPTY_FEELING = re.compile(r"\{(?:空|empty)[,}]")


def launcher_ammo_tval(tval: int, sval: int) -> int | None:
    """The ammo tval a launcher fires (do_cmd_fire's tval_ammo).

    Mirrors get_arrow_kind(): sling -> TV_SHOT, short/long bow -> TV_ARROW,
    crossbows -> TV_BOLT (sv-bow-types.h: SLING=2, SHORT=12, LONG=13,
    LIGHT_XBOW=23, HEAVY_XBOW=24).
    """
    if tval != TVAL_BOW:
        return None
    if sval == SV_BOW_SLING:
        return TVAL_SHOT
    if sval in (SV_BOW_SHORT, SV_BOW_LONG):
        return TVAL_ARROW
    if sval in (SV_BOW_LIGHT_XBOW, SV_BOW_HEAVY_XBOW):
        return TVAL_BOLT
    return None


@dataclass(frozen=True)
class InventoryItem:
    slot: str  # inventory letter, e.g. "a"
    name: str
    count: int
    tval: int
    sval: int
    aware: bool  # the player knows what this item type does
    known: bool  # this specific item is fully identified
    fully_known: bool = False  # this item has been *identified*
    charges: int = 0  # wand/staff charges (item pval)
    pval: int = 0
    fuel: int = 0  # remaining turns for torches, lanterns, and oil flasks
    # Raw recharge timeout: protocol 2 only (None under protocol 3).
    timeout: int | None = 0
    is_equipment: bool = False
    is_ego: bool = False
    is_artifact: bool = False
    artifact_id: int = 0  # FixedArtifactId; 0 for no fixed artifact
    is_cursed: bool = False
    inscription: str = ""
    is_broken: bool = False
    is_bounty: bool = False
    to_h: int = 0
    to_d: int = 0
    to_a: int = 0
    ac: int = 0
    damage_dice_num: int = 0
    damage_dice_sides: int = 0
    known_flags: frozenset[int] = frozenset()
    pseudo_feeling: str = ""
    weight: int = 0  # internal decipounds, displayed to the player as pounds
    weapon_proficiency: int = 0
    # "(charging)" shown on the item (protocol 2: timeout > 0).
    charging: bool = False
    # Protocol 3 only: rods' "(N charging)" count, the printed lamp life and
    # the proficiency rank of the ~d list.
    charging_count: int | None = None
    light_turns: int | None = None
    weapon_proficiency_rank: int | None = None
    # The ego of a known ego piece (bot-json-output.cpp ``ego_id``; EgoDefinitions.jsonc ``id``): the
    # best case of a piece owing its *Identify* reads it (best_case_gear). 0: not told.
    ego_id: int = field(default=0, compare=False)

    @property
    def is_potion(self) -> bool:
        return self.tval == TVAL_POTION

    @property
    def known_empty(self) -> bool:
        """An unidentified wand or staff the game marked empty: eaten or aimed at 0 charges, it
        sets IdentificationFlag::EMPTY and stays unidentified, and its name carries the feeling
        {空} / {empty} (flavor-describer.cpp describe_item_feeling, the first of the inscription's
        comma-separated parts; cmd-item/cmd-eat.cpp: 「この魔法棒にはもう魔力が残っていない」)."""
        return (not self.known and self.tval in (TVAL_WAND, TVAL_STAFF)
                and _EMPTY_FEELING.search(self.name) is not None)

    @property
    def is_empty_bottle(self) -> bool:
        # tval TV_BOTTLE is exclusively the "Empty Bottle" junk left by quaffing
        # a potion; it has no flavour, so it is always identified on sight.
        return self.tval == TVAL_BOTTLE

    @property
    def is_scroll(self) -> bool:
        return self.tval == TVAL_SCROLL

    @property
    def is_food(self) -> bool:
        return self.tval == TVAL_FOOD

    @property
    def is_spellbook(self) -> bool:
        return self.tval in SPELLBOOK_TVALS

    @property
    def is_wand_staff(self) -> bool:
        return self.tval in (TVAL_STAFF, TVAL_WAND)

    @property
    def is_light(self) -> bool:
        return self.tval == TVAL_LITE

    @property
    def is_lantern(self) -> bool:
        return self.tval == TVAL_LITE and self.sval == SV_LITE_LANTERN

    @property
    def is_feanorian_lamp(self) -> bool:
        return self.tval == TVAL_LITE and self.sval == SV_LITE_FEANOR

    @property
    def is_torch(self) -> bool:
        return self.tval == TVAL_LITE and self.sval == SV_LITE_TORCH

    @property
    def is_oil(self) -> bool:
        return self.tval == TVAL_FLASK and self.sval == SV_FLASK_OIL

    @property
    def is_recall_scroll(self) -> bool:
        return (
            self.aware
            and self.tval == TVAL_SCROLL
            and self.sval == SV_SCROLL_WORD_OF_RECALL
        )

    @property
    def is_teleport_scroll(self) -> bool:
        return self.aware and self.tval == TVAL_SCROLL and self.sval == SV_SCROLL_TELEPORT

    @property
    def is_recall_rod(self) -> bool:
        return self.aware and self.tval == TVAL_ROD and self.sval == SV_ROD_RECALL

    @property
    def is_treasure_detection_scroll(self) -> bool:
        return (
            self.aware
            and self.tval == TVAL_SCROLL
            and self.sval == SV_SCROLL_DETECT_TREASURE
        )

    @property
    def is_digging_tool(self) -> bool:
        # Every item of tval TV_DIGGING is a digger; the sval only sets digging
        # power (SV_SHOVEL..SV_MATTOCK = 1..7). Gating on the plain shovel/pick
        # svals alone would reject upgraded diggers (gnomish/dwarven shovel,
        # orcish/dwarven pick, mattock) and make fundraising think it has none.
        return self.tval == TVAL_DIGGING

    @property
    def is_melee_weapon(self) -> bool:
        # A main-hand melee weapon: TV_HAFTED / TV_POLEARM / TV_SWORD. Excludes the
        # digger (TV_DIGGING, its own category) and bows/ammo. Used to re-arm the
        # combat weapon after mining swapped a digging tool into the main hand.
        return self.tval in (TVAL_HAFTED, TVAL_POLEARM, TVAL_SWORD)

    @property
    def is_chest(self) -> bool:
        return self.tval == TVAL_CHEST

    @property
    def is_launcher(self) -> bool:
        # TV_BOW covers every launcher (sling/bows/crossbows). The special
        # non-firing svals (Crimson, Harp) are excluded by ammo matching: they
        # have no ammo tval, so ammo_tval returns None for them.
        return self.tval == TVAL_BOW

    @property
    def ammo_tval(self) -> int | None:
        """The ammo tval this launcher fires (``launcher_ammo_tval``)."""
        return launcher_ammo_tval(self.tval, self.sval)

    @property
    def is_ammo(self) -> bool:
        return self.tval in (TVAL_SHOT, TVAL_ARROW, TVAL_BOLT)


@dataclass(frozen=True)
class StoreItem:
    letter: str  # key to press to select this item at the store prompt
    name: str
    count: int
    tval: int
    sval: int
    price: int
    aware: bool = True
    known: bool = True

    @property
    def is_ammo(self) -> bool:
        return self.tval in (TVAL_SHOT, TVAL_ARROW, TVAL_BOLT)

    @property
    def ammo_tval(self) -> int | None:
        return launcher_ammo_tval(self.tval, self.sval)
    fully_known: bool = True
    is_equipment: bool = False
    is_ego: bool = False
    is_artifact: bool = False
    is_cursed: bool = False
    inscription: str = ""
    is_broken: bool = False
    to_h: int = 0
    to_d: int = 0
    to_a: int = 0
    ac: int = 0
    damage_dice_num: int = 0
    damage_dice_sides: int = 0
    known_flags: frozenset[int] = frozenset()
    charges: int = 0
    pval: int = 0
    pseudo_feeling: str = ""
    weight: int = 0
    weapon_proficiency: int = 0
    fuel: int = 0
    timeout: int | None = 0
    charging: bool = False
    charging_count: int | None = None
    light_turns: int | None = None
    weapon_proficiency_rank: int | None = None
    # The ego of a known ego piece (bot-json-output.cpp ``ego_id``; EgoDefinitions.jsonc ``id``): the
    # best case of a piece owing its *Identify* reads it (best_case_gear). 0: not told.
    ego_id: int = field(default=0, compare=False)
    # JSON omission is semantically different from an exported zero/false.
    # Hand-built StoreItems must opt in to whatever structured evidence their
    # test or caller intends to model.
    exported_fields: frozenset[str] = frozenset()

    @property
    def is_lantern(self) -> bool:
        return self.tval == TVAL_LITE and self.sval == SV_LITE_LANTERN

    @property
    def is_feanorian_lamp(self) -> bool:
        return self.tval == TVAL_LITE and self.sval == SV_LITE_FEANOR

    @property
    def is_torch(self) -> bool:
        return self.tval == TVAL_LITE and self.sval == SV_LITE_TORCH

    @property
    def is_oil(self) -> bool:
        return self.tval == TVAL_FLASK and self.sval == SV_FLASK_OIL

    @property
    def is_recall_scroll(self) -> bool:
        return self.tval == TVAL_SCROLL and self.sval == SV_SCROLL_WORD_OF_RECALL

    @property
    def is_teleport_scroll(self) -> bool:
        return self.tval == TVAL_SCROLL and self.sval == SV_SCROLL_TELEPORT

    @property
    def is_recall_rod(self) -> bool:
        return self.tval == TVAL_ROD and self.sval == SV_ROD_RECALL
    @property
    def is_treasure_detection_scroll(self) -> bool:
        return self.tval == TVAL_SCROLL and self.sval == SV_SCROLL_DETECT_TREASURE

    @property
    def is_digging_tool(self) -> bool:
        # Every item of tval TV_DIGGING is a digger; the sval only sets digging
        # power (SV_SHOVEL..SV_MATTOCK = 1..7). Gating on the plain shovel/pick
        # svals alone would reject upgraded diggers (gnomish/dwarven shovel,
        # orcish/dwarven pick, mattock) and make fundraising think it has none.
        return self.tval == TVAL_DIGGING

    @property
    def is_melee_weapon(self) -> bool:
        """A combat melee weapon, excluding digging tools and missile weapons."""
        return self.tval in (TVAL_HAFTED, TVAL_POLEARM, TVAL_SWORD)


# Feelings that say the item is cursed or broken (pseudo_value_check_heavy and
# _light in simple-perception.cpp).
BAD_PSEUDO_FEELINGS = frozenset({"broken", "terrible", "worthless", "cursed"})


# Light radius, as ItemEntity::get_lite_radius() (item-entity.cpp) adds it up
# from the light flags of src/object-enchant/tr-types.h.  Only the item's known
# flags are read: an artifact that is not fully known does not reveal its own.
LIGHT_RADIUS_BY_FLAG = ((77, 1), (122, 2), (123, 3))  # TR_LITE_1/2/3
DARKNESS_RADIUS_BY_FLAG = ((124, 1), (125, 2), (126, 3))  # TR_LITE_M1/M2/M3
TR_DARK_SOURCE = 146
_RADIUS_FLAGS = frozenset(flag for flag, _ in (*LIGHT_RADIUS_BY_FLAG, *DARKNESS_RADIUS_BY_FLAG))


def flag_light_radius(flags: frozenset[int]) -> int:
    """The radius ``flags`` add (ItemEntity::get_lite_radius without the ego)."""
    if _RADIUS_FLAGS.isdisjoint(flags):
        return 0
    radius = -sum(value for flag, value in DARKNESS_RADIUS_BY_FLAG if flag in flags)
    if TR_DARK_SOURCE not in flags:
        radius += sum(value for flag, value in LIGHT_RADIUS_BY_FLAG if flag in flags)
    return radius


def lights_nothing(item: "InventoryItem | StoreItem") -> bool:
    """A light source whose known flags darken: worn, it lights nothing.

    ★火消しライター (TR_LITE_M1 with TR_DARK_SOURCE) fills the light slot
    with radius -1; worn alone the player's light radius is 0 and the game
    refuses reading on every unlit cell (grid.cpp ``no_lite``; n1-b life-321).
    A light whose flags are not known does not count as dark here.
    """
    flags = item.known_flags
    return (
        item.tval == TVAL_LITE
        and (TR_DARK_SOURCE in flags
             or any(flag in flags for flag, _ in DARKNESS_RADIUS_BY_FLAG))
        and flag_light_radius(flags) <= 0
    )


def observed_item_state(item: object) -> tuple[object, ...]:
    """The observable fields of a pack, equipment or store item: a change in any of them shows
    that a posted operation took effect (cli's posting effect, the town workflow progress)."""
    return tuple(
        getattr(item, field, None)
        for field in (
            "slot", "tval", "sval", "name", "count", "charges",
            "inscription", "known", "fully_known", "is_equipment",
        )
    )


def item_requires_full_identification(item: InventoryItem | StoreItem) -> bool:
    """Return whether normal identification can leave combat traits hidden."""
    return (
        (item.is_ego and not (item.known and item.is_cursed))
        or item.is_artifact
        or (item.tval, item.sval) in RANDOM_RESIST_DRAGON_PROTECTORS
    )


@dataclass(frozen=True)
class StoreState:
    store_type: int
    items: list["StoreItem"] = field(default_factory=list)
    stock_num: int | None = None
    page_top: int | None = None
    page_size: int | None = None
    capacity: int | None = None


@dataclass(frozen=True)
class GridState:
    position: Position
    known: bool
    passable: bool  # the player can walk onto it: MOVE terrain that is not the Pattern
    wall: bool
    has_monster: bool
    has_down_stairs: bool
    has_up_stairs: bool
    unsafe: bool
    terrain_id: int = -1
    is_closed_door: bool = False
    is_door: bool = False  # any door, open or closed (only enterable orthogonally)
    trap: bool = False
    object_count: int = 0
    # Visible floor-object classes. Empty on older emitters, where only the
    # count was available and policy must conservatively treat the pile unknown.
    object_tvals: tuple[int, ...] = ()
    has_entrance: bool = False  # wilderness/town dungeon entrance (enter with '>')
    store_number: int = -1  # -1 = not a store; else the StoreSaleType index
    can_dig: bool = False  # terrain is a dig target (rubble / vein / granite)
    tunnel: bool = False  # terrain can be tunnelled through (true digging gate)
    permanent: bool = False  # undiggable permanent rock
    monster_index: int = 0
    has_gold: bool = False
    entrance_dungeon_id: int = -1
    building_type: int = -1
    has_quest_enter: bool = False
    has_quest_exit: bool = False
    quest_id: int = -1
    building_special: int = -1
    lit: bool = False
    in_view: bool = False
    glow: bool = False
    mnlt: bool = False
    mndk: bool = False
    visibility_flags_present: bool = False
    # Protocol 3 lighting symbol index; cannot recover actual illumination.
    map_lighting: int | None = None
    allows_los: bool = True
    # Player memory, distinct from the emitter's authoritative terrain truth.
    # Hengband rejects tunnelling an unmarked wall before consuming energy.
    marked: bool = False
    # True only when this cell was present in the current wire snapshot.
    # Remembered terrain deliberately carries no live occupancy information.
    currently_observed: bool = True

    @property
    def is_store(self) -> bool:
        return self.store_number >= 0

    @property
    def is_rubble(self) -> bool:
        """A pile of rubble: diggable and blocks movement, but is NOT a wall
        (granite/veins carry the wall flag; rubble does not) and clears quickly
        (tunnel power 10). We tunnel through it with 'T'+direction."""
        return self.can_dig and not self.wall and not self.passable

    @property
    def crossable(self) -> bool:
        """Open ground for a projection and for a flying monster: ``passable``, and the Pattern,
        which stops the player's walk only (it has PROJECTION, and monster_can_cross_terrain,
        monster-info.cpp, lets a CAN_FLY monster over it)."""
        return self.passable or (self.known and self.terrain_id in PATTERN_TERRAIN_IDS)

    @property
    def is_descent(self) -> bool:
        """A tile we can go down from with the '>' command."""
        return self.has_down_stairs or self.has_entrance

    @property
    def enterable(self) -> bool:
        """A grid we can step onto or into with a single move command.

        Floors (``passable``) can be walked onto directly; a closed door is
        opened by moving into it, which is also a legal single move command.
        """
        return self.known and (self.passable or self.is_closed_door)


@dataclass(frozen=True)
class MonsterState:
    index: int
    position: Position
    hp: int
    max_hp: int
    distance: int
    friendly: bool
    pet: bool
    speed: int = 110
    asleep: bool = False
    stunned: bool = False
    confused: bool = False
    fearful: bool = False
    name: str = ""
    race_id: int = 0
    can_summon: bool = False
    level: int = 0
    max_melee_damage: int = 0
    max_ranged_damage: int = 0
    can_multiply: bool = False
    perception: str = "direct"
    # Protocol 3: the level printed for a race the player has killed (None
    # when not printed) and the health-bar speed/invulnerability markers.
    displayed_level: int | None = None
    fast: bool | None = None
    slow: bool | None = None
    invulnerable: bool | None = None
    # The board's health band as sent (bot-json-output.cpp monster_health_band; None when not
    # sent): ``hp`` is its upper estimate, which rounds "lightly_wounded" of a small race up to
    # ``max_hp``.  Read by melee_effect; not part of a monster's identity.
    health: str | None = field(default=None, compare=False)

    @property
    def hostile(self) -> bool:
        return not self.friendly and not self.pet

    @property
    def hp_ratio(self) -> float:
        if self.max_hp <= 0:
            return 1.0
        return self.hp / self.max_hp


@dataclass(frozen=True)
class QuestState:
    id: int
    name: str = ""
    status: int = 0
    type: int = 0
    level: int = 0
    dungeon_id: int | None = None
    r_idx: int | None = None
    cur_num: int | None = None
    max_num: int | None = None
    num_mon: int | None = None
    flags: int | None = None
    complev: int | None = None
    comptime: int | None = None
    fixed: bool = False
    has_reward: bool | None = None
    reward_artifact_id: int | None = None
    reward_baseitem_id: int | None = None
    reward_instant_artifact: bool | None = None


@dataclass(frozen=True)
class Snapshot:
    player: PlayerState
    grids: dict[Position, GridState]
    visible_monsters: list[MonsterState]
    detected_monsters: list[MonsterState] = field(default_factory=list)
    turn: int = 0
    floor_key: tuple[int, int, int] = (0, 0, 0)
    inside_arena: bool = False
    width: int = 0
    height: int = 0
    inventory: list[InventoryItem] = field(default_factory=list)
    equipment: list[InventoryItem] = field(default_factory=list)
    equipment_observed: bool = False
    grids_observed: bool = False
    can_see_own_grid: bool | None = None
    grid_map_schema_error: bool = False
    unsafe_rows: tuple[tuple[bool, ...], ...] | None = None
    unsafe_rows_malformed: bool = False
    feeling: int | None = None
    light_radius: int | None = None
    found_items: tuple[tuple[int, ...], ...] | None = None
    # The look-command names of each cell's found non-gold objects, in the
    # order of found_items' classes (None while hallucinating).
    found_item_names: dict[Position, tuple[str | None, ...]] | None = None
    # The identity of each cell's found non-gold objects, in the same order
    # (bot-json-output make_bot_item_identity_json: ``sval`` only once the kind
    # is aware; None while hallucinating).
    found_item_ids: dict[Position, tuple[dict | None, ...]] | None = None
    store: "StoreState | None" = None  # present only while standing in a store
    recall_dungeon_id: int = 0
    entered_dungeon_ids: tuple[int, ...] = ()
    dungeon_recall_depths: dict[int, int] = field(default_factory=dict)
    conquered_dungeon_ids: tuple[int, ...] = ()  # dungeons whose final guardian is dead
    visited_town_ids: tuple[int, ...] | None = None
    # Deepest level reached in the recall-target dungeon (where Word of Recall
    # lands). Persists in the save across bot restarts, unlike the policy's
    # in-memory watermark; 0 when an older emitter did not send it.
    recall_depth: int = 0
    yeek_cave_conquered: bool = False
    angband_recall_unlocked: bool = False
    quests: dict[int, QuestState] = field(default_factory=dict)
    # From the emitter's floor.in_town (AngbandWorld::is_in_any_town). None when an
    # older emitter did not send it, so in_town falls back to the floor heuristic.
    town_flag: bool | None = None
    town_id: int = -1
    town_index: int = 0
    messages: tuple[str, ...] = ()
    completed_operation_sequence: int | None = None
    completed_operation_owner: str | None = None
    completed_operation_receipt: dict[str, object] | None = None
    magic_eater_wand_charges: int | None = None
    # Viewer-only: the Magic-Eater power list the completed operation displayed.
    magic_eater_power_list: dict | None = None
    # The completed operation's ``m`` was refused with no turn passing (me_menu).
    magic_eater_command_refused: bool = False
    # The game refuses the magic commands (``m``, the class power ``U``) on this floor: a
    # NO_MAGIC dungeon or the absorption message seen here.  Set by the policy at the
    # decision's start (magic_absorption.annotate); the state line does not carry it.
    magic_refused_here: bool = False
    protocol_version: int = PROTOCOL_LEGACY
    # Protocol-3 screen values (None when the emitter predates them).
    dungeon_name: str | None = None
    clock: tuple[int | None, int, int] | None = None  # (day, hour, minute)
    # (known, index, length, color, conditions) of the tracked-monster bar.
    health_bar: tuple[bool, int | None, int | None, str | None, tuple[str, ...]] | None = None

    def in_bounds(self, position: Position) -> bool:
        # With unknown dimensions, treat everything as in-bounds (no filtering).
        if self.width <= 0 or self.height <= 0:
            return True
        return 0 <= position.y < self.height and 0 <= position.x < self.width

    @property
    def dungeon_level(self) -> int:
        return self.floor_key[1]

    @property
    def in_town(self) -> bool:
        # The emitter's flag is authoritative: it is True ONLY on a real town tile
        # (is_in_any_town), which the surface open-wilderness — sharing dungeon_id
        # 0 / level 0 with the town — is NOT. Fall back to the old (imprecise)
        # surface heuristic only when an older emitter omits the flag.
        if self.town_flag is not None:
            return self.town_flag
        return self.floor_key[0] == 0 and self.floor_key[1] == 0

    @property
    def on_open_wilderness(self) -> bool:
        # On the surface (level 0) but NOT a town tile: the open wilderness, where
        # out-of-depth monsters roam and there are no stores. The bot must treat it
        # as a hostile transit zone, never a place to shop/explore/fight.
        return self.floor_key[1] == 0 and not self.in_town

    def grid_at(self, position: Position) -> GridState | None:
        return self.grids.get(position)


def _as_bool(value: Any) -> bool:
    return bool(value)


# A grid_map.unsafe_rows hex digit's four columns, lowest bit first.
_HEX_DIGIT_BITS = {
    digit: tuple(bool((int(digit, 16) >> bit) & 1) for bit in range(4))
    for digit in "0123456789abcdef"
}


def _grid_state_from_record(grid_data: Mapping[str, Any]) -> GridState:
    """One decoded grid record (``_decode_grid_map`` / ``nearby_grids``)."""
    pos = Position(int(grid_data["y"]), int(grid_data["x"]))
    terrain = grid_data.get("terrain", {})
    flags = grid_data.get("flags", {})
    known = bool(grid_data.get("known", flags.get("known", False)))
    monster_index = int(grid_data.get("monster_index", 0))
    move = known and _as_bool(terrain.get("move", False))
    allows_los = known and _as_bool(
        terrain.get("los", terrain.get("move", False))
    )
    door = known and _as_bool(terrain.get("door", False))
    terrain_id = int(grid_data.get("terrain_id", -1))
    return GridState(
        position=pos,
        known=known,
        passable=move and terrain_id not in PATTERN_TERRAIN_IDS,
        wall=known and _as_bool(terrain.get("wall", False)),
        has_monster=known and monster_index > 0,
        has_down_stairs=known and _as_bool(terrain.get("down_stairs", False)),
        has_up_stairs=known and _as_bool(terrain.get("up_stairs", False)),
        unsafe=known and _as_bool(flags.get("unsafe", False)),
        terrain_id=terrain_id,
        is_closed_door=door and not move,
        is_door=door,
        trap=known and _as_bool(terrain.get("trap", False)),
        object_count=int(grid_data.get("object_count", 0)),
        object_tvals=tuple(int(value) for value in grid_data.get("object_tvals", [])),
        has_entrance=known and _as_bool(terrain.get("entrance", False)),
        store_number=int(grid_data.get("store_number", -1)) if known else -1,
        can_dig=known
        and (
            _as_bool(terrain.get("can_dig", False))
            or _as_bool(terrain.get("has_gold", False))
        ),
        tunnel=known and _as_bool(terrain.get("tunnel", False)),
        permanent=known and _as_bool(terrain.get("permanent", False)),
        monster_index=monster_index if known else 0,
        has_gold=known and _as_bool(terrain.get("has_gold", False)),
        entrance_dungeon_id=(
            int(grid_data.get("entrance_dungeon_id", -1)) if known else -1
        ),
        building_type=int(grid_data.get("building_type", -1)) if known else -1,
        has_quest_enter=known and _as_bool(terrain.get("quest_enter", False)),
        has_quest_exit=known and _as_bool(terrain.get("quest_exit", False)),
        quest_id=int(grid_data.get("quest_id", -1)) if known else -1,
        building_special=(
            int(grid_data.get("building_special", -1)) if known else -1
        ),
        lit=known and _as_bool(flags.get("lite", False)),
        in_view=known and _as_bool(flags.get("view", False)),
        glow=known and _as_bool(flags.get("glow", False)),
        mnlt=known and _as_bool(flags.get("mnlt", False)),
        mndk=known and _as_bool(flags.get("mndk", False)),
        visibility_flags_present=bool(
            grid_data.get("visibility_flags_present", False)
        ),
        map_lighting=grid_data.get("lighting"),
        marked=_as_bool(flags.get("mark", False)),
        allows_los=allows_los,
    )


def _grid_states_from_grid_map(
    grid_map: Mapping[str, Any], protocol: int
) -> dict[Position, GridState]:
    """``_grid_state_from_record`` over ``_decode_grid_map``, without its cost.

    A large floor emits ~12,000 cells, nearly all of them plain palette cells
    without a sidecar.  Such a cell's record differs from its palette entry's
    only in y/x, which feed nothing but ``position``, so its GridState is the
    palette entry's state at another position: build that state once per
    palette entry and give each cell a copy of its field values.  Sidecar
    cells go through the record path unchanged.  The result (keys, insertion
    order, every field value) is the one the per-record loop produced.

    A plain cell whose position and field values are those of the previous
    parse's plain cell there is that same (frozen) GridState object: most of a
    large floor is unchanged from one board to the next, and the floor memory
    (``_with_grid_memory``) skips an identical cell object without re-deriving
    its terrain signature.  Equal values make the reuse unobservable except
    through ``is``, which only that memory uses.
    """
    sidecars = {
        (int(cell["y"]), int(cell["x"])): cell
        for cell in grid_map.get("cells", [])
    }
    previous = _plain_grid_cells.previous
    current: dict[tuple[int, int], tuple[dict[str, Any], GridState]] = {}
    templates: dict[int, dict[str, Any]] = {}
    grids: dict[Position, GridState] = {}
    new_state = object.__new__
    set_state = object.__setattr__
    for y, x0, length, palette_index, record in _grid_map_runs(grid_map, protocol):
        template = templates.get(palette_index)
        for x in range(x0, x0 + length):
            cell = sidecars.get((y, x)) if sidecars else None
            if cell is not None:
                grid = _grid_state_from_record(_grid_record_at(record, y, x, cell))
            else:
                if template is None:
                    template = _shared_grid_template(dict(
                        _grid_state_from_record(_grid_record_at(record, y, x)).__dict__
                    ))
                    templates[palette_index] = template
                key = (y, x)
                reused = previous.get(key)
                if reused is not None and reused[0] is template:
                    grid = reused[1]
                else:
                    # The template's field values in field order (``position``
                    # replaced in place); the frozen dataclass __init__ would
                    # only set the same values one by one.
                    values = template.copy()
                    values["position"] = Position(y, x)
                    grid = new_state(GridState)
                    set_state(grid, "__dict__", values)
                current[key] = (template, grid)
            grids[grid.position] = grid
    _plain_grid_cells.previous = current
    return grids


class _PlainGridCells:
    """The last grid_map parse's plain cells: (y, x) -> (template, state)."""

    previous: dict[tuple[int, int], tuple[dict[str, Any], GridState]] = {}


_plain_grid_cells = _PlainGridCells()
# One template object per distinct set of field values (position aside), so a
# template identity test is a value test across parses.
_GRID_TEMPLATES: dict[tuple[Any, ...], dict[str, Any]] = {}
_GRID_TEMPLATE_LIMIT = 4096


def _shared_grid_template(template: dict[str, Any]) -> dict[str, Any]:
    key = tuple(value for name, value in template.items() if name != "position")
    shared = _GRID_TEMPLATES.get(key)
    if shared is None:
        if len(_GRID_TEMPLATES) >= _GRID_TEMPLATE_LIMIT:
            _GRID_TEMPLATES.clear()
        _GRID_TEMPLATES[key] = shared = template
    return shared


# Stand-in HP/max-HP for a monster whose identity is hidden by hallucination:
# large enough that the hunt heuristic treats it as "not clearly beatable" (so
# the bot does not chase an unidentified threat) while melee/flee, which key off
# position, still engage or disengage it normally.
UNKNOWN_MONSTER_HP = 9999


def _estimated_monster_hp(max_hp: int, health: str) -> int:
    upper_percent = {
        "unhurt": 100,
        "lightly_wounded": 99,
        "wounded": 59,
        "badly_wounded": 24,
        "almost_dead": 9,
    }.get(health, 100)
    return max(1, (max_hp * upper_percent + 99) // 100)


# The five elements a Potion of Resistance opposes (quaff-effects.cpp resistance()).
_OPPOSED_ELEMENTS = ("acid", "elec", "fire", "cold", "pois")
# policy_constants.OPPOSITION_ABILITY (not imported: policy_constants imports this module); no
# game flag, the board's one more layer of the five elements' opposition.
_OPPOSITION_ABILITY = "oppose_elements"
_LASTING_SOURCES = frozenset({"equipment", "permanent"})


def _running_opposition(ability_sources, status_bar_data) -> bool:
    """Whether the board carries the opposition layer of a Potion of Resistance as well as a
    lasting resistance to each of the five elements: two layers each, as the damage model reads
    ``resist_<element>`` plus ``OPPOSITION_ABILITY``.

    The opposition is the status bar's resist_<element> keys (bot-json-output.cpp; resist_potion
    and oneshot_breath read it there), else the temporary source.  Without a lasting resistance
    the ``resist_<element>`` ability already is the opposition's one layer, so nothing is added
    (never more layers than the game's).  n1-c life-214 (Angband 80F, 2026-11-16): after the
    drink the projection still read the fire breath at one layer (p95 420 against HP 414),
    called it instant death and read Teleportation into a mind-worm nest."""
    if isinstance(status_bar_data, list):
        bar = {str(entry.get("key")) for entry in status_bar_data if isinstance(entry, Mapping)}
        opposed = {name for name in _OPPOSED_ELEMENTS if f"resist_{name}" in bar}
    else:
        opposed = {name for name in _OPPOSED_ELEMENTS
                   if "temporary" in ability_sources.get(f"resist_{name}", frozenset())}
    return all(name in opposed
               and ability_sources.get(f"resist_{name}", frozenset()) & _LASTING_SOURCES
               for name in _OPPOSED_ELEMENTS)


def parse_snapshot(
    data: dict[str, Any], monrace_knowledge: dict[int, MonraceKnowledge] | None = None
) -> Snapshot:
    protocol = snapshot_protocol_version(data)
    v3 = protocol >= PROTOCOL_SCREEN_PARITY
    if v3 and require(data, "type", "snapshot") not in BOARD_SNAPSHOT_TYPES:
        raise ProtocolSchemaError(
            f"protocol 3 {data.get('type')!r} snapshot is not a board"
        )
    player_data = data["player"]
    status = player_data.get("status", {})
    melee = player_data.get("melee", {})
    stats = player_data.get("stats", {})
    drained_stats = tuple(
        name
        for name in STAT_NAMES
        if isinstance(stats.get(name), dict) and _as_bool(stats[name].get("drained", False))
    )
    stats_at_max = tuple(
        name
        for name in STAT_NAMES
        if isinstance(stats.get(name), dict) and _as_bool(stats[name].get("at_racial_max", False))
    )
    # The emitter moved the per-source objects to "ability_sources" (hengband
    # PR #5517) precisely because reusing "abilities" for a changed value type
    # broke this parse silently -- a non-empty dict is truthy, so every ability
    # read as granted.  Pinned captures and any emitter build older than the
    # rename still carry them under "abilities", where the value may instead be
    # a flat boolean, so accept both keys.
    ability_data = player_data.get("ability_sources") or player_data.get("abilities", {})
    ability_sources = {
        key: frozenset(
            source for source, granted in value.items() if _as_bool(granted)
        )
        for key, value in ability_data.items()
        if isinstance(value, dict)
    }
    abilities = frozenset(
        key
        for key, value in ability_data.items()
        if (
            bool(ability_sources.get(key, ()))
            if isinstance(value, dict)
            else _as_bool(value)
        )
    )
    stat_names = tuple(STAT_NAMES)
    equipment_data = data.get("equipment", [])
    if v3:
        # stats.<stat>.cur is gone (never printed, not derivable from the
        # printed values); read the printed max/top/use/index/drained.
        v3_stats = {
            name: require(stats, name, "player.stats") for name in stat_names
        }
        stat_cur: tuple[int, ...] | None = None
        stat_max = tuple(
            require_int(v3_stats[name], "max", f"player.stats.{name}") for name in stat_names
        )
        stat_top = tuple(
            require_int(v3_stats[name], "top", f"player.stats.{name}") for name in stat_names
        )
        stat_use = tuple(
            require_int(v3_stats[name], "use", f"player.stats.{name}") for name in stat_names
        )
        stat_index = tuple(
            require_int(v3_stats[name], "index", f"player.stats.{name}")
            for name in stat_names
        )
        for name in stat_names:
            require(v3_stats[name], "drained", f"player.stats.{name}")
        skill_values = v3_player_skills(player_data, equipment_data)
    else:
        stat_cur = tuple(int(stats.get(name, {}).get("cur", 0)) for name in stat_names)
        stat_max = tuple(int(stats.get(name, {}).get("max", 0)) for name in stat_names)
        stat_top = ()
        stat_use = tuple(int(stats.get(name, {}).get("use", 0)) for name in stat_names)
        stat_index = tuple(int(stats.get(name, {}).get("index", 0)) for name in stat_names)
        skills = player_data.get("skills", {})
        skill_values = {
            "melee_skill": int(skills.get("melee", 0)),
            "shooting_skill": int(skills.get("shooting", skills.get("melee", 0))),
            "saving_skill": int(skills.get("saving", 0)),
            "device_skill": int(skills.get("device", 0)),
            "stealth_skill": int(skills.get("stealth", 0)),
            "two_weapon_skill": int(skills.get("two_weapon", 0)),
            "shield_skill": int(skills.get("shield", 0)),
        }
    displayed_totals = "mutation_blows" in melee or any(
        key in melee and melee[key] is None
        for key in ("main_hand_to_h", "sub_hand_to_h", "main_hand_to_d", "sub_hand_to_d")
    )
    melee_values = {}
    if displayed_totals:
        melee_values["mutation_blows"] = require_int(melee, "mutation_blows", "player.melee")
        if melee_values["mutation_blows"] < 0:
            raise ProtocolSchemaError("player.melee.mutation_blows is negative")
        for hand in ("main", "sub"):
            blows_key = f"{hand}_hand_blows"
            blows = require_int(melee, blows_key, "player.melee")
            bonuses = [
                require(melee, f"{hand}_hand_to_{kind}", "player.melee")
                for kind in ("h", "d")
            ]
            inactive = any(value is None for value in bonuses)
            if blows < 0 or (inactive and (blows != 0 or bonuses != [None, None])):
                raise ProtocolSchemaError(f"player.melee inconsistent inactive {hand} hand")
            melee_values[blows_key] = blows
            for kind, value in zip(("h", "d"), bonuses):
                key = f"{hand}_hand_to_{kind}"
                melee_values[key] = None if value is None else require_int(melee, key, "player.melee")
    else:
        # Preserve legacy parsing and decisions exactly.
        for hand in ("main", "sub"):
            for suffix in ("blows", "to_h", "to_d"):
                key = f"{hand}_hand_{suffix}"
                melee_values[key] = int(melee.get(key, 0))
    raw_speed_display = player_data.get("speed_display")
    status_bar_data = player_data.get("status_bar")
    player = PlayerState(
        position=Position(int(player_data["y"]), int(player_data["x"])),
        hp=int(player_data["hp"]),
        max_hp=int(player_data["max_hp"]),
        mp=int(player_data.get("mp", 0)),
        max_mp=int(player_data.get("max_mp", 0)),
        level=int(player_data.get("level", 1)),
        food_state=str(player_data.get("food_state", "unknown")),
        speed=int(player_data.get("speed", 110)),
        exp=int(player_data.get("exp", 0)),
        gold=int(player_data.get("gold", 0)),
        recalling=_as_bool(player_data.get("recalling", False)),
        food_type=int(player_data.get("food_type", 0)),
        blind=_as_bool(status.get("blind", False)),
        confused=_as_bool(status.get("confused", False)),
        afraid=_as_bool(status.get("afraid", False)),
        poisoned=_as_bool(status.get("poisoned", False)),
        stunned=_as_bool(status.get("stunned", False)),
        cut=_as_bool(status.get("cut", False)),
        paralyzed=_as_bool(status.get("paralyzed", False)),
        hallucinated=_as_bool(status.get("hallucinated", False)),
        class_id=int(player_data.get("class_id", -1)),
        race_id=int(player_data.get("race_id", -1)),
        personality_id=int(player_data.get("personality_id", -1)),
        mimic_form=int(player_data.get("mimic_form", 0)),
        ac=int(player_data.get("ac", 0)),
        melee_displayed_totals=displayed_totals,
        **melee_values,
        drained_stats=drained_stats,
        stats_at_max=stats_at_max,
        abilities=(abilities | {_OPPOSITION_ABILITY}
                   if _running_opposition(ability_sources, status_bar_data) else abilities),
        ability_sources=AbilitySources(ability_sources),
        immunities=frozenset(
            element for element, sources in player_data.get("immunities", {}).items()
            if isinstance(sources, dict) and any(_as_bool(granted) for granted in sources.values())
        ),
        stat_cur=stat_cur,
        stat_max=stat_max,
        stat_use=stat_use,
        stat_index=stat_index,
        stat_top=stat_top,
        **skill_values,
        max_exp=_optional_int(player_data.get("max_exp")),
        exp_drained=_optional_bool(player_data.get("exp_drained")),
        max_level=_optional_int(player_data.get("max_level")),
        level_drained=_optional_bool(player_data.get("level_drained")),
        exp_to_advance=_optional_int(player_data.get("exp_to_advance")),
        status_bar=(
            tuple(
                str(entry.get("key"))
                for entry in status_bar_data
                if isinstance(entry, Mapping)
            )
            if isinstance(status_bar_data, list)
            else None
        ),
        cut_rank=_optional_int(status.get("cut_rank")),
        stun_rank=_optional_int(status.get("stun_rank")),
        speed_display=(
            (
                int(raw_speed_display.get("value", 0)),
                str(raw_speed_display.get("text", "")),
                str(raw_speed_display.get("color", "")),
                bool(raw_speed_display.get("riding", False)),
            )
            if isinstance(raw_speed_display, Mapping)
            else None
        ),
        can_study=(
            None if "study" not in player_data
            else isinstance(player_data["study"], Mapping)
            and player_data["study"].get("kind") == "study"
        ),
    )

    floor_data = data.get("floor", {})
    width = int(floor_data.get("width", 0))
    height = int(floor_data.get("height", 0))
    grid_map = data.get("grid_map")
    grid_map_valid = isinstance(grid_map, Mapping) and not grid_map.get(
        "schema_error", False
    )
    if grid_map_valid:
        grids = _grid_states_from_grid_map(grid_map, protocol)
    else:
        grids = {}
        for grid_data in data.get("nearby_grids", []):
            grid = _grid_state_from_record(grid_data)
            grids[grid.position] = grid

    positions = {
        grid.monster_index: grid.position
        for grid in grids.values()
        if grid.monster_index > 0
    }
    knowledge_by_id = monrace_knowledge or {}
    depth = int(floor_data.get("level", 0))
    monsters: list[MonsterState] = []
    for monster_data in data.get("visible_monsters", []):
        index = int(monster_data["index"])
        position = positions.get(index) or _exported_position(monster_data)
        if position is None:
            continue
        friendly = bool(monster_data.get("friendly", False))
        pet = bool(monster_data.get("pet", False))
        if monster_data.get("hallucinated", False):
            # Identity is unknowable while hallucinating; we still know a monster
            # occupies this tile (the player sees a random symbol there). Treat it
            # as a threat of unknown strength so the bot keeps defending itself —
            # it will not rest into it, will melee it if adjacent, and will flee
            # when hurt — without ever looking up (absent) monrace knowledge.
            monsters.append(
                MonsterState(
                    index=index,
                    position=position,
                    hp=UNKNOWN_MONSTER_HP,
                    max_hp=UNKNOWN_MONSTER_HP,
                    distance=player.position.distance_to(position),
                    friendly=friendly,
                    pet=pet,
                )
            )
            continue
        # A shadower is read as the worst race it can be here (hidden_race, n1-b life-424).
        race_id = hidden_race.reading_race(
            knowledge_by_id, int(monster_data.get("race_id", 0)), depth)
        knowledge = knowledge_by_id.get(race_id)
        if knowledge is None:
            raise MissingMonraceKnowledgeError(
                f"missing monster knowledge for race_id={race_id}"
            )
        max_hp = knowledge.max_hp
        health = str(monster_data.get("health", "unhurt"))
        monsters.append(
            MonsterState(
                index=index,
                position=position,
                hp=_estimated_monster_hp(max_hp, health),
                max_hp=max_hp,
                distance=player.position.distance_to(position),
                friendly=friendly,
                pet=pet,
                speed=knowledge.speed,
                asleep=bool(monster_data.get("asleep", False)),
                stunned=bool(monster_data.get("stunned", False)),
                confused=bool(monster_data.get("confused", False)),
                fearful=bool(monster_data.get("fearful", False)),
                name=str(monster_data.get("name", "")),
                race_id=race_id,
                can_summon=knowledge.can_summon,
                level=knowledge.level,
                max_melee_damage=knowledge.max_melee_damage,
                max_ranged_damage=knowledge.max_ranged_damage,
                can_multiply=knowledge.can_multiply,
                **_monster_screen_fields(monster_data),
            )
        )

    detected_monsters: list[MonsterState] = []
    for monster_data in data.get("detected_monsters", []):
        index = int(monster_data["index"])
        position = Position(
            int(monster_data["y"]), int(monster_data["x"])
        )
        friendly = bool(monster_data.get("friendly", False))
        pet = bool(monster_data.get("pet", False))
        distance = int(
            monster_data.get(
                "distance", player.position.distance_to(position)
            )
        )
        if monster_data.get("hallucinated", False):
            detected_monsters.append(
                MonsterState(
                    index=index,
                    position=position,
                    hp=UNKNOWN_MONSTER_HP,
                    max_hp=UNKNOWN_MONSTER_HP,
                    distance=distance,
                    friendly=friendly,
                    pet=pet,
                    perception="detected",
                )
            )
            continue
        # A shadower is read as the worst race it can be here (hidden_race, n1-b life-424).
        race_id = hidden_race.reading_race(
            knowledge_by_id, int(monster_data.get("race_id", 0)), depth)
        knowledge = knowledge_by_id.get(race_id)
        if knowledge is None:
            raise MissingMonraceKnowledgeError(
                f"missing monster knowledge for race_id={race_id}"
            )
        max_hp = knowledge.max_hp
        health = str(monster_data.get("health", "unhurt"))
        detected_monsters.append(
            MonsterState(
                index=index,
                position=position,
                hp=_estimated_monster_hp(max_hp, health),
                max_hp=max_hp,
                distance=distance,
                friendly=friendly,
                pet=pet,
                speed=knowledge.speed,
                asleep=bool(monster_data.get("asleep", False)),
                stunned=bool(monster_data.get("stunned", False)),
                confused=bool(monster_data.get("confused", False)),
                fearful=bool(monster_data.get("fearful", False)),
                name=str(monster_data.get("name", "")),
                race_id=race_id,
                can_summon=knowledge.can_summon,
                level=knowledge.level,
                max_melee_damage=knowledge.max_melee_damage,
                max_ranged_damage=knowledge.max_ranged_damage,
                can_multiply=knowledge.can_multiply,
                perception="detected",
                **_monster_screen_fields(monster_data),
            )
        )

    floor_key = (
        int(floor_data.get("dungeon_id", 0)),
        int(floor_data.get("level", 0)),
        int(floor_data.get("quest_id", 0)),
    )
    # The emitter reports the arena as a town floor with a town's key.  It is neither:
    # the way back must be a floor change (a fresh town visit, arena.py).
    inside_arena = bool(floor_data.get("inside_arena", False))
    if inside_arena:
        floor_key = ARENA_FLOOR_KEY

    progress = data.get("progress", {})
    quests: dict[int, QuestState] = {}
    for quest_data in progress.get("quests", []):
        quest_id = int(quest_data.get("id", 0))
        quests[quest_id] = QuestState(
            id=quest_id,
            name=str(quest_data.get("name", "")),
            status=int(quest_data.get("status", 0)),
            type=int(quest_data.get("type", 0)),
            level=int(quest_data.get("level", 0)),
            dungeon_id=(
                int(quest_data["dungeon_id"])
                if "dungeon_id" in quest_data else None
            ),
            r_idx=int(quest_data["r_idx"]) if "r_idx" in quest_data else None,
            cur_num=(
                int(quest_data["cur_num"]) if "cur_num" in quest_data else None
            ),
            max_num=(
                int(quest_data["max_num"]) if "max_num" in quest_data else None
            ),
            num_mon=(
                int(quest_data["num_mon"]) if "num_mon" in quest_data else None
            ),
            flags=int(quest_data["flags"]) if "flags" in quest_data else None,
            complev=(
                int(quest_data["complev"]) if "complev" in quest_data else None
            ),
            comptime=(
                int(quest_data["comptime"]) if "comptime" in quest_data else None
            ),
            fixed=_as_bool(quest_data.get("fixed", False)),
            has_reward=(
                _as_bool(quest_data["has_reward"])
                if "has_reward" in quest_data else None
            ),
            reward_artifact_id=(
                int(quest_data["reward_artifact_id"])
                if quest_data.get("reward_artifact_id") is not None
                else None
            ),
            reward_baseitem_id=(
                int(quest_data["reward_baseitem_id"])
                if "reward_baseitem_id" in quest_data else None
            ),
            reward_instant_artifact=(
                _as_bool(quest_data["reward_instant_artifact"])
                if "reward_instant_artifact" in quest_data else None
            ),
        )
    unsafe_rows = None
    unsafe_rows_malformed = False
    raw_unsafe_rows = grid_map.get("unsafe_rows") if grid_map_valid else None
    if grid_map_valid and "unsafe_rows" in grid_map and raw_unsafe_rows is not None:
        digits = (width + 3) // 4
        if (
            isinstance(raw_unsafe_rows, list)
            and len(raw_unsafe_rows) == height
            and all(
                isinstance(row, str)
                and len(row) == digits
                and re.fullmatch(r"[0-9a-f]*", row) is not None
                for row in raw_unsafe_rows
            )
        ):
            # Digit x // 4, bit x % 4 of each validated row, per column.
            unsafe_rows = tuple(
                tuple(chain.from_iterable([_HEX_DIGIT_BITS[digit] for digit in row]))[:width]
                for row in raw_unsafe_rows
            )
        else:
            unsafe_rows_malformed = True

    raw_feeling = floor_data.get("feeling")
    feeling = (
        int(raw_feeling)
        if isinstance(raw_feeling, int)
        and not isinstance(raw_feeling, bool)
        and 0 <= raw_feeling <= 10
        else None
    )
    raw_light_radius = player_data.get("light_radius")
    light_radius = (
        int(raw_light_radius)
        if isinstance(raw_light_radius, int) and not isinstance(raw_light_radius, bool)
        else None
    )
    found_items = None
    raw_found_items = grid_map.get("found_items") if grid_map_valid else None
    if raw_found_items is not None and isinstance(raw_found_items, list):
        parsed_found_items: list[tuple[int, ...]] = []
        for row in raw_found_items:
            if not isinstance(row, list) or len(row) < 3:
                parsed_found_items = []
                break
            try:
                values = tuple(int(value) for value in row)
            except (TypeError, ValueError):
                parsed_found_items = []
                break
            if values[2] < 0 or len(values) != values[2] + 3:
                parsed_found_items = []
                break
            parsed_found_items.append(values)
        else:
            found_items = tuple(parsed_found_items)
    found_item_names = None
    raw_found_item_names = grid_map.get("found_item_names") if grid_map_valid else None
    if isinstance(raw_found_item_names, list):
        parsed_found_item_names: dict[Position, tuple[str | None, ...]] | None = {}
        for row in raw_found_item_names:
            if (not isinstance(row, list) or len(row) < 2
                    or not all(isinstance(value, int) and not isinstance(value, bool)
                               for value in row[:2])):
                parsed_found_item_names = None
                break
            parsed_found_item_names[Position(row[0], row[1])] = tuple(
                name if isinstance(name, str) else None for name in row[2:])
        found_item_names = parsed_found_item_names
    found_item_ids = None
    raw_found_item_ids = grid_map.get("found_item_ids") if grid_map_valid else None
    if isinstance(raw_found_item_ids, list):
        parsed_found_item_ids: dict[Position, tuple[dict | None, ...]] | None = {}
        for row in raw_found_item_ids:
            if (not isinstance(row, list) or len(row) < 2
                    or not all(isinstance(value, int) and not isinstance(value, bool)
                               for value in row[:2])):
                parsed_found_item_ids = None
                break
            parsed_found_item_ids[Position(row[0], row[1])] = tuple(
                dict(entry) if isinstance(entry, dict) else None for entry in row[2:])
        found_item_ids = parsed_found_item_ids

    return Snapshot(
        player=player,
        grids=grids,
        visible_monsters=monsters,
        detected_monsters=detected_monsters,
        messages=tuple(str(message) for message in data.get("messages", [])),
        magic_eater_wand_charges=data.get("_magic_eater_wand_charges"),
        magic_eater_power_list=data.get("_magic_eater_power_list"),
        magic_eater_command_refused=bool(data.get("_magic_eater_command_refused")),
        completed_operation_sequence=(
            int(data["_completed_operation_sequence"])
            if data.get("_completed_operation_sequence") is not None else None
        ),
        completed_operation_owner=(
            str(data["_completed_operation_owner"])
            if data.get("_completed_operation_owner") is not None else None
        ),
        completed_operation_receipt=(
            dict(data["_completed_operation_receipt"])
            if isinstance(data.get("_completed_operation_receipt"), dict)
            else None
        ),
        turn=int(data.get("turn", 0)),
        floor_key=floor_key,
        inside_arena=inside_arena,
        width=width,
        height=height,
        town_flag=(
            False if inside_arena else
            _as_bool(floor_data["in_town"]) if "in_town" in floor_data else None
        ),
        town_id=int(floor_data.get("town_id", -1)),
        town_index=int(floor_data.get("town_index", 0)),
        inventory=_parse_items(data.get("inventory", []), protocol=protocol),
        equipment=_parse_items(equipment_data, protocol=protocol),
        equipment_observed="equipment" in data,
        can_see_own_grid=data.get("player", {}).get("can_see_own_grid"),
        grids_observed=(
            "nearby_grids" in data
            or (
                isinstance(grid_map, Mapping)
                and not bool(grid_map.get("schema_error", False))
            )
        ),
        grid_map_schema_error=bool(
            isinstance(grid_map, Mapping) and grid_map.get("schema_error", False)
        ),
        unsafe_rows=unsafe_rows,
        unsafe_rows_malformed=unsafe_rows_malformed,
        feeling=feeling,
        light_radius=light_radius,
        found_items=found_items,
        found_item_names=found_item_names,
        found_item_ids=found_item_ids,
        store=_parse_store(data.get("store"), protocol=protocol),
        recall_dungeon_id=int(progress.get("recall_dungeon_id", 0)),
        entered_dungeon_ids=tuple(
            int(dungeon_id) for dungeon_id in progress.get("entered_dungeon_ids", [])
        ),
        dungeon_recall_depths={
            int(dungeon_id): int(depth)
            for dungeon_id, depth in progress.get("dungeon_recall_depths", {}).items()
        },
        conquered_dungeon_ids=tuple(
            int(dungeon_id) for dungeon_id in progress.get("conquered_dungeon_ids", [])
        ),
        visited_town_ids=(
            tuple(int(town_id) for town_id in progress["visited_town_ids"])
            if "visited_town_ids" in progress
            else None
        ),
        recall_depth=int(progress.get("recall_depth", 0)),
        yeek_cave_conquered=_as_bool(progress.get("yeek_cave_conquered", False)),
        angband_recall_unlocked=_as_bool(
            progress.get("angband_recall_unlocked", False)
        ),
        quests=quests,
        protocol_version=protocol,
        dungeon_name=(
            str(floor_data["dungeon_name"])
            if isinstance(floor_data.get("dungeon_name"), str)
            else None
        ),
        clock=_parse_clock(data.get("clock")),
        health_bar=_parse_health_bar(data.get("health_bar")),
    )


def _optional_int(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def _optional_bool(value: Any) -> bool | None:
    return value if isinstance(value, bool) else None


def _exported_position(monster_data: Mapping[str, Any]) -> Position | None:
    """The cell the game exports with a monster in view (#47 D57, n1-c life-085).

    bot-json-output.cpp make_visible_monsters_json lists a monster the player
    sees (ml and the grid in view) with its y/x, because it "can be perceived
    without knowing its terrain (infravision, detection)": the zombie's
    infravision showed the Super Great Silver Jelly beside it in the dark,
    but its unlit cell was not in the grid map, so the monster was dropped.
    """
    y, x = _optional_int(monster_data.get("y")), _optional_int(monster_data.get("x"))
    return None if y is None or x is None else Position(y, x)


def _monster_screen_fields(monster_data: Mapping[str, Any]) -> dict[str, Any]:
    """Protocol-3 per-monster screen values (absent keys stay None)."""
    return {
        "displayed_level": _optional_int(monster_data.get("level")),
        "fast": _optional_bool(monster_data.get("fast")),
        "slow": _optional_bool(monster_data.get("slow")),
        "invulnerable": _optional_bool(monster_data.get("invulnerable")),
        "health": (str(monster_data["health"]) if monster_data.get("health") is not None
                   else None),
    }


def _parse_clock(clock: Any) -> tuple[int | None, int, int] | None:
    if not isinstance(clock, Mapping):
        return None
    hour, minute = _optional_int(clock.get("hour")), _optional_int(clock.get("minute"))
    if hour is None or minute is None:
        return None
    return (_optional_int(clock.get("day")), hour, minute)


def _parse_health_bar(bar: Any):
    if not isinstance(bar, Mapping):
        return None
    conditions = bar.get("conditions", [])
    return (
        bool(bar.get("known", False)),
        _optional_int(bar.get("index")),
        _optional_int(bar.get("length")),
        str(bar["color"]) if isinstance(bar.get("color"), str) else None,
        tuple(str(value) for value in conditions) if isinstance(conditions, list) else (),
    )


def _item_protocol_fields(
    item_data: Mapping[str, Any], *, protocol: int, tval: int, sval: int, known: bool
) -> dict[str, Any]:
    """Fuel, charging and proficiency fields, dispatched on the protocol.

    Protocol 2 exported the raw ``fuel`` / ``timeout`` / ``weapon_proficiency``;
    protocol 3 removed the first two and gates the number of the third.  The
    protocol-3 path never reads a removed key.
    """
    if protocol >= PROTOCOL_SCREEN_PARITY:
        charging, charging_count = v3_item_charging(item_data, tval=tval, known=known)
        proficiency, rank = v3_weapon_proficiency(item_data)
        light_turns = item_data.get("light_turns") if known else None
        return {
            "fuel": v3_item_fuel(item_data, tval=tval, sval=sval, known=known),
            "timeout": None,
            "charging": charging,
            "charging_count": charging_count,
            "light_turns": int(light_turns) if light_turns is not None else None,
            "weapon_proficiency": proficiency,
            "weapon_proficiency_rank": rank,
        }
    timeout = int(item_data.get("timeout", 0))
    return {
        "fuel": int(item_data.get("fuel", 0)),
        "timeout": timeout,
        "charging": timeout > 0,
        "weapon_proficiency": int(item_data.get("weapon_proficiency", 0)),
    }


def _parse_store(store_data: Any, *, protocol: int = PROTOCOL_LEGACY) -> "StoreState | None":
    if not store_data:
        return None
    items = []
    for it in store_data.get("items", []):
        dice = it.get("damage_dice", {})
        name = str(it.get("name", ""))
        tval = int(it.get("tval", 0))
        charges = _store_item_charges(it, name=name, tval=tval)
        items.append(StoreItem(
            letter=str(it.get("letter", "")),
            name=name,
            count=int(it.get("count", 1)),
            tval=tval,
            sval=int(it.get("sval", -1)),
            price=int(it.get("price", 0)),
            aware=_as_bool(it.get("aware", False)),
            known=_as_bool(it.get("known", False)),
            fully_known=_as_bool(it.get("fully_known", False)),
            is_equipment=_as_bool(it.get("is_equipment", False)),
            is_ego=_as_bool(it.get("is_ego", False)),
            ego_id=int(it.get("ego_id") or 0),
            is_artifact=_as_bool(it.get("is_artifact", False)),
            is_cursed=_as_bool(it.get("is_cursed", False)),
            inscription=str(it.get("inscription", "")),
            is_broken=_as_bool(it.get("is_broken", False)),
            to_h=int(it.get("to_h", 0)),
            to_d=int(it.get("to_d", 0)),
            to_a=int(it.get("to_a", 0)),
            ac=_item_base_ac(it, name, tval, _as_bool(it.get("known", False))),
            damage_dice_num=int(dice.get("num", 0)),
            damage_dice_sides=int(dice.get("sides", 0)),
            known_flags=frozenset(int(flag) for flag in it.get("known_flags", [])),
            charges=charges,
            pval=charges if tval in {TVAL_WAND, TVAL_STAFF} else int(it.get("pval", 0)),
            pseudo_feeling=str(it.get("pseudo_feeling", "")),
            weight=int(it.get("weight", 0)),
            **_item_protocol_fields(
                it,
                protocol=protocol,
                tval=tval,
                sval=int(it.get("sval", -1)),
                known=_as_bool(it.get("known", False)),
            ),
            exported_fields=_exported_fields(it, protocol),
        ))
    return StoreState(
        store_type=int(store_data.get("store_type", -1)),
        items=items,
        stock_num=(
            int(store_data["stock_num"]) if "stock_num" in store_data else None
        ),
        capacity=(int(store_data["capacity"]) if "capacity" in store_data else None),
        page_top=(
            int(store_data["page_top"]) if "page_top" in store_data else None
        ),
        page_size=(
            int(store_data["page_size"]) if "page_size" in store_data else None
        ),
    )


_STORE_CHARGES_RE = re.compile(r"[\(（]\s*(\d+)\s*(?:回分|charges?)\s*[\)）]", re.IGNORECASE)


# Armour (soft/hard armour, dragon armour, shields, cloaks, helms, crowns,
# gloves, boots): the kinds whose description always carries their AC.
ARMOUR_TVALS = frozenset({30, 31, 32, 33, 34, 35, 36, 37, 38})
_UNKNOWN_ARMOUR_AC = re.compile(r" \[(\d+)\]")


def _item_base_ac(data: Mapping[str, Any], name: str, tval: int, known: bool) -> int:
    """The item's base AC: the emitted value, or the one its name prints.

    Protocol 3 emits ``ac`` only for an identified item, but the game prints
    the base AC of unidentified armour in its name (flavor-describer.cpp
    describe_ac: " [ac]" for every protector).  Without it an
    unidentified セスタス [5] {並} weighed AC 0 against a 革グローブ [1,+3]
    (owner 2026-11-13: the base AC is known; to_a stays unknown, read as 0).
    """
    if "ac" in data:
        return int(data.get("ac") or 0)
    if known or tval not in ARMOUR_TVALS:
        return 0
    match = _UNKNOWN_ARMOUR_AC.search(name)
    return int(match.group(1)) if match else 0


def _store_item_charges(item_data: Any, *, name: str, tval: int) -> int:
    """Recover player-visible device charges omitted by ordinary store JSON."""
    if tval not in {TVAL_WAND, TVAL_STAFF}:
        return int(item_data.get("pval", 0))
    if "charges" in item_data:
        return int(item_data["charges"])
    if "pval" in item_data:
        return int(item_data["pval"])
    match = _STORE_CHARGES_RE.search(name)
    return int(match.group(1)) if match else 0


def _exported_fields(item_data: Mapping[str, Any], protocol: int) -> frozenset[str]:
    """Keys the store row exported, naming protocol-3 fuel evidence ``fuel``."""
    fields = {str(key) for key in item_data}
    if protocol >= PROTOCOL_SCREEN_PARITY and "light_turns" in fields:
        fields.add("fuel")
    return frozenset(fields)


def _parse_items(items_data: Any, *, protocol: int = PROTOCOL_LEGACY) -> list[InventoryItem]:
    items: list[InventoryItem] = []
    for item_data in items_data or []:
        dice = item_data.get("damage_dice", {})
        tval = int(item_data.get("tval", 0))
        sval = int(item_data.get("sval", -1))
        known = _as_bool(item_data.get("known", False))
        items.append(
            InventoryItem(
                slot=str(item_data.get("slot", "")),
                name=str(item_data.get("name", "")),
                count=int(item_data.get("count", 1)),
                tval=tval,
                sval=sval,
                aware=_as_bool(item_data.get("aware", False)),
                known=known,
                fully_known=_as_bool(item_data.get("fully_known", False)),
                charges=int(item_data.get("charges", 0)),
                pval=int(item_data.get("pval", 0)),
                is_equipment=_as_bool(item_data.get("is_equipment", False)),
                is_ego=_as_bool(item_data.get("is_ego", False)),
                ego_id=int(item_data.get("ego_id") or 0),
                is_artifact=_as_bool(item_data.get("is_artifact", False)),
                artifact_id=int(item_data.get("artifact_id") or 0),
                is_cursed=_as_bool(item_data.get("is_cursed", False)),
                inscription=str(item_data.get("inscription", "")),
                is_broken=_as_bool(item_data.get("is_broken", False)),
                is_bounty=_as_bool(item_data.get("is_bounty", False)),
                to_h=int(item_data.get("to_h", 0)),
                to_d=int(item_data.get("to_d", 0)),
                to_a=int(item_data.get("to_a", 0)),
                ac=_item_base_ac(item_data, str(item_data.get("name", "")), tval, known),
                damage_dice_num=int(dice.get("num", 0)),
                damage_dice_sides=int(dice.get("sides", 0)),
                known_flags=frozenset(
                    int(flag) for flag in item_data.get("known_flags", [])
                ),
                pseudo_feeling=str(item_data.get("pseudo_feeling", "")),
                weight=int(item_data.get("weight", 0)),
                **_item_protocol_fields(
                    item_data, protocol=protocol, tval=tval, sval=sval, known=known
                ),
            )
        )
    return items
