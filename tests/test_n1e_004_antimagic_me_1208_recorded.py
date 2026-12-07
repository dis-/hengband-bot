"""n1-e life-004: the Anti-magic cave absorbed ``UCg`` 81 times until loop-detected (2026-12-08).

n1-e life-004 (Magic-Eater CL 33, HP 533/533, bot-cf1e6a8e6) dived the over-extension valve's
alternate, the Anti-magic cave (dungeon 16, lib/edit/DungeonDefinitions.jsonc ``NO_MAGIC``).  On
43F (floor (16, 43, 0)) the new floor's detection ``me-power:new-floor:detect-all:powerful`` (key
``UCg``: the Powerful Activation of the absorbed Rod of Detection) was posted before every step,
turns 3162333-3162905: the game answered each with 「ダンジョンが魔法を吸収した！」 and no game
turn (io/input-key-processor.cpp:418-421, racial/racial-switcher.cpp:201 cmd_limit_cast), the
menu walk's refusal (``magic_eater_command_refused``) held for one board only, and the
seek-loot / auto-destroy steps between the refusals turned in (21..24, 46..48) until the owner
halt ``loop-detected`` (02:53:04).

The fix (magic_absorption): the board's answer ``refused_here`` (the dungeon's static NO_MAGIC
flag, or the absorption message the game printed there) is read by every absorbed-power and
realm-spell gate, so no ``m`` / ``U`` key is composed on such a floor; a Magic-Eater (class_roles
``plays_by_magic_commands``) takes no NO_MAGIC dungeon as a destination (the held alternate is
released for the Mountain) and starts the return to town there (``magic-absorbed-dungeon``): it
reads its Word of Recall scroll, which the dungeon lets through (cmd-read.cpp:31 tests the arena
only).

Recorded (tests/fixtures/n1e-004-antimagic-me-1208.json.gz, see
tests/extract_n1e_004_antimagic_me_1208_fixture.py): the 84 player-turn boards of the capture
(3162659-3162905, a refused ``UCg`` passes no turn, so a turn has two), the 180 decision rows,
the summary's terrain, visit counts and absorbed staffs, the over-extension record and the ledger.

DECLARED RECONSTRUCTED: (1) the absorbed-power lists (``_me_device_lists``) are not in the capture:
the staffs and the wand from the summary's absorption record (``_me_staff_sequence.absorbed``) and
the Rod of Detection the live key ``UCg`` cast (rod ``g`` = SV_ROD_DETECTION), one charge, each at
90%.  (2) The held alternate: the last decision's over-extension record names the Anti-magic cave
as the alternate and the target; its reason is not recorded and is set ``over_extended_dives``.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import gzip
import io
import json
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import magic_absorption, me_capability
from hengbot.exploration_ledger import ExplorationLedger
from hengbot.me_menu_uses import compile_menu_key
from hengbot.me_staff_sequence import MeStaffSequence
from hengbot.model import (
    SV_ROD_DETECTION, SV_SCROLL_WORD_OF_RECALL, TVAL_SCROLL, Position, parse_snapshot)
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1e-004-antimagic-me-1208.json.gz"
ANTI_MAGIC_CAVE = 16
MOUNTAIN = 14
FLOOR = (ANTI_MAGIC_CAVE, 43, 0)
LIVE_KEY, LIVE_REASON = "UCg", "me-power:new-floor:detect-all:powerful"
ABSORBED = "ダンジョンが魔法を吸収した！"
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
with gzip.open(FIXTURE, "rt", encoding="utf-8") as _stream:
    DATA = json.load(_stream)
BOARDS = DATA["boards"]


def _device_rows(kind):
    """DECLARED RECONSTRUCTED (1)."""
    if kind == "rod":
        return ({"name": me_capability.names("rod", SV_ROD_DETECTION)[0], "charging": 0,
                 "max": 1, "fail": 10, "success": 90},)
    rows = []
    for key, count in DATA["me_staff_absorbed"].items():
        row_kind, sval = key.split(":")
        if row_kind == kind:
            rows.append({"name": me_capability.names(kind, int(sval))[0], "current": count,
                         "max": count, "fail": 10, "success": 90})
    return tuple(rows)


def _menu_command(key, reason):
    """The command a menu walk would send for ``key`` (``m``, ``U``, ``G``, ``b``), else None."""
    try:
        plan = compile_menu_key(key, reason)
    except ValueError:
        return None
    return None if plan is None else plan[0]


def drive(raws, *, prepare=None):
    """(turn, key, reason, return trigger, alternate, target) of each board."""
    directory = TemporaryDirectory()
    try:
        policy = _policy(Path(directory.name), MONRACE)
        first = parse_snapshot(copy.deepcopy(raws[0]), MONRACE)
        policy._skill_exp_cache = (0, 0, first.player.level, policy._town_visit_epoch)
        ledger_path = Path(directory.name) / "exploration-ledger.json"
        ledger_path.write_text(json.dumps(DATA["ledger"]), encoding="utf-8")
        ledger = ExplorationLedger(ledger_path)
        ledger.bind(first)
        policy._exploration_ledger = ledger
        policy.prime(first)
        terrain = DATA["terrain"]
        for name in ("floor", "wall", "door", "rubble", "known", "marked"):
            getattr(policy, f"_remembered_{name}_t").update(
                tuple(cell) for cell in terrain[f"{name}_t"])
        policy._remembered_downstairs.update(Position(*cell) for cell in terrain["downstairs"])
        policy._remembered_upstairs.update(Position(*cell) for cell in terrain["upstairs"])
        for y, x, count in DATA["visit_counts"]:
            policy._visit_counts[Position(y, x)] = count
        policy._me_staff_sequence = MeStaffSequence(absorbed=dict(DATA["me_staff_absorbed"]),
                                                    powers_read=True)
        policy._me_device_lists = {kind: (first.turn, _device_rows(kind))
                                   for kind in ("staff", "wand", "rod")}
        # DECLARED RECONSTRUCTED (2).
        policy._alternate_dungeon = DATA["over_extension"]["alternate_dungeon_id"]
        policy._alternate_dungeon_reason = "over_extended_dives"
        policy._target_dungeon_id = DATA["over_extension"]["target_dungeon_id"]
        if prepare is not None:
            prepare(policy)
        rows, owner = [], None
        for raw in raws:
            raw = copy.deepcopy(raw)
            if owner:
                raw["_completed_operation_owner"] = owner
            board = policy.with_known_skill_exp(parse_snapshot(raw, MONRACE))
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                key = policy.choose_key(board)
            rows.append((board.turn, key, policy.last_reason,
                         policy._last_return_trigger if policy._returning_to_town else None,
                         policy._alternate_dungeon, policy._target_dungeon_id))
            owner = policy.last_reason if key else None
            if key:
                policy.confirm_key_posted(key)
        return rows
    finally:
        directory.cleanup()


def _magic_rows(rows):
    return [row for row in rows if row[1] and _menu_command(row[1], row[2])
            in magic_absorption.REFUSED_COMMANDS]


def _without_static_flag(policy):
    """The dungeon's NO_MAGIC flag unknown: only the absorption message can tell it."""
    info = policy._dungeon_knowledge[ANTI_MAGIC_CAVE]
    policy._dungeon_knowledge[ANTI_MAGIC_CAVE] = replace(info, flags=info.flags - {"NO_MAGIC"})


