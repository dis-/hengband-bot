"""The guardian duel counts the Magic-Eater's absorbed attack, so the Yeek cave's 12F stairs are
taken (n1-b life-454, 2026-12-13).

n1-b life-454 (Mind Flayer Magic-Eater Lv33, HP 326/326, no dungeon conquered, Q2 not taken so
Angband is closed: random_quest_hold, owner 2026-11-05) went up and down the Yeek cave's 10-12F
from 2026-12-12 13:57 to 12-13 11:11.  The cave is 13 floors deep and its last floor holds
『ボルドール』 (lib/edit/DungeonDefinitions.jsonc id 2 ``maxDepth`` 13, ``final_floor.guardian``
237; MonraceDefinitions 237: 18d10 FORCE_MAXHP, three blows of 1d9/1d9/1d8).  In the last 6000
decision records every 12F board carries ``descent_refusal`` ``expired-or-ineligible-downstairs``
(900 explore, 231 seek-loot, ...) and the floor was left by ``stuck:ascend`` (ladder_idle: nothing
to explore, any known stair) at turns 13087814, 13098992-ish, 13118496 and 13119329: the stairs
onto 13F were refused by policy ``_guardian_floor_blocked`` because ``_guardian_fight_viable``
judged the duel by the main hand alone, 2.0 damage an action (to-hit 23, skill 71, the reference
AC) for 90 attacks over ``UNIQUE_COMBAT_MAX_ATTACKS`` (20), while the character's absorbed attack
deals 124.2 an action (me_ranged_first.best_expected).  The town keeps the target on the cave
until it is conquered (random_quest_hold ``settle_target``), so the dive never ended.

The fix asks the duel with ``ranged_order`` (each action the stronger of the main hand and the
adjacent chooser's answer), as the town duel (policy_town ``_town_monster_unbeatable``) and the
2026-11-28 decision (the kill count reads speed_valuation.offense_per_action) do.

Recorded (tests/extract_n1b_454_yeek_stagnation_1213_fixture.py, ``n1b-454-yeek-stagnation-1213``):
the town-arrival checkpoint of 2026-12-13 11:07:16 (turn 13112172), 66 journal rows; row 65 read
the recall back to the Yeek cave 12F (``rhb``, ``town:recall-to-yeek-cave``).

Pins: (a) DECLARED CONSTRUCTED: from the policy after rows 0-64, a Yeek cave 12F board (the read
board's player and pack, a lit 9x9 room, a down stair underfoot, nothing in sight; each later
board carries the executor's receipt of the decided key and ten game turns): after the new floor's
absorbed detections the bot reads '>' (``descend``).  (b) On the recorded read board the guardian
of the Orc cave (23F, within the resistance limit 49) is now beatable, so the conquest target
(policy_quest ``_conquest_target``, the deepest entered unconquered dungeon whose guardian the kit
can clear) is the Orc cave and the read goes there (``rhc``) instead of the Yeek cave.  (c) Kept:
Angband stays closed by the Q2 hold on every board, and the guardians the kit still cannot clear
(the Mountain, the Castle, the Dark cave) keep their floors refused.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import random_quest_hold
from hengbot.latch_onset_capture import checkpoint_bytes, restore_checkpoint_bytes
from hengbot.model import DUNGEON_ANGBAND, DUNGEON_YEEK_CAVE, Position
from hengbot.policy import HengbotPolicy
from policy_fixtures import grid
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import post

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-454-yeek-stagnation-1213"
READ_ROW = 65
READ = ("rhb", "town:recall-to-yeek-cave")
ORC_CAVE = 3
FIXED_READ = ("rhc", "town:recall-to-alt-dungeon")
UNBEATEN = {14: 50, 12: 65, 19: 72}  # Mountain, Castle, Dark cave: dungeon -> max depth
BOARDS = 8


def quiet(call, *args):
    with contextlib.redirect_stdout(io.StringIO()):
        return call(*args)


def floor_12(board):
    """The constructed Yeek cave 12F landing (module docstring, pin a)."""
    cells = {}
    for y in range(5, 16):
        for x in range(5, 16):
            inner = 6 <= y <= 14 and 6 <= x <= 14
            cells[Position(y, x)] = grid(y, x, passable=inner, downstairs=(y, x) == (10, 10),
                                         lit=inner, in_view=inner)
    return replace(board, player=replace(board.player, position=Position(10, 10), recalling=False),
                   grids=cells, floor_key=(DUNGEON_YEEK_CAVE, 12, 0), town_flag=False, store=None,
                   visible_monsters=[], turn=board.turn + 200)


class YeekStagnation454RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = TemporaryDirectory()
        cls.addClassCleanup(cls.scratch.cleanup)
        root = Path(cls.scratch.name)
        driver = cli_driver(root)
        cls.mismatches, cls.targets = [], []
        with contextlib.redirect_stdout(io.StringIO()):
            policy, cls.journal, steps = load(FIXTURE, root, driver=driver)
            for row, (recorded, supply) in enumerate(steps[:READ_ROW]):
                board = supply()
                key = driver(policy, board, policy.choose_key(board))
                if (key, policy.last_reason) != (recorded["key"], recorded["reason"]):
                    cls.mismatches.append(row)
                cls.targets.append((policy._target_dungeon_id,
                                    random_quest_hold.hold_active(board, policy)))
                post(policy, recorded["key"])
            cls.checkpoint = checkpoint_bytes(policy)
            cls.read_board = steps[READ_ROW][1]()
            cls.read_key = driver(policy, cls.read_board, policy.choose_key(cls.read_board))
        cls.read_policy = policy

    def restored(self):
        return restore_checkpoint_bytes(HengbotPolicy, self.checkpoint)

    def test_the_visit_replays_to_the_read(self):
        self.assertEqual(self.mismatches, [])
        self.assertEqual((self.journal[READ_ROW]["key"], self.journal[READ_ROW]["reason"]), READ)
        self.assertEqual(self.read_board.dungeon_recall_depths[DUNGEON_YEEK_CAVE], 12)
        self.assertEqual(self.read_board.conquered_dungeon_ids, ())

    # (a) ------------------------------------------------------------------------------------
    def test_the_12f_landing_takes_the_down_stair(self):
        policy = self.restored()
        board = floor_12(self.read_board)
        decided = []
        for _ in range(BOARDS):
            key = quiet(policy.choose_key, board)
            decided.append((key, policy.last_reason, policy._descent_refusal_reason))
            if key == ">":
                break
            post(policy, key)
            board = replace(board, turn=board.turn + 10,
                            completed_operation_owner=policy.last_reason)
        self.assertEqual(decided[-1][:2], (">", "descend"), decided)
        self.assertFalse(policy._guardian_floor_blocked(board, DUNGEON_YEEK_CAVE, 13))

    # (b) ------------------------------------------------------------------------------------
    def test_the_read_goes_to_the_conquest_target(self):
        policy = self.read_policy
        self.assertEqual((self.read_key, policy.last_reason), FIXED_READ)
        self.assertEqual((policy._target_dungeon_id, policy._target_dungeon_reason),
                         (ORC_CAVE, "conquest"))
        self.assertEqual(quiet(policy._town_recall_destination, self.read_board)[1], ORC_CAVE)
        self.assertTrue(policy._guardian_fight_viable(
            self.read_board, policy._dungeon_knowledge[DUNGEON_YEEK_CAVE]))

    # (c) ------------------------------------------------------------------------------------
    def test_angband_stays_closed_and_unbeaten_guardians_stay_refused(self):
        self.assertTrue(all(hold for _target, hold in self.targets))
        self.assertNotIn(DUNGEON_ANGBAND, {target for target, _hold in self.targets})
        policy, board = self.read_policy, self.read_board
        self.assertTrue(random_quest_hold.entry_refused(board, DUNGEON_ANGBAND, policy))
        for dungeon, bottom in UNBEATEN.items():
            self.assertEqual(policy._dungeon_knowledge[dungeon].max_depth, bottom)
            self.assertTrue(policy._guardian_floor_blocked(board, dungeon, bottom), dungeon)


if __name__ == "__main__":
    unittest.main()
