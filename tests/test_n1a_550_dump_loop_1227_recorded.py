"""A dump refused at a board is not asked for again at that board (n1-a life-550, 2026-12-27).

Back from Angband 99F (Amberite Chaos Warrior Lv50) with two worn pieces forgotten -- a glimpse of
Igolonak (turn 24933159, 「あまりの恐怖に全てのことを忘れてしまった！」) left スピードの指輪 and
知能のアミュレット {未鑑定} -- every character dump was refused as ``equipment-stat-modifiers-unknown``.
The finale's check step (finale_prep ``_check_calibration``) asked its owner for the calibration on
every decision and ``_calibration_acquisition`` asked for a new dump each time: rows 12-24 choose the
dump at game turn 24958278 in place of the walk to the Home, whose staff of Identify identifies both
pieces, until row 24 is loop-detected (14:22:29, build bot-ae09d16e7).

Recorded: tests/fixtures/n1a-550-dump-loop-1227 (tests/extract_n1a_550_dump_loop_1227_fixture.py):
the arrival policy, the visit's 25 rows and the sheet the game wrote last.  Rows 0-8 decide as
recorded; the dump of row 9 was asked on row 7's board, unchanged since the refusal read on row 6.

DECLARED CONSTRUCTED:
* the game writes the sheet while it handles the posted macro; the test writes the recorded one (a
  fresh mtime) at that point;
* the recorded ``_periodic_dump_requested`` latch is left out past row 0: no timer of the CLI was due
  in the visit (row 0 records it unset), so each later one is the recorded policy's own request;
* past row 9 the visit is simulated (tests/support/town_visit_sim) on that row's board, with the
  store pages and the Home list last shown; the staff of Identify gives a worn piece the row the
  board showed before the glimpse, and the sheet then names it so; a pack wand it reads holds 10 charges.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import json
import lzma
import os
import re
import time
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import finale_prep, warrior_optimization
from hengbot.cli import _consume_response_sequence
from hengbot.latch_onset_capture import checkpoint_bytes, restore_checkpoint_bytes
from hengbot.model import parse_snapshot
from hengbot.policy import HengbotPolicy
from hengbot.policy_calibration import ANSWERED, CalibrationMixin
from hengbot.policy_constants import CHARACTER_DUMP_MACRO, EQUIPMENT_SLOT_KEY
from hengbot.town_arrival_checkpoint import SIDECAR_DIRECTORY
from hengbot.warrior_optimization import load_character_calibration
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import TownVisit, post

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-dump-loop-1227"
REFUSAL = "equipment-stat-modifiers-unknown"
DUMP = "periodic:character-dump"
FIRST_DUMP_ROW, REFUSED_ROW, REPEATED_ROW, ROWS = 5, 6, 9, 25
CAPS = (("CLOSURE_TIME_CAP_SECONDS", 6.0), ("FINALE_SEARCH_SECONDS", 2.0))


def unpacked(name):
    return lzma.decompress((FIXTURE / name).read_bytes())


SHEET = unpacked("bot_rogue2.txt.xz")
SHOWN = json.loads(unpacked("pages.json.xz"))


def write_sheet(policy, raw=SHEET):
    """The game's dump file, written now (DECLARED CONSTRUCTED)."""
    path, now = Path(policy._character_dump_path), time.time_ns()
    path.write_bytes(raw)
    os.utime(path, ns=(now, now))


def replay(root, until=ROWS):
    """Decide the recorded rows until the first that differs:
    (policy, driver, journal, [(recorded, decided, unavailable reason)], board)."""
    driver = cli_driver(root)
    policy, journal, steps = load(FIXTURE, root, driver=driver)
    rows, board = [], None
    for recorded, supply in steps[:until]:
        own = policy._periodic_dump_requested
        board = supply()
        if recorded["row"]:
            policy._periodic_dump_requested = own
        with contextlib.redirect_stdout(io.StringIO()):
            key = driver(policy, board, policy.choose_key(board))
        rows.append(((recorded["key"], recorded["reason"]), (key, policy.last_reason),
                     policy._calibration_unavailable_reason))
        if rows[-1][0] != rows[-1][1]:
            break
        post(policy, key)
        if key == CHARACTER_DUMP_MACRO:
            write_sheet(policy)
    return policy, driver, journal, rows, board


