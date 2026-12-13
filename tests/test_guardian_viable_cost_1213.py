"""The guardian duel's verdict is judged once per guardian and kit (2026-12-13).

After df6d67cd2d ("Count the absorbed attack in the guardian duel projection") each action of the
duel (policy_quest ``_guardian_fight_viable``) is the stronger of the main hand and the adjacent
chooser's answer (me_ranged_first ``best_expected``), so a strong kit passes the 20-attack cap and
the projection goes on to the guardian's damage over the fight, for every guardian asked: the
conquest selection (``_conquest_target``, every entered dungeon), the guardian floor checks
(``_guardian_floor_blocked``) and the hunt, in each decision and again in its facts (cli
``_capture_decision_facts``).  The live bots' decision rose from 163-190 ms to 341 ms (n1-c,
Angband 90F; facts 18-31 ms to 215 ms).  guardian_viable_memo remembers the verdict per guardian
and ``strength_signature``.

Recorded: the n1-b life-454 town-arrival fixture (tests/fixtures/n1b-454-yeek-stagnation-1213,
replayed to its read row as tests/test_n1b_454_yeek_stagnation_1213_recorded.py does).

Pins: (a) repeated guardian floor checks, decisions on the constructed Yeek cave 12F landing and
their facts judge each guardian's duel (counted at ``_duel_fight_viable`` on the guardian's
stand-in, the same on main) at most once (main: once per ask).  (b) The remembered verdict of
every dungeon's guardian equals the duel judged afresh, on the town board and the 12F board.
(c) Another kit judges again: without the absorbed powers, or without the main-hand weapon.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from collections import Counter
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import cli
from hengbot.latch_onset_capture import checkpoint_bytes, restore_checkpoint_bytes
from hengbot.model import DUNGEON_YEEK_CAVE
from hengbot.policy import HengbotPolicy
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import post
from test_n1b_454_yeek_stagnation_1213_recorded import FIXTURE, READ_ROW, UNBEATEN, floor_12

ROUNDS = 4
BOARDS = 6


def quiet(call, *args):
    with contextlib.redirect_stdout(io.StringIO()):
        return call(*args)


@contextlib.contextmanager
def counted_duels():
    """Counter of the duel judgements by guardian race: ``_duel_fight_viable`` asked for the
    guardian's stand-in (``_guardian_fight_viable`` names it ``guardian:<race>``)."""
    duels = Counter()
    original = HengbotPolicy._duel_fight_viable

    def counting(policy, snapshot, opponent, player_hp, **options):
        if (opponent.name or "").startswith("guardian:"):
            duels[opponent.race_id] += 1
        return original(policy, snapshot, opponent, player_hp, **options)
    with mock.patch.object(HengbotPolicy, "_duel_fight_viable", counting):
        yield duels


class GuardianViableCost1213Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = TemporaryDirectory()
        cls.addClassCleanup(cls.scratch.cleanup)
        root = Path(cls.scratch.name)
        driver = cli_driver(root)
        with contextlib.redirect_stdout(io.StringIO()):
            policy, _journal, steps = load(FIXTURE, root, driver=driver)
            for recorded, supply in steps[:READ_ROW]:
                board = supply()
                driver(policy, board, policy.choose_key(board))
                post(policy, recorded["key"])
            cls.checkpoint = checkpoint_bytes(policy)
            cls.read_board = steps[READ_ROW][1]()

    def restored(self):
        return restore_checkpoint_bytes(HengbotPolicy, self.checkpoint)

    def guardians(self, policy):
        return {dungeon: info for dungeon, info in sorted(policy._dungeon_knowledge.items())
                if info.guardian_id > 0}

    # (a) ------------------------------------------------------------------------------------
    def test_floor_checks_and_facts_judge_each_guardian_once(self):
        policy, board = self.restored(), self.read_board
        with counted_duels() as duels:
            for _ in range(ROUNDS):
                for dungeon, bottom in UNBEATEN.items():
                    self.assertTrue(policy._guardian_floor_blocked(board, dungeon, bottom), dungeon)
                self.assertFalse(policy._guardian_floor_blocked(board, DUNGEON_YEEK_CAVE, 13))
                quiet(cli._capture_decision_facts, board, policy)
        asked = {policy._dungeon_knowledge[dungeon].guardian_id
                 for dungeon in (*UNBEATEN, DUNGEON_YEEK_CAVE)}
        self.assertLessEqual(asked, set(duels), duels)
        self.assertEqual(max(duels.values()), 1, duels)

    def test_decisions_and_their_facts_judge_each_guardian_once(self):
        policy, board = self.restored(), floor_12(self.read_board)
        decided = []
        with counted_duels() as duels:
            for _ in range(BOARDS):
                key = quiet(policy.choose_key, board)
                decided.append((key, policy.last_reason))
                quiet(cli._capture_decision_facts, board, policy)
                post(policy, key)
                board = replace(board, turn=board.turn + 10,
                                completed_operation_owner=policy.last_reason)
        self.assertIn((">", "descend"), decided)
        yeek = policy._dungeon_knowledge[DUNGEON_YEEK_CAVE].guardian_id
        self.assertEqual(duels[yeek], 1, (duels, decided))
        self.assertLessEqual(max(duels.values()), 1, duels)

    # (b) ------------------------------------------------------------------------------------
    def test_remembered_verdicts_equal_the_fresh_duel(self):
        policy = self.restored()
        for board in (self.read_board, floor_12(self.read_board)):
            for dungeon, info in self.guardians(policy).items():
                fresh = policy._guardian_duel_viable(board, info)
                self.assertEqual(policy._guardian_fight_viable(board, info), fresh, dungeon)
                self.assertEqual(policy._guardian_fight_viable(board, info), fresh, dungeon)
        info = policy._dungeon_knowledge[DUNGEON_YEEK_CAVE]
        self.assertTrue(policy._guardian_fight_viable(self.read_board, info))
        for dungeon in UNBEATEN:
            self.assertFalse(policy._guardian_fight_viable(
                self.read_board, policy._dungeon_knowledge[dungeon]), dungeon)

    # (c) ------------------------------------------------------------------------------------
    def test_another_kit_judges_again(self):
        policy, board = self.restored(), self.read_board
        info = policy._dungeon_knowledge[DUNGEON_YEEK_CAVE]
        powers = policy._me_device_lists
        unarmed = replace(board, equipment=[item for item in board.equipment
                                            if item.slot != "main_hand"])
        with counted_duels() as duels:
            self.assertTrue(policy._guardian_fight_viable(board, info))
            self.assertTrue(policy._guardian_fight_viable(board, info))
            self.assertEqual(duels[info.guardian_id], 1)
            # No absorbed list displayed: judged again, as the fresh duel judges it.
            policy._me_device_lists = {}
            self.assertEqual(policy._guardian_fight_viable(board, info),
                             policy._guardian_duel_viable(board, info))
            self.assertEqual(duels[info.guardian_id], 3)
            policy._me_device_lists = powers
            self.assertTrue(policy._guardian_fight_viable(board, info))
            self.assertEqual(duels[info.guardian_id], 4)
            # The main-hand weapon taken off: judged again.
            self.assertEqual(policy._guardian_fight_viable(unarmed, info),
                             policy._guardian_duel_viable(unarmed, info))
            self.assertEqual(duels[info.guardian_id], 6)
            self.assertEqual(policy._guardian_fight_viable(unarmed, info),
                             policy._guardian_duel_viable(unarmed, info))
            self.assertEqual(duels[info.guardian_id], 7)


if __name__ == "__main__":
    unittest.main()
