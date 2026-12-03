"""Quest 33 on n1-b life-424 (2026-12-01 19:56:27-19:57:24): the sweep stopped by name with the three
Dagons asleep in a room its walk may not enter.

The chain (Klackon Magic-Eater Lv46, HP 646/687, +20, telepathy; sweep-kills: the three Bokrugs and the
three Its):

 * 19:57:20 (turn 16656686-16656692, [15,39]): the powered Rod of Detection showed the rest of the floor.
   The three 父なる『ダゴン』 (race 595, EVIL, vision 12) lay asleep at [20,45], [21,47] and [22,45];
   the Gachapins and the Queens in their rooms east of them.
 * No stop had anything coming (the wait reader awaits the awake only), 段2's lure waits for every Dagon
   dead and 段3 for the Queens: a full pass of the stops found nothing to walk or hold.  The hunt of the
   known Dagons walks beside them by the plan's walk, and every cell of their room lies within 30 of a
   living Queen (vision 30): both sides act there, the split refuses it.  The sweep stopped by name on
   [14,35], quest:blocked:sweep-nothing-comes, and the bot was halted.

Now (quest_sweep_end): the sleepers the hunt may not walk up to are woken from the nearest cell the
plan's walk reaches where the game processes them (their vision 12: [15,40], 7 from [20,45], out of every
Queen's 30), the player waiting there up to WAKE_HOLD_TURNS holds each; a Dagon shown awake has the stops
read again (it is awaited then); with every sleeper's holds spent the floor is given up (Recall read, the
quest fails: owner 2026-11-17 「固定クエストの失敗処理（諦めて帰還）はそんなに手厚くしなくていい」).

Supervisor 2026-12-03 (in-game decision): a sleeping monster does not act, so the sleeping Dagons make no
cell where both sides act (quest_alignment_split ``summoners``: they act only beside, where the blow wakes
them), and with only them left asleep inside the Queens' range (``dormant_races``) the lure phase of the
Queens' side is the next step (``DormantTest``, ``RestartTest``).  The wake and the give-up above stay the
last resort (``phase_held_by_the_dagons``, ``GiveUpTest``).

Recorded: tests/fixtures/n1b-424-q33-sleepers-1201 (tests/extract_n1b_424_q33_sleepers_1201_fixture.py):
the same process's town-arrival checkpoint (19:55:34), the records the process left at the stop
(quest-plan.pkl, sweep-kills.json, map-memory.pkl), the stop board, the detection board and the quest
visit's decisions.

DECLARED CONSTRUCTED: the policy is restored as a restart restores it (the arrival checkpoint with the
records of the stop set to be read on its first board), which is how the halted bot resumes.  The walk
moves the player along the keys on the stop board; a powered detection's board shows what the detection
board showed (the boards after a cast); ``WakeTest`` shows one Dagon awake from a given board on, and
``GiveUpTest`` spends the sleepers' holds and shows the recall counting down after it is read.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import json
import lzma
import tempfile
import unittest
from unittest import mock
from pathlib import Path

from hengbot import quest_alignment_split, quest_exposure, quest_lure_approach, quest_room_sweep, quest_sweep_end
from hengbot.latch_onset_capture import restore_checkpoint_bytes
from hengbot.model import parse_snapshot
from hengbot.policy import HengbotPolicy

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-424-q33-sleepers-1201"
CASE = json.loads(lzma.decompress((FIXTURE / "boards.json.xz").read_bytes()).decode("utf-8", "surrogateescape"))
QUEST = 33
DAGON = 595
QUEEN = 581
STOP_REASON = "quest:blocked:sweep-nothing-comes"
STEPS = {"1": (1, -1), "2": (1, 0), "3": (1, 1), "4": (0, -1), "6": (0, 1), "7": (-1, -1), "8": (-1, 0), "9": (-1, 1)}
DETECTION = "me-power:quest-remaining-unseen:"
GAME_TURNS_A_HOLD = 33   # +20: energy 30 a game turn, 100 to act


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
    return deciding


def decide(deciding, raw):
    snapshot = parse_snapshot(copy.deepcopy(raw), deciding._monrace_knowledge)
    key = str(deciding.choose_key(snapshot))
    deciding.confirm_key_posted(key)
    return snapshot, key, deciding.last_reason


def dagons(raw):
    return [monster for monster in (*raw["visible_monsters"], *raw["detected_monsters"])
            if monster["race_id"] == DAGON]


def nearest_dagon(cell) -> int:
    return min(quest_exposure.game_distance(cell, (monster["y"], monster["x"])) for monster in dagons(CASE["stop_board"]))


class Walk:
    """The stop board decided again and again with the player moved by the keys; a cast's next board
    shows the detection board's monsters; ``awake_from`` shows the first Dagon awake from that decision."""

    def __init__(self, deciding, *, awake_from=None, recall_after_read=False):
        self.deciding, self.raw = deciding, copy.deepcopy(CASE["stop_board"])
        self.awake_from, self.recall_after_read = awake_from, recall_after_read
        self.rows, self.last_key = [], ""

    def run(self, count, until=None):
        for _ in range(count):
            step = len(self.rows)
            self.raw["turn"] = CASE["stop_board"]["turn"] + GAME_TURNS_A_HOLD * step
            self.raw["messages"] = []
            shown = CASE["detection_board"] if self.last_key[:1] in ("U", "m") else CASE["stop_board"]
            monsters = copy.deepcopy(shown["detected_monsters"])
            if self.awake_from is not None and step >= self.awake_from:
                first = dagons(CASE["stop_board"])[0]["index"]
                for monster in monsters:
                    if monster["index"] == first:
                        monster["asleep"] = False
            self.raw["detected_monsters"] = monsters
            here = (self.raw["player"]["y"], self.raw["player"]["x"])
            _snapshot, key, reason = decide(self.deciding, self.raw)
            self.rows.append((here, key, reason))
            self.last_key = key
            if reason == quest_sweep_end.GIVE_UP_RECALL_REASON and self.recall_after_read:
                self.raw["player"]["recalling"] = True
            if key in STEPS:
                dy, dx = STEPS[key]
                self.raw["player"]["y"] += dy
                self.raw["player"]["x"] += dx
            if until is not None and until(reason):
                break
        return self.rows


