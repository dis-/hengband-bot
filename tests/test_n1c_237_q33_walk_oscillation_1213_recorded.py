"""Quest 33 on n1-c life-237 (2026-12-13 06:57): the mixed assault's walk and the lure's walk undid each other.

n1-c life-237 (Zombie Magic-Eater Lv46, HP 890/890, telepathy, hasted by the absorbed Speed) was halted
by the server at turn 4855834 on [1,44], ``stall:floor-dwell:quest-strategy:mixed-assault-walk``: in its
last 1500 decisions 746 ``summoned-lure-walk`` and 739 ``mixed-assault-walk``, every cell of rows 1-2,
columns 41-53 walked about 35 times in 600 decisions, nothing in view.

The chain (the 193 decisions and 90 boards of the capture):

 * The sides were mixed, so the assault on the EVIL side was latched (quest_mixed_assault, owner
   2026-11-23 「加速して向かい、強引に邪悪側を排除する。」).  Its target, the Gachapin index 33 (race 441,
   +10) in its room at (22,58), was on a board only from [3,55]: telepathy reaches MAX_PLAYER_SIGHT 20
   (monster-update.cpp decide_sight_invisible_monster), and (22,58) is 20 from [3,55], 22 from [2,54].
 * From [3,55] the assault walked to it the way the walk goes, west along row 1 and down the centre
   corridor (x 39), out of telepathy's reach at once.  It read the Gachapin's cell as known only while
   the detections' memory of it was fresh (quest_detect_remaining ``kept_rows``, ``stale_turns`` 50 game
   turns at +10).  About 16 steps on, on [4,39]-[6,39], 51-55 game turns after the sighting, the cell
   went stale, the assault had no target, and the next rung, the lure of the steps after a summon
   (quest_summon_answer ``after_key``), walked back up and east toward its member's pulling cells
   (about (9,51)), through [3,55], where the Gachapin was sensed again: about 100 game turns a lap.

Now (quest_mixed_assault ``_targets``): the side's tracked members are read where a board last showed
them at any age, until that cell is looked at with nothing on it (quest_room_sweep ``_hunt_targets``, the
sweep hunt's reading).  The assault keeps the walk to (22,58) and gets there.

Recorded: tests/fixtures/n1c-237-q33-walk-oscillation-1213 (tests/extract_n1c_237_q33_walk_oscillation_1213_fixture.py):
the 90 boards of the quest floor before the stop and the capture's last 193 decisions.

DECLARED CONSTRUCTED: the policy is n1-c life-217's town arrival (tests/test_quest33_alignment_split
``recorded``), not life-237's: the capture has no checkpoint.  The navigator is built by deciding the
first board twice (the detection the policy casts there and the walk after it, standing for the casts the
floor had before the capture) and then given what the record shows and the capture does not hold: the
assault latched; the steps after a summon luring (``LURING``) one member, an ant of the Queens (index 203,
race 548, last at (21,56), read as coming, so its pulling cells about (9,51) are walked to); and the
Gachapin's last cell (22,58) at game turn 4855557, the board on which the assault began before the
first captured board.  With these, the reverted replay of the 89 later boards makes the record's
reason on every board (``ReplayTest``).  The walk-on boards are the stop board with its turn advanced 3
game turns a step (a step's time in the record), its messages cleared and the player moved along the
keys; nothing is shown on them, so the walk ends when (22,58) is looked at.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import json
import lzma
import unittest
from collections import Counter
from contextlib import ExitStack
from pathlib import Path
from unittest import mock

from hengbot import (quest_alignment_split, quest_detect_remaining, quest_exposure, quest_mixed_assault,
                     quest_summon_answer, quest_wait_placement)
from hengbot.model import parse_snapshot
from tests import test_n1c_235_q33_lure_approach_1211_recorded as lure_approach_235
from tests.test_quest33_alignment_split import QUEST, quest_dir, recorded

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-237-q33-walk-oscillation-1213"
CASE = json.loads(lzma.decompress((FIXTURE / "boards.json.xz").read_bytes()).decode("utf-8", "surrogateescape"))
GACHAPIN, GACHAPIN_RACE, GACHAPIN_CELL = 33, 441, (22, 58)
SEEN_BEFORE = 4855557          # the assault began on [3,55] on this board, before the first captured one
SENSED_CELL = (3, 55)
ANT, ANT_RACE, ANT_CELL = 203, 548, (21, 56)
STOP_TURN = 4855834
GAME_TURNS_A_STEP = 3
TELEPATHY = 20                 # MAX_PLAYER_SIGHT (monster-update.cpp decide_sight_invisible_monster)
ASSAULT = quest_mixed_assault.WALK_REASON
LURE = quest_summon_answer.LURE_WALK_REASON
HASTE = "quest-strategy:quaff-speed:absorbed-power"
STEPS = {"1": (1, -1), "2": (1, 0), "3": (1, 1), "4": (0, -1), "6": (0, 1), "7": (-1, -1), "8": (-1, 0), "9": (-1, 1)}


def recorded_board(turn):
    return next(raw for raw in CASE["boards"] if raw["turn"] == turn)


def cell_of(raw):
    return raw["player"]["y"], raw["player"]["x"]


class Deciding:
    """DECLARED CONSTRUCTED: life-217's arrival policy with the navigator the module docstring names."""

    def __init__(self):
        self.scratch, self.policy, _board = recorded("n1c-217")
        first = self.snapshot(CASE["boards"][0])
        self.policy._skill_exp_cache = (0, 0, first.player.level, self.policy._town_visit_epoch)
        for _ in range(2):
            self.policy.confirm_key_posted(str(self.policy.choose_key(first)))
        navigator = self.navigator
        navigator.mixed_assault = True
        navigator.summon_state = quest_summon_answer.LURING
        navigator.summon_group = {ANT: (ANT_RACE, ANT_CELL, False)}
        navigator.summon_comes = {ANT: True}
        navigator.summon_comes_basis = {ANT: (quest_wait_placement.hide_line(first), False)}
        navigator.remain_seen = {GACHAPIN: (GACHAPIN_RACE, GACHAPIN_CELL, SEEN_BEFORE)}

    @property
    def navigator(self):
        return self.policy._quest_navigators[QUEST]

    def snapshot(self, raw):
        return parse_snapshot(copy.deepcopy(raw), self.policy._monrace_knowledge)

    def decide(self, raw):
        key = str(self.policy.choose_key(self.snapshot(raw)))
        self.policy.confirm_key_posted(key)
        return key, self.policy.last_reason

    def close(self):
        self.scratch.cleanup()


