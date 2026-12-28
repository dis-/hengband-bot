"""Beside a hostile the bow answers when it is worth more than the blow (n1-b life-472, 2026-12-25).

Recorded (tests/extract_adjacent_bow_1225_fixture.py):

* the stop board of ``stall:melee`` 09:59 (n1-b life-472, Warrior-Mage Lv33, dungeon 14 32F): two
  swords at the 5% floor of the hit chance, arrows in the pack, 92 decisions of ``melee`` before it;
* two boards of melee characters whose blow is the stronger answer with rounds in the pack: n1-a
  life-525 (Warrior Lv40, 49F, 大バシリスク) and life-546 (Rogue Lv46, 58F, ショゴス).

DECLARED RECONSTRUCTED: each board is decided by the policy restored from n1-b life-472's 09:50 town
checkpoint (the dives' own states are not captured), open-loop.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import attack_expectation, me_ranged_first
from hengbot.model import parse_snapshot
from support.town_arrival_fixture import load

FIXTURES = Path(__file__).with_name("fixtures")
TOWN = FIXTURES / "n1b-472-dual-swap-1225"
BOARDS = FIXTURES / "adjacent-bow-1225.json.xz"   # {"stop": board, "melee": [board, board]}


class AdjacentBowRecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.boards = json.loads(lzma.decompress(BOARDS.read_bytes()))

    def policy(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        return load(TOWN, Path(scratch.name))[0]

    def decide(self, raw):
        """The answer to ``raw`` once the restored policy has read its spell list (a screen read that
        takes no game time and is its first decision in the dungeon)."""
        policy = self.policy()
        board = parse_snapshot(raw, policy._monrace_knowledge)
        with contextlib.redirect_stdout(io.StringIO()):
            policy.choose_key(board)
            self.assertEqual(policy.last_reason, "periodic:realm-spells")
            key = policy.choose_key(board)
        return policy, board, key

    def beside(self, board):
        here = board.player.position
        return [monster for monster in board.visible_monsters
                if monster.hostile and here.distance_to(monster.position) == 1]

    @staticmethod
    def drained(raw):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the stop board without mana
        raw = dict(raw)
        raw["player"] = {**raw["player"], "mp": 0}
        return raw

    def test_the_stalled_blows_become_ranged_answers(self):
        """Its attack spell (realm_attack_spells, 2026-12-28); without mana, the shot."""
        for raw, reason in ((self.boards["stop"], "ranged:realm-spell:mana-burst"),
                            (self.drained(self.boards["stop"]), "ranged:fire")):
            policy, board, key = self.decide(raw)
            (target,) = self.beside(board)
            arrows = policy._matching_ammo(board)
            shot = attack_expectation.launcher_shot(policy, board, target, arrows)
            blow = attack_expectation.melee(policy, board, target)
            self.assertGreater(shot, 5 * blow)
            self.assertEqual(policy.last_reason, reason)
            self.assertEqual(key[-1], policy._direction_key(board.player.position, target.position))

    def test_without_arrows_and_mana_the_blow_goes_on(self):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the stop board with its ammunition removed
        raw = self.drained(self.boards["stop"])
        raw["inventory"] = [item for item in raw["inventory"] if item["tval"] not in (16, 17, 18)]
        policy, _board, key = self.decide(raw)
        self.assertEqual((len(key), policy.last_reason), (1, "melee"))

    def test_a_shot_that_cannot_be_aimed_leaves_the_blow(self):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the stop board, the player blind
        raw = dict(self.boards["stop"])
        raw["player"] = {**raw["player"], "status": {**raw["player"]["status"], "blind": True}}
        policy = self.policy()
        board = parse_snapshot(raw, policy._monrace_knowledge)
        self.assertTrue(board.player.blind)
        (target,) = self.beside(board)
        self.assertIsNone(me_ranged_first.adjacent_shot(policy, board, target, "5"))
        self.assertIsNone(me_ranged_first.attack_key(policy, board, target))

    def test_a_stronger_blow_stays_a_blow(self):
        for raw in self.boards["melee"]:
            policy = self.policy()
            board = parse_snapshot(raw, policy._monrace_knowledge)
            target = policy._weakest(self.beside(board))
            shot = me_ranged_first._shot_option(policy, board, target, "5")
            self.assertGreater(shot[0], 50)   # the launcher could answer
            self.assertGreater(attack_expectation.melee(policy, board, target), shot[0])
            self.assertIsNone(me_ranged_first.attack_key(policy, board, target))

    def test_the_kill_estimates_do_not_count_the_rounds(self):
        policy = self.policy()
        board = parse_snapshot(self.boards["stop"], policy._monrace_knowledge)
        (target,) = self.beside(board)
        self.assertEqual(me_ranged_first.best_expected(policy, board, target),
                         attack_expectation.melee(policy, board, target))


if __name__ == "__main__":
    unittest.main()
