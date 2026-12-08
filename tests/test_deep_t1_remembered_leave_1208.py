"""A remembered, not-shown T1 far away no longer turns the verdict to LEAVE on the approach it
is only assumed to have made (deep_t1_verdict ``nearest_reading`` and ``_redetect``,
coordinator 2026-12-08).

n1-d life-004 (Magic-Eater, Angband 92-95F, bot-94cd9e79d, 40 minutes; evidence
jsonlog/incidents-ring-hunt-leave-1208/n1d004-leave-after-use-remembered.jsonl.gz): 175
*Destruction* uses, 61 of them followed by a ``LEAVE`` within 80 decisions; of those 61, 47 were
read only from remembered threatening T1s, 10 from one shown, 4 from none threatening.  The
remembered threatening T1s' recorded distances: <=13: 3, 14-18: 12, 19-30: 36, >30: 24 (median
25).  ``threatens_now`` read each as one cell nearer for every action since it was last shown,
whatever the board proved: the telepathy (MAX_PLAYER_SIGHT 20) that did not show a mind-having
one, or a detection cast since that did not show it.  Owner 2026-11-10 「積極的に*破壊*で消しにいく」
and its P1 (after the own *Destruction* the exploration goes on), owner 2026-12-08
「強敵を破壊で消したら探索を続行してよいルールにしたはずだが守られているか？」.

DECLARED CONSTRUCTED: the evidence rows carry no boards.  The board is n1-c life-228's recorded
86F board 39029897 (tests/fixtures/n1c-228-deep-pending-1203: a telepathic Magic-Eater with the
Rod of Detection absorbed, HP 1028, speed +23, Angband known not DARKNESS); the remembered T1 is
its shown 禁断の護り手 (race 746: spells, 558 a player turn, two actions a player turn) moved to the
evidence's median 25 cells and given another index, remembered 60 game turns before the board;
the verdict's other readings (known T1s, can act, the *Destruction* gates, no walk step) are
patched to the evidence's state: after the use, no use in reach and no safe walk.
"""
import tests  # noqa: F401 -- isolate live runtime files

import copy
from dataclasses import replace
import json
import lzma
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from hengbot import (ability_sources, deep_detection_rod, deep_t1_verdict, deep_teleport,
                     destruction_use, me_powers, monster_memory, t1_spell_range, threat_tiers)
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

DIRECTORY = Path(__file__).with_name("fixtures") / "n1c-228-deep-pending-1203"
BOARD_TURN = 39029897
GUARDIAN = 22         # 禁断の護り手's index on the board
REMEMBERED = 200      # the constructed remembered T1's index (none on the board)
SHADOW_NAME = "あやしい影"
EMPTY_MIND_RACE = 929  # EMPTY_MIND and WEIRD_MIND, spells, 952 a player turn (HP 1028)
ELAPSED = 60
PENDING_REASON = deep_t1_verdict.PREFIX + deep_t1_verdict.PENDING
LEAVE_REASON = deep_t1_verdict.PREFIX + "leave-no-safe-approach"


def _xz(name):
    return lzma.decompress((DIRECTORY / name).read_bytes()).decode("utf-8")