def old_targets(policy, snapshot, navigator, plan, side):
    """``_targets`` before this change: on the board, then the kept cells while fresh (``kept_rows``);
    the member walked to is not kept past them."""
    split = quest_alignment_split.split_of(plan)
    rows = []
    for monster in quest_mixed_assault._known(snapshot):
        if quest_alignment_split._monster_side(policy, monster, split) == side:
            knowledge = policy._monrace_knowledge.get(monster.race_id)
            rows.append((bool(getattr(knowledge, "can_summon", False)),
                         (monster.position.y, monster.position.x), monster.index))
    for index, (race, cell, _turn) in quest_detect_remaining.kept_rows(policy, snapshot, navigator, plan).items():
        knowledge = policy._monrace_knowledge.get(race)
        if quest_alignment_split.side(knowledge) == side:
            rows.append((bool(getattr(knowledge, "can_summon", False)), tuple(cell), index))
    return rows


def revert():
    return (mock.patch.object(quest_mixed_assault, "_targets", old_targets),)


def replay(*, reverted=False):
    """[(turn, cell, key, reason)] of the 89 recorded boards after the first, decided in order."""
    with ExitStack() as stack:
        for patch in (revert() if reverted else ()):
            stack.enter_context(patch)
        deciding = Deciding()
        try:
            return [(raw["turn"], cell_of(raw), *deciding.decide(raw)) for raw in CASE["boards"][1:]]
        finally:
            deciding.close()