class TheRecordingTest(unittest.TestCase):

    def test_the_stop_came_with_the_dagons_asleep_in_the_queens_reach(self):
        last = CASE["recorded"][-1]
        self.assertEqual((last["turn"], last["position"], last["reason"]), (16656713, [14, 35], STOP_REASON))
        races = [race for race, _turn in CASE["sweep_kills"]["kills"]]
        self.assertEqual((races.count(393), races.count(489), races.count(DAGON)), (3, 3, 0))
        shown = dagons(CASE["stop_board"])
        self.assertEqual(sorted((monster["y"], monster["x"], monster["asleep"]) for monster in shown),
                         [(20, 45, True), (21, 47, True), (22, 45, True)])
        queens = [monster for monster in CASE["detection_board"]["detected_monsters"] if monster["race_id"] == QUEEN]
        self.assertEqual(len(queens), 3)
        quest = next(quest for quest in CASE["stop_board"]["progress"]["quests"] if quest["id"] == QUEST)
        self.assertEqual(quest["status"], 1)   # taken, not completed
        reasons = [row["reason"] for row in CASE["recorded"]]
        self.assertIn("quest-strategy:detect-remaining-walk", reasons)
        self.assertNotIn(quest_room_sweep.HUNT_REASON, reasons)   # no walk reached beside a Dagon

    def test_every_cell_beside_a_dagon_is_refused_by_the_split(self):
        with tempfile.TemporaryDirectory() as scratch:
            deciding = restarted(Path(scratch))
            snapshot, _key, _reason = decide(deciding, CASE["stop_board"])
            navigator = deciding._quest_navigators[QUEST]
            plan = deciding.approved_quest_strategy(QUEST).engagement_plan["room_sweep"]
            refused = quest_alignment_split.refused_cells(deciding, snapshot, navigator, plan)
            for monster in dagons(CASE["stop_board"]):
                beside = {(monster["y"] + dy, monster["x"] + dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1)
                          if (dy or dx) and navigator.battlefield.terrain.get((monster["y"] + dy, monster["x"] + dx))
                          in quest_exposure.STAND_KINDS}
                self.assertTrue(beside)
                self.assertLessEqual(beside, refused, monster)


LURE_WALK = "quest-strategy:lure-walk"
BREEDER_HUNT = "quest-strategy:breeder-hunt"


def phase_held_by_the_dagons():
    """The reading before the supervisor's decision of 2026-12-03: the sleeping Dagons hold the lure
    phase (no race dormant), so the stops' end wakes them or gives the floor up."""
    return mock.patch.object(quest_alignment_split, "dormant_races", return_value=frozenset())


class DormantTest(unittest.TestCase):
    """Supervisor 2026-12-03 (in-game decision): a sleeping monster does not act, so it does not make a
    cell where both sides act; with only sleepers inside a living summoner's range left, the awake
    summoner of the other side is the next target."""

    def test_the_sleeping_dagons_act_only_beside_and_are_dormant(self):
        with tempfile.TemporaryDirectory() as scratch:
            deciding = restarted(Path(scratch))
            snapshot, _key, _reason = decide(deciding, CASE["stop_board"])
            navigator = deciding._quest_navigators[QUEST]
            plan = deciding.approved_quest_strategy(QUEST).engagement_plan["room_sweep"]
            rows = quest_alignment_split.summoners(deciding, snapshot, navigator, plan)
            self.assertEqual(sorted(cell for _side, cell, reach in rows if reach == quest_alignment_split.SLEEPER_REACH),
                             [(20, 45), (21, 47), (22, 45)])
            self.assertEqual(quest_alignment_split.dormant_races(deciding, snapshot, navigator, plan), {DAGON})
            self.assertTrue(quest_lure_approach.active(deciding, snapshot, navigator, plan))
            # Woken on [15,40] (7 from [20,45], 31 from the nearest Queen) a Dagon acts out of contact;
            # beside it, inside a Queen's 30, it would act in contact.
            dagon = next(monster for monster in snapshot.detected_monsters if monster.race_id == DAGON)
            self.assertFalse(quest_alignment_split.wakes_into_contact(deciding, snapshot, navigator, plan, dagon, (15, 40)))
            self.assertTrue(quest_alignment_split.wakes_into_contact(
                deciding, snapshot, navigator, plan, dagon, (dagon.position.y - 1, dagon.position.x + 1)))


