"""The cover step from a faster summoner starts with the escape's Speed (n1-c life-248, 1223).

Recorded (鉄獄 66F, the Magic-Eater, HP 789/789, speed +0, absorbed Speed 26 charges at 95%;
tests/extract_n1c_248_cover_step_haste_1223_fixture.py), an angel pit awake after a *Destruction*:

- 4357616 (decision 46850): プラネター (race 942, speed +20, melee, a summoner) awake in view two cells
  off, T2 with its drops worth the kill: 'summoner:retreat' '3', the step toward cover, unhasted.
- 4357628 (46851, HP 587, slightly stunned): three angels in reach, Word of Recall read
  ('deep-teleport:recall').
- 4357643 (46852, HP 192): 'emergency:teleport'; the character died at the landing.

Why unhasted: the retreat's Speed dose (policy_combat ``_flee_sustain_key``: at a retreat's start
against a melee monster at least as fast; owner 2026-11-10 「接敵してしまったらまず加速」) asks policy
``_escape_action_selected`` whether the decided action is a retreat, and that list held the flee step,
the status retreat and the reposition but not the cover step.

DECLARED CONSTRUCTED: a fresh production policy primed with the window's first board (4357482), with
the absorbed-power lists of the death capture's policy state; each decision is completed with the
live key, and the next board carries the live reason as the completed operation's owner.  The three
last decisions replay as live without the fix.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import io
import json
import lzma
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy import HengbotPolicy
from tests.support.recorded import EDIT, _policy

DIRECTORY = Path(__file__).with_name("fixtures") / "n1c-248-cover-step-haste-1223"
COVER, RECALL, TELEPORT = 46850, 46851, 46852
PLANETAR = 942
LIVE = {
    COVER: ("summoner:retreat", "3"),
    RECALL: ("deep-teleport:recall", "rh"),
    TELEPORT: ("emergency:teleport", "rg"),
}
SPEED = ("emergency:quaff-speed:absorbed-power", "mAw")


def _xz(name):
    return lzma.decompress((DIRECTORY / name).read_bytes()).decode("utf-8")


class N1c248CoverStepHasteRecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards.jsonl.xz").splitlines() if line.strip()]
        cls.live = json.loads(_xz("live-decisions.json.xz"))
        cls.lists = json.loads(_xz("me-device-lists.json.xz"))

    def replay(self):
        """{decision sequence: (reason, key)} of the window."""
        with TemporaryDirectory() as directory:
            policy = _policy(Path(directory), self.monrace)
            start = parse_snapshot(copy.deepcopy(self.boards[0]), self.monrace)
            policy.prime(start)
            policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
            policy._me_device_lists = {kind: (start.turn, tuple(dict(row) for row in found))
                                       for kind, (_turn, found) in self.lists.items()}
            decided, previous = {}, None
            for count, (raw, (sequence, _turn, reason, live_key)) in enumerate(zip(self.boards, self.live)):
                # TEST_FAKERY_LINT_ALLOW: recorded-mutated: only the client's completed-operation fields (the live reason of the board before) are added; the game board is as recorded
                raw = copy.deepcopy(raw)
                if previous is not None:
                    raw["_completed_operation_sequence"] = count
                    raw["_completed_operation_owner"] = previous
                board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
                with contextlib.redirect_stdout(io.StringIO()):
                    key = policy.choose_key(board)
                decided[sequence] = (policy.last_reason, key)
                policy.confirm_key_posted(live_key)
                previous = reason
            return decided

    def test_the_record(self):
        recorded = {sequence: (reason, key) for sequence, _turn, reason, key in self.live}
        self.assertEqual({sequence: recorded[sequence] for sequence in LIVE}, LIVE)
        board = self.boards[[row[0] for row in self.live].index(COVER)]
        player = board["player"]
        self.assertEqual((player["hp"], player["max_hp"], player["speed"]), (789, 789, 110))
        planetar, = (monster for monster in parse_snapshot(copy.deepcopy(board), self.monrace).visible_monsters
                     if monster.race_id == PLANETAR)
        self.assertEqual((planetar.asleep, planetar.speed), (False, 130))

    def test_the_cover_step_starts_with_speed(self):
        decided = self.replay()
        self.assertEqual(decided[COVER], SPEED)
        self.assertEqual(decided[TELEPORT], LIVE[TELEPORT])

    def test_revert_walks_unhasted(self):
        selected = HengbotPolicy._escape_action_selected

        def without(policy):
            return policy.last_reason != "summoner:retreat" and selected(policy)

        with mock.patch.object(HengbotPolicy, "_escape_action_selected", without):
            decided = self.replay()
        self.assertEqual({sequence: decided[sequence] for sequence in LIVE}, LIVE)


if __name__ == "__main__":
    unittest.main()
