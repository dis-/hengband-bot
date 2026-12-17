"""The finale's recovery drinks the carried Restore potion of a drained stat when neither the
absorbed Restoration nor a Mushroom of Restoring answers (n1-e life-013, Angband 100F,
2026-12-17 11:04, death).

n1-e life-013 (Zombie Magic-Eater) had INT drained 19 times on the Serpent's floor (stat_use
146 at the fight's start, 66 on 5216423, 18 at the death on 5216592); the Rocket's success at
the fire fell from 85% toward 64% (cmd-magiceat.cpp: 3 points of fail per adj_mag_stat step).
It had no absorbed Rod of Restoration and no Mushroom of Restoring, and the pack's Potion of
Restore Intelligence stayed unused to the death: ``_restore_stats`` looked only at the rod and
the mushroom.

Fixture finale-leave-n1e-013-1217 (tests/extract_n1e_013_finale_leave_1217_fixture.py), its first
board 5216423 (INT and CON drained, the Restore Intelligence potion in the pack).
DECLARED RECONSTRUCTED: the device lists (finale_416 ``LISTS``) without the Rod of Restoration,
as the policy state's rod list at the death.
"""
import tests  # noqa: F401 -- isolate live runtime files

import copy
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import angband_finale_battle as battle
from hengbot.model import RESTORE_POTION_SVAL_BY_STAT, TVAL_POTION, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support import finale_416
from tests.support.recorded import EDIT, _policy

FIXTURE = "finale-leave-n1e-013-1217.jsonl.gz"
NO_RESTORATION_ROD = {"rod": ((6, 5),)}


class N1e013FinaleRestoreInt1217RecordedTest(unittest.TestCase):
    def test_the_drained_int_takes_the_carried_potion(self):
        raw = finale_416.boards(FIXTURE)[0]
        self.assertEqual(raw["turn"], 5216423)
        monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), monrace)
        board = policy.with_known_skill_exp(parse_snapshot(copy.deepcopy(raw), monrace))
        policy.prime(board)
        self.assertIn("int", board.player.drained_stats)
        potion = next(item for item in board.inventory
                      if (item.tval, item.sval) == (TVAL_POTION, RESTORE_POTION_SVAL_BY_STAT["int"]))
        self.assertGreater(potion.count, 0)
        with mock.patch.dict(finale_416.LISTS, NO_RESTORATION_ROD):
            policy._me_device_lists = finale_416.device_lists(board.turn)
            held = battle.battle(policy, board)
            key = battle._restore_stats(policy, board, held)
        self.assertIsNotNone(key)  # main: None, the potion never drunk
        self.assertEqual(policy.last_reason, battle.RESTORE_STATS_REASON)
        self.assertIn(potion.slot, key)


if __name__ == "__main__":
    unittest.main()
