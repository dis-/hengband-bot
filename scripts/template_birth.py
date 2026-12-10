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
Realm classes are refused (no realm menu handling; not needed for the Magic-Eater).

Proof (2026-12-10, `caps` on the server's templates): bot_mindflayer-20261207-fixed CON 18/80 (= n1-b life-444's
death dump, life rating 112 also equal), bot_play3-20261116-fixed CON 18/130 INT 18/120 (= n1-c life-224's dump).

Usage:
  python template_birth.py caps SAVE [SAVE ...] [--name NAME] [--json]
  python template_birth.py birth --source SAVE --out PATH --port PORT --workdir DIR
        [--min CON=120 --min INT=100] [--min-life-rating 100] [--min-gold N] [--max-rolls 200]
        [--game BIN] [--lib DIR] [--bot-src DIR]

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
    quick["player_hp_max_level"] = hp[-1]
    r.skip(2 + 8 * 2)   # chaos_patron, virtues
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


def caps_line(record: dict) -> str:
    quick = record["quick_start"]["caps"]
    own = record["player"]["caps"]
    parts = " ".join(f"{k} {cap_text(v)}" for k, v in zip(STAT_KEYS, quick))
    same = "" if quick == own else "  (character's own caps differ: " + " ".join(
        f"{k} {cap_text(v)}" for k, v in zip(STAT_KEYS, own)) + ")"
    q = record["quick_start"]
    return (f"{Path(record['file']).name}: {record['name']} race {q['race']} class {q['class']} personality "
            f"{q['personality']} sex {q['sex']} realms {q['realm1']}/{q['realm2']}  quick-start caps: {parts}  "
            f"life rating {record['life_rating']}/100  gold {q['gold']}{same}")


# --- birth -------------------------------------------------------------------------------------------------------
def _label(index: int) -> str:
    """I2AU (src/birth/birth-select-race.cpp:33): a..z, then A..Z."""
    return chr(ord("a") + index) if index < 26 else chr(ord("A") + index - 26)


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


def _screen_gold(game: Game) -> int | None:
    """所持金 on the roll result screen (display_player), or None when it is not shown."""
    screen = game.request("screen", attrs=False)
    for line in screen.get("lines") or []:
        text = line if isinstance(line, str) else line.get("text", "")
        match = re.search(r"(?:所持金|Gold)\s+(\d+)", text)
        if match:
            return int(match.group(1))
    return None


def one_birth(args, source: dict, workdir: Path, seed: int, min_gold: int = 0) -> Path:
    """One real birth from a copy of the source save; returns the new save file.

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
    q = source["quick_start"]
    game = Game(args, workdir)
    game.start(seed)
    try:
        choices = {"sex": chr(ord("a") + q["sex"]), "race": _label(q["race"]), "class": _label(q["class"]),
                   "personality": _label(q["personality"])}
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
                raise RuntimeError("realm menus are not handled (the source has realms)")
            elif kind == "option":              # the birth options screen: keep the source's options
                game.keys("\x1b")
            elif kind == "birth" and step in ("stat_limits", "chara_limits"):
                game.keys("\x1b")
            elif kind == "birth" and step == "roll_result":
                # The starting gold is rolled with the stats (get_money, src/birth/birth-body-spec.cpp:46) and copied
                # by the quick start; "r" rolls both again (the caps are rolled later, at the name).
                gold = _screen_gold(game)
                if gold is not None and gold < min_gold and rerolls < 500:
                    rerolls += 1
                    game.keys("r")
                    time.sleep(1.0)   # let the new roll be drawn before the screen is read again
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
    source = read_save(args.source, args.name)
    q = source["quick_start"]
    if q["realm1"] or q["realm2"]:
        print("the source has realms; realm menus are not handled", file=sys.stderr)
        return 2
    minimums = parse_minimums(args.min)
    min_gold = q["gold"] if args.min_gold is None else args.min_gold
    print("source:", caps_line(source), flush=True)
    workdir = Path(args.workdir)
    seen = set()
    for roll in range(1, args.max_rolls + 1):
        seed = secrets.randbits(31) or 1
        new_save = one_birth(args, source, workdir / "roll", seed, min_gold)
        record = read_save(new_save, source["name"])
        caps = record["quick_start"]["caps"]
        ok = all(caps[i] - 18 >= n for i, n in minimums.items()) and (
            args.min_life_rating is None or (record["life_rating"] or 0) >= args.min_life_rating) and (
            record["quick_start"]["gold"] >= min_gold)
        same_choice = all(record["quick_start"][k] == q[k] for k in ("sex", "race", "class", "personality",
                                                                      "realm1", "realm2"))
        print(f"roll {roll} seed {seed}: {caps_line(record)}  {'ACCEPT' if ok and same_choice else 'reject'}",
              flush=True)
        seen.add(tuple(caps))
        if roll >= 5 and len(seen) == 1:
            raise RuntimeError("five rolls gave the same caps: the birth is not random")
        if not same_choice:
            raise RuntimeError("the birth did not reproduce the source's choices")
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
                              "life_rating": record["life_rating"]}, ensure_ascii=False), flush=True)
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
    b = sub.add_parser("birth")
    b.add_argument("--source", required=True)
    b.add_argument("--name", help="character name (default: from the source file name)")
    b.add_argument("--out", required=True)
    b.add_argument("--port", type=int, required=True)
    b.add_argument("--workdir", required=True)
    b.add_argument("--min", action="append", default=[], help="STAT=N: cap at least 18/N (e.g. CON=120)")
    b.add_argument("--min-life-rating", type=int, default=None,
                   help="also require this life rating (the quick start copies the whole HP roll table too)")
    b.add_argument("--min-gold", type=int, default=None,
                   help="starting gold at least this (default: the source's); the quick start copies it")
    b.add_argument("--max-rolls", type=int, default=200)
    home = Path.home()
    b.add_argument("--game", default=str(home / "build-jp" / "src" / "hengband"))
    b.add_argument("--lib", default=str(home / "hengband" / "lib"))
    b.add_argument("--bot-src", default=str(home / "hengbot-smoke" / "bot-current" / "src"))
    args = parser.parse_args(argv)
    if args.cmd == "caps":
        status = 0
        for path in args.saves:
            try:
                record = read_save(path, args.name)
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
