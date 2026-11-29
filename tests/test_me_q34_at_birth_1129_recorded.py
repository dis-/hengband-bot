"""A freshly born Magic-Eater meets Q34's offence by its absorbed Magic Missile (owner 2026-11-29).

Owner 2026-11-29 (verbatim): 「魔道具術師は開始直後にマジックミサイルを取り込むだけでQ34をクリアできる。
後回しにする理由は薄い。」  n1-b life-421 (Klackon Magic-Eater, CL1, HP 58) measured its blows at
2.88 per 10 game turns against the Magic-Eater's 3.5 row, the Q34-first opening released it and
Q34 waited (life-424: CL15).  QUEST_34's ``absorbed_attack`` row (quest_absorbed_attack) counts
the absorbed attack's expected damage against the Killer bee while 4 or more of its uses are held.

Recorded (tests/extract_me_q34_at_birth_1129_fixture.py, ``me-q34-at-birth-1129``): the birth board
(turn 1) and the board after the opening's purchases (turn 849, 20 lit torches), decided through
``choose_key`` by a fresh production policy.

DECLARED CONSTRUCTED: the absorbed list (the snapshot log does not carry it; the live bot absorbed
the birth outfit's Wand of Magic Missile on its first town decision, ``magic-eater:absorb``): one
absorbed Magic Missile row of 12 charges (the wand holds 9-17), or of 3 for the short case.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot.me_device_attacks import observe_lists
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.quest_opening_readiness import RELEASED
from tests.support.recorded import EDIT, _policy
from tests.test_me_device_attacks import power_list, row

FIXTURE = Path(__file__).with_name("fixtures") / "me-q34-at-birth-1129.jsonl.xz"
BIRTH, STOCKED = 1, 849
MISSILE = "マジック・ミサイル"


class MeQ34AtBirth1129RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        lines = lzma.decompress(FIXTURE.read_bytes()).decode("utf-8").splitlines()
        cls.raws = {raw["turn"]: raw for raw in map(json.loads, filter(None, lines))}
        cls.scratch = TemporaryDirectory()
        cls.count = 0

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def policy(self, charges):
        type(self).count += 1
        directory = Path(self.scratch.name) / str(self.count)
        directory.mkdir()
        policy = _policy(directory, self.monrace)
        birth = self.raws[BIRTH]
        policy.prime(parse_snapshot(copy.deepcopy(birth), self.monrace))
        policy._skill_exp_cache = (0, 0, birth["player"]["level"], policy._town_visit_epoch)
        listed = dict(copy.deepcopy(birth), turn=0, _magic_eater_power_list=power_list(
            "wand", row(MISSILE, 5, current=charges, count=1)))
        observe_lists(policy, parse_snapshot(listed, self.monrace))
        return policy

    def decide(self, policy, turn):
        board = policy.with_known_skill_exp(parse_snapshot(copy.deepcopy(self.raws[turn]), self.monrace))
        with contextlib.redirect_stdout(io.StringIO()):
            key = policy.choose_key(board)
        return key, policy.last_reason, board

    def test_the_stocked_birth_board_requests_q34(self):
        policy = self.policy(12)
        for turn in (BIRTH, STOCKED):
            key, reason, board = self.decide(policy, turn)
            self.assertIsNone(getattr(policy, RELEASED, None), (turn, reason))
            self.assertTrue(policy._opening_q34_active(board), turn)
        self.assertEqual(reason, "fixedquest:request:approach", key)
        self.assertTrue(policy._evaluate_fixed_quest_readiness(board, 34, require_target_town=True))
        force = policy._fixed_quest_readiness["strategy_force"]
        self.assertGreaterEqual(force["dps"]["measured"], force["dps"]["required"])
        self.assertLess(force["melee_dps"], force["dps"]["required"])   # the blows alone: 2.88

    def test_short_absorbed_uses_leave_the_blows_alone_measured(self):
        policy = self.policy(3)
        _key, reason, board = self.decide(policy, STOCKED)
        self.assertNotEqual(reason, "fixedquest:request:approach")
        self.assertFalse(policy._evaluate_fixed_quest_readiness(board, 34, require_target_town=True))
        dps = policy._fixed_quest_readiness["strategy_force"]["dps"]
        self.assertLess(dps["measured"], dps["required"])


if __name__ == "__main__":
    unittest.main()
