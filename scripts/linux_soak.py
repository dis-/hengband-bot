"""Runs ON a Linux soak machine: keep one headless game + bot alive for hours and count every stop.

Owner decision 2026-10-14 (direction C): measure stop reasons and counts by long parallel runs instead of adding
per-scene tests. One process of this script supervises ONE instance; start several with different names/ports.

usage: ~/hengbot-smoke/venv/bin/python linux_soak.py <bot code dir> <instance> [--hours 24] [--port 47831]
           [--seed 20261014] [--template <save>] [--continue] [--on-escalate new|stop]

Layout: ~/hengbot-soak/<instance>/events.jsonl (one JSON line per event) and life-NNN/{save,user,jsonlog,
state.jsonl,captures/}. A "life" is one character: a new life starts at the first run, after a death and (by
default) after an escalation (the same stop reason 3 times in 30 minutes), so the farm keeps measuring.
Every bot exit is an event: the reason is read from the bot's own stop marker exactly like the Windows
supervisor (scripts/bot_autorecover.py), the last log windows are kept under captures/, ESC is sent, and the bot is
started again. Nothing here changes policy code. The machine is shared: everything runs at nice 19 and the
instance stops itself when available memory stays under 60 MB.
"""
from __future__ import annotations

import argparse
import collections
import gzip
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HOME = Path.home()
SMOKE = HOME / "hengbot-smoke"          # venv, lib/edit farm and the quick-start template live here
GAME = HOME / "build-jp" / "src" / "hengband"
LIB = HOME / "hengband" / "lib"
PY = SMOKE / "venv" / "bin" / "python"
EDIT = SMOKE / "lib" / "edit"
SOAK = HOME / "hengbot-soak"
WINDOW_S = 30 * 60
SAME_REASON_LIMIT = 3
# Stops the owner asked to end the run and be reported, not restarted (owner 2026-11-13, the crossbow light
# stops: hengbot torch_release.HALT_REASONS): the runner saves, creates ~/hengbot-soak/<instance>.paused
# (the unit's ConditionPathExists keeps systemd from starting it again; n1b_guard.py skips a paused instance)
# and ends.  The bot names the stop in its banner (cli._policy_final_stop_banner).
OWNER_HALT_REASONS = frozenset({
    "light:torch-worn-with-crossbow",
    "light:no-lantern-with-crossbow",
    "light:lamp-fuel-out-with-crossbow",
})
# A character at this level or above is not restarted after its first non-death stop: the runner saves, pauses the
# instance like an owner halt and waits for the fix (owner 2026-11-16, after n1-b life-407 Lv50 retired while the
# supervisor could not stop it by hand).  Resume after the fix by removing the .paused file and starting the unit.
HALT_LEVEL = 30
# A game that ends without the death question (the runner sees game_dead and no DEATH_TEXT) is a crash of the game
# itself: the signal handler panic-saves and quits with 「ソフトのバグ」 (src/io/signal-handlers.cpp
# handle_signal_abort).  At HALT_LEVEL or above the character is not discarded (supervisor 2026-12-03, after n1-b
# life-427 Lv36 at Angband 55F with full HP was replaced by a new character on 2026-12-02 23:32 and restored by hand):
# the save is copied to saved-copies/<instance>-life-<n>-crash-<stamp>.SOAK, the instance pauses with this rule and the
# runner exits 5 like the other halts.  --continue then resumes the same life from its (panic) save.
GAME_CRASH_HALT_RULE = "game-crash-halt"
MEMORY_FLOOR_KB = 60_000
# 2026-10-20 19:13 the disk filled up (95 GB) and preserve() crashed the runner. Below this the runner saves the game
# and stops cleanly; the Windows watcher deletes old captures on this machine at 10 GB, copying nothing to Windows
# (owner decisions 2026-10-20 / 2026-10-21).
DISK_FLOOR_BYTES = 2 * 1024 ** 3
# Bot outputs that are never rotated by the bot itself; rotated here (one previous generation) while the bot is down.
ROTATE_LOGS = ("ownership-claims.jsonl", "town-work-receipts.jsonl", "ownership-metrics.jsonl",
               "loadout-report.jsonl", "bot-posted-characters.jsonl", "owner-retired-log-only.jsonl")
ROTATE_BYTES = 200 * 1024 ** 2
DEATH_TEXT = "画面を保存しますか"
DEATH_DUMP_WAIT_S = 30
# 2026-10-22 (plans/DESIGN-control-context-1022.md section 7): at every stop the game's screen and state are read
# once each through the control port and kept as captures/<stop>/control-at-stop.json.gz, on this machine only
# (the 10 GB capture cleanup removes them with their capture; nothing is copied to Windows).
CONTROL_AT_STOP = "control-at-stop.json.gz"
CONTROL_READ_SECONDS = 5
# Owner 2026-12-10 「n1-bの死亡dumpを見ると、自己分析結果で耐久の最大値が低いことが分かる。こういうときはクイックスタート
# ではなく新規にキャラクタを作り直す方が良い」: every life is quick-started from the slot's template and gets the
# template's stat caps (src/birth/quick-start.cpp:158), so a low CON cap in a death dump is the template's.  A CON cap
# below 18/100 is logged as `template-low-stat-cap` naming the template (n1-b's bot_mindflayer-20261207 had 18/80 for
# seven lives; the winning play3 template has 18/130).  Remaking the template is by hand: scripts/template_birth.py.
LOW_CON_CAP = 100          # 18/100
DUMP_STAT_KEYS = ("STR", "INT", "WIS", "DEX", "CON", "CHR")
# src/io-dump/character-dump.cpp:448-462: the header, then one line per stat, "<name> 18/<n>" when known (self
# knowledge, or the stat sits at its cap), else "<name> ???".
DUMP_CAPS_HEADERS = ("能力の最大値", "Limits of maximum stats")
DUMP_CAP_LINE = re.compile(r"^\s*\S+\s*:?\s*(?:18/(\d+)|(\?\?\?))\s*$")


def dump_stat_caps(text: str) -> dict | None:
    """The six stat caps of a character dump as {"STR": n, ...} (n = the part after "18/"); a stat the dump shows as
    ??? is None ("unknown", never low).  None when the dump has no caps section."""
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if line.strip() in DUMP_CAPS_HEADERS:
            caps = {}
            for key, row in zip(DUMP_STAT_KEYS, lines[index + 1:index + 1 + len(DUMP_STAT_KEYS)]):
                match = DUMP_CAP_LINE.match(row)
                if not match:
                    return None
                caps[key] = int(match.group(1)) if match.group(1) else None
            return caps if len(caps) == len(DUMP_STAT_KEYS) else None
    return None