class Visit(TownVisit):
    """The simulated visit with the staff's worn target and the dump answered (module docstring)."""

    def __init__(self, *args, known, character, **kwargs):
        super().__init__(*args, **kwargs)
        self.known, self.character, self.dumps = known, character, []

    def decide(self):
        """``TownVisit.decide`` with the policy's own dump request kept (the sim clears it)."""
        policy = self.policy
        policy._periodic_save_requested = False
        board = policy.with_known_skill_exp(
            parse_snapshot(copy.deepcopy(self.raw), policy._monrace_knowledge))
        policy.observe_store_screen(board.store is not None)
        self.driver.visit_before = copy.copy(policy._store_visit)
        with contextlib.redirect_stdout(io.StringIO()):
            key = self.driver(policy, board, policy.choose_key(board))
        self.rows.append((key, policy.last_reason))
        self.board = board
        return board, key

    def reply(self, key):
        staff = re.fullmatch(r"u([a-zA-Z])(/[a-l]|[a-zA-Z])", key)
        if staff is None:
            return super().reply(key)
        following = copy.deepcopy(self.raw)
        following["turn"] += 10
        self._quiet(following)
        used = self._pack_item(following, staff.group(1))
        used["charges"] -= 1
        used["name"] = re.sub(r"\d+回分", f"{used['charges']}回分", used["name"])
        target = staff.group(2)
        if len(target) == 1:
            item = self._pack_item(following, target)
            item.update({"ac": 0, "to_a": 0, "to_d": 0, "to_h": 0, "damage_dice": {"num": 0, "sides": 0},
                         "is_artifact": False, "is_broken": False, "is_cursed": False, "is_ego": False,
                         "known_flags": [], "known": True, "charging": False, "charges": 10, "pval": 10})
            self.events.append(("identify", item["name"]))
            return following
        slot = next(name for name, letter in EQUIPMENT_SLOT_KEY.items() if letter == target[1])
        index = next(i for i, item in enumerate(following["equipment"]) if item["slot"] == slot)
        self.events.append(("identify", following["equipment"][index]["name"]))
        following["equipment"][index] = copy.deepcopy(self.known[slot])
        return following

    def sheet(self):
        text = SHEET.decode("utf-8")
        for slot, item in self.known.items():
            worn = next(each for each in self.raw["equipment"] if each["slot"] == slot)
            text = re.sub(rf"(?m)^{EQUIPMENT_SLOT_KEY[slot]}\) .*?(\r?)$",
                          lambda found: f"{EQUIPMENT_SLOT_KEY[slot]}) {worn['name']}{found.group(1)}", text)
        return text.encode("utf-8")

    def step(self):
        """One decision and its answer; its reason."""
        policy = self.policy
        _board, key = self.decide()
        reason = policy.last_reason
        if not key:
            return reason
        following = self.reply(key)
        post(policy, key)
        self.raw = following
        if key.startswith("~9"):
            self.consume_home_answer()
        if key.startswith("~f"):
            self.consume_skill_answer()
        if key == CHARACTER_DUMP_MACRO:
            self.dumps.append(len(self.rows))
            write_sheet(policy, self.sheet())
            line = dict(self.character, turn=self.raw["turn"])
            line["sequence"] = (policy._character_response_sequence or 0) + 1
            _consume_response_sequence([json.dumps(line, ensure_ascii=False) + "\n"], policy,
                                       lambda _key: True, policy._monrace_knowledge,
                                       parse_snapshots=False, knowledge_ledger_path=self.ledger)
        return reason


def simulated(policy, driver, journal, root):
    """The visit from row 9's board on."""
    character = next(json.loads(line) for line in journal[REFUSED_ROW]["inputs"]
                     if "character" in json.loads(line))
    return Visit(policy, json.loads(journal[REPEATED_ROW]["line"]), pages=SHOWN["pages"],
                 shelf=SHOWN["home"]["knowledge"]["items"], home_answer=SHOWN["home"], driver=driver,
                 scratch=root, known=SHOWN["known"], character=character)