def sensed(cell) -> bool:
    """Telepathy shows the Gachapin from ``cell`` (MAX_PLAYER_SIGHT 20; ``TheRecordingTest`` checks the
    record agrees on every board)."""
    return quest_exposure.game_distance(cell, GACHAPIN_CELL) <= TELEPATHY


def walk_board(cell, step):
    """DECLARED CONSTRUCTED: the stop board with the player on ``cell``; the Gachapin as the board of
    4855763 showed it while ``sensed``."""
    raw = copy.deepcopy(recorded_board(STOP_TURN))
    raw["turn"], raw["messages"] = STOP_TURN + GAME_TURNS_A_STEP * step, []
    raw["player"]["y"], raw["player"]["x"] = cell
    if sensed(cell):
        raw["detected_monsters"] = [copy.deepcopy(next(
            monster for monster in recorded_board(4855763)["detected_monsters"] if monster["index"] == GACHAPIN))]
    return raw


def walk(count, *, reverted=False):
    """A restart at the stop, its record restored as the stop left it (the Gachapin last at 4855763, no
    walk's member: the record of the build that stopped has none), deciding ``count`` boards with the
    player moved by the keys: [(cell, key, reason)]."""
    rows = []
    with ExitStack() as stack:
        for patch in (revert() if reverted else ()):
            stack.enter_context(patch)
        deciding = Deciding()
        deciding.navigator.remain_seen = {GACHAPIN: (GACHAPIN_RACE, GACHAPIN_CELL, 4855763)}
        try:
            cell = cell_of(recorded_board(STOP_TURN))
            for step in range(count):
                key, reason = deciding.decide(walk_board(cell, step))
                rows.append((cell, key, reason))
                if key in STEPS:
                    dy, dx = STEPS[key]
                    cell = (cell[0] + dy, cell[1] + dx)
        finally:
            deciding.close()
    return rows


def reversals(cells) -> int:
    """Steps that went back onto the cell the step before left."""
    return sum(1 for before, between, now in zip(cells, cells[1:], cells[2:]) if before == now != between)


class _Quest(unittest.TestCase):
    def setUp(self):
        if quest_dir() is None:
            self.skipTest("the Hengband quest data is not available")