def input_context_of(result) -> tuple[str, str]:
    """(kind, prompt) of one screen/state result: the published kind, "null" (the game waits without publishing
    it), "absent" (a successful reply from a game without input_context) or "unavailable" (no reply)."""
    if not isinstance(result, dict):
        return "unavailable", ""
    if "input_context" not in result:
        return "absent", ""
    context = result["input_context"]
    if context is None:
        return "null", ""
    if not isinstance(context, dict) or not isinstance(context.get("kind"), str):
        return "unavailable", ""
    prompt = context.get("prompt")
    return context["kind"], prompt if isinstance(prompt, str) else ""


def _life_current(life):
    try:
        return json.loads((life / "jsonlog" / "life-summary.json").read_text(encoding="utf-8")).get("current")
    except (OSError, ValueError, AttributeError, TypeError):
        return None


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def tail_bytes(path: Path, count: int) -> bytes:
    try:
        with path.open("rb") as stream:
            stream.seek(0, 2)
            size = stream.tell()
            stream.seek(max(0, size - count))
            data = stream.read()
    except OSError:
        return b""
    return data[data.find(b"\n") + 1:] if size > count else data


def last_row(path: Path) -> dict:
    for line in reversed(tail_bytes(path, 400_000).splitlines()):
        try:
            return json.loads(line)
        except ValueError:
            continue
    return {}


def rss_kb(proc) -> int:
    """Resident memory of a child process (0 when it has gone)."""
    try:
        for line in Path(f"/proc/{proc.pid}/status").read_text().splitlines():
            if line.startswith("VmRSS:"):
                return int(line.split()[1])
    except (OSError, AttributeError):
        pass
    return 0


def available_kb() -> int:
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1])
    return 10**9


def stop_reason(life: Path) -> str:
    """Normalised reason from the last marker the bot printed (same rules as bot_autorecover.py)."""
    out = tail_bytes(life / "bot-stdout.log", 4000).decode("utf-8", "replace")
    err = tail_bytes(life / "bot-stderr.log", 8000).decode("utf-8", "replace")
    if "Traceback" in err:
        last = [line for line in err.splitlines() if line.strip()][-1:]
        return "crash:" + (last[0][:120] if last else "unknown")
    markers = [marker for marker in re.findall(r"<([a-z][a-z0-9:_\-]*)[^>]*>", out)
               if marker not in {"identify:staged-tail-released", "floor-transition:esc"}]
    if not markers:
        stuck = re.findall(r"<stuck-prompt> owner=(\S+)", err)
        return "stuck-prompt:" + stuck[-1] if stuck else "exit:no-marker"
    return re.sub(r"\d+", "#", markers[-1])


BOUNDED_WAIT_REASONS = frozenset({"quest-strategy:hold", "quest-search:wait-redetect", "detected:hold-choke", "summoner:hold-choke", "anaguma:hold"})


def stalled_reason(life: Path, seconds: int = 300) -> str | None:
    """A bot that keeps deciding without stopping can still be stuck (2026-10-15: quest 34 posted
    '5' for chest:await-drop ~30 times a second for 45 minutes). Stalled = at least 50 decisions in
    the last ``seconds`` and every one has the same reason, key, position and floor."""
    cutoff = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - seconds))
    rows = []
    for line in tail_bytes(life / "jsonlog" / "bot-decisions.jsonl", 2_000_000).splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if (row.get("time") or "")[:19] >= cutoff:
            rows.append(row)
    if len(rows) < 50:
        return None
    shapes = {(row.get("reason"), row.get("key"), json.dumps(row.get("position"), sort_keys=True),
               json.dumps(row.get("floor"), sort_keys=True)) for row in rows}
    if len(shapes) != 1:
        return None
    reason = next(iter(shapes))[0]
    # 2026-11-08: the bot's own bounded waits (cli.py exempts them from its loop guard) are no stall.
    # Q25's ambush waits up to 5000 player actions by owner rule (QUEST_25 wait_limits, 2026-11-06),
    # and this 2 MB tail covers only ~20 s of rows, so n1-a life-494 was retired mid-wait.
    if reason in BOUNDED_WAIT_REASONS:
        return None
    # 2026-11-18: a Word of Recall countdown is bounded (randint0(21)+15 ticks of 10 game turns, at most
    # 350 game turns); a fast character posts ~120 waits in it (n1-b life-411 was halted mid-wait).
    # Rows carry player.recalling since bot eaa2c216a5; past 400 game turns it is a stall again.
    if all((row.get("player") or {}).get("recalling") for row in rows):
        turns = [row.get("turn") or 0 for row in rows]
        if max(turns) - min(turns) <= 400:
            return None
    return "stall:" + re.sub(r"\d+", "#", str(reason))


DWELL_MINUTES = 30

# Owner request 2026-11-25 「勝利したキャラクターはその場でセーブしてセーブデータをローカルに保存するようにして」
# (after n1-c life-221 won on 2026-11-24 and played on until a loop halt).  The game marks the win only in
# on_defeat_last_boss (src/monster-floor/monster-death.cpp): total_winner = true, and the diary line below goes to
# the life's playrecord-*.txt at once (exe_write_diary opens, appends and closes the file).  The bot's snapshot has
# no winner field, so the runner watches the playrecord.  On a win it stops the bot, saves in place, copies the save
# and the user files to saved-copies/<instance without dash>-<life>-winner-<YYYYmmdd-HHMM>/ (SHA256SUMS, and the
# marker winner-copy-ready written last), pauses the instance (rule "winner") and exits 5.  Nothing is retired or
# deleted: the coordinator retires the life after verifying its local copy.  A life holding winner-copy-ready (or
# retired) is never copied again.
SAVED_COPIES = SOAK / "saved-copies"
WINNER_MARKER = "winner-copy-ready"
WINNER_TEXT = ("見事に変愚蛮怒の勝利者となった！", "finally became *WINNER* of Hengband!")
WINNER_PATTERNS = tuple(sorted({text.encode(codec) for text in WINNER_TEXT for codec in ("euc_jp", "utf-8", "cp932")}))
WINNER_SAVE_WAIT_S = 20


