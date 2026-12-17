"""Quest 31 on n1-e life-015 (2026-12-17 12:19-12:20): the sweep and the retake of the hold took turns.

n1-e life-015 (Zombie Magic-Eater Lv25, build bot-92234b835) was stopped three times on the quest floor
[0,22,31] with ``loop-detected`` (``navigation exhausted``) and retired by the guard.

Stops 1 and 2: the opening hold [18,1] was over and, QUEST_31's ``post_wave_light_steps`` being 0, the
post-wave phase had begun with it.  The sweep's verdict (_quest_strategy_may_leave_hold) was then read
from each board alone.  A フオルン (race 329, NEVER_MOVE, TELE_TO; index 10) stood at [1,28] and was in
view only from column 29, across the trees (no firing line: it was never shot).  Its TELE_TO puts a
threat on the 3-turn prediction (103), so a board showing it denied leaving and
``quest-strategy:retake-hold`` stepped west or south toward [18,1]; on the next cell it was out of view,
leaving was allowed, and ``quest-strategy:placement-sweep`` stepped back: (14,28)/(14,29) and
(15,29)/(14,29) in stop 1, (10,28)/(10,29) in stop 2.  Now the post-wave phase has one owner of
movement, the sweep (policy_quest ``may_leave_hold``): a board's enemy is no retake.

Only stop 1's walk is replayed for the flip: on stop 2's boards the fresh policy below shoots the
Huorn from (10,29) (``quest-strategy:ranged-fire``) with or without the change, so it makes no retake.

Stop 3 (12:20:16, not copied): the sweep's repeat walked the remembered cells with nothing in view
until the no-progress stop.  Now a repeat round that goes quest_sweep_repeat ``IDLE_LIMIT`` boards with
no kill and no new hostile index is over: rest when hurt, then the KILL_ALL patrol.

Recorded: tests/fixtures/n1e-015-q31-sweep-hold-flip-1217
(tests/extract_n1e_015_q31_sweep_hold_flip_1217_fixture.py): the quest floor's boards of the two
captures and the first capture's decisions.

DECLARED CONSTRUCTED: the captures hold no restorable policy.  A fresh production policy (the quest's
knowledge and approved plan, as tests/test_q31_survey_sweep_recorded) is given the phase the record
shows: the opening hold's 60 quiet turns counted and the post-wave phase begun (the first board's own
latch, ``post_wave_light_steps`` 0), and, for the repeat, one round walked (the record's
``placement-sweep-repeat`` at 12:19:55).  The repeat test walks the second capture's quiet boards (no
hostile in view, after the last kill line at turn 1276928) again and again: the boards are the
recorded ones, their order repeated.
"""
from __future__ import annotations

import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import json
import lzma
import unittest
from pathlib import Path

from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy import HengbotPolicy
from hengbot.quest_knowledge import load_quest_knowledge
from hengbot.quest_strategies import load_quest_strategies

ROOT = Path(__file__).resolve().parents[1]
EDIT = Path("C:/hengband/lib/edit")
FIXTURE = ROOT / "tests" / "fixtures" / "n1e-015-q31-sweep-hold-flip-1217"
QUEST = 31
HUORN = 329
HELD = 10                       # the Huorn at [1,28], in view from column 29 only
RETAKE = "quest-strategy:retake-hold"
SWEEP = "quest-strategy:placement-sweep"
STOP_1_FLIP = 1276520           # stop 1's last walk: after the rest, to the stop
QUIET = (1276960, 1277521)      # stop 2's walk with nothing in view after the last kill line
STEPS = {"1": (1, -1), "2": (1, 0), "3": (1, 1), "4": (0, -1), "6": (0, 1), "7": (-1, -1), "8": (-1, 0),
         "9": (-1, 1)}


def load(number):
    return json.loads(lzma.decompress((FIXTURE / f"stop{number}.json.xz").read_bytes()).decode(
        "utf-8", "surrogateescape"))


STOP_1, STOP_2 = load(1), load(2)


def huorn_in_view(raw) -> bool:
    return any(monster["race_id"] == HUORN and monster["index"] == HELD
               for monster in raw["visible_monsters"])