class TheRecordingTest(unittest.TestCase):

    def test_the_two_walks_took_turns(self):
        reasons = Counter(row["reason"] for row in CASE["recorded"])
        self.assertEqual(reasons[LURE] + reasons[ASSAULT] + reasons[HASTE] + reasons["survival:mana-absorb"],
                         len(CASE["recorded"]))
        self.assertGreater(reasons[LURE], 80)
        self.assertGreater(reasons[ASSAULT], 80)
        # Each lap: the lure hands over to the assault on [3,55], the assault to the lure on [4..6,39].
        rows = [row for row in CASE["recorded"] if row["reason"] in (LURE, ASSAULT)]
        handovers = [(row["reason"], tuple(row["position"])) for before, row in zip(rows, rows[1:])
                     if row["reason"] != before["reason"]]
        self.assertGreaterEqual(len(handovers), 10)
        for reason, cell in handovers:
            if reason == ASSAULT:
                self.assertEqual(cell, SENSED_CELL)
            else:
                self.assertIn(cell, {(4, 39), (5, 39), (6, 39)})

    def test_the_gachapin_was_sensed_only_from_the_east_cell(self):
        for raw in CASE["boards"]:
            shown = [monster for monster in (*raw["visible_monsters"], *raw["detected_monsters"])
                     if monster["index"] == GACHAPIN]
            # On the board exactly where telepathy reaches it (``sensed``, the walk-on boards' model).
            self.assertEqual(bool(shown), sensed(cell_of(raw)), raw["turn"])
            if shown:
                self.assertEqual(cell_of(raw), SENSED_CELL)
                self.assertEqual((shown[0]["race_id"], shown[0]["y"], shown[0]["x"]), (GACHAPIN_RACE, *GACHAPIN_CELL))
        on_board = [raw["turn"] for raw in CASE["boards"] if any(
            monster["index"] == GACHAPIN for monster in raw["detected_monsters"])]
        self.assertEqual(on_board, [4855660, 4855763])
        # Game distance 20 from [3,55] (MAX_PLAYER_SIGHT), 22 from [2,54].
        self.assertEqual(quest_exposure.game_distance(SENSED_CELL, GACHAPIN_CELL), 20)
        self.assertEqual(quest_exposure.game_distance((2, 54), GACHAPIN_CELL), 22)
        board = recorded_board(STOP_TURN)
        self.assertEqual(cell_of(board), (1, 44))
        quest = next(quest for quest in board["progress"]["quests"] if quest["id"] == QUEST)
        self.assertEqual((quest["status"], quest["type"]), (1, 6))   # TAKEN, KILL_ALL

    def test_the_lure_came_back_when_the_kept_cell_went_stale(self):
        """The assault gave the board to the lure 51-55 game turns after each sighting: the +10
        Gachapin's fresh window is 50 (quest_detect_remaining ``stale_turns``)."""
        rows = CASE["recorded"]
        began = [row["turn"] for before, row in zip(rows, rows[1:])
                 if row["reason"] == ASSAULT and before["reason"] == LURE]
        ended = [row["turn"] for before, row in zip(rows, rows[1:])
                 if row["reason"] == LURE and before["reason"] in (ASSAULT, HASTE)]
        ended = [turn for turn in ended if turn > began[0]]
        gaps = [end - start for start, end in zip(began, ended)]
        self.assertGreaterEqual(len(gaps), 4)
        for gap in gaps:
            self.assertTrue(50 < gap <= 56, gaps)


class ReplayTest(_Quest):

    def test_the_reverted_replay_makes_the_recorded_reasons(self):
        """The reconstruction: without the change, every board the record decided gets its reason."""
        made = replay(reverted=True)
        recorded_reasons = {row["turn"]: row["reason"] for row in CASE["recorded"]}
        self.assertEqual(len(made), 89)
        decided = [(turn, reason) for turn, _cell, _key, reason in made if turn in recorded_reasons]
        self.assertEqual(len(decided), 88)   # the stop board's decision is not in the capture
        self.assertEqual(decided, [(turn, recorded_reasons[turn]) for turn, _reason in decided])

    def test_the_assault_keeps_the_walk_on_every_recorded_board(self):
        made = replay()
        reasons = Counter(reason for *_head, reason in made)
        self.assertEqual(set(reasons), {ASSAULT, HASTE}, reasons)


class WalkOnTest(_Quest):

    def test_from_the_stop_the_walk_goes_to_the_gachapin_without_a_step_back(self):
        """The lure until telepathy shows the Gachapin, then the assault's walk to it without a step
        back or a lure, until the shot at it."""
        rows = walk(56)
        first = next(number for number, row in enumerate(rows) if row[2] == ASSAULT)
        self.assertEqual({reason for _cell, _key, reason in rows[:first]}, {LURE})
        self.assertTrue(sensed(rows[first][0]))
        after = rows[first:]
        self.assertNotIn(LURE, {reason for _cell, _key, reason in after}, rows)
        walked = [cell for cell, _key, reason in after if reason == ASSAULT]
        self.assertGreaterEqual(len(walked), 40, rows)
        self.assertEqual(reversals(walked), 0, rows)
        # It gets there: the last board is no step, the Gachapin 5 or less away.
        cell, key, _reason = rows[-1]
        self.assertNotIn(key, STEPS, rows)
        self.assertLessEqual(quest_exposure.game_distance(cell, GACHAPIN_CELL), 5)

    def test_the_reverted_walk_turns_back_to_the_lure(self):
        rows = walk(40, reverted=True)
        reasons = [reason for _cell, _key, reason in rows]
        handed_back = [number for number in range(1, len(reasons))
                       if reasons[number] == LURE and reasons[number - 1] == ASSAULT]
        self.assertTrue(handed_back, rows)
        self.assertGreater(reversals([cell for cell, *_rest in rows]), 1, rows)