class WinnerWatch:
    """Reads only the new bytes of a life's playrecord-*.txt and says whether the winner line has appeared."""

    def __init__(self, life: Path):
        self.life = life
        self.done = False
        self.offsets: dict[Path, int] = {}
        self.keep = max(len(pattern) for pattern in WINNER_PATTERNS)

    def seen(self) -> bool:
        for path in sorted((self.life / "user").glob("playrecord-*.txt")):
            try:
                size = path.stat().st_size
                start = self.offsets.get(path, 0)
                if size < start:      # the file was replaced: read it again from the top
                    start = 0
                if size == start:
                    continue
                begin = max(0, start - self.keep)   # a line split across two reads is still found
                with path.open("rb") as stream:
                    stream.seek(begin)
                    data = stream.read(size - begin)
            except OSError:
                continue
            self.offsets[path] = size
            if any(pattern in data for pattern in WINNER_PATTERNS):
                return True
        return False


def winner_copy_name(instance: str, life_index: int, stamp: str | None = None) -> str:
    return f"{instance.replace('-', '')}-{life_index:03d}-winner-{stamp or time.strftime('%Y%m%d-%H%M')}"


def make_winner_copy(life: Path, instance: str, life_index: int, dest_root: Path | None = None,
                     stamp: str | None = None) -> Path:
    """Copy save/ (to the top, like saved-copies/n1c-221-winner-20261124) and user/ (dumps, playrecord, prefs) to
    <dest_root>/<name>/, write SHA256SUMS (sha256sum -c format) and last the marker holding the path.  Built under a
    hidden .partial name and renamed, so the final directory is always complete."""
    dest_root = dest_root or SAVED_COPIES
    dest_root.mkdir(parents=True, exist_ok=True)
    name = winner_copy_name(instance, life_index, stamp)
    final = dest_root / name
    suffix = 1
    while final.exists():
        suffix += 1
        final = dest_root / f"{name}-{suffix}"
    work = dest_root / f".{final.name}.partial"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir()
    files = []
    for source in sorted((life / "save").iterdir()):
        if source.is_file():
            shutil.copy2(source, work / source.name)
            files.append(source.name)
    (work / "user").mkdir()
    for source in sorted((life / "user").iterdir()):
        if source.is_file():
            shutil.copy2(source, work / "user" / source.name)
            files.append(f"user/{source.name}")
    lines = []
    for relative in files:
        digest = hashlib.sha256()
        with (work / relative).open("rb") as stream:
            for block in iter(lambda: stream.read(1 << 20), b""):
                digest.update(block)
        lines.append(f"{digest.hexdigest()}  {relative}\n")
    (work / "SHA256SUMS").write_text("".join(lines), encoding="utf-8")
    os.rename(work, final)
    (final / WINNER_MARKER).write_text(str(final) + "\n", encoding="utf-8")
    return final


def halt_rule_for(reason: str, died: bool, game_dead: bool, level) -> str | None:
    """The rule that pauses the instance at this bot exit instead of restarting it, or None.

    A death never halts.  A game that ended without the death text halts only at HALT_LEVEL or above
    (GAME_CRASH_HALT_RULE); below it the runner starts a new character as before.  The other halts read the bot's
    own stop: an owner halt reason, a crash of our code, and the first stop of a character at HALT_LEVEL."""
    grown = isinstance(level, int) and level >= HALT_LEVEL
    if died:
        return None
    if game_dead:
        return GAME_CRASH_HALT_RULE if grown else None
    if reason in OWNER_HALT_REASONS:
        return "owner-halt"
    if reason.startswith("crash:"):
        # A crash is our own code (2026-11-28: 478b571d14 discarded four n1-c characters
        # through the same-reason escalation): pause and wait for the fix, never a new life.
        return "crash-halt"
    if grown:
        return f"level-{HALT_LEVEL}-first-stop"
    return None


def crash_save_copy(save: Path, instance: str, life_index: int, dest_root: Path | None = None,
                    stamp: str | None = None) -> dict:
    """Copy the save a crashed game left (its panic save, or the last ordinary save when the panic save failed) to
    <dest_root>/<instance>-life-<n>-crash-<stamp>.SOAK.  Never raises: the fields say what was copied or why not."""
    dest_root = dest_root or SAVED_COPIES
    name = f"{instance}-life-{life_index:03d}-crash-{stamp or time.strftime('%Y%m%d-%H%M%S')}.SOAK"
    try:
        stat = save.stat()
        dest_root.mkdir(parents=True, exist_ok=True)
        target = dest_root / name
        shutil.copy2(save, target)
    except OSError as error:
        return {"crash_copy": None, "crash_copy_error": f"{type(error).__name__}: {error}"}
    return {"crash_copy": str(target), "save_bytes": stat.st_size,
            "save_mtime": time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(stat.st_mtime))}


def dominant_reason(life: Path) -> str:
    reasons = collections.Counter()
    for line in tail_bytes(life / "jsonlog" / "bot-decisions.jsonl", 1_000_000).splitlines():
        try:
            reasons[str(json.loads(line).get("reason"))] += 1
        except ValueError:
            continue
    reasons.pop("None", None)
    return reasons.most_common(1)[0][0] if reasons else "unknown"


