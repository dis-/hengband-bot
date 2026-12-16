"""Quest 33 on n1-d life-012 (2026-12-17 01:47 and 01:51): the mixed assault's walk stepped back and forth.

n1-d life-012 (Zombie Magic-Eater Lv46, hasted) was stopped twice on the quest floor [0,45,33] with
``loop-detected`` (``navigation exhausted``): ``quest-strategy:mixed-assault-walk`` sent '9' from (12,37)
and '1' from (11,38) in turn (01:47:02-01:47:04, HP 889/890, the 3-turn prediction 72), and four
minutes after the restart '1' from (26,38) and '9' from (27,37) (01:50:56-01:51:01).

The walk's target did not change: the replay holds ``navigator.mixed_assault_goal`` on the same member
(index 10, the Gachapin last at (20,57)) on every board of both stops.  What changed from cell to cell
is the walk's way: it went round the monsters each cell showed (quest_room_sweep ``_path`` with
``board.occupied``).  On (12,37) two 巨大火アリ (race 548, the Queens' ants: GOOD, not the side the
assault strikes) stood on (13,37) beside the player and (14,37) in the corridor down, so the way went
back by (11,38), where they were out of view and the way led through (12,37) again.  On (26,38) a
monster on the north way sent the walk south by (27,37), where it was out of view and the north way by
(26,38) was the shorter.  Now (quest_mixed_assault ``_through``): the way is chosen through the
monsters, a hostile of either side beside the player on its next cell is struck (the plan's blow).

The stops themselves: the two-cell alternation of the same reason, twice, then again on the same floor,
is the pingpong guard's escalation (pingpong_guard ``observe``: ``policy._nav_exhausted``), which on a
quest floor that cannot be left is the visible ``livelock:exhausted`` stop (policy_navigation
``_navigation_livelock_key``).  The guard reads only the moves, not kills; the replay of the first stop
ends on that stop.

Recorded: tests/fixtures/n1d-012-q33-assault-flip-1217 (tests/extract_n1d_012_q33_assault_flip_1217_fixture.py):
the boards and decisions of the quest floor in the two captures.

DECLARED CONSTRUCTED: the policy is n1-c life-217's town arrival (tests/test_quest33_alignment_split
``recorded``), not life-012's: the captures hold no restorable checkpoint.  The navigator is built by
deciding the first board twice and then latching the assault (``mixed_assault``), as the record shows.
The policy is not life-012's, so its fight before the walk differs (which device, which blow); on the
assault's walk the replay without the change makes the record's keys: the first stop's last run of
walks and the stop board, the second stop's walk from 7717238.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import json
import lzma
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest import mock

from hengbot import quest_mixed_assault, quest_plan_base
from hengbot.model import parse_snapshot
from tests.test_quest33_alignment_split import QUEST, quest_dir, recorded

FIXTURE = Path(__file__).with_name("fixtures") / "n1d-012-q33-assault-flip-1217"
ASSAULT = quest_mixed_assault.WALK_REASON
MELEE = quest_plan_base.MELEE_REASON
ANT_RACE = 548                       # 巨大火アリ, a Queen's summon (GOOD)
GOAL = 10                            # the member the walk went for on every walk board of both stops
FLIP_1 = {(12, 37): "9", (11, 38): "1"}
FLIP_2 = {(27, 37): "9", (26, 38): "1"}
BACK_1 = {(12, 37): "9"}            # the step back to the cell the walk came from
BACK_2 = {(26, 38): "1"}            # the step off the north way, which (27,37) undid
WALK_2 = 7717238                     # the second stop's walk after its last blow
STEPS = {"1": (1, -1), "2": (1, 0), "3": (1, 1), "4": (0, -1), "6": (0, 1), "7": (-1, -1), "8": (-1, 0), "9": (-1, 1)}


def load(number):
    return json.loads(lzma.decompress((FIXTURE / f"stop{number}.json.xz").read_bytes()).decode(
        "utf-8", "surrogateescape"))


STOP_1, STOP_2 = load(1), load(2)


def cell_of(raw):
    return raw["player"]["y"], raw["player"]["x"]


def last_walk_run(case) -> list[dict]:
    """The recorded decisions of the last unbroken run of the assault's walk."""
    rows = case["recorded"]
    start = len(rows)
    while start and rows[start - 1]["reason"] == ASSAULT:
        start -= 1
    return rows[start:]


class Deciding:
    """DECLARED CONSTRUCTED: life-217's arrival policy with the navigator the module docstring names."""

    def __init__(self, case):
        self.scratch, self.policy, _board = recorded("n1c-217")
        first = self.snapshot(case["boards"][0])
        self.policy._skill_exp_cache = (0, 0, first.player.level, self.policy._town_visit_epoch)
        for _ in range(2):
            self.policy.confirm_key_posted(str(self.policy.choose_key(first)))
        self.navigator.mixed_assault = True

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