class DumpLoop550Test(unittest.TestCase):
    def setUp(self):
        holder = TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(holder.cleanup)
        self.root = Path(holder.name)
        for name, value in CAPS:
            patcher = mock.patch.object(warrior_optimization, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_the_refused_board_is_not_dumped_again(self):
        policy, _driver, journal, rows, board = replay(self.root)
        self.assertEqual([row["reason"] for row in journal].count(DUMP), 15)
        self.assertEqual(len(rows), REPEATED_ROW + 1)
        self.assertEqual(rows[FIRST_DUMP_ROW][1], (CHARACTER_DUMP_MACRO, DUMP))
        self.assertEqual(rows[REFUSED_ROW][2], REFUSAL)
        recorded, decided, _reason = rows[REPEATED_ROW]
        self.assertEqual(recorded, (CHARACTER_DUMP_MACRO, DUMP))
        self.assertNotEqual(decided, recorded)
        self.assertEqual({item.name for item in board.equipment if not item.known},
                         {"スピードの指輪 {未鑑定}", "知能のアミュレット {未鑑定}"})
        # The reader gets the refusal by name and the phase waits for the town's work.
        self.assertEqual(policy._calibration_acquisition(board), ANSWERED + REFUSAL)
        self.assertFalse(policy._periodic_dump_requested)
        self.assertEqual(finale_prep.phase(policy).step, finale_prep.CHECK)

    def test_the_town_identifies_the_pieces_and_then_one_dump_calibrates(self):
        policy, driver, journal, _rows, _board = replay(self.root, REPEATED_ROW)
        visit = simulated(policy, driver, journal, self.root)
        for _ in range(60):
            visit.step()
            if policy._character_calibration is not None:
                break
        self.assertIsNotNone(policy._character_calibration,
                             (policy._calibration_unavailable_reason, visit.rows[-12:]))
        self.assertEqual([event for event in visit.events if event[0] == "identify"][:2],
                         [("identify", "スピードの指輪 {未鑑定}"), ("identify", "知能のアミュレット {未鑑定}")])
        self.assertLessEqual(len(visit.dumps), 2, visit.rows)
        self.assertIsNone(finale_prep.phase(policy).stopped)
        # An accepted dump is this board's answer as a refused one is.
        self.assertTrue(policy._calibration_dump_answered(visit.board))

    def test_without_the_bound_the_recorded_loop_returns(self):
        """Revert proof of the request's bound: every row decides as recorded."""
        with mock.patch.object(CalibrationMixin, "_calibration_dump_answered", lambda self, board: False):
            _policy, _driver, _journal, rows, _board = replay(self.root)
        self.assertEqual([row[0] for row in rows], [row[1] for row in rows])
        self.assertEqual(len(rows), ROWS)

    def test_a_calibration_dropped_on_the_answered_board_asks_for_no_dump(self):
        """The calibration's own invalidation reads the same bound: the arrival's calibration (its
        INT and WIS undrained) does not describe row 9's board, whose dump is already read; once
        the board changes the dump is asked and the old answer is spent."""
        policy, _driver, _journal, _rows, _board = replay(self.root, REPEATED_ROW)
        _policy, _journal, steps = load(FIXTURE, self.root / "again")
        board = steps[REPEATED_ROW][1]()
        stale = load_character_calibration(
            self.root / "town-arrival" / SIDECAR_DIRECTORY / "_character_calibration_path")
        policy._calibration_observed_equipment = tuple(board.equipment)
        policy._character_calibration, policy._periodic_dump_requested = stale, False
        self.assertIsNone(policy._validated_character_calibration(board))
        self.assertEqual(policy._calibration_unavailable_reason, "visible-stat-key")
        self.assertFalse(policy._periodic_dump_requested)
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: row 9's board with another maximum HP
        changed = replace(board, player=replace(board.player, max_hp=board.player.max_hp - 1))
        policy._character_calibration = stale
        self.assertIsNone(policy._validated_character_calibration(changed))
        self.assertTrue(policy._periodic_dump_requested)
        self.assertIsNone(policy._calibration_answered_board)

    def test_a_restarted_process_asks_once_more(self):
        """The dump's calibration is dropped with its process, so its answer is too."""
        policy, _driver, _journal, _rows, _board = replay(self.root, REPEATED_ROW)
        self.assertIsNotNone(policy._calibration_answered_board)
        restored = restore_checkpoint_bytes(HengbotPolicy, checkpoint_bytes(policy))
        self.assertIsNone(restored._calibration_answered_board)

    def test_the_step_limit_logs_the_calibrations_reason(self):
        policy, _driver, _journal, _rows, board = replay(self.root, REPEATED_ROW)
        held = finale_prep.phase(policy)
        held.since = policy._decision_sequence - finale_prep.STEP_LIMIT[finale_prep.CHECK] - 1
        finale_prep.observe(policy, board, {})
        self.assertEqual(held.stopped, "check:step-limit")
        self.assertIn((finale_prep.CHECK, f"calibration:{REFUSAL}"),
                      [row[1:] for row in finale_prep.describe(policy)["log"]])


if __name__ == "__main__":
    unittest.main()
