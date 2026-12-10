"""Quest 33 on n1-e life-009 (2026-12-11 03:22): the detection walk and the sweep walk pulled the player back and forth.

The chain (Zombie Magic-Eater Lv46, HP 982/982, telepathy, one absorbed Rod of Detection; sweep-kills:
the three Bokrugs, Queens, Gachapins and Dagons and one of the three Its):

 * The other two Its (race 393: EVIL, invisible, EMPTY_MIND, speed +0) died unnamed in the fight of
   turn 8559353-8559358 (「何かは死んだ。」, no kill line names them), so quest_alignment_split ``living``
   kept reading two alive and quest_detect_remaining looked for them over the whole floor.
 * The floor's casts at the planned 45 (the rod's Powerful Activation) are [15,39], then [15,40] for the
   two cells [15,39] leaves, (1,78) and (29,78).  A member not shown counted as covered only within
   ``stale_turns`` (10 moves: 100 game turns for an It) of a cast, and the absorbed rod recharges in
   460 (resting) to 940 game turns: the second powered cast never came while the first was fresh, so the
   write-off of the dead (``_write_off``) could not happen, though the powered casts from [1,55]
   (8564294) and [15,39] (8564495) left no cell an It could have stayed outside both (what [15,39]
   leaves is 55 king's moves from what [1,55] leaves; an It makes at most 21 in those 201 game turns).
 * On [15,39] the walk to the next cast's cell (``walk_key``) stepped east to [15,40]; there no ready
   power reached the two corners (the rod charging, the Detect Evil staff's 30), ``walk_key`` handed the
   board on and the sweep's walk to its stop [5,10] (the wait cell (14,1)) stepped west; off the cast
   cell ``walk_key`` stepped back east.  The livelock guard read two Teleport scrolls
   (``livelock:teleport-explore``), the walk came back each time, and the loop detector stopped the bot.

Now (quest_detect_remaining): a cast keeps covering, for a race, the cells a member could not have
reached from where the cast left it (``_unseen_room``: the cells outside each cast's area, spread by the
moves the race makes since; Chebyshev, walls ignored, so never smaller than the game's), so the two
casts above write the two Its off on the first board of the restart (the sweep then walks on to the stops
of the lower floor); and the walk to the next cast's cell is taken only with a
detection of the planned reach (45) ready now (``walk_key``, ``_reach_now``): with none, the sweep owns
the board and the Detect Evil staff is cast where the player stands, as before.

Recorded: tests/fixtures/n1e-009-q33-walk-loop-1211 (tests/extract_n1e_009_q33_walk_loop_1211_fixture.py):
the same process's town-arrival checkpoint (03:19:30), the records the process left at the stop
(quest-plan.pkl, sweep-kills.json, map-memory.pkl), the boards from turn 8563989 to the stop, the two
boards of the unnamed deaths and the capture's last 135 decisions.

DECLARED CONSTRUCTED: the policy is restored as a restart restores it (the arrival checkpoint with the
records of the stop set to be read on its first board), which is how the halted bot resumes.  The stop
board is decided again with its turn advanced 7 game turns a step (a step's time in the recording) and
its messages cleared, the player moved along the keys.  ``WalkOwnerTest`` keeps of the plan's casts only
the powered one on [15,39] (8564495), so nothing writes the Its off.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import json
import lzma
import pickle
import tempfile
import unittest
from pathlib import Path

from hengbot import quest_detect_remaining, quest_room_sweep
from hengbot.latch_onset_capture import restore_checkpoint_bytes
from hengbot.model import parse_snapshot
from hengbot.policy import HengbotPolicy

FIXTURE = Path(__file__).with_name("fixtures") / "n1e-009-q33-walk-loop-1211"
CASE = json.loads(lzma.decompress((FIXTURE / "boards.json.xz").read_bytes()).decode("utf-8", "surrogateescape"))
QUEST = 33
IT = 393
STOP_TURN = 8564536
CENTRE_CAST = ((15, 39), 8564495, quest_detect_remaining.POWERFUL_RAD, "detect-all")
NORTH_CAST = ((1, 55), 8564294, quest_detect_remaining.POWERFUL_RAD, "detect-all")
CORNERS = ((1, 78), (29, 78))
GAME_TURNS_A_STEP = 7
STEPS = {"1": (1, -1), "2": (1, 0), "3": (1, 1), "4": (0, -1), "6": (0, 1), "7": (-1, -1), "8": (-1, 0), "9": (-1, 1)}
DETECTION = "me-power:quest-remaining-unseen:"
UNNAMED_DEATH = "何かは死んだ。"


def restarted(scratch: Path, *, casts=None) -> HengbotPolicy:
    """The arrival policy with the stop's records to restore on its first board (a restart); ``casts``
    in place of the plan record's detections (``WalkOwnerTest``)."""
    deciding = restore_checkpoint_bytes(HengbotPolicy, lzma.decompress((FIXTURE / "policy.pkl.xz").read_bytes()))
    (scratch / "map-memory.pkl").write_bytes(lzma.decompress((FIXTURE / "map-memory.pkl.xz").read_bytes()))
    held = pickle.loads(lzma.decompress((FIXTURE / "quest-plan.pkl.xz").read_bytes()))
    if casts is not None:
        held["navigators"][QUEST].remain_detections = tuple(casts)
    (scratch / "quest-plan.pkl").write_bytes(pickle.dumps(held))
    (scratch / "sweep-kills.json").write_text(json.dumps(CASE["sweep_kills"]), encoding="utf-8")
    deciding._quest_plan_record_path = scratch / "quest-plan.pkl"
    deciding._map_memory_record_path = scratch / "map-memory.pkl"
    deciding._sweep_kill_record_path = scratch / "sweep-kills.json"
    for mark in ("_quest_plan_record_read", "_sweep_kill_record_read", "_map_memory_record_read"):
        deciding.__dict__.pop(mark, None)
    deciding._skill_exp_request_inflight = True
    return deciding