class Deciding:
    """DECLARED CONSTRUCTED: a fresh policy in the post-wave phase (module docstring)."""

    monraces = None

    def __init__(self, rounds=0):
        if Deciding.monraces is None:
            Deciding.monraces = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        self.policy = HengbotPolicy(
            quest_knowledge={QUEST: load_quest_knowledge(EDIT / "quests")[QUEST]},
            quest_strategies={QUEST: load_quest_strategies(ROOT / "strategy/quests")[QUEST]},
            monrace_knowledge=Deciding.monraces,
        )
        self.rounds = rounds

    def decide(self, raw):
        snapshot = parse_snapshot(copy.deepcopy(raw), Deciding.monraces)
        self.policy.prime(snapshot)
        # The capture has no knowledge rows (the ~f skill list): an empty cache, as n1b-421's test.
        self.policy._skill_exp_cache = (0, 0, snapshot.player.level, self.policy._town_visit_epoch)
        self.policy._quest_strategy_initial_hold_turns[QUEST] = 60
        self.policy._quest_strategy_post_wave_light_attempted.add(QUEST)
        if self.rounds:
            self.policy._quest_strategy_sweep_rounds.setdefault(QUEST, self.rounds)
        key = str(self.policy.choose_key(snapshot))
        self.policy.confirm_key_posted(key)
        return snapshot, key, self.policy.last_reason


def toward_hold(snapshot, key) -> bool:
    """The step brings the player nearer the hold [18,1] (a retake's step)."""
    step = STEPS.get(key)
    if step is None:
        return False
    here = snapshot.player.position
    there = Position(here.y + step[0], here.x + step[1])
    hold = Position(18, 1)
    return there.distance_to(hold) < here.distance_to(hold)


class _Quest(unittest.TestCase):
    def setUp(self):
        if not (EDIT / "quests").is_dir():
            self.skipTest("the Hengband quest data is not available")


class TheRecordingTest(unittest.TestCase):

    def test_the_record_alternates_the_retake_and_the_sweep_on_the_huorn_in_view(self):
        rows = [row for row in STOP_1["recorded"] if row["turn"] >= STOP_1_FLIP]
        boards = {raw["turn"]: raw for raw in STOP_1["boards"]}
        retakes = [row for row in rows if row["reason"] == RETAKE]
        self.assertEqual(len(retakes), 2)
        for row in rows:
            if row["reason"] == RETAKE:
                self.assertEqual(row["position"], [14, 29])
                self.assertTrue(huorn_in_view(boards[row["turn"]]))
            else:
                self.assertEqual(row["reason"], SWEEP)
                self.assertFalse(huorn_in_view(boards[row["turn"]]))


class TheFlipTest(_Quest):

    def replay(self, case, first_turn):
        deciding = Deciding()
        return [deciding.decide(raw) for raw in case["boards"] if raw["turn"] >= first_turn]

    def assert_no_retake(self, rows):
        seen = [(snapshot, key, reason) for snapshot, key, reason in rows
                if any(monster.index == HELD for monster in snapshot.visible_monsters)]
        self.assertGreaterEqual(len(seen), 2)
        for snapshot, key, reason in seen:
            self.assertNotEqual(reason, RETAKE, (snapshot.turn, snapshot.player.position, key))
            if reason.startswith("quest-strategy:placement-sweep"):
                self.assertFalse(toward_hold(snapshot, key), (snapshot.turn, key))

    def test_stop_1_the_huorn_in_view_sends_no_one_back_to_the_hold(self):
        self.assert_no_retake(self.replay(STOP_1, STOP_1_FLIP))


class TheRepeatBoundTest(_Quest):

    def test_a_repeat_round_with_nothing_new_hands_the_floor_over(self):
        quiet = [raw for raw in STOP_2["boards"] if QUIET[0] <= raw["turn"] <= QUIET[1]]
        self.assertGreaterEqual(len(quiet), 40)
        self.assertFalse(any(raw["visible_monsters"] for raw in quiet))
        deciding = Deciding(rounds=1)
        reasons = []
        for lap in range(6):
            for raw in quiet:
                reasons.append(deciding.decide(raw)[2])
        sweeping = [reason for reason in reasons if reason.startswith("quest-strategy:placement-sweep")]
        # The walk was the sweep's at first; it ends within the bound and does not come back.
        self.assertTrue(any(reason.startswith("quest-strategy:placement-sweep") for reason in reasons[:20]),
                        reasons[:20])
        last_sweep = max(index for index, reason in enumerate(reasons)
                         if reason.startswith("quest-strategy:placement-sweep"))
        self.assertLess(last_sweep, 150, reasons[last_sweep - 2:last_sweep + 3])
        self.assertLess(len(sweeping), 150)
        after = reasons[last_sweep + 1:]
        self.assertTrue(after)
        self.assertTrue(all(reason.startswith(("quest-patrol", "quest-strategy:sweep-give-up", "rest"))
                            for reason in after), sorted(set(after)))


if __name__ == "__main__":
    unittest.main()
