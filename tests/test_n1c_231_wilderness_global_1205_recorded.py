"""n1-c life-231 (2026-12-05 07:59:21, loop-detected): a refused '<' on an ambush map sent again.

The Zombie Magic-Eater (Lv47, bot-5cb8dbfd4) read Recall on Angband 87F (emergency:recall, a
basilisk at melee) and came up on a wilderness tile, not a town (world-movement-processor.cpp
execute_recall: the surface at the stored wilderness position).  No cross-town or Zul trip was
under way (policy-state: _cross_town_shopping and _zul_trip null); the wilderness owner
(policy_supply._wilderness_survival_key) walked the global map to the nearest town, levitating
over the mountains ('^').  At turn 4186818 a global-map step was ambushed (cmd-move.cpp:383
「襲撃だ！」): the player landed on [63,179] of a mountain tile's local map, at night, with the
ambush flag set.  '<' was refused (input-key-processor.cpp:326 「襲撃から逃げるにはマップの端まで
移動しなければならない。」, no turn); the flag is cleared only by the border step
(movement-execution.cpp:126).

The board showed 9 cells, all MOUNTAIN (terrain 97: WALL + CAN_FLY, so ``passable`` False), the
player's own cell too; the rest of the dark tile was not on the board.  The edge walk skipped
every heading (a known non-passable cell, or no cell on the board at all), so it answered
``wilderness:edge-blocked`` with '5' and dropped the refusal, and the next board sent '<' again:
35 '<' and 35 '5' on [63,179] (a green dragon came and was killed in between) until the loop
detector stopped the bot.

The fix: wilderness_exit.edge_step_open is the one answer of "may an edge step try this cell"
(grid.cpp:1100 player_can_enter: a levitating player enters CAN_FLY mountains; unseen ground is
tried), read by both edge walks (policy_supply._wilderness_edge_key, zul_trip._edge_heading_key);
and the blocked wait no longer drops the refusal, which stands until the tile is left.

Fixture: tests/fixtures/n1c-231-wilderness-global-1205.json.gz
(tests/extract_n1c_231_wilderness_global_1205_fixture.py): the boards from the Recall's arrival to
the second refusal and the dragon's boards, unchanged, and the surface decision-log rows through
the stop.  Every decision goes through the public choose_key.  The dragon boards are fed after the
refusal boards to the same policy (on the live run 25 waits came between them): a recorded board
sequence the fixed bot would not reach, DECLARED as such.  The no-levitation case is DECLARED
CONSTRUCTED (the levitation sources cleared on the recorded refusal board).
"""
import tests  # noqa: F401 -- isolate live runtime files

import copy
import gzip
import json
import unittest
from pathlib import Path

from hengbot.model import Position, parse_snapshot
from hengbot.policy_constants import UP_STAIRS_KEY
from tests.test_town_decision_speed_caches import build_policy
from tests.test_wilderness_refusal_1203 import decide

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-231-wilderness-global-1205.json.gz"
AMBUSH = "襲撃から逃げるにはマップの端まで移動しなければならない。"
MOUNTAIN = 97  # lib/edit/TerrainDefinitions.jsonc
HERE = (63, 179)
AMBUSHED, REFUSED, AFTER_WAIT, REFUSED_AGAIN = 7, 8, 9, 10  # indexes into the boards
DOWN = "2"  # toward the bottom edge (row 65), the nearest of the four


def load_case():
    with gzip.open(FIXTURE, "rt", encoding="utf-8") as stream:
        return json.load(stream)


def without_levitation(board):
    board["player"]["ability_sources"]["levitation"] = {
        "equipment": False, "permanent": False, "riding": None, "temporary": False}
    return board


class RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case = load_case()

    def boards(self):
        return [copy.deepcopy(board) for board in self.case["boards"]]

    def walk(self, boards):
        policy = build_policy()
        policy.prime(parse_snapshot(boards[0], policy._monrace_knowledge))
        return policy, [(decide(policy, board), policy.last_reason) for board in boards]

    def test_recorded_rows_and_board(self):
        rows = [(row["r"], row["k"], tuple(row["p"])) for row in self.case["decisions"]]
        ambush = [row for row in rows if row[2] == HERE]
        self.assertEqual(sum(1 for row in ambush if row[:2] == ("wilderness:enter-global", "<")), 35)
        self.assertEqual(sum(1 for row in ambush if row[:2] == ("wilderness:edge-blocked", "5")), 35)
        self.assertEqual(rows[-1][:2], ("loop-detected", ""))
        boards = self.boards()
        self.assertEqual(boards[AMBUSHED]["messages"], ["襲撃だ！"])
        self.assertEqual(boards[REFUSED]["messages"], [AMBUSH])
        self.assertEqual(boards[REFUSED]["turn"], boards[AMBUSHED]["turn"])  # refused without a turn
        self.assertEqual(boards[AFTER_WAIT]["messages"], [])
        snapshot = parse_snapshot(boards[REFUSED], build_policy()._monrace_knowledge)
        self.assertEqual((snapshot.player.position.y, snapshot.player.position.x), HERE)
        self.assertIn("levitation", snapshot.player.abilities)
        self.assertEqual(len(snapshot.grids), 9)
        self.assertEqual({grid.terrain_id for grid in snapshot.grids.values()}, {MOUNTAIN})
        self.assertFalse(any(grid.passable for grid in snapshot.grids.values()))
        self.assertIsNone(snapshot.grid_at(Position(65, 179)))

    def test_the_ambush_is_left_by_the_edge(self):
        _policy, decided = self.walk(self.boards())
        self.assertEqual(decided[AMBUSHED], (UP_STAIRS_KEY, "wilderness:enter-global"))
        # The refusal: a step over the mountain toward the bottom edge, not the wait.
        self.assertEqual(decided[REFUSED], (DOWN, "wilderness:edge-walk"))
        # The live bot sent '<' on the board after its answer and on every one after.
        for index in (AFTER_WAIT, REFUSED_AGAIN):
            self.assertNotEqual(decided[index][0], UP_STAIRS_KEY, decided[index])

    def test_after_the_dragon_the_refusal_stands(self):
        policy, _decided = self.walk(self.boards())
        answers = [(decide(policy, copy.deepcopy(board)), policy.last_reason)
                   for board in self.case["dragon"]]
        turns = [board["turn"] for board in self.case["dragon"]]
        self.assertEqual(turns, [4186872, 4186872, 4186876, 4186880, 4186880])
        # The dragon beside the player at 4186876: the ordinary combat rules, not '<'.
        self.assertNotEqual(answers[2][0], UP_STAIRS_KEY, answers[2])
        self.assertFalse(answers[2][1].startswith("wilderness:"), answers[2])
        # Killed (4186880; the live bot sent '<' and was refused again): still the edge.
        for answer in answers[3:]:
            self.assertNotEqual(answer[0], UP_STAIRS_KEY, answer)

    def test_without_levitation_the_blocked_wait_keeps_the_refusal(self):
        """DECLARED CONSTRUCTED: no levitation, so the mountains around are walls and no heading opens."""
        boards = [without_levitation(board) for board in self.boards()]
        policy, decided = self.walk(boards[:REFUSED + 1])
        self.assertNotEqual(decided[REFUSED][0], UP_STAIRS_KEY, decided[REFUSED])
        for step in range(1, 4):
            later = copy.deepcopy(boards[AFTER_WAIT])
            later["turn"] = boards[REFUSED]["turn"] + 3 * step
            key = decide(policy, later)
            self.assertNotEqual(key, UP_STAIRS_KEY, policy.last_reason)


if __name__ == "__main__":
    unittest.main()
