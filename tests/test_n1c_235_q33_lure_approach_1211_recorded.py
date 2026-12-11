"""Quest 33 on n1-c life-235 (2026-12-11 08:44:34-35): the lure and the fire answer walked the player back and forth.

The chain (Zombie Magic-Eater Lv47, HP 827/1021, telepathy; sweep-kills: the three Its and Gachapins, one
Queen and the three Dagons):

 * After a summon's disengage the steps (quest_summon_answer ``after_key``) kept a group; the member
   lured (``navigator.summon_target``) was index 66, a ボーシン (race 177) sensed at (18,35), read as never
   coming, so the lure closed on the cells it is shot from (``attack_cells``), south-west of [1,39].
 * Index 11, a 巨大火アリ (race 548, a hiding pack, read as never coming) at (15,50), was in the player's
   view from [1,38] (board 4561363 and 4561368) and only sensed, or not shown, from [1,39] (4561365,
   4561371).  In view it was ``stranded`` (a member in view that does not come), and the fire answer
   (``fire_answer_key``) closed on its own shooting cells, east: [1,38] '6' to [1,39].  On [1,39] nothing
   was stranded and the lure stepped '4' back to [1,38], until the loop detector stopped the bot at
   08:44:41 (turn 4561371).

Not this morning's change (quest_detect_remaining, n1e-009-q33-walk-loop-1211): with that module as it was
before 88cc4cf1fc the replay alternates the same (checked when this was written, not kept as a test).

Now (quest_summon_answer ``stranded``): while the lure has a member, the members of the group are not
closed on by the fire answer; the walk among the members is the lure's.  From the stop the lure walks
south-west to 66's shooting cells without a step back.

Recorded: tests/fixtures/n1c-235-q33-lure-approach-1211 (tests/extract_n1c_235_q33_lure_approach_1211_fixture.py):
the same process's town-arrival checkpoint (08:35:14), the records the process left at the stop
(quest-plan.pkl, sweep-kills.json, map-memory.pkl), the boards from turn 4561140 to the stop and the
capture's last decisions of the quest visit.

DECLARED CONSTRUCTED: the policy is restored as a restart restores it (the arrival checkpoint with the
records of the stop set to be read on its first board), which is how the halted bot resumes.  A board
decided is the stop board (4561371) with its turn advanced 3 game turns a step (a step's time in the
recording), its messages cleared and the player moved along the keys; on [1,38] index 11 is shown in view
(moved from the sensed list to the visible one, as board 4561368 showed it from that cell), so the facts
of every board are the same two monsters on the same cells.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import json
import lzma
import pickle
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from hengbot import quest_summon_answer
from hengbot.latch_onset_capture import restore_checkpoint_bytes
from hengbot.model import parse_snapshot
from hengbot.policy import HengbotPolicy

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-235-q33-lure-approach-1211"
CASE = json.loads(lzma.decompress((FIXTURE / "boards.json.xz").read_bytes()).decode("utf-8", "surrogateescape"))
QUEST = 33
STOP_TURN = 4561371
STOP_CELL = (1, 39)
IN_VIEW_CELL = (1, 38)
LURED = 66      # ボーシン, race 177
STRANDED = 11   # 巨大火アリ, race 548
GAME_TURNS_A_STEP = 3
STEPS = {"1": (1, -1), "2": (1, 0), "3": (1, 1), "4": (0, -1), "6": (0, 1), "7": (-1, -1), "8": (-1, 0), "9": (-1, 1)}
LURE = quest_summon_answer.LURE_WALK_REASON
APPROACH = quest_summon_answer.FIRE_APPROACH_REASON


def restarted(scratch: Path) -> HengbotPolicy:
    """The arrival policy with the stop's records to restore on its first board (a restart)."""
    deciding = restore_checkpoint_bytes(HengbotPolicy, lzma.decompress((FIXTURE / "policy.pkl.xz").read_bytes()))
    (scratch / "map-memory.pkl").write_bytes(lzma.decompress((FIXTURE / "map-memory.pkl.xz").read_bytes()))
    (scratch / "quest-plan.pkl").write_bytes(lzma.decompress((FIXTURE / "quest-plan.pkl.xz").read_bytes()))
    (scratch / "sweep-kills.json").write_text(json.dumps(CASE["sweep_kills"]), encoding="utf-8")
    deciding._quest_plan_record_path = scratch / "quest-plan.pkl"
    deciding._map_memory_record_path = scratch / "map-memory.pkl"
    deciding._sweep_kill_record_path = scratch / "sweep-kills.json"
    for mark in ("_quest_plan_record_read", "_sweep_kill_record_read", "_map_memory_record_read"):
        deciding.__dict__.pop(mark, None)
    deciding._skill_exp_request_inflight = True
    return deciding


def recorded_board(turn):
    return next(raw for raw in CASE["boards"] if raw["turn"] == turn)


def board_at(cell, step):
    """DECLARED CONSTRUCTED: the stop board with the player on ``cell`` (module docstring)."""
    raw = copy.deepcopy(recorded_board(STOP_TURN))
    raw["turn"], raw["messages"] = STOP_TURN + GAME_TURNS_A_STEP * step, []
    raw["player"]["y"], raw["player"]["x"] = cell
    if tuple(cell) == IN_VIEW_CELL:
        seen = next(monster for monster in recorded_board(4561368)["visible_monsters"]
                    if monster["index"] == STRANDED)
        raw["detected_monsters"] = [monster for monster in raw["detected_monsters"] if monster["index"] != STRANDED]
        raw["visible_monsters"] = [*raw["visible_monsters"], copy.deepcopy(seen)]
    return raw


