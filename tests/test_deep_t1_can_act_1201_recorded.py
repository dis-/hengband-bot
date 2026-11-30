"""Which deep T1s can act: the one reading of t1_spell_range (coordinator 2026-12-01).

t1_spell_range (2026-11-30) read every 50F+ T1 shown on the floor visit and not shown now as able
to cast, those shown asleep included, for the rest of the floor.  The game lowers a sleeper's
counter only while the player is within its sensing radius (the race's ``vision``, ``aaf``) or
within 20 with its grid in view (monster-status.cpp:114-170), and wakes it otherwise only by a
hit, a shriek or the like; a sleeper casts nothing (monster-processor.cpp:198).  A T1 last shown
asleep is now read asleep while the player stays outside that region and no line may have woken
it; the danger of a cell sums the casts of the T1s that can act (``danger_at``).

Recorded:

* n1-c life-226 84F (tests/fixtures/n1c-226-death-1130, as tests/test_n1c_226_death_1130_recorded):
  the all-detect (4952394) showed グレート・ヘル・ワイアーム (race 1193, vision 30) asleep 38 cells
  off.  While the explore walked from 38 to 31 off it was held asleep and made no band; on 4952429,
  30 off (inside its sensing radius), its sleep no longer held and its band came back.  Live, it
  was awake 19 off on 4952501.
* n1-c life-227 84F 00:02 (tests/fixtures/deep-stuck-one-answer-1201.json.gz, ``stuck-0002``):
  蛇たちの父『イグ』 (race 814, vision 100) was last shown asleep 15 cells off: inside its sensing
  radius, so it can act and its band (255 cells) stays, and the board still reads the stuck
  escape's Recall.  The other two stuck boards' T1s were shown awake (87F クトゥルフの落とし子,
  90F 悪の魔術師『クリングゾール』).

DECLARED CONSTRUCTED:
* ``test_a_shriek_wakes_the_far_sleeper`` adds a stirring line (spells-sight.cpp:247) to the
  board 4952401 it asks;
* ``test_two_t1s_that_reach_the_hp_only_together`` raises the HP of the asked board (87F
  5911904) between one Cthulhu spawn's cast sum and two.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
from dataclasses import replace
import io
import unittest
from unittest import mock

from hengbot import destruction_use, monster_memory, t1_spell_range
from hengbot.model import game_distance
from tests import test_deep_stuck_one_answer_1201_recorded as stuck_1201
from tests import test_n1c_226_death_1130_recorded as death_226
from tests.test_n1c_226_death_1130_recorded import (
    DEATH_BOARD, LIVE_DEATH_STEP, WYRM_CELL, WYRM_INDEX, WYRM_RACE)

WYRM_KEY = (WYRM_INDEX, WYRM_RACE)
FAR_BOARD = 4952401  # 37 cells off
WOKEN_BOARD = 4952429  # 30 off: inside the wyrm's vision 30
AFTER_WOKEN = 4952433
STIRRING = "何かが突如興奮したような騒々しい音が遠くに聞こえた！"
YIG_RACE = 814


def _threat_keys(policy, board):
    return {(monster.index, monster.race_id) for monster, _total in t1_spell_range.threats(policy, board)}


class DeepT1CanActRecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        death_226.N1c226Death1130RecordedTest.setUpClass()
        stuck_1201.DeepStuckOneAnswerRecordedTest.setUpClass()

    def wyrm_floor(self, asked):
        # The recorded tests' own replays (their fixtures and declared constructions).
        helper = death_226.N1c226Death1130RecordedTest("test_the_step_into_the_awake_wyrms_range_is_not_taken")
        policy, board, decided = helper.replay(asked)
        self.addCleanup(helper.doCleanups)
        return policy, board, decided

    def ask(self, policy, board):
        with contextlib.redirect_stdout(io.StringIO()):
            return policy.choose_key(board)

    # ------------------------------------------------------------ 226: the far sleeper

    def test_inside_its_vision_the_sleeper_is_read_awake(self):
        policy, board, decided = self.wyrm_floor(AFTER_WOKEN)
        vision = policy._monrace_knowledge[WYRM_RACE].vision
        self.assertEqual(vision, 30)
        memory = monster_memory.entries(policy, board, monster_memory.DEEP_T1)
        self.assertFalse(memory[WYRM_KEY][0].asleep)
        _reason, _key, _cell, zone = decided[WOKEN_BOARD]
        self.assertTrue(any(game_distance(WYRM_CELL, cell) <= 12 for cell in zone))

    def test_the_held_sleeper_is_no_threat_and_the_woken_one_is(self):
        policy, board, _decided = self.wyrm_floor(FAR_BOARD)
        self.ask(policy, board)
        self.assertTrue(monster_memory.entries(policy, board, monster_memory.DEEP_T1)[WYRM_KEY][0].asleep)
        self.assertNotIn(WYRM_KEY, _threat_keys(policy, board))
        policy, board, _decided = self.wyrm_floor(WOKEN_BOARD)
        self.ask(policy, board)
        self.assertIn(WYRM_KEY, _threat_keys(policy, board))
        wyrm = next(monster for monster, _total in t1_spell_range.threats(policy, board)
                    if (monster.index, monster.race_id) == WYRM_KEY)
        self.assertEqual(t1_spell_range.cast_sum(policy, board, wyrm), 1088)

    def test_a_shriek_wakes_the_far_sleeper(self):
        policy, board, _decided = self.wyrm_floor(FAR_BOARD)
        board = replace(board, messages=(*board.messages, STIRRING))
        self.ask(policy, board)
        self.assertFalse(monster_memory.entries(policy, board, monster_memory.DEEP_T1)[WYRM_KEY][0].asleep)
        self.assertIn(WYRM_KEY, _threat_keys(policy, board))

    def test_the_death_board_still_keeps_off_the_awake_wyrm(self):
        policy, board, _decided = self.wyrm_floor(DEATH_BOARD)
        policy._explore_path = [LIVE_DEATH_STEP]
        key = self.ask(policy, board)
        self.assertNotEqual(key, "7")
        self.assertIn(WYRM_KEY, _threat_keys(policy, board))

    # ------------------------------------------------------------ 227: the stuck boards

    def test_the_sleeper_inside_its_vision_keeps_its_band(self):
        helper = stuck_1201.DeepStuckOneAnswerRecordedTest("test_the_record")
        self.addCleanup(helper.doCleanups)
        policy, decided, board = helper.replay("stuck-0002")
        yig = [monster for (_index, race), (monster, _turn)
               in monster_memory.entries(policy, board, monster_memory.DEEP_T1).items() if race == YIG_RACE]
        self.assertEqual(len(yig), 1)
        self.assertEqual(policy._monrace_knowledge[YIG_RACE].vision, 100)
        self.assertEqual(game_distance(yig[0].position, board.player.position), 15)
        self.assertFalse(yig[0].asleep)  # last shown asleep; inside its vision 100 it may wake
        self.assertGreaterEqual(len(t1_spell_range.zone(policy, board)), 200)
        self.assertEqual(decided[helper.target("stuck-0002")][0], "stuck:deep-recall")

    def test_two_t1s_that_reach_the_hp_only_together(self):
        helper = stuck_1201.DeepStuckOneAnswerRecordedTest("test_the_record")
        self.addCleanup(helper.doCleanups)
        policy, _decided, board = helper.replay("stuck-2346")
        found = t1_spell_range.threats(policy, board)
        self.assertEqual(len(found), 3)
        single = max(total for _monster, total in found)
        # DECLARED CONSTRUCTED: an HP one spawn's sum does not reach and two do.
        raised = replace(board, player=replace(board.player, hp=single + 1))
        with mock.patch.object(destruction_use, "means_in_hand", lambda *args: False):
            zone = t1_spell_range.zone(policy, raised)
            for cell in list(zone)[:50]:
                near = [monster for monster, _total in found
                        if game_distance(monster.position, cell) <= t1_spell_range.SPELL_RANGE]
                self.assertGreaterEqual(len(near), 2, cell)
            singles = [cell for cell in raised.grids
                       if cell != raised.player.position
                       and sum(game_distance(monster.position, cell) <= t1_spell_range.SPELL_RANGE
                               for monster, _total in found) == 1]
            self.assertTrue(singles)
            self.assertFalse(any(cell in zone for cell in singles))


if __name__ == "__main__":
    unittest.main()
