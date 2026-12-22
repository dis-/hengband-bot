"""Read the stat caps of a quick-start template, and make a new template by a real birth.

Why (owner 2026-12-10, verbatim): 「n1-bの死亡dumpを見ると、自己分析結果で耐久の最大値が低いことが分かる。
こういうときはクイックスタートではなく新規にキャラクタを作り直す方が良い」.  Every bot character is quick-started
from a template save (scripts/linux_soak.py new_life), and the quick start copies the template's stat caps
(src/birth/quick-start.cpp:158 `stat_max_max = previous_char.stat_max_max`); the caps are rolled only at a real birth
(src/birth/birth-wizard.cpp set_name_history -> src/birth/birth-stat.cpp get_max_stats: six 1d7 summing to 24,
cap = 18 + 60 + 10 * die, i.e. 18/70..18/130).  So a template with a low CON cap gives every life a low CON cap.

Reading the caps (``caps``): the savefile itself is parsed; the template is never loaded into a game, so nothing in
it changes.  A savefile is a byte stream where each stored byte is the running XOR of the values written
(src/save/save-util.cpp sf_put), so value[i] = stored[i] ^ stored[i - 1].  The player record (src/save/player-writer.cpp
wr_player) starts with the character name, then died_from and last_message, then the quick-start record
(src/save/info-writer.cpp save_quick_start: sex, race, class, personality, realm1, realm2, age, ht, wt, sc, au,
stat_max[6], stat_max_max[6], player_hp[50], chaos_patron, virtues[8], history[4], 0, quick_ok), then the player's
history[4], race, class, personality, sex, realm1, realm2, 0, hit die, expfact, age, ht, wt, stat_max[6],
stat_max_max[6].  The quick-start caps are what the next quick-started character gets; the player's caps are the
template character's own (equal for a freshly born template).  The record is found by the name and accepted only
when both cap sets are valid rolls (each 18/70..18/130 in steps of 10, the six dice summing to 24).

Making a template (``birth``, run on the server): copy the source template to a throwaway save directory, start the
headless game with -n on an unused control port, answer the quick-start question with "n" and choose the source's
sex, race, class and personality from the birth menus (menu label = index, src/birth/birth-select-*.cpp I2AU), accept
the first stat roll, type the name, keep the history, start, save (^S) and stop the game.  Each roll gets a fresh
random --fixed-seed (logged, so a roll can be reproduced): without it every birth from one source save is the same.
The game options are the source's (they are loaded from the source save before the birth; the options record of the
result is compared byte by byte with the source's).  The caps are read from the new save with the same reader; a roll
that fails the minimums is thrown away and rolled again.  --min-life-rating also gates the HP roll table, which the
quick start copies as well (quick-start.cpp player_hp), so a high CON cap is not paid for with a low life rating.
The starting gold is copied too (quick-start.cpp au) and is gated at the source's by default (--min-gold): on
2026-12-10 a template with 157 gold instead of 236 left n1-b's first town visit at 2 gold, waiting for torches it could
not pay for (town:blocked:stage-deadline:buy at Lv1, three lives in a minute).

Hit points (2026-12-11): the quick start copies the HP roll table player_hp[50] as well (quick-start.cpp:161), so the
template fixes every life's max HP at each level: player_hp[level - 1] + (adj_con_mhp[CON index] - 128) * level / 4
(src/player/player-status.cpp:413 update_max_hitpoints; Sorcerer, Berserker and mimic forms change it and are not
modelled).  player_hp[0] = hit die + 3 rolls of 1d(hit die) and each level adds one roll (src/spell/spells-status.cpp
:235 roll_hitdice), hit die = race + class + personality (src/birth/birth-stat.cpp get_extra).  The CON at level 1 is
the template's stat_max with the race, class and personality adjustments (modify_stat_value), read from the game's own
tables (--game-src).  bot_mindflayer-20261207-fixed has player_hp[0] 50 (CL1 HP 50, CL7 98, as lives 444/445 showed);
bot_mindflayer-20261210-fixed has 31 (CL1 HP 31, as lives 450-452 showed), with the same CON 17 (use 15, +0 at CL1):
the difference is the roll alone, and it refused Q34 at CL1 (worst adjacent 42 >= HP 31) and failed Q1's HP floor.
The roll result screen shows the CL1 max HP (birth-wizard.cpp display_auto_roller_result runs update_creature before
display_player), so --min-hp-cl1 is gated there with the gold ("r" rolls stats, gold and HP again); --min-hp-cl7 is
checked from the saved roll table, like the caps.
--class N --realm1 R --patron P (2026-12-14, n1-a's Amberite Chaos Warrior from the Amberite Rogue template): the
class menu picks class N, the first realm menu realm R (CLASS_REALM1_CHOICES: only the Chaos Warrior's and the
Warrior-Mage's are known; any other realm class is refused), and the roll result screen is rolled again ("r") until
it shows patron P (the patron is rolled with the stats and copied by the quick start, quick-start.cpp:167); the saved
quick-start record's chaos_patron is checked too.
--realm2 R (2026-12-22, n1-b's Amberite Warrior-Mage of the Chaos realm2): the second realm menu picks realm R
(CLASS_REALM2_CHOICES: the Warrior-Mage's only; its single realm1 Arcane needs no --realm1).
--race N (2026-12-13) picks another race number on the race menu, for a new kind of character from an existing
template (n1-b: Golem Magic-Eater, race 23, from the Mind Flayer Magic-Eater template); everything else (sex, class,
personality, options, the default --min-gold) is still the source's.  The new save's stats and max HP are computed
from its own race (add_hit_points reads the race of the record it is given).

Proof (2026-12-10, `caps` on the server's templates): bot_mindflayer-20261207-fixed CON 18/80 (= n1-b life-444's
death dump, life rating 112 also equal), bot_play3-20261116-fixed CON 18/130 INT 18/120 (= n1-c life-224's dump).

Usage:
  python template_birth.py caps SAVE [SAVE ...] [--name NAME] [--json] [--game-src DIR]
  python template_birth.py birth --source SAVE --out PATH --port PORT --workdir DIR [--race N]
        [--class N --realm1 R --realm2 R] [--patron P]
        [--min CON=120 --min INT=100] [--min-life-rating 100] [--min-gold N] [--min-hp-cl1 N] [--min-hp-cl7 N]
        [--max-rolls 200] [--max-rerolls 3000] [--game BIN] [--lib DIR] [--bot-src DIR] [--game-src DIR]

``--min STAT=N`` means a cap of at least 18/N.  ``birth`` never touches --source, writes --out only for an accepted
roll, and refuses to overwrite an existing --out.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from hengbot.warrior_equipment_evaluator import modify_stat_value  # noqa: E402
from hengbot.warrior_loadout_evaluator import constitution_hp_bonus  # noqa: E402

STAT_KEYS = ("STR", "INT", "WIS", "DEX", "CON", "CHR")
# get_max_stats (src/birth/birth-stat.cpp:167): cap = 18 + 60 + die * 10, die = 1d7, the six dice sum to 24.
CAP_BASE = 18 + 60
CAP_DICE_SUM = 24
PY_MAX_LEVEL = 50          # src/system/system-variables.h:9
PLAYER_HISTORY_LINES = 4   # src/player/player-history.h
# The options record (src/save/info-writer.cpp wr_options) starts after the header (22 bytes, src/save/save.cpp
# wr_savefile_new) and the randomizer (2 + 2 + 63 * 4 bytes, wr_randomizer, RAND_DEG = 63): 4 * u32 0, delay u32,
# hitpoint_warn, mana_warn, cheat u16, autosave_l, autosave_t, autosave_freq s16, then option flags, option masks,
# window flags and window masks (8 * 4 bytes each, MAX_WINDOW_ENTITIES = 8).
OPTIONS_START = 22 + 4 + 63 * 4
OPTIONS_LENGTH = 16 + 4 + 1 + 1 + 2 + 1 + 1 + 2 + 4 * 8 * 4
CON = STAT_KEYS.index("CON")
# The stat adjustment tables of the game, in the order of the race / class / personality numbers: each entry is a
# localized name pair followed by its six stat adjustments (r_adj, c_adj, a_adj).
STAT_ADJUSTMENT_TABLES = ("src/player/race-info-table.cpp", "src/player-info/class-info.cpp",
                          "src/player/player-personality.cpp")
_ADJUSTMENT_ROW = re.compile(r'\{\s*"[^"]+",\s*"([^"]+)"\s*\}[^{]*?\{\s*' + r",\s*".join([r"(-?\d+)"] * 6) + r"\s*\}",
                             re.S)
# update_max_hitpoints changes the formula for these classes (English names of src/player-info/class-info.cpp).
HP_FORMULA_CLASSES_NOT_MODELLED = ("Sorcerer", "Berserker")


def decode(data: bytes) -> bytes:
    """The values the game wrote (the header's own XOR resets make its first ~14 bytes garbage; nothing here reads
    them)."""
    out = bytearray(len(data))
    prev = 0
    for i, byte in enumerate(data):
        out[i] = byte ^ prev
        prev = byte
    return bytes(out)


class _Reader:
    def __init__(self, data: bytes, pos: int):
        self.data, self.pos = data, pos

    def byte(self) -> int:
        value = self.data[self.pos]
        self.pos += 1
        return value

    def s16(self) -> int:
        value = int.from_bytes(self.data[self.pos:self.pos + 2], "little", signed=True)
        self.pos += 2
        return value

    def u16(self) -> int:
        value = int.from_bytes(self.data[self.pos:self.pos + 2], "little")
        self.pos += 2
        return value

    def skip(self, count: int) -> None:
        self.pos += count

    def string(self, limit: int = 1024) -> bytes:
        end = self.data.index(b"\0", self.pos, self.pos + limit)
        value = self.data[self.pos:end]
        self.pos = end + 1
        return value


def cap_text(raw: int) -> str:
    return f"18/{raw - 18}"


def valid_caps(caps: list[int]) -> bool:
    dice = [(c - CAP_BASE) / 10 for c in caps]
    return all(d == int(d) and 1 <= d <= 7 for d in dice) and sum(dice) == CAP_DICE_SUM


def _parse_player(data: bytes, pos: int) -> dict:
    r = _Reader(data, pos)
    name = r.string(64).decode("utf-8", "replace")
    r.string()   # died_from
    r.string()   # last_message
    quick = {"sex": r.byte(), "race": r.byte(), "class": r.byte(), "personality": r.byte(),
             "realm1": r.byte(), "realm2": r.byte()}
    r.skip(2 * 4)   # age, ht, wt, sc
    quick["gold"] = int.from_bytes(data[r.pos:r.pos + 4], "little", signed=True)
    r.skip(4)
    quick["stat_max"] = [r.s16() for _ in STAT_KEYS]
    quick["caps"] = [r.s16() for _ in STAT_KEYS]
    hp = [r.s16() for _ in range(PY_MAX_LEVEL)]
    quick["player_hp"] = hp
    quick["player_hp_max_level"] = hp[-1]
    quick["chaos_patron"] = r.s16()
    r.skip(8 * 2)   # virtues
    for _ in range(PLAYER_HISTORY_LINES):
        r.string()
    r.skip(1)
    quick["quick_ok"] = bool(r.byte())
    for _ in range(PLAYER_HISTORY_LINES):
        r.string()
    player = {"race": r.byte(), "class": r.byte(), "personality": r.byte(), "sex": r.byte(),
              "realm1": r.byte(), "realm2": r.byte()}
    r.skip(1)
    player["hit_die"] = r.byte()
    r.skip(2 + 2 * 3)   # expfact, age, ht, wt
    player["stat_max"] = [r.s16() for _ in STAT_KEYS]
    player["caps"] = [r.s16() for _ in STAT_KEYS]
    return {"name": name, "quick_start": quick, "player": player}


def read_save(path: str | os.PathLike, name: str | None = None) -> dict:
    """The caps (and birth choices) of a savefile, without loading it into a game.

    ``name`` is the character name; by default it is taken from a template file name ``BOT_PLAY.<name>-<date>...``.
    Raises ValueError when no player record with valid caps is found."""
    raw = Path(path).read_bytes()
    data = decode(raw)
    if name is None:
        base = Path(path).name
        name = base.split(".", 1)[1].split("-", 1)[0] if base.startswith("BOT_PLAY.") else None
    if not name:
        raise ValueError("no character name given and none in the file name")
    needle = name.encode("utf-8") + b"\0"
    found = []
    pos = data.find(needle)
    while pos >= 0:
        if pos == 0 or data[pos - 1] == 0:
            try:
                record = _parse_player(data, pos)
            except (ValueError, IndexError):
                record = None
            if record and valid_caps(record["quick_start"]["caps"]) and valid_caps(record["player"]["caps"]):
                found.append(record)
        pos = data.find(needle, pos + 1)
    if len(found) != 1:
        raise ValueError(f"{path}: {len(found)} player records named {name!r} with valid caps (want exactly 1)")
    record = found[0]
    hit_die = record["player"]["hit_die"]
    # PlayerType::calc_life_rating (src/system/player-type-definition.cpp:235): player_hp[49] * 100 / (sides +
    # floor((sides + 1) * 52 / 2)); the quick start copies player_hp too (quick-start.cpp), so it is the template's.
    expected = hit_die + (hit_die + 1) * (3 + PY_MAX_LEVEL - 1) // 2
    record["life_rating"] = record["quick_start"]["player_hp_max_level"] * 100 // expected if expected else None
    record["options"] = data[OPTIONS_START:OPTIONS_START + OPTIONS_LENGTH].hex()
    record["file"] = str(path)
    record["md5"] = hashlib.md5(raw).hexdigest()
    return record


def default_game_src() -> Path:
    """The hengband checkout this script sits in (bot-client is inside it), else ~/hengband.  The server has no
    game source: copy the three STAT_ADJUSTMENT_TABLES there and pass --game-src."""
    for parent in Path(__file__).resolve().parents:
        if (parent / STAT_ADJUSTMENT_TABLES[0]).exists():
            return parent
    return Path.home() / "hengband"


def stat_adjustments(game_src: str | os.PathLike, race: int, pclass: int, personality: int) -> dict:
    """The race + class + personality stat adjustments from the game's own tables, and the class's English name."""
    rows = []
    for table in STAT_ADJUSTMENT_TABLES:
        text = (Path(game_src) / table).read_text(encoding="utf-8")
        rows.append([(m.group(1), [int(v) for v in m.groups()[1:]]) for m in _ADJUSTMENT_ROW.finditer(text)])
    picked = [rows[0][race], rows[1][pclass], rows[2][personality]]
    return {"adjustments": [sum(row[1][i] for row in picked) for i in range(len(STAT_KEYS))],
            "class_name": picked[1][0]}


def add_hit_points(record: dict, game_src: str | os.PathLike | None) -> dict:
    """Add the level 1 stats (stat_use) and the max HP at each level a quick-started life gets from this template
    (``max_hp`` index = level - 1), or None for both when the game source is not there."""
    q = record["quick_start"]
    record["stat_use"] = record["max_hp"] = None
    if game_src is None or not (Path(game_src) / STAT_ADJUSTMENT_TABLES[0]).exists():
        return record
    adj = stat_adjustments(game_src, q["race"], q["class"], q["personality"])
    if adj["class_name"] in HP_FORMULA_CLASSES_NOT_MODELLED:
        return record
    use = [modify_stat_value(v, a) for v, a in zip(q["stat_max"], adj["adjustments"])]
    record["stat_use"] = use
    record["max_hp"] = [max(hp + constitution_hp_bonus(use[CON], level), level + 1)
                        for level, hp in enumerate(q["player_hp"], start=1)]
    return record


def stat_text(value: int) -> str:
    return str(value) if value <= 18 else f"18/{value - 18}"


def caps_line(record: dict) -> str:
    quick = record["quick_start"]["caps"]
    own = record["player"]["caps"]
    parts = " ".join(f"{k} {cap_text(v)}" for k, v in zip(STAT_KEYS, quick))
    same = "" if quick == own else "  (character's own caps differ: " + " ".join(
        f"{k} {cap_text(v)}" for k, v in zip(STAT_KEYS, own)) + ")"
    q = record["quick_start"]
    return (f"{Path(record['file']).name}: {record['name']} race {q['race']} class {q['class']} personality "
            f"{q['personality']} sex {q['sex']} realms {q['realm1']}/{q['realm2']} patron {q['chaos_patron']}"
            f"  quick-start caps: {parts}  "
            f"life rating {record['life_rating']}/100  gold {q['gold']}{same}{_hp_text(record)}")


def _hp_text(record: dict) -> str:
    q = record["quick_start"]
    rolls = f"  HP rolls CL1 {q['player_hp'][0]} CL7 {q['player_hp'][6]}"
    if record.get("max_hp") is None:
        return rolls + "  (max HP and stats: no game source)"
    stats = " ".join(f"{k} {stat_text(v)}" for k, v in zip(STAT_KEYS, record["stat_use"]))
    return f"{rolls}  max HP CL1 {record['max_hp'][0]} CL7 {record['max_hp'][6]}  CL1 stats: {stats}"


def hp_accepts(record: dict, min_hp_cl1: int | None, min_hp_cl7: int | None) -> bool:
    """The HP minimums of ``birth`` (None = not asked).  A minimum asked of a record without max HP fails."""
    wanted = [(level, n) for level, n in ((1, min_hp_cl1), (7, min_hp_cl7)) if n is not None]
    if not wanted:
        return True
    if record.get("max_hp") is None:
        return False
    return all(record["max_hp"][level - 1] >= n for level, n in wanted)


# --- birth -------------------------------------------------------------------------------------------------------
def _label(index: int) -> str:
    """I2AU (src/birth/birth-select-race.cpp:33): a..z, then A..Z."""
    return chr(ord("a") + index) if index < 26 else chr(ord("A") + index - 26)


# PlayerRaceType::MAX (src/player-info/race-types.h): the race menu offers 0..MAX_RACES - 1.
MAX_RACES = 38
BIRTH_CHOICE_KEYS = ("sex", "race", "class", "personality", "realm1", "realm2")


# PlayerClassType::MAX (src/player-info/class-types.h): the class menu offers 0..MAX_CLASSES - 1.
MAX_CLASSES = 29
# The first realm menu of a class with a realm (src/player/player-realm.cpp realm1 choices, :56-60): its labels are
# I2AU over the choices in RealmType order (src/birth/birth-select-realm.cpp analyze_realms).  Only the classes a
# template was made for are listed; a realm class not listed is refused.
CLASS_REALM1_CHOICES = {
    # WARRIOR_MAGE: ARCANE only (player-realm.cpp:59); select_realm (birth-select-realm.cpp:191) picks a single
    # choice without a menu, check_realm_selection then asks 「何かキーを押してください」 (an any_key input).
    6: (7,),
    7: (4, 9),     # CHAOS_WARRIOR: CHAOS, DAEMON (player-realm.cpp:60)
}
# The second realm menu (player-realm.cpp realm2 choices, :77 for the WARRIOR_MAGE): analyze_realms
# (birth-select-realm.cpp:58-75) walks RealmType LIFE..CRUSADE and skips the realm1, so a Warrior-Mage's labels are
# a LIFE, b SORCERY, c NATURE, d CHAOS, e DEATH, f TRUMP, g CRAFT, h DAEMON, i CRUSADE (owner 2026-12-22: n1-b's
# Warrior-Mage of the Chaos realm2).
CLASS_REALM2_CHOICES = {
    6: (1, 2, 3, 4, 5, 6, 7, 8, 9, 10),
}
# The chaos patrons in patron_list order (src/player/patron.cpp:32-), as the roll result screen shows them after
# 「守護魔神 : 」 / "Patron   : " (src/view/display-util.cpp:58; display-player.cpp:273-275 for a Chaos Warrior).
# The patron is rolled with the stats (birth-wizard.cpp:527 randnum0(MAX_PATRON) each roll) and copied by the quick
# start (quick-start.cpp:167), so the template fixes every life's patron.
PATRON_NAMES = (("スローター", "Slortar"), ("マベロード", "Mabelode"), ("チャードロス", "Chardros"),
                ("ハイオンハーン", "Hionhurn"), ("キシオムバーグ", "Xiombarg"), ("ピアレー", "Pyaray"),
                ("バラン", "Balaan"), ("アリオッチ", "Arioch"), ("イーカー", "Eequor"), ("ナージャン", "Narjhan"),
                ("バロ", "Balo"), ("コーン", "Khorne"), ("スラーネッシュ", "Slaanesh"), ("ナーグル", "Nurgle"),
                ("ティーンチ", "Tzeentch"), ("カイン", "Khaine"))


def wanted_choices(source_quick: dict, race: int | None = None, pclass: int | None = None,
                   realm1: int | None = None, realm2: int | None = None) -> dict:
    """The birth choices of the new template: the source's, with the race replaced when ``race`` is given (--race,
    2026-12-13: n1-b's next race is a Golem Magic-Eater made from the Mind Flayer template).  The race menu has no
    race-specific prompt (src/birth/birth-select-race.cpp select_race; birth-wizard.cpp let_player_select_race asks
    only よろしいですか？), and a class outside the race's ``choice`` bits is only shown in parentheses
    (birth-select-class.cpp birth_class_label), not refused or asked about.

    ``pclass`` (--class, 2026-12-14: n1-a's Amberite Chaos Warrior made from the Amberite Rogue template) replaces
    the class; a new class has the source's realms only when ``realm1`` names its first realm (CLASS_REALM1_CHOICES),
    else none, and no second realm.  A class with a single first realm takes it without --realm1 (the game shows no
    menu).  ``realm2`` (--realm2, 2026-12-22: n1-b's Warrior-Mage of the Chaos realm2) names the second realm of a
    class with a second realm menu (CLASS_REALM2_CHOICES); such a class must be given one."""
    wanted = {k: source_quick[k] for k in BIRTH_CHOICE_KEYS}
    if race is not None:
        if not 0 <= race < MAX_RACES:
            raise ValueError(f"race {race} is not on the race menu (0..{MAX_RACES - 1})")
        wanted["race"] = race
    if pclass is not None:
        if not 0 <= pclass < MAX_CLASSES:
            raise ValueError(f"class {pclass} is not on the class menu (0..{MAX_CLASSES - 1})")
        if pclass != wanted["class"]:
            wanted.update({"class": pclass, "realm1": 0, "realm2": 0})
    if realm1 is not None:
        wanted["realm1"] = realm1
    elif not wanted["realm1"] and len(CLASS_REALM1_CHOICES.get(wanted["class"], ())) == 1:
        wanted["realm1"] = CLASS_REALM1_CHOICES[wanted["class"]][0]
    if realm2 is not None:
        wanted["realm2"] = realm2
    second_choices = CLASS_REALM2_CHOICES.get(wanted["class"], ())
    if wanted["realm2"] and (wanted["realm2"] not in second_choices or wanted["realm2"] == wanted["realm1"]):
        raise ValueError(f"realm {wanted['realm2']} is not a known second realm of class {wanted['class']}"
                         f" (CLASS_REALM2_CHOICES)")
    if not wanted["realm2"] and second_choices:
        raise ValueError(f"class {wanted['class']} has a second realm menu: give --realm2")
    if wanted["realm1"] and wanted["realm1"] not in CLASS_REALM1_CHOICES.get(wanted["class"], ()):
        raise ValueError(f"realm {wanted['realm1']} is not a known first realm of class {wanted['class']}"
                         f" (CLASS_REALM1_CHOICES)")
    if not wanted["realm1"] and wanted["class"] in CLASS_REALM1_CHOICES:
        raise ValueError(f"class {wanted['class']} has a realm menu: give --realm1")
    return wanted


def menu_keys(wanted: dict) -> dict:
    """The key that picks each choice on its birth menu (sex: a/b, the others I2AU; the first realm: its place in
    the class's CLASS_REALM1_CHOICES)."""
    keys = {"sex": chr(ord("a") + wanted["sex"]), "race": _label(wanted["race"]), "class": _label(wanted["class"]),
            "personality": _label(wanted["personality"])}
    if wanted["realm1"]:
        keys["first_realm"] = _label(CLASS_REALM1_CHOICES[wanted["class"]].index(wanted["realm1"]))
    if wanted["realm2"]:
        shown = [realm for realm in CLASS_REALM2_CHOICES[wanted["class"]] if realm != wanted["realm1"]]
        keys["second_realm"] = _label(shown.index(wanted["realm2"]))
    return keys


def patron_index(name: str) -> int | None:
    """The patron_list index of a shown patron name (ja or en), else None."""
    return next((i for i, names in enumerate(PATRON_NAMES) if name in names), None)


def same_choices(record_quick: dict, wanted: dict) -> bool:
    """The new save's quick-start record has exactly the wanted birth choices."""
    return all(record_quick[k] == wanted[k] for k in BIRTH_CHOICE_KEYS)


class Game:
    """One headless game on its own port and save directory (AGENTS.md: -ds/-du in a work directory)."""

    def __init__(self, args, workdir: Path):
        self.args, self.workdir = args, workdir
        sys.path.insert(0, str(args.bot_src))
        from hengbot.control_client import ControlClient
        self._client_class = ControlClient
        self.proc = None

    def start(self, seed: int) -> None:
        log = (self.workdir / "game.log").open("a")
        self.proc = subprocess.Popen(
            [str(self.args.game), "--headless", "--headless-term-size=0:213x68",
             f"--control-port={self.args.port}", f"--fixed-seed={seed}", f"-dsave={self.workdir / 'save'}",
             f"-duser={self.workdir / 'user'}", "-n", "-uTPL"],
            cwd=str(Path(self.args.lib).parent), env=dict(os.environ, ANGBAND_PATH=f"{self.args.lib}/"),
            stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)

    def request(self, op: str, **fields) -> dict:
        client = self._client_class(self.args.port, request_budget=60)
        try:
            return client.request(op, **fields) or {}
        finally:
            client.close()

    def keys(self, keys: str) -> None:
        client = self._client_class(self.args.port, request_budget=60)
        try:
            client.send_keys(keys)
        finally:
            client.close()

    def input(self) -> dict:
        """The input the game waits for (tools/bot/README.md, input_context)."""
        screen = self.request("screen", attrs=False)
        return screen.get("input_context") or {}

    def stop(self) -> None:
        if self.proc and self.proc.poll() is None:
            self.proc.kill()
            self.proc.wait(timeout=10)


def _wait_input(game: Game, want, timeout: float = 120.0) -> dict:
    deadline = time.time() + timeout
    last = {}
    while time.time() < deadline:
        if game.proc.poll() is not None:
            raise RuntimeError(f"game exited ({game.proc.returncode}) waiting for {want}")
        try:
            last = game.input()
        except Exception:   # noqa: BLE001 - the server does not answer during the auto-roller
            last = {}
        if want(last):
            return last
        time.sleep(0.5)
    raise RuntimeError(f"timed out; last input {json.dumps(last, ensure_ascii=False)[:400]}")


def _step(info: dict) -> str | None:
    return info.get("step")


def roll_screen(lines: list) -> dict:
    """所持金 and the max HP (ＨＰ chp/mhp) on the roll result screen (display_player); a value not shown is None."""
    found = {"gold": None, "max_hp": None, "patron": None}
    for line in lines or []:
        text = line if isinstance(line, str) else line.get("text", "")
        if found["patron"] is None and (match := re.search(r"(?:守護魔神|Patron)\s*:\s*(\S+)", text)):
            found["patron"] = patron_index(match.group(1))
        if found["gold"] is None and (match := re.search(r"(?:所持金|Gold)\s+(\d+)", text)):
            found["gold"] = int(match.group(1))
        if found["max_hp"] is None and (match := re.search(r"(?:ＨＰ|Hit points)\s+-?\d+\s*/\s*(\d+)", text)):
            found["max_hp"] = int(match.group(1))
    return found


def roll_short(found: dict, min_gold: int, min_hp_cl1: int | None, patron: int | None = None) -> bool:
    """Roll again: the gold or the CL1 max HP shown is below its minimum (a value not shown is not held against), or
    the patron shown is not the wanted ``patron`` (--patron; a Chaos Warrior's screen always shows it)."""
    return ((found["gold"] is not None and found["gold"] < min_gold)
            or (min_hp_cl1 is not None and found["max_hp"] is not None and found["max_hp"] < min_hp_cl1)
            or (patron is not None and found.get("patron") != patron))


def one_birth(args, source: dict, workdir: Path, seed: int, min_gold: int = 0, min_hp_cl1: int | None = None,
              wanted: dict | None = None) -> Path:
    """One real birth from a copy of the source save, choosing ``wanted`` (default: the source's choices); returns
    the new save file.

    The seed matters: without --fixed-seed the game keeps the RNG state loaded from the save (src/core/game-play.cpp
    :167 initializes it only for a new game WITH a fixed seed), so every birth from one source save rolled the same
    caps (2026-12-10: 31 identical rolls)."""
    if workdir.exists():
        shutil.rmtree(workdir)
    (workdir / "save").mkdir(parents=True)
    (workdir / "user").mkdir()
    uid = os.getuid()
    save = workdir / "save" / f"{uid}.TPL"
    shutil.copyfile(args.source, save)
    choices = menu_keys(wanted or wanted_choices(source["quick_start"]))
    game = Game(args, workdir)
    game.start(seed)
    try:
        info: dict = {}
        rerolls = 0
        while True:
            previous = info
            # Wait for a new input after each key, so no key lands on the next prompt (a stray "y" on the
            # quick-start question would quick-start).
            info = _wait_input(game, lambda i: bool(i.get("kind")) and i != previous, timeout=600)
            kind, step, prompt = info.get("kind"), _step(info), info.get("prompt") or ""
            if kind == "confirm" and "クイック" in prompt:   # クイック・スタートを使いますか？
                game.keys("n")
            elif kind == "confirm" and "よろしい" in prompt:  # よろしいですか？ after race / class / personality
                game.keys("y")
            elif kind == "birth" and step in choices:
                game.keys(choices[step])
            elif kind == "birth" and step in ("first_realm", "second_realm", "element_realm"):
                raise RuntimeError(f"realm menu {step} is not handled for the wanted choices")
            elif kind == "option":              # the birth options screen: keep the source's options
                game.keys("\x1b")
            elif kind == "birth" and step in ("stat_limits", "chara_limits"):
                game.keys("\x1b")
            elif kind == "birth" and step == "roll_result":
                # The starting gold and the HP table are rolled with the stats (get_money, src/birth/birth-body-spec.cpp
                # :46; get_extra -> roll_hitdice) and copied by the quick start; "r" rolls all again (the caps are
                # rolled later, at the name).
                lines = game.request("screen", attrs=False).get("lines")
                found = roll_screen(lines)
                if (roll_short(found, min_gold, min_hp_cl1, getattr(args, "patron", None))
                        and rerolls < args.max_rerolls):
                    rerolls += 1
                    game.keys("r")
                    # Let the new roll be drawn before the screen is read again (a new roll may show the same
                    # numbers, so the wait ends after a second at the latest).
                    deadline = time.time() + 1.0
                    while time.time() < deadline and game.request("screen", attrs=False).get("lines") == lines:
                        time.sleep(0.05)
                    info = {}         # the next roll may look the same to the input context
                else:
                    game.keys("\r")
            elif kind == "string":              # the name (a typed character replaces the default first)
                game.keys(source["name"] + "\r")
            elif kind == "birth" and step == "history":
                game.keys("\r")
            elif kind == "birth" and step == "start":
                game.keys("\r")
                break
            elif kind in ("more", "any_key"):
                game.keys("\x1b")
            else:
                raise RuntimeError(f"unexpected input during birth: {json.dumps(info, ensure_ascii=False)[:400]}")
            time.sleep(0.4)
        # In the game: clear messages, then save (^S) and wait for the save file to change.
        before = save.stat().st_mtime_ns if save.exists() else 0
        _wait_input(game, lambda i: i.get("kind") in ("command", "more", "any_key"), timeout=60)
        for _ in range(3):
            game.keys("\x1b")
            time.sleep(0.3)
        game.keys("\x13")
        deadline = time.time() + 30
        while time.time() < deadline:
            time.sleep(1)
            saves = sorted((workdir / "save").glob(f"{uid}.*"), key=lambda p: p.stat().st_mtime_ns)
            if saves and saves[-1].stat().st_mtime_ns > before:
                time.sleep(1)
                return saves[-1]
        raise RuntimeError("the save file did not change after ^S")
    finally:
        game.stop()


def parse_minimums(items: list[str]) -> dict[int, int]:
    out = {}
    for item in items:
        key, value = item.split("=")
        out[STAT_KEYS.index(key.upper())] = int(value)
    return out


def birth(args) -> int:
    out = Path(args.out)
    if out.exists():
        print(f"refusing to overwrite {out}", file=sys.stderr)
        return 2
    source = add_hit_points(read_save(args.source, args.name), args.game_src)
    if (args.min_hp_cl1 is not None or args.min_hp_cl7 is not None) and source["max_hp"] is None:
        print(f"--min-hp-cl1/--min-hp-cl7 need the game's stat tables under --game-src ({args.game_src})",
              file=sys.stderr)
        return 2
    q = source["quick_start"]
    try:
        wanted = wanted_choices(q, args.race, args.pclass, args.realm1, args.realm2)
    except ValueError as error:
        print(error, file=sys.stderr)
        return 2
    minimums = parse_minimums(args.min)
    min_gold = q["gold"] if args.min_gold is None else args.min_gold
    print("source:", caps_line(source), flush=True)
    if args.race is not None:
        # The new save's own race is what add_hit_points reads for its stats and max HP; the source's line above
        # (and its gold, the default --min-gold, and its options) stay the source's.
        print(f"new race: {args.race} (source race {q['race']})", flush=True)
    if args.pclass is not None or args.realm1 is not None or args.realm2 is not None or args.patron is not None:
        print(f"new class {wanted['class']} realm1 {wanted['realm1']} realm2 {wanted['realm2']} patron "
              f"{args.patron} (source class {q['class']} realm1 {q['realm1']} realm2 {q['realm2']})", flush=True)
    workdir = Path(args.workdir)
    seen = set()
    for roll in range(1, args.max_rolls + 1):
        seed = secrets.randbits(31) or 1
        new_save = one_birth(args, source, workdir / "roll", seed, min_gold, args.min_hp_cl1, wanted)
        record = add_hit_points(read_save(new_save, source["name"]), args.game_src)
        caps = record["quick_start"]["caps"]
        ok = all(caps[i] - 18 >= n for i, n in minimums.items()) and (
            args.min_life_rating is None or (record["life_rating"] or 0) >= args.min_life_rating) and (
            record["quick_start"]["gold"] >= min_gold) and hp_accepts(record, args.min_hp_cl1, args.min_hp_cl7) and (
            args.patron is None or record["quick_start"]["chaos_patron"] == args.patron)
        same_choice = same_choices(record["quick_start"], wanted)
        print(f"roll {roll} seed {seed}: {caps_line(record)}  {'ACCEPT' if ok and same_choice else 'reject'}",
              flush=True)
        seen.add(tuple(caps))
        if roll >= 5 and len(seen) == 1:
            raise RuntimeError("five rolls gave the same caps: the birth is not random")
        if not same_choice:
            raise RuntimeError("the birth did not reproduce the wanted choices " + json.dumps(wanted))
        if ok:
            if record["options"] != source["options"]:
                diff = [i for i in range(0, len(source["options"]), 2)
                        if source["options"][i:i + 2] != record["options"][i:i + 2]]
                print(f"WARNING: options record differs from the source at bytes {[d // 2 for d in diff]}",
                      flush=True)
            else:
                print("options record identical to the source", flush=True)
            shutil.copyfile(new_save, out)
            print(json.dumps({"accepted_roll": roll, "seed": seed, "out": str(out),
                              "md5": read_save(out, source["name"])["md5"],
                              "caps": {k: cap_text(v) for k, v in zip(STAT_KEYS, caps)},
                              "life_rating": record["life_rating"], "gold": record["quick_start"]["gold"],
                              "chaos_patron": record["quick_start"]["chaos_patron"],
                              "max_hp_cl1": record["max_hp"] and record["max_hp"][0],
                              "max_hp_cl7": record["max_hp"] and record["max_hp"][6]}, ensure_ascii=False), flush=True)
            return 0
    print(f"no roll met the minimums in {args.max_rolls} rolls", file=sys.stderr)
    return 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    caps = sub.add_parser("caps")
    caps.add_argument("saves", nargs="+")
    caps.add_argument("--name")
    caps.add_argument("--json", action="store_true")
    caps.add_argument("--game-src", default=str(default_game_src()),
                      help="the game's source tree (stat adjustment tables for the max HP and the CL1 stats)")
    b = sub.add_parser("birth")
    b.add_argument("--source", required=True)
    b.add_argument("--name", help="character name (default: from the source file name)")
    b.add_argument("--race", type=int, default=None,
                   help="the game's race number for the new template (default: the source's), e.g. 23 = Golem")
    b.add_argument("--class", dest="pclass", type=int, default=None,
                   help="the game's class number for the new template (default: the source's), e.g. 7 = Chaos "
                        "Warrior; a new class drops the source's realms")
    b.add_argument("--realm1", type=int, default=None,
                   help="the first realm (RealmType) of a class with a realm menu (CLASS_REALM1_CHOICES), e.g. 4 = "
                        "Chaos")
    b.add_argument("--realm2", type=int, default=None,
                   help="the second realm (RealmType) of a class with a second realm menu (CLASS_REALM2_CHOICES), "
                        "e.g. 4 = Chaos for a Warrior-Mage")
    b.add_argument("--patron", type=int, default=None,
                   help="the chaos patron (patron_list index, PATRON_NAMES), rerolled on the roll result screen, "
                        "e.g. 3 = Hionhurn")
    b.add_argument("--out", required=True)
    b.add_argument("--port", type=int, required=True)
    b.add_argument("--workdir", required=True)
    b.add_argument("--min", action="append", default=[], help="STAT=N: cap at least 18/N (e.g. CON=120)")
    b.add_argument("--min-life-rating", type=int, default=None,
                   help="also require this life rating (the quick start copies the whole HP roll table too)")
    b.add_argument("--min-gold", type=int, default=None,
                   help="starting gold at least this (default: the source's); the quick start copies it")
    b.add_argument("--min-hp-cl1", type=int, default=None,
                   help="max HP at CL1 at least this (gated on the roll result screen with the gold)")
    b.add_argument("--min-hp-cl7", type=int, default=None,
                   help="max HP at CL7 at least this (from the saved HP roll table)")
    b.add_argument("--max-rolls", type=int, default=200)
    b.add_argument("--max-rerolls", type=int, default=3000,
                   help="'r' rerolls on the roll result screen per birth for the gold / CL1 HP minimums")
    b.add_argument("--game-src", default=str(default_game_src()))
    home = Path.home()
    b.add_argument("--game", default=str(home / "build-jp" / "src" / "hengband"))
    b.add_argument("--lib", default=str(home / "hengband" / "lib"))
    b.add_argument("--bot-src", default=str(home / "hengbot-smoke" / "bot-current" / "src"))
    args = parser.parse_args(argv)
    if args.cmd == "caps":
        status = 0
        for path in args.saves:
            try:
                record = add_hit_points(read_save(path, args.name), args.game_src)
            except (OSError, ValueError) as error:
                print(f"{path}: ERROR {error}")
                status = 1
                continue
            if args.json:
                record = dict(record, options=None)
                print(json.dumps(record, ensure_ascii=False))
            else:
                print(caps_line(record))
        return status
    return birth(args)


if __name__ == "__main__":
    sys.exit(main())
