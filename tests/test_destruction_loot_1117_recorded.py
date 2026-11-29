"""A non-urgent *Destruction* keeps the remembered floor items out of its circle first (1117).

Owner 2026-11-17 (the 50F+ efficiency study's 第2位, 「価値の高い品は先に拾ってから撃つ」;
destruction_loot's docstring): from a place none of the remembered items lies within the circle
of (17, the worst radius), else after the potions, scrolls, devices, rings and amulets inside it
are picked up while no hostile is in view; else the use as before.

Recorded (tests/fixtures/deep-efficiency-1117-destruction-loot.jsonl.gz, see
tests/extract_deep_efficiency_1117_fixtures.py): n1-b life-411 (Magic-Eater), the Castle's 64F,
turns 5162650-5162719: ``sensed-t1:approach-destruction`` toward the sensed T1s (a 火龍 13 cells
off, awake), then on turn 5162719 the use ``mA3``.  Fifteen detected items lay within 17 of it, every
one on ground the map did not show: no clean place within reach and no known walk to them, so the
use was made as recorded (the realistic case of the study's 64F approaches).  Since 2026-11-23 (the
loot yield study, C:/hengband-backups/pdca/loot-yield-1123: such piles were most of the valuables
the non-urgent uses deleted) the fetch walks toward them by the reachable remembered frontier
nearest them (destruction_loot ``_frontier_step``), with no hostile in view.  DECLARED RECONSTRUCTED: the
absorbed *Destruction* list row (22 charges at 95%).  DECLARED CONSTRUCTED: on the use's board, the
found items replaced by one potion pile on mapped floor -- 2 cells off (45,86) (no clean place can
exist within 8: the fetch), or 17 cells north (30,86) (a step south clears it: the place).
DECLARED CONSTRUCTED (supervisor 2026-11-28, the danger bound destruction_loot ``worsened``): the
boards before the use's are decided without the bound.  On 5162706 the begun fetch met 『火蜂』
awake in the telepathy, which now ends the scene (the use made on the use's board); these tests
ask the 11-17 order on a board where the floor is not worse than the walk's first one, so the
use's board is the bound's first.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from hengbot import destruction_loot, me_capability
from hengbot.model import SV_STAFF_DESTRUCTION, TVAL_POTION, Position, game_distance, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "deep-efficiency-1117-destruction-loot.jsonl.gz"
USE = 5162719
NEAR_PILE = (45, 86)
FAR_PILE = (30, 86)


def _one_pile(raw, cell):
    raw = copy.deepcopy(raw)
    grid_map = raw["grid_map"]
    grid_map["found_items"] = [[cell[0], cell[1], 1, TVAL_POTION]]
    grid_map["found_item_names"] = [[cell[0], cell[1], "体力回復の薬"]]
    grid_map["found_item_ids"] = [[cell[0], cell[1], {"sval": 30}]]
    return raw

# DECLARED CONSTRUCTED (supervisor 2026-11-29, destruction_loot ``target_closes``): the walks these
# scenes ask are the ones a sleeping target allows; their targets were awake within reach of the
# player's cell, which now makes the use at once (tests/test_no_loot_walk_awake_t1_1129_recorded.py).
_AWAKE_TARGET_RULE_OFF = mock.patch.object(destruction_loot, "target_closes", return_value=False)


def setUpModule():
    _AWAKE_TARGET_RULE_OFF.start()


def tearDownModule():
    _AWAKE_TARGET_RULE_OFF.stop()



class DestructionLootRecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with gzip.open(FIXTURE, "rt", encoding="utf-8") as stream:
            cls.boards = [json.loads(line) for line in stream if line.strip()]
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")

    def replay(self, pile=None):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        first = parse_snapshot(copy.deepcopy(self.boards[0]), self.monrace)
        policy.prime(first)
        policy._skill_exp_cache = (0, 0, first.player.level, policy._town_visit_epoch)
        policy._me_device_lists = {"staff": (first.turn, ({
            "name": me_capability.names("staff", SV_STAFF_DESTRUCTION)[0], "current": 22,
            "max": 22, "fail": 5, "success": 95},))}
        for raw in self.boards:
            if raw["turn"] == USE and pile is not None:
                raw = _one_pile(raw, pile)
            board = policy.with_known_skill_exp(parse_snapshot(copy.deepcopy(raw), self.monrace))
            with contextlib.ExitStack() as stack:
                if board.turn != USE:
                    # DECLARED CONSTRUCTED (module docstring): the prefix without the bound.
                    stack.enter_context(mock.patch.object(
                        destruction_loot, "worsened", return_value=False))
                key = policy.choose_key(board)
            if board.turn == USE:
                return board, key, policy.last_reason
            if key:
                policy.confirm_key_posted(key)
        raise AssertionError("no use board")

    def test_the_recorded_use_with_no_known_way_to_its_items_walks_toward_them(self):
        board, key, reason = self.replay()
        self.assertEqual(reason, destruction_loot.FRONTIER_REASON, key)
        self.assertNotEqual(key, "mA3")

    def test_a_valuable_pile_beside_is_fetched_first(self):
        board, key, reason = self.replay(NEAR_PILE)
        self.assertEqual(reason, "destruction-loot:fetch", key)
        here = board.player.position
        step = Position(here.y + {"7": -1, "8": -1, "9": -1, "1": 1, "2": 1, "3": 1}.get(key, 0),
                        here.x + {"7": -1, "4": -1, "1": -1, "9": 1, "6": 1, "3": 1}.get(key, 0))
        self.assertLess(game_distance(step, Position(*NEAR_PILE)),
                        game_distance(here, Position(*NEAR_PILE)))

    def test_a_far_pile_is_kept_out_by_a_step_away(self):
        board, key, reason = self.replay(FAR_PILE)
        self.assertEqual(reason, "destruction-loot:place", key)
        self.assertIn(key, {"1", "2", "3"})


if __name__ == "__main__":
    unittest.main()