def replay(case, *, reverted=False):
    """[(turn, cell, key, reason, goal)] of the case's boards after the first, decided in order.
    ``reverted``: without ``_through`` (the walk round the monsters seen, as before)."""
    with ExitStack() as stack:
        if reverted:
            stack.enter_context(mock.patch.object(quest_mixed_assault, "_through",
                                                  lambda *args, **kwargs: None, create=True))
        deciding = Deciding(case)
        try:
            return [(raw["turn"], cell_of(raw), *deciding.decide(raw), deciding.navigator.mixed_assault_goal)
                    for raw in case["boards"][1:]]
        finally:
            deciding.close()


def ant_on(raw, cell) -> bool:
    return any(monster["race_id"] == ANT_RACE and (monster["y"], monster["x"]) == cell
               for monster in raw["visible_monsters"])


def flips(rows, flip) -> int:
    """Boards on one of the two cells that send the record's step to the other."""
    return sum(1 for _turn, cell, key, reason, _goal in rows if flip.get(cell) == key and reason == ASSAULT)


class _Quest(unittest.TestCase):
    def setUp(self):
        if quest_dir() is None:
            self.skipTest("the Hengband quest data is not available")


class TheRecordingTest(unittest.TestCase):

    def test_both_stops_end_in_a_two_cell_flip_of_the_assault_walk(self):
        for case, flip in ((STOP_1, FLIP_1), (STOP_2, FLIP_2)):
            tail = case["recorded"][-4:]
            self.assertEqual({row["reason"] for row in tail}, {ASSAULT})
            self.assertEqual({tuple(row["position"]) for row in tail}, set(flip))
            self.assertEqual([flip[tuple(row["position"])] for row in tail], [row["key"] for row in tail])
        self.assertGreaterEqual(min(row["hp"] for row in STOP_1["recorded"][-8:]), 880)

    def test_on_the_first_stop_the_ants_stood_in_the_corridor_by_12_37(self):
        on_cell = [raw for raw in STOP_1["boards"] if cell_of(raw) == (12, 37)]
        self.assertGreaterEqual(len(on_cell), 4)
        self.assertTrue(all(ant_on(raw, (13, 37)) for raw in on_cell))
        self.assertFalse(any(ant_on(raw, (13, 37)) for raw in STOP_1["boards"] if cell_of(raw) == (11, 38)))


class ReplayTest(_Quest):

    @classmethod
    def setUpClass(cls):
        if quest_dir() is None:
            return
        cls.main_1 = replay(STOP_1, reverted=True)
        cls.branch_1 = replay(STOP_1)
        cls.main_2 = replay(STOP_2, reverted=True)
        cls.branch_2 = replay(STOP_2)

    def test_without_the_change_the_first_stop_is_made_again(self):
        """Main: the record's key on every board of the last walk run, the same member walked to, the
        two-cell flip, and the stop on the last board."""
        run = {row["turn"]: row["key"] for row in last_walk_run(STOP_1)}
        self.assertGreater(len(run), 40)
        made = [(turn, key, reason, goal) for turn, _cell, key, reason, goal in self.main_1 if turn in run]
        self.assertEqual([(turn, key) for turn, key, _reason, _goal in made], sorted(run.items()))
        self.assertEqual({(reason, goal) for _turn, _key, reason, goal in made}, {(ASSAULT, GOAL)})
        self.assertGreaterEqual(flips(self.main_1, FLIP_1), 8)
        self.assertEqual(self.main_1[-1][3], "livelock:exhausted")

    def test_with_the_change_the_first_walk_goes_through(self):
        """Branch: on (12,37) the blow at the ant on (13,37) ('2'), not the step back; no two-cell flip and
        no stop."""
        on_cell = [row for row in self.branch_1 if row[1] == (12, 37)]
        self.assertTrue(on_cell)
        for turn, _cell, key, reason, goal in on_cell:
            self.assertEqual((key, reason, goal), ("2", MELEE, GOAL), turn)
        self.assertEqual(flips(self.branch_1, BACK_1), 0)
        self.assertNotIn("livelock:exhausted", {reason for *_head, reason, _goal in self.branch_1})

    def test_without_the_change_the_second_flip_is_made_again(self):
        walked = [row for row in self.main_2 if row[0] >= WALK_2]
        recorded_keys = {row["turn"]: row["key"] for row in STOP_2["recorded"]}
        self.assertEqual([key for turn, _cell, key, _reason, _goal in walked[:-1]],
                         [recorded_keys[turn] for turn, *_rest in walked[:-1]])
        self.assertGreaterEqual(flips(walked, FLIP_2), 3)
        self.assertEqual({goal for *_head, goal in walked}, {GOAL})

    def test_with_the_change_the_second_walk_keeps_its_way(self):
        """Branch: from (26,38) the walk does not step to (27,37) and back."""
        walked = [row for row in self.branch_2 if row[0] >= WALK_2]
        self.assertEqual(flips(walked, BACK_2), 0, walked)


if __name__ == "__main__":
    unittest.main()