class DeepT1RememberedLeave1208Test(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.raw = next(board for board in map(json.loads, filter(str.strip, _xz("boards.jsonl.xz").splitlines()))
                       if board["turn"] == BOARD_TURN)
        cls.lists = json.loads(_xz("me-device-lists.json.xz"))

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.policy = _policy(Path(directory.name), self.monrace)
        self.board = parse_snapshot(copy.deepcopy(self.raw), self.monrace)
        self.policy.prime(self.board)
        self.policy._me_device_lists = {kind: (self.board.turn, tuple(rows))
                                        for kind, (_turn, rows) in self.lists.items()}
        me_powers.observe(self.policy, self.board)
        here = self.board.player.position
        guardian = monster_memory.shown_by_index(self.board)[GUARDIAN]
        self.monster = replace(guardian, index=REMEMBERED, position=Position(here.y, here.x - 25))

    def remember(self, monster, turn=None):
        self.monster = monster
        monster_memory.put(self.policy, self.board, monster_memory.DEEP_T1, {
            (monster.index, monster.race_id): (monster, BOARD_TURN - ELAPSED if turn is None else turn)})

    def verdict(self):
        """The verdict of the board with the remembered T1 the only known one, acting."""
        gates = (mock.patch.object(deep_t1_verdict, "in_scope", return_value=True),
                 mock.patch.object(t1_spell_range, "known_t1s", return_value=[self.monster]),
                 mock.patch.object(threat_tiers, "instant_death", return_value=mock.Mock(holds=False)),
                 mock.patch.object(t1_spell_range, "can_act", return_value=True),
                 mock.patch.object(destruction_use, "walk_spared_race", return_value=None),
                 mock.patch.object(destruction_use, "spares", return_value=False),
                 mock.patch.object(destruction_use, "approach_gates", return_value=True),
                 mock.patch.object(destruction_use, "in_sure_radius", return_value=False),
                 mock.patch.object(deep_teleport, "_walk_step", return_value=None))
        for gate in gates:
            gate.start()
            self.addCleanup(gate.stop)
        return deep_t1_verdict.verdict(self.policy, self.board)

    def no_telepathy(self):
        patch = mock.patch.object(ability_sources, "has_ability", return_value=False)
        patch.start()
        self.addCleanup(patch.stop)

    def zap_landed(self, position, turn):
        deep_detection_rod._memory(self.policy, self.board)["landed_at"] = [(position, turn)]

    def test_the_board(self):
        self.remember(self.monster)
        self.assertTrue(ability_sources.has_ability(self.board.player, "telepathy"))
        self.assertLess(t1_spell_range.cast_sum(self.policy, self.board, self.monster), self.board.player.hp)
        self.assertTrue(me_powers.detection_ready(self.policy, self.board))
        self.no_telepathy()
        nearest, bound = deep_t1_verdict.nearest_reading(self.policy, self.board, self.monster)
        self.assertEqual(bound, deep_t1_verdict.APPROACH)
        self.assertLessEqual(nearest, t1_spell_range.SPELL_RANGE)

    def test_out_of_the_telepathy_does_not_threaten(self):
        self.remember(self.monster)
        self.assertEqual(deep_t1_verdict.nearest_reading(self.policy, self.board, self.monster),
                         (deep_t1_verdict.TELEPATHY_RANGE + 1, deep_t1_verdict.TELEPATHY))
        found = self.verdict()
        self.assertEqual((found.kind, found.reason), (deep_t1_verdict.PENDING, PENDING_REASON))
        row = deep_t1_verdict.report(self.policy, self.board)["t1s"][0]
        self.assertEqual((row["nearest"], row["bound"], row["shown"], row["threatens"]),
                         (deep_t1_verdict.TELEPATHY_RANGE + 1, deep_t1_verdict.TELEPATHY, False, False))

    def test_a_shadower_keeps_the_assumed_approach(self):
        self.remember(replace(self.monster, name=SHADOW_NAME))
        self.assertEqual(deep_t1_verdict.nearest_reading(self.policy, self.board, self.monster)[1],
                         deep_t1_verdict.APPROACH)
        found = self.verdict()
        self.assertEqual((found.kind, found.reason), (deep_t1_verdict.PENDING, deep_t1_verdict.REDETECT_REASON))

    def test_an_empty_mind_keeps_the_assumed_approach(self):
        knowledge = self.monrace[EMPTY_MIND_RACE]
        self.assertIn("EMPTY_MIND", knowledge.flags)
        self.remember(replace(self.monster, race_id=EMPTY_MIND_RACE, name=knowledge.names[0]))
        self.assertEqual(deep_t1_verdict.nearest_reading(self.policy, self.board, self.monster)[1],
                         deep_t1_verdict.APPROACH)
        self.assertEqual(self.verdict().reason, deep_t1_verdict.REDETECT_REASON)

    def test_outside_a_detection_since_does_not_threaten(self):
        self.no_telepathy()
        self.remember(self.monster)
        self.zap_landed(self.board.player.position, BOARD_TURN)
        nearest, bound = deep_t1_verdict.nearest_reading(self.policy, self.board, self.monster)
        self.assertEqual(bound, deep_t1_verdict.DETECTION)
        self.assertGreater(nearest, t1_spell_range.SPELL_RANGE + 2)
        self.assertEqual(self.verdict().reason, PENDING_REASON)

    def test_a_detection_before_the_last_sighting_proves_nothing(self):
        self.no_telepathy()
        self.remember(self.monster)
        self.zap_landed(self.board.player.position, BOARD_TURN - ELAPSED - 1)
        self.assertEqual(deep_t1_verdict.nearest_reading(self.policy, self.board, self.monster)[1],
                         deep_t1_verdict.APPROACH)
        self.assertEqual(self.verdict().reason, deep_t1_verdict.REDETECT_REASON)

    def test_the_redetection_is_cast_before_the_leave(self):
        self.no_telepathy()
        self.remember(self.monster)
        self.assertEqual(self.verdict().reason, deep_t1_verdict.REDETECT_REASON)
        key = deep_t1_verdict.key(self.policy, self.board)
        self.assertIsNotNone(key)
        self.assertTrue(self.policy.last_reason.startswith(
            f"{me_powers.REASON}:{me_powers.DEEP_T1_REDETECT}:detect-all"), self.policy.last_reason)

    def test_one_redetection_a_sighting_then_the_leave(self):
        """A detection landed since the last sighting that did not bound it (cast far away): the
        board answered, the leave stands."""
        self.no_telepathy()
        self.remember(self.monster)
        far = self.board.player.position
        self.zap_landed(Position(far.y, far.x + 60), BOARD_TURN - ELAPSED // 2)
        self.assertEqual(deep_t1_verdict.nearest_reading(self.policy, self.board, self.monster)[1],
                         deep_t1_verdict.APPROACH)
        found = self.verdict()
        self.assertEqual((found.kind, found.reason), (deep_t1_verdict.LEAVE, LEAVE_REASON))

    def test_no_detection_means_leaves(self):
        self.no_telepathy()
        self.remember(self.monster)
        with mock.patch.object(me_powers, "detection_ready", return_value=False), \
                mock.patch.object(deep_detection_rod, "zap_ready", return_value=False):
            found = self.verdict()
        self.assertEqual((found.kind, found.reason), (deep_t1_verdict.LEAVE, LEAVE_REASON))

    def test_casts_reaching_the_hp_leave_without_a_redetection(self):
        self.no_telepathy()
        self.remember(self.monster)
        with mock.patch.object(t1_spell_range, "cast_sum", return_value=self.board.player.hp):
            found = self.verdict()
        self.assertEqual((found.kind, found.reason), (deep_t1_verdict.LEAVE, LEAVE_REASON))

    def test_a_shown_t1_leaves_without_a_redetection(self):
        self.no_telepathy()
        self.monster = monster_memory.shown_by_index(self.board)[GUARDIAN]
        found = self.verdict()
        self.assertEqual((found.kind, found.reason), (deep_t1_verdict.LEAVE, LEAVE_REASON))


if __name__ == "__main__":
    unittest.main()