def decide(deciding, raw):
    snapshot = parse_snapshot(copy.deepcopy(raw), deciding._monrace_knowledge)
    key = str(deciding.choose_key(snapshot))
    deciding.confirm_key_posted(key)
    return snapshot, key, deciding.last_reason


def walk_on(deciding, boards: int):
    """[(cell, key, reason)] of the stop board decided ``boards`` times, the player moved along the keys."""
    raw = copy.deepcopy(stop_board())
    rows = []
    for _ in range(boards):
        raw["messages"] = []
        _snapshot, key, reason = decide(deciding, raw)
        rows.append(((raw["player"]["y"], raw["player"]["x"]), key, reason))
        raw["turn"] += GAME_TURNS_A_STEP
        if key in STEPS:
            dy, dx = STEPS[key]
            raw["player"]["y"] += dy
            raw["player"]["x"] += dx
    return rows


def stop_board():
    return CASE["boards"][-1]


def reversals(rows) -> int:
    """Steps that went back onto the cell the step before left."""
    cells = [cell for cell, _key, _reason in rows]
    return sum(1 for before, now in zip(cells, cells[2:]) if before == now)


class TheRecordingTest(unittest.TestCase):

    def test_the_walks_alternated_with_the_quest_open_and_two_its_unnamed(self):
        board = stop_board()
        self.assertEqual((board["turn"], (board["player"]["y"], board["player"]["x"])), (STOP_TURN, (15, 39)))
        quest = next(quest for quest in board["progress"]["quests"] if quest["id"] == QUEST)
        self.assertEqual((quest["status"], quest["type"]), (1, 6))   # TAKEN, KILL_ALL
        races = [race for race, _turn in CASE["sweep_kills"]["kills"]]
        self.assertEqual([races.count(race) for race in (581, IT, 441, 489, 595)], [3, 1, 3, 3, 3])
        self.assertTrue(any(UNNAMED_DEATH in message for row in CASE["unnamed"] for message in row["messages"]))
        tail = [(tuple(row["position"]), row["reason"]) for row in CASE["recorded"][-6:]]
        self.assertEqual({reason for _cell, reason in tail},
                         {quest_room_sweep.WALK_REASON, quest_detect_remaining.WALK_REASON})
        self.assertLessEqual({cell for cell, _reason in tail}, {(15, 38), (15, 39), (15, 40)})
        held = pickle.loads(lzma.decompress((FIXTURE / "quest-plan.pkl.xz").read_bytes()))
        casts = held["navigators"][QUEST].remain_detections
        self.assertIn(CENTRE_CAST, casts)
        self.assertIn(NORTH_CAST, casts)


class RestartTest(unittest.TestCase):

    def test_the_two_casts_write_the_its_off_and_the_sweep_walks_on(self):
        with tempfile.TemporaryDirectory() as scratch:
            deciding = restarted(Path(scratch))
            rows = walk_on(deciding, 30)
            navigator = deciding._quest_navigators[QUEST]
            plan = deciding.approved_quest_strategy(QUEST).engagement_plan["room_sweep"]
            self.assertEqual(navigator.split_kills.get(IT), 3)
            self.assertEqual([turn for race, turn in navigator.split_kill_turns if race == IT][-2:],
                             [STOP_TURN, STOP_TURN])   # on the restart's first board
            snapshot = parse_snapshot(copy.deepcopy(stop_board()), deciding._monrace_knowledge)
            self.assertEqual(quest_detect_remaining.missing(deciding, snapshot, navigator, plan), [])
            reasons = [reason for _cell, _key, reason in rows]
            self.assertNotIn(quest_detect_remaining.WALK_REASON, reasons)
            self.assertFalse([reason for reason in reasons if reason.startswith(DETECTION)])
            self.assertFalse([reason for reason in reasons if reason.startswith("livelock")])
            self.assertEqual(reversals(rows), 0, rows)


class WalkOwnerTest(unittest.TestCase):

    def test_no_walk_to_the_next_cast_cell_without_a_detection_of_the_planned_reach(self):
        with tempfile.TemporaryDirectory() as scratch:
            deciding = restarted(Path(scratch), casts=[CENTRE_CAST])
            rows = walk_on(deciding, 20)
            navigator = deciding._quest_navigators[QUEST]
            plan = deciding.approved_quest_strategy(QUEST).engagement_plan["room_sweep"]
            snapshot = parse_snapshot(copy.deepcopy(stop_board()), deciding._monrace_knowledge)
            self.assertEqual(quest_detect_remaining.missing(deciding, snapshot, navigator, plan), [IT])
            reasons = [reason for _cell, _key, reason in rows]
            self.assertNotIn(quest_detect_remaining.WALK_REASON, reasons)
            self.assertFalse([reason for reason in reasons if reason.startswith("livelock")])
            self.assertEqual(reversals(rows), 0, rows)
            self.assertIn(quest_room_sweep.WALK_REASON, reasons)


if __name__ == "__main__":
    unittest.main()