class N1e004AntiMagicRecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.recorded = drive(BOARDS)
        cls.last = drive([BOARDS[-1]] * 10)

    # ------------------------------------------------------------ the record

    def test_the_record_posted_the_absorbed_detection_before_every_step(self):
        live = [row for row in DATA["decisions"] if row["key"] == LIVE_KEY]
        self.assertEqual(len(live), 81)
        self.assertEqual({row["reason"] for row in live}, {LIVE_REASON})
        self.assertEqual(DATA["decisions"][-1]["reason"], "loop-detected")
        self.assertTrue(all(tuple(raw["floor"][name] for name in ("dungeon_id", "level", "quest_id"))
                            == FLOOR for raw in BOARDS))
        absorbed = [raw for raw in BOARDS if any(ABSORBED in line for line in raw["messages"])]
        self.assertEqual(len(absorbed), 42)
        self.assertEqual((DATA["over_extension"]["alternate_dungeon_id"],
                          DATA["over_extension"]["target_dungeon_id"]),
                         (ANTI_MAGIC_CAVE, ANTI_MAGIC_CAVE))

    def test_the_replay_without_the_boards_answer_posts_the_live_key(self):
        """The fixture reproduces the live decision when the floor's refusal is not read."""
        with mock.patch.object(magic_absorption, "annotate", lambda policy, board: board), \
                mock.patch.object(magic_absorption, "return_due", lambda policy, board: False), \
                mock.patch.object(magic_absorption, "destination_refused", lambda *args: False):
            rows = drive([BOARDS[-1]] * 3)
        self.assertEqual([row[1:3] for row in rows], [(LIVE_KEY, LIVE_REASON)] * 3)

    # ------------------------------------------------------------ the fix

    def test_no_magic_command_is_posted_on_the_anti_magic_cave(self):
        self.assertEqual(_magic_rows(self.recorded), [])
        self.assertEqual(_magic_rows(self.last), [])
        self.assertEqual([row for row in self.recorded + self.last if not row[1]], [])

    def test_the_last_board_reads_word_of_recall_to_go_home(self):
        turn, key, reason, trigger, _alternate, _target = self.last[0]
        self.assertEqual((turn, reason, trigger),
                         (BOARDS[-1]["turn"], "return:recall", magic_absorption.RETURN_TRIGGER))
        letter = key[1]
        item = next(item for item in BOARDS[-1]["inventory"] if item["slot"] == letter)
        self.assertEqual(key[0], "r")
        self.assertEqual((item["tval"], item["sval"]), (TVAL_SCROLL, SV_SCROLL_WORD_OF_RECALL))
        # Every later decision on the unchanged board stays on the return.
        self.assertTrue(all(row[3] == magic_absorption.RETURN_TRIGGER for row in self.last))

    def test_the_first_board_already_heads_home(self):
        self.assertEqual(self.recorded[0][2:4], ("return:recall", magic_absorption.RETURN_TRIGGER))

    def test_the_held_anti_magic_alternate_is_released(self):
        alternates = {row[4] for row in self.recorded}
        targets = {row[5] for row in self.recorded}
        self.assertNotIn(ANTI_MAGIC_CAVE, alternates | targets)
        self.assertEqual(alternates, {MOUNTAIN})

    def test_the_absorption_message_alone_stops_the_reposting(self):
        """Defence in depth: the dungeon's flag unknown, the first board posts the live key; the
        board the game answered with the absorption message is the last one."""
        start = 76  # turn 3162889, no message; then the absorbed board, then 3162895
        rows = drive(BOARDS[start:start + 4], prepare=_without_static_flag)
        self.assertEqual([row[0] for row in rows], [3162889, 3162889, 3162895, 3162895])
        self.assertEqual(rows[0][1:3], (LIVE_KEY, LIVE_REASON))
        self.assertEqual(_magic_rows(rows[1:]), [])
        self.assertEqual(rows[1][3], magic_absorption.RETURN_TRIGGER)


if __name__ == "__main__":
    unittest.main()
