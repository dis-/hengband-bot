"""Every race that hides the real one is read as the worst candidate at every depth (hidden_race).

The table check of n1-b life-424's class of fault: for each race of lib/edit/MonraceDefinitions.jsonc
whose flags carry the KAGE flag, at every depth 0-127, ``model.parse_snapshot`` (the one place a
monster's race is read) gives the visible and the detected monster a race that hides nothing, is a
candidate of the depth, and ranks at least as high as every candidate; every other race is read as
itself.  The board is the death board of the recorded test (tests/fixtures/n1b-424-kage-death-1201).
"""
import tests  # noqa: F401 -- isolate live runtime files

import copy
import json
import lzma
from pathlib import Path
import unittest

from hengbot import hidden_race
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-424-kage-death-1201"
DEPTHS = range(0, hidden_race.MAX_LEVEL + 1)


def _death_board():
    text = lzma.decompress((FIXTURE / "boards-88f.jsonl.xz").read_bytes()).decode("utf-8")
    return [json.loads(line) for line in text.splitlines() if line.strip()][-1]


class HiddenRaceTableTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.board = _death_board()
        cls.hidden = sorted(race_id for race_id, knowledge in cls.monrace.items()
                            if hidden_race.hides_race(knowledge))

    def parsed(self, race_id, depth):
        raw = copy.deepcopy(self.board)
        raw["floor"]["level"] = depth
        visible = raw["visible_monsters"][0]
        visible["race_id"] = race_id
        detected = dict(visible, index=visible["index"] + 1000, y=1, x=1, distance=30)
        raw["detected_monsters"] = [detected]
        snapshot = parse_snapshot(raw, self.monrace)
        return snapshot.visible_monsters[0], snapshot.detected_monsters[0]

    def test_the_table_has_a_hidden_race(self):
        # 『あやしい影』 (MonsterMiscType::KAGE); the check below is empty without it.
        self.assertTrue(self.hidden)

    def test_every_hidden_race_is_read_as_the_worst_candidate_at_every_depth(self):
        for race_id in self.hidden:
            for depth in DEPTHS:
                pool = hidden_race.shadower_candidates(self.monrace, depth)
                worst = max(hidden_race.shadower_rank(self.monrace[each]) for each in pool)
                for monster in self.parsed(race_id, depth):
                    with self.subTest(race=race_id, depth=depth, perception=monster.perception):
                        read = self.monrace[monster.race_id]
                        self.assertFalse(hidden_race.hides_race(read))
                        self.assertIn(monster.race_id, pool)
                        self.assertEqual(hidden_race.shadower_rank(read), worst)
                        self.assertEqual((monster.max_hp, monster.speed), (read.max_hp, read.speed))
                        self.assertEqual(monster.name, "あやしい影")

    def test_the_candidates_follow_the_placement_rules(self):
        # one-monster-placer.cpp:239: no unique, no Nazgul, nothing below level 10; get_mon_num's
        # nasty bonus bounds the top.
        for depth in (0, 30, 88, hidden_race.MAX_LEVEL):
            for race_id in hidden_race.shadower_candidates(self.monrace, depth):
                knowledge = self.monrace[race_id]
                self.assertFalse({"UNIQUE", "NAZGUL"} & knowledge.flags)
                self.assertGreaterEqual(knowledge.level, hidden_race.MIN_LEVEL)
                self.assertLessEqual(knowledge.level, depth + hidden_race.NASTY_LEVEL_BONUS)

    def test_other_races_are_read_as_themselves(self):
        shown = [race_id for race_id in self.monrace if race_id not in self.hidden][::25]
        for race_id in shown:
            with self.subTest(race=race_id):
                visible, detected = self.parsed(race_id, 88)
                self.assertEqual((visible.race_id, detected.race_id), (race_id, race_id))


if __name__ == "__main__":
    unittest.main()
