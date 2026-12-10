"""The ESP-threat rest rule tiers only the sensed monsters that can end the rest (n1-b life-444, 1210).

Recorded (the Mind Flayer Magic-Eater, telepathy from Lv30; extract_n1b_444_esp_quiet_rest_1210_fixtures.py).
On a board where the HP wants a rest (below REST_TARGET_HP_RATIO, nothing hostile in view), awake
monsters known only by telepathy made the ESP-threat tier strong without a feasible fight, and the
rest was replaced by the leave (policy_combat ``_esp_threat_rest_key``): recorded
``esp-threat:leave-recall``.

The game ends a rest on a sensed monster's move only for a race never killed (``disturb_unknown``),
one of the player's level or above killed before (``disturb_high``), or one in the player's view
and line (``disturb_near``) (monster-floor/monster-move.cpp:457-463; rest_disturbance).  Coordinator
2026-12-10 (owner request 2026-12-10, the slow dives of the Mind Flayer): on floors shallower than 50F the others do not interrupt
the rest, so they are not tiered and the rest is taken.

- tests/fixtures/n1b-444-esp-quiet-rest-1210.jsonl.gz (Angband 35F, 10 boards to 6145933,
  14:16:24): HP 223/353, two awake アポトキシン・コボルド (level 24, printed: killed before) 14-15
  off with no line to the player.  Now the rest's own rungs answer (the absorbed Detect Evil before
  the rest); with every sensed monster read as ending the rest (the old rule) the Recall is read.
- tests/fixtures/n1b-444-esp-unknown-leave-1210.jsonl.gz (Angband 30F, 10 boards to 5394714, Lv33,
  HP 190/339; a Recall read, whose decision rows are rotated away): an awake サイクロプス, a race never
  killed (no printed level), 17 off.  It still ends the rest (``disturb_unknown``), so the strong
  tier still leaves.

DECLARED RECONSTRUCTED: the absorbed power lists are the 14:36:58 town-arrival checkpoint's
(tests/fixtures/n1b-444-me-lists-6212681-1210.json), shown before the first board.
"""
import tests  # noqa: F401 -- isolate live runtime files

import copy
import dataclasses
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from hengbot import rest_disturbance
from hengbot.me_device_attacks import observe_lists
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURES = Path(__file__).with_name("fixtures")
LISTS = FIXTURES / "n1b-444-me-lists-6212681-1210.json"
QUIET = FIXTURES / "n1b-444-esp-quiet-rest-1210.jsonl.gz"
LEAVE = FIXTURES / "n1b-444-esp-unknown-leave-1210.jsonl.gz"
QUIET_TURN = 6145933
KOBOLD = "アポトキシン・コボルド"


def _boards(path):
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


class EspQuietRestRecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.lists = json.loads(LISTS.read_text(encoding="utf-8"))["lists"]

    def drive(self, boards):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        first = parse_snapshot(copy.deepcopy(boards[0]), self.monrace)
        policy.prime(first)
        policy._skill_exp_cache = (0, 0, first.player.level, policy._town_visit_epoch)
        for kind in ("staff", "wand", "rod"):
            listed = dict(copy.deepcopy(boards[0]), turn=boards[0]["turn"] - 1,
                          _magic_eater_power_list={"kind": kind, "rows": copy.deepcopy(self.lists[kind])})
            observe_lists(policy, parse_snapshot(listed, self.monrace))
        previous = key = board = None
        for raw in boards:
            raw = copy.deepcopy(raw)
            if previous is not None:
                raw["_completed_operation_owner"] = previous
            board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
            key = policy.choose_key(board)
            if board.turn == boards[-1]["turn"]:
                break
            if key:
                policy.confirm_key_posted(key)
            previous = policy.last_reason if key else None
        return policy, board, key

    def test_known_races_below_the_level_out_of_line_take_the_rest(self):
        policy, board, key = self.drive(_boards(QUIET))
        self.assertEqual(board.turn, QUIET_TURN)
        self.assertEqual((board.player.hp, board.player.max_hp), (223, 353))
        awake = [m for m in board.detected_monsters if m.hostile and not m.asleep]
        self.assertEqual(sorted(m.name for m in awake), [KOBOLD, KOBOLD])
        self.assertTrue(all(m.displayed_level == 24 for m in awake))
        self.assertFalse(any(rest_disturbance.ends_rest(policy, board, m) for m in awake))
        # Recorded: esp-threat:leave-recall.  Now nothing is tiered and the rest's rungs answer.
        self.assertIsNone(policy._esp_threat_assessment)
        self.assertEqual((key, policy.last_reason), ("mAp", "me-power:before-rest:detect-evil"))

    def test_the_old_reading_reads_the_recall(self):
        # Every sensed monster read as ending the rest (the rule before 2026-12-10).
        with mock.patch.object(rest_disturbance, "ends_rest", lambda *_: True):
            policy, _, key = self.drive(_boards(QUIET))
        self.assertEqual(policy.last_reason, "esp-threat:leave-recall")
        self.assertEqual(policy._esp_threat_assessment["tier"], "strong")
        self.assertEqual(policy._esp_threat_assessment["action"], "leave")

    def test_races_never_killed_still_leave(self):
        policy, board, key = self.drive(_boards(LEAVE))
        self.assertEqual(policy.last_reason, "esp-threat:leave-recall")
        self.assertEqual(policy._esp_threat_assessment["action"], "leave")
        tiered = {index for index, _, _ in policy._esp_threat_assessment["monsters"]}
        unknown = [m for m in board.detected_monsters if m.index in tiered and m.displayed_level is None]
        self.assertTrue(unknown)

    def test_the_disturbance_readings(self):
        policy, board, _ = self.drive(_boards(QUIET))
        kobold = next(m for m in board.detected_monsters if m.name == KOBOLD and not m.asleep)
        self.assertFalse(rest_disturbance.ends_rest(policy, board, kobold))
        # disturb_unknown: a race never killed prints no level.
        self.assertTrue(rest_disturbance.ends_rest(
            policy, board, dataclasses.replace(kobold, displayed_level=None)))
        # disturb_high: killed before and of the player's level or above.
        self.assertTrue(rest_disturbance.ends_rest(
            policy, board, dataclasses.replace(kobold, displayed_level=board.player.level)))
        self.assertFalse(rest_disturbance.ends_rest(
            policy, board, dataclasses.replace(kobold, displayed_level=board.player.level - 1)))
        # 50F+ keeps the reading before 2026-12-10: every sensed hostile is tiered.
        deep = dataclasses.replace(board, floor_key=(board.floor_key[0], 50, board.floor_key[2]))
        self.assertTrue(rest_disturbance.ends_rest(policy, deep, kobold))


if __name__ == "__main__":
    unittest.main()
