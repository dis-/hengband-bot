"""The town end dives when the leaves beside the target's abilities are ones it may depart without
(n1-a life-550, 2026-12-18 11:10:57, town:blocked:survival:depth_abilities).

Recorded (tests/extract_town_end_dive_stockout_1218_fixture.py, ``town-end-dive-stockout-1218``):
the stop board of n1-a life-550 (Amberite Chaos Warrior Lv47, 130,474 gold, build bot-69442cb1d),
125 s after the resume.  Angband's 90F refused for shard resistance; Word of Recall 8 of 11 with
every town tried out of stock (cross_town_shopping tried 0, 1, 2); the town end's leaves were
depth_abilities, recall_departure_ready and equipment_departure_ready (<town-end-safer>); it
adopted the 1F set, closed it and stopped.  town_end_dive ``town_end_key`` answered None: the
recall leaf stood beside the two ability leaves.

Pins (coordinator 2026-12-18): (a) a waivable leaf beside the abilities (the adequate recall, the
OPTIONAL pack slots and Home catalogue this fresh policy reads) takes the deepest enterable dungeon,
also when the recall is a purchase gap no shop can fill (a stock-out, the gold far above the price);
(b) a real survival shortage (no Recall scroll left) keeps the verdict; (c) a purse refusal of a
seen row keeps the 1F mining (``purse_short``).

DECLARED RECONSTRUCTED: a fresh production policy primed on the stop board, its target set to
Angband (the live target).  The capture holds no town-arrival checkpoint: the fresh policy reads
the leaves as depth_abilities beside free_pack_slots_ready and home_catalog_ready, with no purchase
gap; the live leaves (the <town-end-safer> line) are passed as recorded.
"""
import copy
import io
import json
import lzma
import unittest
from contextlib import redirect_stdout
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import departure_leaf_classes, town_end_dive, town_terminal
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy_constants import WAIT_KEY
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "town-end-dive-stockout-1218"
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
STOP = json.loads(lzma.decompress((FIXTURE / "stop.json.xz").read_bytes()).decode("utf-8"))
ANGBAND = 1
DEEPEST_ENTERABLE = 19
LIVE_LEAVES = ("depth_abilities", "recall_departure_ready", "equipment_departure_ready")


class TownEndDiveStockout1218Test(unittest.TestCase):
    def setUp(self):
        self.policy, self.board = self.fresh(STOP)

    def fresh(self, row):
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        policy = _policy(Path(holder.name), dict(MONRACE))
        with redirect_stdout(io.StringIO()):
            policy.prime(parse_snapshot(copy.deepcopy(row), MONRACE))
        policy._target_dungeon_id = ANGBAND
        return policy, parse_snapshot(copy.deepcopy(row), MONRACE)

    def answer(self, leaves, gaps=(), board=None):
        with redirect_stdout(io.StringIO()):
            return town_end_dive.town_end_key(self.policy, board or self.board, leaves, gaps)

    def test_record(self):
        board, policy = self.board, self.policy
        self.assertTrue(board.in_town)
        self.assertEqual(board.player.gold, 130_474)
        self.assertIn("resist_shard", policy._missing_required_abilities(board, 90, owned=True))
        self.assertTrue(policy._recall_adequate(board))
        self.assertGreater(policy._count_recall_scrolls(board), 0)

    def test_the_fresh_town_end_leaves_take_the_dive(self):
        with redirect_stdout(io.StringIO()):
            material = town_terminal.gather_town_end(self.policy, self.board)
        leaves = tuple(dict.fromkeys((*material.survival_unmet, *material.unmet)))
        self.assertIn("depth_abilities", leaves)
        self.assertEqual(self.answer(leaves, material.purchase_gaps), WAIT_KEY)
        self.assertEqual(self.policy._target_dungeon_id, DEEPEST_ENTERABLE)

    def test_the_live_leaves_with_the_stocked_out_recall_take_the_dive(self):
        self.assertEqual(
            set(departure_leaf_classes.town_end_waivable(self.policy, self.board,
                                                         ("recall_departure_ready",))),
            {"recall_departure_ready"})
        self.assertFalse(town_end_dive.purse_short(self.policy, self.board, "recall_departure_ready"))
        self.assertEqual(self.answer(LIVE_LEAVES, ("recall_departure_ready",)), WAIT_KEY)
        self.assertEqual(self.policy._target_dungeon_id, DEEPEST_ENTERABLE)

    def test_no_recall_scroll_keeps_the_verdict(self):
        scroll = self.policy._find_recall_scroll(self.board)
        self.assertIsNotNone(scroll)
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the stop board with its Word of Recall scrolls taken out (a real survival shortage)
        empty = replace(self.board, inventory=[item for item in self.board.inventory
                                               if item.name != scroll.name])
        self.assertEqual(self.policy._count_recall_scrolls(empty), 0)
        self.assertIsNone(self.answer(LIVE_LEAVES, board=empty))
        self.assertEqual(self.policy._target_dungeon_id, ANGBAND)

    def test_a_purse_refusal_keeps_the_mining(self):
        # TEST_FAKERY_LINT_ALLOW: collaborator-wall: the board's shelves hold no recall row to price; the purse's refusal is the condition under test
        with mock.patch.object(town_end_dive, "purse_short", return_value=True):
            self.assertIsNone(self.answer(LIVE_LEAVES, ("recall_departure_ready",)))
        self.assertEqual(self.policy._target_dungeon_id, ANGBAND)


if __name__ == "__main__":
    unittest.main()