class RestartTest(unittest.TestCase):

    def test_the_stop_board_takes_the_lure_phase_next(self):
        with tempfile.TemporaryDirectory() as scratch:
            rows = Walk(restarted(Path(scratch))).run(30)
        reasons = [reason for _here, _key, reason in rows]
        self.assertEqual(rows[0][2], LURE_WALK)
        self.assertIn(rows[0][1], STEPS)
        self.assertGreaterEqual(reasons.count(LURE_WALK), 5, rows)
        # No wake, no give-up, no stop: the plan has a next step (the walk to the lure's cells by the
        # door [16,39]; the red worm mass the detection shows is hunted on the same way).
        self.assertLessEqual(set(reasons), {LURE_WALK, BREEDER_HUNT, "quest-strategy:detect-remaining-walk"}
                             | {reason for reason in reasons if reason.startswith(DETECTION)})

    def test_held_by_the_dagons_the_stop_board_walks_to_wake_them_and_holds_there(self):
        with tempfile.TemporaryDirectory() as scratch, phase_held_by_the_dagons():
            rows = Walk(restarted(Path(scratch))).run(30)
        reasons = [reason for _here, _key, reason in rows]
        self.assertNotIn(STOP_REASON, reasons)
        self.assertEqual(rows[0][2], quest_sweep_end.WAKE_WALK_REASON)
        walked = [here for here, key, reason in rows if reason == quest_sweep_end.WAKE_WALK_REASON]
        held = [here for here, key, reason in rows if reason == quest_sweep_end.WAKE_HOLD_REASON]
        self.assertGreaterEqual(len(held), 5, rows)
        distances = [nearest_dagon(here) for here in walked]
        self.assertEqual(distances, sorted(distances, reverse=True), rows)
        self.assertEqual({here for here in held}, {(15, 40)})
        self.assertEqual(nearest_dagon((15, 40)), 7)


class WakeTest(unittest.TestCase):

    def test_a_dagon_awake_has_the_stops_read_again(self):
        with tempfile.TemporaryDirectory() as scratch:
            walk = Walk(restarted(Path(scratch)), awake_from=16)
            rows = walk.run(24)
        before, after = rows[:16], rows[16:]
        self.assertIn(LURE_WALK, {reason for _here, _key, reason in before})
        after_reasons = {reason for _here, _key, reason in after}
        # Awake, the Dagon acts: not dormant, the lure waits for it again and the stops await it.
        self.assertTrue(after_reasons & {quest_room_sweep.WALK_REASON, quest_room_sweep.HOLD_REASON}, after)
        self.assertNotIn(LURE_WALK, after_reasons)
        self.assertNotIn(STOP_REASON, after_reasons)


class GiveUpTest(unittest.TestCase):

    def test_with_nothing_to_wake_left_the_quest_is_given_up_as_the_last_resort(self):
        with tempfile.TemporaryDirectory() as scratch, phase_held_by_the_dagons():
            deciding = restarted(Path(scratch))
            walk = Walk(deciding, recall_after_read=True)
            walk.run(1)
            navigator = deciding._quest_navigators[QUEST]
            navigator.sweep_wake = {monster["index"]: quest_sweep_end.WAKE_HOLD_TURNS
                                    for monster in dagons(CASE["stop_board"])}
            rows = walk.run(12)
        reasons = [reason for _here, _key, reason in rows[1:]]
        self.assertIn(quest_sweep_end.GIVE_UP_RECALL_REASON, reasons)
        read = reasons.index(quest_sweep_end.GIVE_UP_RECALL_REASON)
        self.assertLessEqual(set(reasons[read + 1:]), {quest_sweep_end.GIVE_UP_WAIT_REASON, BREEDER_HUNT}
                             | {reason for reason in reasons if reason.startswith(DETECTION)})
        self.assertEqual(deciding._unviable_quest_floor, tuple(CASE["stop_board"]["floor"][key]
                                                               for key in ("dungeon_id", "level", "quest_id")))
        self.assertNotIn(STOP_REASON, reasons)


if __name__ == "__main__":
    unittest.main()