class UnchangedTest(_Quest):

    def test_a_target_on_the_board_is_walked_to_as_before(self):
        """The board of the sighting on [3,55]: the same step under the same reason with and without."""
        rows = []
        for reverted in (False, True):
            with ExitStack() as stack:
                for patch in (revert() if reverted else ()):
                    stack.enter_context(patch)
                deciding = Deciding()
                try:
                    rows.append(deciding.decide(recorded_board(4855763)))
                finally:
                    deciding.close()
        self.assertEqual(rows[0], rows[1])
        self.assertEqual(rows[0][1], ASSAULT)

    def test_a_stale_member_never_walked_to_is_no_target(self):
        """n1-c life-235's stop (the assault latched, three Bokrugs last shown 1371 game turns before,
        no walk's member): the same rows with and without the change, no assault's walk."""
        now = lure_approach_235.walk(10)
        with revert()[0]:
            before = lure_approach_235.walk(10)
        self.assertEqual(now, before)
        self.assertNotIn(ASSAULT, {reason for _cell, _key, reason in now})

    def test_the_walks_member_is_dropped_when_its_cell_is_looked_at_empty(self):
        """DECLARED CONSTRUCTED: the stop board with the player beside (22,58) and nothing shown: the
        goal is dropped, so a stale cell no walk goes for again."""
        deciding = Deciding()
        try:
            navigator = deciding.navigator
            navigator.remain_seen = {GACHAPIN: (GACHAPIN_RACE, GACHAPIN_CELL, SEEN_BEFORE)}
            navigator.mixed_assault_goal = GACHAPIN
            raw = copy.deepcopy(recorded_board(STOP_TURN))
            raw["turn"] = STOP_TURN + 600
            raw["player"]["y"], raw["player"]["x"] = (GACHAPIN_CELL[0] + 2, GACHAPIN_CELL[1] - 1)
            snapshot = deciding.snapshot(raw)
            plan = deciding.policy.approved_quest_strategy(QUEST).engagement_plan["room_sweep"]
            targets = quest_mixed_assault._targets(deciding.policy, snapshot, navigator, plan,
                                                   quest_alignment_split.EVIL)
            self.assertEqual(targets, [])
            self.assertIsNone(navigator.mixed_assault_goal)
        finally:
            deciding.close()

    def test_away_from_its_cell_the_walks_member_stays_the_target_at_any_age(self):
        deciding = Deciding()
        try:
            navigator = deciding.navigator
            navigator.remain_seen = {GACHAPIN: (GACHAPIN_RACE, GACHAPIN_CELL, SEEN_BEFORE)}
            navigator.mixed_assault_goal = GACHAPIN
            raw = copy.deepcopy(recorded_board(STOP_TURN))
            raw["turn"] = STOP_TURN + 600
            snapshot = deciding.snapshot(raw)
            plan = deciding.policy.approved_quest_strategy(QUEST).engagement_plan["room_sweep"]
            targets = quest_mixed_assault._targets(deciding.policy, snapshot, navigator, plan,
                                                   quest_alignment_split.EVIL)
            self.assertEqual(targets, [(True, GACHAPIN_CELL, GACHAPIN)])
        finally:
            deciding.close()


if __name__ == "__main__":
    unittest.main()
