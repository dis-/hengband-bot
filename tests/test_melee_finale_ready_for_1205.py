"""The melee finale's readiness per target: melee_finale ``ready_for`` (supervisor 2026-12-05,
melee S3).

The descent asks one function whether a melee character is ready for Oberon (99F) or the Serpent
of Chaos (100F), and why not.  Oberon is fought first: the Serpent's column is asked only once
Oberon is dead (``order:oberon-first``).  With the supplies and the gear met, the only reason left
is the battle loop's (stage S4, ``melee battle loop not implemented``), and the 95F cap stays.

Recorded: n1-a life-546, tests/fixtures/n1a-546-melee-finale-1205 (the town-arrival board of game
turn 12767104).  The owned gear's set is the read-only search's in the melee rank (the policy's own
candidates, warrior_optimization), as in tests/test_melee_finale_readiness_1205.py.

DECLARED CONSTRUCTED: the supplied Home (the recorded census with the *Healing* stack at 60 and a
copy of the pack's Teleportation and Heroism stacks holding the 25 and 16 short), the Oberon-dead
board (quest 8 replaced as REWARDED), the Angband recall depth 95 of the cap's check.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import angband_cap, angband_finale, finale_prep, melee_finale
from hengbot import melee_finale_table as table
from hengbot.equipment_optimizer import current_loadout
from hengbot.model import DUNGEON_ANGBAND, QuestState
from hengbot.warrior_optimization import prepare_warrior_optimization
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-melee-finale-1205"
TELEPORT, HEROISM, STAR_HEALING = (70, 9), (75, 32), (75, 38)


def search(policy, board):
    calibration = policy._validated_character_calibration(board)
    live = current_loadout(policy._equipment_catalog.items)
    candidates = policy._collect_equipment_candidates(board, None, calibration, live)
    inputs = policy._equipment_optimizer_inputs(board, candidates, calibration)
    return prepare_warrior_optimization(
        board, candidates.search_catalog, policy._monrace_knowledge,
        **{**inputs, "loadout_report_path": None}, finale=True, cap_lifted=True)


def supplied(policy, board):
    """The recorded Home with the three short rows filled (DECLARED CONSTRUCTED)."""
    policy = copy.deepcopy(policy)
    pack = {(item.tval, item.sval): item for item in board.inventory}
    home = [replace(item, count=60) if (item.tval, item.sval) == STAR_HEALING else item
            for item in policy._home_knowledge_items]
    home += [replace(pack[TELEPORT], count=25), replace(pack[HEROISM], count=16)]
    policy._home_knowledge_items = tuple(home)
    return policy


class ReadyForTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = TemporaryDirectory()
        cls.policy, _journal, steps = load(FIXTURE, Path(cls.scratch.name))
        cls.board = cls.policy._with_cached_skill_exp(steps[0][1]())
        cls.dead = replace(cls.board, quests={**cls.board.quests, 8: QuestState(id=8, status=3)})

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def setUp(self):
        angband_finale.memory(self.policy).owned_best = None

    def test_the_recorded_board(self):
        """Short of the Teleportation scrolls, the Heroism and (the Serpent) the *Healing*; the
        worn board misses resist curse (no set searched yet)."""
        ready, reasons = melee_finale.ready_for(self.policy, self.board, table.OBERON)
        self.assertFalse(ready)
        self.assertEqual(reasons, ["supply:heroism:14/15", "supply:teleport:15/40",
                                   "gear:resist_curse", table.BATTLE_LOOP_REASON])
        _ready, reasons = melee_finale.ready_for(self.policy, self.board, table.SERPENT)
        self.assertEqual(reasons, ["order:oberon-first", "supply:star_healing:28/60",
                                   "supply:heroism:14/30", "supply:teleport:15/40",
                                   "gear:resist_curse", table.BATTLE_LOOP_REASON])
        report = melee_finale.readiness(self.policy, self.board)
        self.assertEqual(report["targets"][table.OBERON]["reasons"][-1], table.BATTLE_LOOP_REASON)
        self.assertFalse(report["ready"])

    def test_supplied_and_geared_only_the_battle_loop_is_left(self):
        policy = supplied(self.policy, self.board)
        angband_finale.keep_owned_best(policy, self.board, search(policy, self.board))
        self.assertEqual(melee_finale.ready_for(policy, self.board, table.OBERON),
                         (False, [table.BATTLE_LOOP_REASON]))
        self.assertEqual(melee_finale.ready_for(policy, self.board, table.SERPENT),
                         (False, ["order:oberon-first", table.BATTLE_LOOP_REASON]))
        self.assertEqual(melee_finale.ready_for(policy, self.dead, table.SERPENT),
                         (False, [table.BATTLE_LOOP_REASON]))
        report = melee_finale.readiness(policy, self.dead)
        self.assertEqual(report["target"], table.SERPENT)
        self.assertEqual(report["targets"][table.SERPENT]["reasons"], [table.BATTLE_LOOP_REASON])
        self.assertFalse(report["ready"])
        # The 95F cap stays: the style is not played while the loop is not written.
        board = replace(self.board, dungeon_recall_depths={
            **(self.board.dungeon_recall_depths or {}), DUNGEON_ANGBAND: 95})
        angband_finale.observe(policy, board)
        self.assertFalse(angband_finale.preparing(board))
        self.assertFalse(finale_prep.lifted(policy))
        self.assertLessEqual(angband_cap.cap(DUNGEON_ANGBAND, policy), 95)


if __name__ == "__main__":
    unittest.main()