def decide(deciding, raw):
    snapshot = parse_snapshot(copy.deepcopy(raw), deciding._monrace_knowledge)
    key = str(deciding.choose_key(snapshot))
    deciding.confirm_key_posted(key)
    return snapshot, key, deciding.last_reason


def walk(count, start=STOP_CELL):
    """A restart at the stop deciding ``count`` boards with the player moved by the keys:
    [(cell, key, reason)]."""
    rows = []
    with tempfile.TemporaryDirectory() as scratch:
        deciding = restarted(Path(scratch))
        cell = start
        for step in range(count):
            _snapshot, key, reason = decide(deciding, board_at(cell, step))
            rows.append((cell, key, reason))
            if key in STEPS:
                dy, dx = STEPS[key]
                cell = (cell[0] + dy, cell[1] + dx)
    return rows


def old_stranded(policy, snapshot, navigator, plan, board, acting):
    """``stranded`` before this change: every member in view that does not come, lure or no lure."""
    indices = {monster.index for monster in acting}
    return [monster for monster in board.in_view
            if monster.index in indices and not monster.asleep and monster not in board.beside
            and not quest_summon_answer.breeder_quest.hunted(policy, snapshot, monster.race_id)
            and quest_summon_answer._comes_not(policy, snapshot, navigator, plan, board, monster)
            and (quest_summon_answer.attack_cells(policy, snapshot, navigator, monster)
                 or (quest_summon_answer._stays(policy, monster.race_id)
                     and quest_summon_answer.recharges_first(policy, snapshot, monster.race_id)))]


def revert():
    """Before this change, for the no-alternation property (tests/test_quest_no_alternation_property.py)."""
    return (mock.patch.object(quest_summon_answer, "stranded", old_stranded),)


def reversals(rows) -> int:
    """Steps that went back onto the cell the step before left."""
    cells = [cell for cell, _key, _reason in rows]
    return sum(1 for before, between, now in zip(cells, cells[1:], cells[2:]) if before == now != between)


class TheRecordingTest(unittest.TestCase):

    def test_the_lure_and_the_fire_answer_alternated_on_two_cells(self):
        tail = [(tuple(row["position"]), row["key"], row["reason"]) for row in CASE["recorded"][-4:]]
        self.assertEqual(tail, [((1, 39), "4", LURE), ((1, 38), "6", APPROACH),
                                ((1, 39), "4", LURE), ((1, 38), "6", APPROACH)])
        board = recorded_board(STOP_TURN)
        self.assertEqual((board["player"]["y"], board["player"]["x"]), STOP_CELL)
        quest = next(quest for quest in board["progress"]["quests"] if quest["id"] == QUEST)
        self.assertEqual((quest["status"], quest["type"]), (1, 6))   # TAKEN, KILL_ALL
        # 11 in view from [1,38], only sensed or not shown from [1,39].
        for turn, cell, in_view in ((4561363, (1, 38), True), (4561365, (1, 39), False),
                                    (4561368, (1, 38), True), (4561371, (1, 39), False)):
            raw = recorded_board(turn)
            self.assertEqual((raw["player"]["y"], raw["player"]["x"]), cell)
            self.assertEqual(any(monster["index"] == STRANDED for monster in raw["visible_monsters"]), in_view)
        held = pickle.loads(lzma.decompress((FIXTURE / "quest-plan.pkl.xz").read_bytes()))
        navigator = held["navigators"][QUEST]
        self.assertEqual(navigator.summon_target, LURED)
        self.assertEqual(navigator.summon_group[LURED][0], 177)
        self.assertEqual(navigator.summon_group[STRANDED][0], 548)
        self.assertIs(navigator.summon_comes[LURED], False)
        self.assertIs(navigator.summon_comes[STRANDED], False)


class TheStopTest(unittest.TestCase):

    def test_in_view_of_the_ant_the_lure_keeps_the_walk(self):
        """[1,39] then [1,38] with 11 in view: the lure's step both times, west, never the fire answer's."""
        rows = walk(2)
        self.assertEqual(rows[0], (STOP_CELL, "4", LURE))
        self.assertEqual(rows[1][0], IN_VIEW_CELL)
        self.assertEqual(rows[1][2], LURE)
        self.assertIn(rows[1][1], {"1", "4", "7"})

    def test_the_reverted_closing_steps_back_east(self):
        with revert()[0]:
            rows = walk(4)
        self.assertEqual([(cell, reason) for cell, _key, reason in rows],
                         [(STOP_CELL, LURE), (IN_VIEW_CELL, APPROACH), (STOP_CELL, LURE), (IN_VIEW_CELL, APPROACH)])


class WalkOnTest(unittest.TestCase):

    def test_the_walk_goes_on_south_west_without_a_step_back(self):
        rows = walk(14)
        self.assertEqual(reversals(rows), 0, rows)
        reasons = [reason for _cell, _key, reason in rows]
        self.assertNotIn(APPROACH, reasons)
        walked = [cell for cell, key, reason in rows if reason == LURE]
        self.assertGreaterEqual(len(walked), 8, rows)
        # Each step of the walk lowers the distance to 66 at (18,35).
        distances = [max(abs(cell[0] - 18), abs(cell[1] - 35)) for cell in walked]
        self.assertEqual(distances, sorted(distances, reverse=True), rows)
        self.assertLess(distances[-1], distances[0])
        # Past the walk the player stands (the rest, a shot), not walks back.
        last = rows[-1]
        self.assertNotIn(last[1], STEPS, rows)


if __name__ == "__main__":
    unittest.main()