class Instance:
    def __init__(self, args):
        self.args = args
        self.code = Path(args.code).resolve()
        self.root = SOAK / args.instance
        self.apply_class_override()
        self.root.mkdir(parents=True, exist_ok=True)
        self.events = self.root / "events.jsonl"
        self.game = None
        self.bot = None
        self.life = None
        self.life_index = 0
        self.recent = collections.deque()
        self.dwell_key = None
        self.dwell_since = time.time()
        self.winner_watch = None
        sys.path.insert(0, str(self.code / "src"))

    def log(self, event: str, **fields) -> None:
        row = last_row(self.life / "state.jsonl") if self.life else {}
        player = row.get("player") or {}
        floor = row.get("floor") or {}
        record = {"time": now(), "instance": self.args.instance, "life": self.life_index, "event": event,
                  "build": self.code.name, "level": player.get("level"), "depth": floor.get("level"),
                  "dungeon": floor.get("dungeon_id"), "turn": row.get("turn"), **fields}
        with self.events.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")
        print(json.dumps(record, ensure_ascii=False), flush=True)

    # --- game -----------------------------------------------------------------------------------------
    def save_file(self) -> Path:
        return self.life / "save" / f"{os.getuid()}.SOAK"

    def start_game(self, fresh: bool) -> None:
        state = self.life / "state.jsonl"
        # The Windows live terminal is 213x68. At the headless default 80x24 the dump's overwrite question
        # ("現存するファイル <absolute path> に上書きしますか? [y/n]") overflows the row, the bot cannot
        # recognise it, and every character dump became a stuck prompt (2026-10-16).
        args = ["nice", "-n", "19", str(GAME), "--headless", f"--headless-term-size=0:{self.args.term_size}",
                f"--control-port={self.args.port}",
                f"--bot-json-output={state}", f"--fixed-seed={self.args.seed + self.life_index}",
                f"-dsave={self.life / 'save'}", f"-duser={self.life / 'user'}"]
        if fresh:
            args.append("-n")
        args.append("-uSOAK")
        # The owner's auto-pickup/destroy rules (lib/user/picktype.prf on the Windows machine, copied unchanged to
        # ~/hengbot-smoke/picktype.prf): the Windows game loads them from lib/user, but -duser pointed this game at an
        # empty life user directory, so bones and corpses were never destroyed on the floor (owner 2026-10-23).
        # The game splits pref lines on LF only; a CRLF copy left "?" at every line end and no rule matched
        # (2026-10-23 05:xx: corpses were stepped on and never auto-destroyed), so write it with LF.
        pick = SMOKE / "picktype.prf"
        if pick.exists():
            (self.life / "user" / "picktype.prf").write_bytes(pick.read_bytes().replace(b"\r\n", b"\n"))
        # Owner request 2026-10-27 「観戦用botの死亡dumpを確保して」: the game's auto_dump option writes
        # <name>_Autodump_<time>.txt into the user directory at death (show_death_info), after the death question that
        # capture_death_dump() answers. user.prf is read after the save file (load_all_pref_files); pref.prf is read
        # before it, so the saved option would win there.
        pref = self.life / "user" / "user.prf"
        lines = pref.read_text(encoding="utf-8").splitlines() if pref.exists() else []
        if "Y:auto_dump" not in lines:
            pref.write_text("\n".join(lines + ["Y:auto_dump"]) + "\n", encoding="utf-8")
        if state.exists():
            state.unlink()
        self.game = subprocess.Popen(args, cwd=HOME / "hengband", env=dict(os.environ, ANGBAND_PATH=f"{LIB}/"),
                                     stdout=(self.life / "game.log").open("a"), stderr=subprocess.STDOUT)
        from hengbot.control_client import ControlClient
        client = ControlClient(self.args.port, request_budget=5)
        start = time.time()
        answered = False
        try:
            while not (state.exists() and state.stat().st_size > 0):
                if self.game.poll() is not None:
                    raise RuntimeError("game exited before its first snapshot")
                screen = client.request("screen", retry_until_deadline=False) or {}
                text = "\n".join((line if isinstance(line, str) else line.get("text", ""))
                                 for line in (screen.get("lines") or []))
                if fresh and "クイック・スタート" in text and not answered:
                    client.send_keys("y")
                    answered = True
                elif "強制的に削除してもよろしいですか" in text:
                    # ... followed by this question about that stale temporary file; the real save is
                    # separate, so removing the leftover temporary file is safe.
                    client.send_keys("y")
                    time.sleep(1)
                elif "-続く-" in text and "-続く-" != getattr(self, "_last_more", None):
                    # A killed game can leave a temporary save file; loading then stops at
                    # "古いテンポラリ・ファイルが残っています。-続く-" (2026-10-16 05:4x).
                    client.send_keys("\x1b")
                    self._last_more = "-続く-"
                    time.sleep(1)
                    self._last_more = None
                if time.time() - start > 120:
                    self.game.kill()   # do not leave a game holding the port behind
                    raise RuntimeError("no first snapshot within 120 s")
                time.sleep(1)
        finally:
            client.close()   # the control server serves one client; the bot needs it next
        time.sleep(2)

    def send_keys(self, keys: str) -> bool:
        from hengbot.control_client import ControlClient
        try:
            client = ControlClient(self.args.port, request_budget=5)
            try:
                client.send_keys(keys)
            finally:
                client.close()
            return True
        except Exception:   # noqa: BLE001 - any failure means the game does not answer
            return False

    def read_control(self) -> dict:
        """Read screen and state once each; every failure is recorded, never raised (the runner must keep
        capturing and restarting: 2026-10-20 19:13 an exception in preserve() stopped it)."""
        record = {"time": now(), "port": self.args.port, "screen": None, "state": None, "errors": []}
        try:
            if self.game is None or self.game.poll() is not None:
                record["errors"].append("game-dead")
            else:
                from hengbot.control_client import ControlClient
                client = ControlClient(self.args.port, request_budget=CONTROL_READ_SECONDS, retries=0,
                                       log=record["errors"].append)
                try:
                    for op, fields in (("screen", {"attrs": False}), ("state", {"map": False})):
                        record[op] = client.request(op, deadline=time.monotonic() + CONTROL_READ_SECONDS,
                                                    **fields)
                        if record[op] is None:
                            record["errors"].append(f"{op}: no reply")
                finally:
                    client.close()   # the control server serves one client; the next bot needs it
        except Exception as error:   # noqa: BLE001 - recording must never stop the runner
            record["errors"].append(f"{type(error).__name__}: {error}")
        record["input_kind"], record["input_prompt"] = input_context_of(record["screen"])
        return record

    def capture_death_dump(self) -> str | None:
        """Answer the death question (「画面を保存しますか？[y/n]」) and wait for the game's own dump at death.

        The bot has already exited; without an answer the game waits there and never reaches show_death_info, where
        auto_dump writes the file. Returns the dump's file name, or None when none appeared within the wait."""
        user = self.life / "user"
        before = set(user.glob("*_Autodump_*.txt"))
        if self.game is None or self.game.poll() is not None:
            return None
        self.send_keys("n")
        deadline = time.time() + DEATH_DUMP_WAIT_S
        while time.time() < deadline:
            time.sleep(1)
            new = sorted(set(user.glob("*_Autodump_*.txt")) - before)
            if new and new[-1].stat().st_size > 0:
                time.sleep(1)   # let the game finish writing the file
                return new[-1].name
            if self.game.poll() is not None:
                break
            self.send_keys("\x1b")   # any other "-more-" between the death and the dump
        return None

    def check_template_caps(self, dump_file: str | None) -> None:
        """Log `template-low-stat-cap` when the death dump shows a CON cap below 18/LOW_CON_CAP (see LOW_CON_CAP).
        Only logs; the template is not changed here."""
        if not dump_file:
            return
        try:
            caps = dump_stat_caps((self.life / "user" / dump_file).read_text(encoding="utf-8", errors="replace"))
        except OSError:
            return
        if not caps or caps["CON"] is None or caps["CON"] >= LOW_CON_CAP:
            return
        marker = self.life / "template"
        template = marker.read_text(encoding="utf-8").strip() if marker.is_file() else str(self.args.template)
        self.log("template-low-stat-cap", template=template, dump=dump_file,
                 caps={k: (f"18/{v}" if v is not None else "???") for k, v in caps.items()},
                 con_floor=f"18/{LOW_CON_CAP}")

    def apply_class_override(self) -> None:
        """This slot's saved template and dump name, when it has been switched (see claim_class_swap)."""
        override = self.root / "class-override.json"
        if override.is_file():
            data = json.loads(override.read_text(encoding="utf-8"))
            self.args.template = data["template"]
            self.args.dump_name = data["dump_name"]

    def claim_class_swap(self) -> None:
        """Owner 2026-11-05 「次にどちらかの戦士が死亡/引退したら戦士の枠を1つ止めて魔道具術師を1枠増やしたい」: the first
        slot named in class-swap-pending.json that starts a new character takes the new class for good. Removing the
        file is the claim, so only one slot can win."""
        pending = SOAK / "class-swap-pending.json"
        try:
            data = json.loads(pending.read_text(encoding="utf-8"))
            if self.args.instance not in data["instances"]:
                return
            pending.unlink()
        except FileNotFoundError:
            return
        (self.root / "class-override.json").write_text(
            json.dumps({"template": data["template"], "dump_name": data["dump_name"]}), encoding="utf-8")
        self.apply_class_override()
        self.log("class-swap", template=data["template"], dump_name=data["dump_name"])

    def new_life(self, why: str) -> None:
        self.stop_processes()
        self.claim_class_swap()
        existing = sorted(self.root.glob("life-[0-9][0-9][0-9]"))
        self.life_index = int(existing[-1].name[5:]) + 1 if existing else 1
        self.life = self.root / f"life-{self.life_index:03d}"
        for name in ("save", "user", "jsonlog", "captures"):
            (self.life / name).mkdir(parents=True)
        # The life's own dump name: an override claimed later is for the NEXT character (2026-11-28).
        (self.life / "dump-name").write_text(self.args.dump_name, encoding="utf-8")
        # The template this life was quick-started from (check_template_caps names it at the death).
        (self.life / "template").write_text(str(self.args.template), encoding="utf-8")
        (self.life / "user" / self.args.dump_name).write_text("", encoding="utf-8")
        shutil.copy2(self.args.template, self.save_file())
        self.recent.clear()
        self.start_game(fresh=True)
        self.log("new-character", why=why)

    def continue_life(self) -> bool:
        existing = sorted(self.root.glob("life-[0-9][0-9][0-9]"))
        if not existing or not (existing[-1] / "save" / f"{os.getuid()}.SOAK").exists():
            return False
        # A life marked "retired" (n1b_guard.py, owner proposal 2026-10-25: a looping viewing character is pulled for
        # verification elsewhere and the slot starts a new character) is never continued.
        if (existing[-1] / "retired").exists():
            return False
        # A new character that was stopped before its first save still has the template save (the Lv45 quick-start
        # source); --continue would load the template character itself (2026-10-26: n1-b life-190 came back as Lv45).
        template = Path(self.args.template)
        save = existing[-1] / "save" / f"{os.getuid()}.SOAK"
        if template.is_file() and save.read_bytes() == template.read_bytes():
            self.log("continue-refused", why="save is still the template (never saved since the quick start)")
            return False
        self.life = existing[-1]
        self.life_index = int(self.life.name[5:])
        # The continued character keeps the dump name it was created with, not the slot's override for
        # the next character (n1-b life-419 ran 34 h on bot_klackon.txt while the game wrote bot_play3.txt).
        marker = self.life / "dump-name"
        if marker.is_file():
            self.args.dump_name = marker.read_text(encoding="utf-8").strip()
        elif not (self.life / "user" / self.args.dump_name).exists():
            own = [p.name for p in (self.life / "user").glob("*.txt")
                   if not p.name.startswith("playrecord-") and "_Autodump_" not in p.name]
            if len(own) == 1:
                self.args.dump_name = own[0]
        marker.write_text(self.args.dump_name, encoding="utf-8")
        self.start_game(fresh=False)
        self.log("continue")
        return True

    # --- bot ------------------------------------------------------------------------------------------
    def rotate_logs(self) -> None:
        """Keep one previous generation of the bot logs that grow without bound (the bot is not running)."""
        for name in ROTATE_LOGS:
            path = self.life / "jsonlog" / name
            try:
                if path.stat().st_size >= ROTATE_BYTES:
                    os.replace(path, path.with_name(name + ".1"))
                    self.log("rotate", file=name)
            except OSError:
                pass

    def start_bot(self) -> None:
        self.rotate_logs()
        life = self.life
        env = dict(os.environ, PYTHONPATH=str(self.code / "src"), HENGBOT_RUNTIME_DIR=str(life / "jsonlog"),
                   HENGBOT_HOME_HISTORY_DIR=str(life))
        self.bot = subprocess.Popen(
            ["nice", "-n", "19", str(PY), "-m", "hengbot", "--state-file", str(life / "state.jsonl"),
             "--decision-log", str(life / "jsonlog" / "bot-decisions.jsonl"),
             "--monrace-definitions", str(EDIT / "MonraceDefinitions.jsonc"),
             "--outpost-map", str(EDIT / "towns" / "01_Outpost_Full.jsonc"),
             "--quest-definitions", str(EDIT / "quests"),
             "--quest-strategies", str(self.code / "strategy" / "quests"),
             "--character-dump-file", str(life / "user" / self.args.dump_name),
             # 2026-10-16: the headless game DOES write the character dump (probe on nth-vps), and without it
             # the equipment optimizer never calibrates ("calibration-required"), so spare gear piles up into
             # overflow stops. Dumps are on by default; --dump-interval-seconds 0 restores the old mode.
             *(["--dump-interval-seconds", self.args.dump_interval_seconds]
               if self.args.dump_interval_seconds is not None else []),
             "--game-save-path", str(self.save_file()),
             "--dungeon-definitions", str(EDIT / "DungeonDefinitions.jsonc"),
             "--control-port", str(self.args.port), "--enforce-crossarea-fundraising",
             "--in-store-shop-ops", "--owner-retired-log-only",
             # 2026-10-23 owner request: stream the bot (hengband.net/bot/); the spectator server reads this file.
             *(["--spectate-file", str(self.root / "spectate.json")] if self.args.spectate else []),
             *(["--min-action-seconds", self.args.min_action_seconds] if self.args.min_action_seconds else []),
             *(["--slow-decision-sample", self.args.slow_decision_sample] if self.args.slow_decision_sample else []),
             *(["--spectate-max-backlog", self.args.spectate_max_backlog] if self.args.spectate_max_backlog else [])],
            cwd=life, env=env, stdout=(life / "bot-stdout.log").open("w"),
            stderr=(life / "bot-stderr.log").open("w"))
        self.bot_started = time.time()
        self.dwell_key, self.dwell_since = None, time.time()

    def preserve(self, reason: str) -> str:
        stamp = time.strftime("%Y%m%d-%H%M%S")
        target = self.life / "captures" / f"{stamp}-{re.sub(r'[^a-z0-9]+', '-', reason.lower())[:60]}"
        target.mkdir(parents=True, exist_ok=True)
        for name, count in (("jsonlog/bot-decisions.jsonl", 3_000_000),
                            ("jsonlog/bot-posted-characters.jsonl", 1_000_000), ("state.jsonl", 3_000_000)):
            data = tail_bytes(self.life / name, count)
            if data:
                with gzip.open(target / (Path(name).name + ".gz"), "wb") as out:
                    out.write(data)
        for name in ("bot-stdout.log", "bot-stderr.log"):
            if (self.life / name).exists():
                shutil.copy(self.life / name, target / name)
        # 2026-11-21: the floor memory (exploration ledger) and the policy checkpoint are overwritten on the
        # next floor; keep a copy so a stop's frontier write-offs and avoid cells stay readable.
        for name in ("jsonlog/exploration-ledger.json", "jsonlog/checkpoints/policy-state.json"):
            source = self.life / name
            if source.exists():
                try:
                    with open(source, "rb") as src, gzip.open(target / (Path(name).name + ".gz"), "wb") as out:
                        shutil.copyfileobj(src, out)
                except OSError:
                    pass
        control = self.read_control()
        self.input_at_stop = {"input_kind": control["input_kind"], "input_prompt": control["input_prompt"]}
        try:
            with gzip.open(target / CONTROL_AT_STOP, "wt", encoding="utf-8") as out:
                json.dump(control, out, ensure_ascii=False)
        except (OSError, TypeError, ValueError) as error:
            self.input_at_stop["control_write_error"] = f"{type(error).__name__}: {error}"
        return target.name

    def winner_seen(self) -> bool:
        """True once the current life's playrecord holds the winner line and the life has no winner copy yet."""
        if self.winner_watch is None or self.winner_watch.life != self.life:
            self.winner_watch = WinnerWatch(self.life)
            marker = self.life / WINNER_MARKER
            if marker.exists() or (self.life / "retired").exists():
                self.winner_watch.done = True
                if marker.exists():
                    self.log("winner-already-copied", copy_dir=marker.read_text(encoding="utf-8").strip())
        if self.winner_watch.done:
            return False
        return self.winner_watch.seen()

    def save_and_confirm(self) -> dict:
        """ESC the prompts away, save (^S) and wait until the save file is newer and stable (up to 2 tries)."""
        save = self.save_file()
        before = save.stat().st_mtime_ns if save.exists() else 0
        result = {"saved": False, "game_answers": False, "save_tries": 0}
        if self.game is None or self.game.poll() is not None:
            result["save_why"] = "game-not-running"
            return result
        for _ in range(2):
            result["save_tries"] += 1
            answered = all(self.send_keys("\x1b") for _ in range(3))
            result["game_answers"] = result["game_answers"] or answered
            if not answered:
                time.sleep(2)
                continue
            self.send_keys("\x13")
            deadline = time.time() + WINNER_SAVE_WAIT_S
            last = None
            while time.time() < deadline:
                time.sleep(1)
                try:
                    stat = save.stat()
                except OSError:
                    continue
                shape = (stat.st_mtime_ns, stat.st_size)
                if stat.st_mtime_ns > before and shape == last:
                    result.update(saved=True, save_mtime=time.strftime("%Y-%m-%dT%H:%M:%S%z",
                                                                        time.localtime(stat.st_mtime)),
                                  save_bytes=stat.st_size)
                    return result
                last = shape
        return result

    def capture_winner_dump(self) -> str | None:
        """Have the game write the character sheet right after the win (owner 2026-12-11 「次から勝利直後に
        dump残して」) and wait for the file.  Until then the newest dump of a winner was the last periodic one,
        written before the win: the winner copy and ended/life-NNN.txt (ended_lives.py takes the newest sheet
        in user/) showed the character before the last fight.  The bot is stopped and save_and_confirm has
        answered the prompts, so the game is at its command prompt; the macro is the bot's own periodic dump
        (the game's default file name, an overwrite answered).  Returns the file's name, or None when no sheet
        was written within the wait."""
        from hengbot.policy_constants import CHARACTER_DUMP_MACRO
        user = self.life / "user"

        def sheets() -> dict:
            found = {}
            for file in user.glob("*.txt"):
                if file.name.startswith("playrecord-") or "_Autodump_" in file.name:
                    continue
                try:
                    stat = file.stat()
                except OSError:
                    continue
                found[file.name] = (stat.st_mtime_ns, stat.st_size)
            return found

        if self.game is None or self.game.poll() is not None:
            return None
        before = sheets()
        if not self.send_keys(CHARACTER_DUMP_MACRO):
            return None
        deadline = time.time() + DEATH_DUMP_WAIT_S
        last = None
        while time.time() < deadline:
            time.sleep(1)
            now_sheets = sheets()
            written = sorted((shape, name) for name, shape in now_sheets.items()
                             if shape[1] > 0 and shape[0] > before.get(name, (0, 0))[0])
            if written and written[-1] == last:   # newer than before the macro and no longer growing
                return written[-1][1]
            last = written[-1] if written else None
            if self.game.poll() is not None:
                break
        return None

    def on_winner(self) -> int:
        uptime = round(time.time() - getattr(self, "bot_started", time.time()))
        if self.bot is not None and self.bot.poll() is None:
            self.bot.kill()
            try:
                self.bot.wait(timeout=10)
            except subprocess.TimeoutExpired:
                pass
        captured = self.preserve("winner")
        saved = self.save_and_confirm()
        saved["winner_dump"] = self.capture_winner_dump()
        copy_dir = make_winner_copy(self.life, self.args.instance, self.life_index)
        (self.life / WINNER_MARKER).write_text(str(copy_dir) + "\n", encoding="utf-8")
        self.winner_watch.done = True
        (SOAK / f"{self.args.instance}.paused").write_text(json.dumps(
            {"time": now(), "rule": "winner", "life": self.life_index, "reason": "winner",
             "captured": captured, "copy_dir": str(copy_dir)}, ensure_ascii=False) + "\n", encoding="utf-8")
        self.log("winner", copy_dir=str(copy_dir), captured=captured, bot_uptime_s=uptime, rule="winner", **saved)
        return 5

    def equipment_search_since_heartbeat(self) -> dict:
        """The seconds the bot spent in town equipment searches and its background worker spent,
        since the last heartbeat (the bot's jsonlog/equipment-search-seconds.json totals,
        loadout_worker; background-loadout-search-1220).  A restarted bot's totals start at 0.
        ``compose_skipped``: why the bot process's compositions made no job, counted since it began."""
        try:
            totals = json.loads((self.life / "jsonlog" / "equipment-search-seconds.json")
                                .read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        previous = getattr(self, "_equipment_search_totals", None) or {}
        self._equipment_search_totals = totals
        numbers = {name for name, value in totals.items() if isinstance(value, (int, float))}
        if any(totals[name] < previous.get(name, 0) for name in numbers
               if isinstance(previous.get(name, 0), (int, float))):
            previous = {}   # the bot restarted: its counters began again
        delta = {name: round(value - previous.get(name, 0), 3) for name, value in totals.items()
                 if name != "worker_peak_rss_kb" and isinstance(value, (int, float))}
        return {"equipment_search": {**delta,
                                     "worker_peak_rss_kb": totals.get("worker_peak_rss_kb", 0),
                                     "compose_skipped": totals.get("compose_skipped") or {}}}

    def stop_processes(self) -> None:
        for proc in (self.bot, self.game):
            if proc is not None and proc.poll() is None:
                proc.kill()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    pass
        self.bot = self.game = None

    # --- main loop ------------------------------------------------------------------------------------
    def run(self) -> int:
        deadline = time.time() + self.args.hours * 3600
        if not (self.args.resume and self.continue_life()):
            self.new_life("start")
        self.start_bot()
        self.log("start")
        low_memory = 0
        peak_bot = peak_game = 0
        next_stall_check = time.time() + 300
        next_heartbeat = time.time() + 1800
        next_disk_check = time.time()
        try:
            last_tick = time.time()
            while time.time() < deadline:
                time.sleep(5)
                # The whole runner can be suspended (2026-10-22 12:06-12:48: no decision and no heartbeat for 42
                # minutes); time the bot did not run must not count as dwelling on its floor (#101 diagnosis B).
                gap = time.time() - last_tick
                last_tick = time.time()
                if gap > 300:
                    self.dwell_since += gap
                bot_rss, game_rss = rss_kb(self.bot), rss_kb(self.game)
                peak_bot, peak_game = max(peak_bot, bot_rss), max(peak_game, game_rss)
                low_memory = low_memory + 1 if available_kb() < MEMORY_FLOOR_KB else 0
                if low_memory >= 3:
                    self.log("memory-guard", available_kb=available_kb(), bot_rss_kb=bot_rss,
                             game_rss_kb=game_rss, peak_bot_rss_kb=peak_bot, peak_game_rss_kb=peak_game)
                    return 3
                if time.time() >= next_disk_check:
                    next_disk_check = time.time() + 60
                    free = shutil.disk_usage(SOAK).free
                    if free < DISK_FLOOR_BYTES:
                        self.send_keys("\x13")   # save, then stop before a write fails
                        time.sleep(3)
                        self.log("disk-guard", disk_free_bytes=free)
                        return 4
                if time.time() >= next_heartbeat:
                    next_heartbeat += 1800
                    self.log("heartbeat", now=_life_current(self.life), available_kb=available_kb(), bot_rss_kb=bot_rss, game_rss_kb=game_rss,
                             peak_bot_rss_kb=peak_bot, peak_game_rss_kb=peak_game,
                             disk_free_gb=round(shutil.disk_usage(SOAK).free / 1024 ** 3, 1),
                             **self.equipment_search_since_heartbeat())
                    peak_bot = peak_game = 0
                game_dead = self.game.poll() is not None
                if self.winner_seen():
                    return self.on_winner()
                stalled = None
                if self.bot.poll() is None and not game_dead and time.time() >= next_stall_check:
                    next_stall_check = time.time() + 60
                    stalled = stalled_reason(self.life)
                    # A bot can keep moving and still make no progress (2026-10-15 20:41-22:41: two hours of
                    # fundraise:seek-upstairs-wander on Yeek 1F escaped the same-square watcher). Stalled =
                    # neither the floor nor the character level changed for DWELL_MINUTES of bot time.
                    row = last_row(self.life / "state.jsonl")
                    dwell = (json.dumps(row.get("floor"), sort_keys=True),
                             (row.get("player") or {}).get("level"))
                    if dwell != self.dwell_key:
                        self.dwell_key, self.dwell_since = dwell, time.time()
                    elif not stalled and time.time() - self.dwell_since >= DWELL_MINUTES * 60:
                        stalled = "stall:floor-dwell:" + re.sub(r"\d+", "#", dominant_reason(self.life))
                    if stalled:
                        self.bot.kill()
                        self.bot.wait(timeout=10)
                if self.bot.poll() is None and not game_dead:
                    continue
                uptime = round(time.time() - self.bot_started)
                if self.bot.poll() is None:      # the game went away under a running bot
                    self.bot.kill()
                    self.bot.wait(timeout=10)
                reason = "game-exited" if game_dead else stalled or stop_reason(self.life)
                err = tail_bytes(self.life / "bot-stderr.log", 8000)
                died = DEATH_TEXT.encode("utf-8") in err or DEATH_TEXT.encode("cp932") in err
                captured = self.preserve(reason)
                stamp = time.time()
                self.recent.append((stamp, reason))
                while self.recent and stamp - self.recent[0][0] > WINDOW_S:
                    self.recent.popleft()
                repeats = sum(1 for _, other in self.recent if other == reason)
                level = (last_row(self.life / "state.jsonl").get("player") or {}).get("level") or 0
                # The game's exit status (1 after its panic save 「ソフトのバグ」, z-util.cpp quit()).
                exited = {"game_returncode": self.game.returncode} if game_dead else {}
                halt_rule = halt_rule_for(reason, died, game_dead, level)
                if halt_rule:
                    if game_dead:
                        # Nothing answers keys any more: keep the save the game left (and a copy of it).
                        answered = False
                        exited.update(crash_save_copy(self.save_file(), self.args.instance, self.life_index))
                    else:
                        answered = all(self.send_keys("\x1b") for _ in range(3))
                        if answered:
                            self.send_keys("\x13")   # save: the board stays for the report
                            time.sleep(2)
                    (SOAK / f"{self.args.instance}.paused").write_text(json.dumps(
                        {"time": now(), "rule": halt_rule, "life": self.life_index, "reason": reason,
                         "captured": captured, **exited}, ensure_ascii=False) + "\n", encoding="utf-8")
                    self.log("owner-halt", reason=reason, captured=captured, bot_uptime_s=uptime,
                             game_answers=answered, rule=halt_rule, **exited)
                    return 5
                if died or game_dead:
                    death_dump = self.capture_death_dump() if died else None
                    self.log("death" if died else "game-exited", reason=reason, captured=captured,
                             bot_uptime_s=uptime, **({"death_dump": death_dump} if died else exited))
                    if died:
                        self.check_template_caps(death_dump)
                    self.new_life("death" if died else "game-exited")
                elif repeats >= SAME_REASON_LIMIT:
                    self.log("escalate", reason=reason, captured=captured, bot_uptime_s=uptime,
                             why="same-reason-x3-in-30min")
                    if self.args.on_escalate == "stop":
                        return 2
                    self.new_life("escalate")
                else:
                    answered = all(self.send_keys("\x1b") for _ in range(3))
                    # A separate field: game_answers stays the bool that selects new_life below.
                    after_esc = self.read_control()["input_kind"]
                    # --dump-interval-seconds 0 also turns off the bot's periodic save; save here,
                    # while no bot is posting, so --continue resumes this character.
                    if answered:
                        self.send_keys("\x13")
                        time.sleep(2)
                    self.log("restart", reason=reason, captured=captured, bot_uptime_s=uptime,
                             repeats_in_window=repeats, game_answers=answered,
                             **getattr(self, "input_at_stop", {}), input_kind_after_esc=after_esc)
                    if not answered:
                        self.new_life("game-unresponsive")
                self.start_bot()
            self.send_keys("\x13")   # save before the scheduled end
            time.sleep(3)
            self.log("end")
            return 0
        finally:
            self.stop_processes()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("code")
    parser.add_argument("instance")
    parser.add_argument("--hours", type=float, default=24.0)
    # 2026-10-31: the game writes the character dump to <character name>.txt. n1-c's template character is
    # "bot_test2", so its dump was bot_test2.txt while the bot read an empty bot-test.txt: the equipment optimizer
    # never calibrated and never changed gear (owner: 「n1-cの装備最適化が明確に壊れている」).
    parser.add_argument("--dump-name", default="bot-test.txt",
                        help="file name of the character dump in the life's user directory (<character name>.txt)")
    parser.add_argument("--port", type=int, default=47831)
    parser.add_argument("--term-size", default="213x68", help="main headless terminal, <cols>x<rows>")
    parser.add_argument("--dump-interval-seconds", default=None,
                        help="passed to the bot; default = the bot's own interval (dumps on)")
    parser.add_argument("--seed", type=int, default=20261014)
    parser.add_argument("--template", default=str(SMOKE / "BOT_PLAY.cl45-20261011-1620"),
                        help="save used as the quick-start source of every new character")
    parser.add_argument("--continue", dest="resume", action="store_true",
                        help="continue the newest life of this instance instead of starting a new character")
    parser.add_argument("--on-escalate", choices=("new", "stop"), default="new")
    parser.add_argument("--spectate-max-backlog", default=None,
                        help="passed to the bot: wait only while this many spectator frames are unplayed (owner "
                             "2026-10-25: 240; bot >= the spectate-frames change)")
    parser.add_argument("--slow-decision-sample", default=None,
                        help="passed to the bot: record where the time goes in decisions slower than this many seconds "
                             "(owner 2026-10-26, the viewing bots: 5; bot >= the slow-decision-sample flag)")
    parser.add_argument("--min-action-seconds", default=None,
                        help="passed to the bot: wait so one action takes at least this long (owner 2026-10-25, the "
                             "viewing bots on hengband.net: 0.25; bot >= the min-action-seconds flag)")
    parser.add_argument("--spectate", action="store_true",
                        help="let the bot write <instance>/spectate.json for the spectator page (bot >= the spectate-file flag)")
    # The bot finds WildernessDefinition.jsonc only in a lib/edit above its state file or cwd (both under SOAK);
    # without it every global-map board looks like local wilderness and '<' is re-posted forever
    # (c4-a life-003 20261016-212250).  SOAK/lib -> SMOKE/lib makes it visible.
    link = SOAK / "lib"
    if not (link / "edit" / "WildernessDefinition.jsonc").is_file():
        if not link.exists():
            link.symlink_to(SMOKE / "lib")
        if not (link / "edit" / "WildernessDefinition.jsonc").is_file():
            print(f"{link}/edit/WildernessDefinition.jsonc is missing; the bot cannot read the global map", file=sys.stderr)
            return 2
    # kill (SIGTERM) must still run run()'s finally, or the game and bot are left behind on the port.
    import signal
    signal.signal(signal.SIGTERM, lambda *_args: sys.exit(143))
    return Instance(parser.parse_args()).run()


if __name__ == "__main__":
    sys.exit(main())
