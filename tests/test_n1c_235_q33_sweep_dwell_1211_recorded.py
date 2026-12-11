"""Quest 33 on n1-c life-235 (2026-12-11 11:20-11:45): the sweep walked its rounds with the quest open until the dwell stop.

The chain (Zombie Magic-Eater Lv47, HP 1021/1021, telepathy, an always-hasted row; sweep-kills: three
each of the five tracked races -- every Queen, It, Gachapin, Bokrug and Dagon dead):

 * Left on the floor: the 巨大火アリ (race 548) of the Queens' summons and one 巨大軍隊アリ (race 473),
   a hiding pack (monster-sweep-grid.cpp HidingMoveGridDecider at full HP), shown by telepathy in the
   upper half (rows 7-16).  No stop of the plan waits for them (nothing comes) and no walk closes on
   them (owner 2026-11-25 (b)-1: a hiding pack is closed on only to a shot's cell, and the plan's fight
   shoots only within RANGED_MAX_DISTANCE 10).
 * The rounds walked the bottom corridor between [26,18] and [27,66] (the stops [20,39], [26,..], the
   two last targets' doors).  At each end an ant across the lava rows ((10..11,9..12), (10..11,58..61))
   was in view at 15-17 cells, so the board read an enemy acting (``Board.acting``) and the
   always-hasted row's dose (``quest-strategy:quaff-speed:absorbed-power``) came due about once a round.
 * quest_room_sweep ``_note_contact`` counted that dose as the round's contact (any answer but the
   walk's own steps), so no round was found empty (``sweep_found_nothing``), ``_walk_over`` never held
   and kill_all_patrol (the detection and the hunt of what is known, owner 2026-11-13) was never asked.
   The rounds went on from 89 (the plan record at the stop) for about 12,000 steps until the floor-dwell
   stop at 11:45:46 (turn 4643269, [24,32], round 89, the last stop, the Freesias' door [25,73]).

Now (quest_plan_base ``survival_stage_answer``, read by ``_note_contact``): the survival stage's cure,
Healing and haste answer no hostile and are no contact.  From the stop the round ends at [25,73] with
nothing met and the patrol detects (the absorbed powerful detection) and hunts the known ants.

Not today's earlier changes (88cc4cf1fc quest_detect_remaining, 721bde0130 the lure's walk): neither
reads the round's contact, and every tracked race is dead (quest_detect_remaining looks for tracked
members only; the summon steps are not under way, ``summon_state`` None).

Recorded: tests/fixtures/n1c-235-q33-sweep-dwell-1211 (tests/extract_n1c_235_q33_sweep_dwell_1211_fixture.py):
the process's town-arrival checkpoint (08:35:14), the records the process left at the stop
(quest-plan.pkl, sweep-kills.json, map-memory.pkl), the boards from turn 4640000 to the stop and the
capture's last decisions.

DECLARED CONSTRUCTED: the policy is restored as a restart restores it (the arrival checkpoint with the
records of the stop set to be read on its first board), which is how the halted bot resumes.  A board
decided is the latest recorded board that stood the player on the cell (else the stop board with the
player moved there), with its turn advanced 4 game turns a step and its messages cleared; on [27,66] it is
the board of the recorded dose there (4642708: the haste run out, speed 112, the ant index 4 in view at
(11,58)), and after the dose the next recorded board there (4642714, speed 122).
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

from hengbot import quest_plan_base, quest_room_sweep
from hengbot.latch_onset_capture import restore_checkpoint_bytes
from hengbot.model import parse_snapshot
from hengbot.policy import HengbotPolicy

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-235-q33-sweep-dwell-1211"
CASE = json.loads(lzma.decompress((FIXTURE / "boards.json.xz").read_bytes()).decode("utf-8", "surrogateescape"))
QUEST = 33
STOP_TURN = 4643269
STOP_CELL = (24, 32)
DOSE_CELL, DOSE_TURN, DOSED_TURN = (27, 66), 4642708, 4642714
TRACKED = (581, 393, 441, 489, 595)
GAME_TURNS_A_STEP = 4
STEPS = {"1": (1, -1), "2": (1, 0), "3": (1, 1), "4": (0, -1), "6": (0, 1), "7": (-1, -1), "8": (-1, 0), "9": (-1, 1)}
PATROL = "quest-patrol:"
DOSE = quest_plan_base.SPEED_REASON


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


def board_at(cell, step, dosed=False):
    """DECLARED CONSTRUCTED: the board decided with the player on ``cell`` (module docstring);
    ``dosed``: the haste was taken already, so on [27,66] the board after the recorded dose."""
    if tuple(cell) == DOSE_CELL:
        raw = copy.deepcopy(recorded_board(DOSED_TURN if dosed else DOSE_TURN))
    else:
        found = [raw for raw in CASE["boards"] if (raw["player"]["y"], raw["player"]["x"]) == tuple(cell)]
        raw = copy.deepcopy(found[-1] if found else recorded_board(STOP_TURN))
    raw["turn"], raw["messages"] = STOP_TURN + GAME_TURNS_A_STEP * step, []
    raw["player"]["y"], raw["player"]["x"] = cell
    return raw


def walk(count, start=STOP_CELL):
    """A restart at the stop deciding ``count`` boards with the player moved by the keys:
    [(cell, key, reason, sweep_round, found_nothing)]."""
    rows = []
    with tempfile.TemporaryDirectory() as scratch:
        deciding = restarted(Path(scratch))
        cell = start
        for step in range(count):
            dosed = any(row[2].startswith(DOSE) for row in rows)
            snapshot = parse_snapshot(board_at(cell, step, dosed), deciding._monrace_knowledge)
            key = str(deciding.choose_key(snapshot))
            deciding.confirm_key_posted(key)
            navigator = quest_plan_base._navigator(deciding, snapshot, QUEST)
            rows.append((cell, key, deciding.last_reason, navigator.sweep_round, navigator.sweep_found_nothing))
            if key in STEPS:
                dy, dx = STEPS[key]
                cell = (cell[0] + dy, cell[1] + dx)
    return rows


def revert():
    """Before this change: every answer but the walk's own steps was the round's contact."""
    return mock.patch.object(quest_plan_base, "survival_stage_answer", lambda reason: False)


class TheRecordingTest(unittest.TestCase):

    def test_every_tracked_summoner_dead_the_quest_open_and_the_rounds_walked(self):
        races = [race for race, _turn in CASE["sweep_kills"]["kills"]]
        self.assertEqual([races.count(race) for race in TRACKED], [3, 3, 3, 3, 3])
        board = recorded_board(STOP_TURN)
        self.assertEqual((board["player"]["y"], board["player"]["x"]), STOP_CELL)
        quest = next(quest for quest in board["progress"]["quests"] if quest["id"] == QUEST)
        self.assertEqual((quest["status"], quest["type"]), (1, 6))   # TAKEN, KILL_ALL
        self.assertEqual({row["reason"] for row in CASE["recorded"]}, {quest_room_sweep.WALK_REASON})
        held = pickle.loads(lzma.decompress((FIXTURE / "quest-plan.pkl.xz").read_bytes()))
        navigator = held["navigators"][QUEST]
        self.assertEqual((navigator.sweep_round, navigator.sweep_stage), (89, 21))
        self.assertFalse(navigator.sweep_found_nothing)
        self.assertIsNone(navigator.summon_state)
        # The dose board: the haste run out, an ant in view across the lava, beyond the shot's 10.
        dose = recorded_board(DOSE_TURN)
        self.assertEqual(((dose["player"]["y"], dose["player"]["x"]), dose["player"]["speed"]), (DOSE_CELL, 112))
        ant = next(monster for monster in dose["visible_monsters"] if monster["race_id"] == 548)
        self.assertGreater(max(abs(ant["y"] - DOSE_CELL[0]), abs(ant["x"] - DOSE_CELL[1])), 10)
        self.assertEqual(recorded_board(4642714)["player"]["speed"], 122)


class TheRoundEndTest(unittest.TestCase):

    def test_the_round_ends_empty_and_the_patrol_takes_the_floor(self):
        rows = walk(46)
        reasons = [reason for _cell, _key, reason, _round, _found in rows]
        self.assertIn(DOSE, {reason.split(":absorbed-power")[0] for reason in reasons}, rows)
        patrol = [index for index, reason in enumerate(reasons) if reason.startswith(PATROL)]
        self.assertTrue(patrol, rows)
        first = patrol[0]
        self.assertEqual(rows[first][3], 90)
        self.assertTrue(rows[first][4])
        self.assertTrue(all(reason.startswith(PATROL) for reason in reasons[first:]), rows[first:])

    def test_the_reverted_count_walks_the_next_round(self):
        with revert():
            rows = walk(46)
        reasons = [reason for _cell, _key, reason, _round, _found in rows]
        self.assertFalse([reason for reason in reasons if reason.startswith(PATROL)], rows)
        self.assertIn(DOSE, {reason.split(":absorbed-power")[0] for reason in reasons}, rows)
        self.assertEqual(rows[-1][3], 90)
        self.assertFalse(rows[-1][4])
        self.assertEqual(reasons[-1], quest_room_sweep.WALK_REASON)


class TheAnswerTest(unittest.TestCase):

    def test_the_survival_stage_answers_and_no_other(self):
        for reason in (quest_plan_base.CURE_REASON, quest_plan_base.HEAL_REASON, quest_plan_base.SPEED_REASON,
                       quest_plan_base.SPEED_REASON + ":absorbed-power"):
            self.assertTrue(quest_plan_base.survival_stage_answer(reason), reason)
        for reason in (quest_plan_base.MELEE_REASON, quest_plan_base.HOLD_REASON, "ranged:magic-eater-powerful",
                       quest_room_sweep.WALK_REASON, "quest-strategy:summoned-strike", None):
            self.assertFalse(quest_plan_base.survival_stage_answer(reason), reason)


if __name__ == "__main__":
    unittest.main()
