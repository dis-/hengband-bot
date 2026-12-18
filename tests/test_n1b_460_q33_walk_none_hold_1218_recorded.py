"""Quest 33 on n1-b life-460 (2026-12-18 10:19:43-10:26:58): the room sweep gave no step and the general
plan held the entry stair until the stop.

n1-b life-460 (Golem Magic-Eater Lv46, HP 926/926, build bot-9ebae1cd3) fought the summons on the Quest
33 floor [0,45,33], walked the room sweep (``quest-strategy:sweep-walk``, nine boards from 10:19:37),
and at 10:19:43 the sweep's walk (quest_room_sweep ``walk_key``) answered None.  The general plan of
policy_quest then owned the floor: ``quest-strategy:retake-hold`` walked 46 steps back to QUEST_33's
``hold_position`` [13,39] (the entry stair, the sweep's first stop) and ``quest-strategy:hold`` waited
there 2,000 boards with nothing in view, until the navigator's hold budget named it
``quest:blocked:hold`` (10:26:01) and the watcher stopped the bot (10:26:58).  Nothing on the floor ends
that wait: it is the hold of a plan with no placement sweep (quest_hold_owner).

Now a room sweep's floor is its own (quest_hold_owner ``hold_owns_after_walk``): a walk with no step
ends the plan's walk for the visit (``sweep_walk_ended``) and its own end answers -- the KILL_ALL
patrol, bounded by its rounds, then the give-up (quest_sweep_end).

Recorded: tests/fixtures/n1b-460-q33-walk-none-hold-1218
(tests/extract_n1b_460_q33_walk_none_hold_1218_fixture.py): the capture's first three boards (all on
[13,39], no hostile in view or detected) and the run of posted reasons since 10:15:38.

DECLARED CONSTRUCTED: the live navigator state was not recorded (the capture keeps the last 62 boards
and a policy summary without the sweep's stage, round or spent waits), so why the walk went empty at
10:19:43 is not known.  A fresh production policy (the quest's knowledge and approved plan) is given a
navigator on the sweep's stop [20,39] (stands[11], no wait, after the Queens 581 dead; round 3, the
Queens' kill line set to their ten placements) and an engagement claim (left_cells ``shared``, the
kind the record's summons leave-teleports had made on five other cells of this floor) on the door
[13,40], the stair's only way out: the stops then give no step from [13,39], as the record's did.  The
boards are the recorded ones.  On the main of 9ebae1cd3e the same construction answers
``quest-strategy:hold`` '5' on every board (the general plan's hold on QUEST_33's ``hold_position``).

What the bot does now on these boards: the KILL_ALL patrol (``quest-patrol:walk``: with no step off the
stair its rounds pass, ``kill_all_patrol.ROUNDS``), then the give-up's Recall
(``quest-strategy:sweep-give-up-recall``).  No board answers the sweep's walk again
(``sweep_walk_ended`` is latched), so no retake/sweep pair can form.
"""
from __future__ import annotations

import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import json
import lzma
import unittest
from pathlib import Path

from hengbot import left_cells, quest_plan_base, quest_room_sweep
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy import HengbotPolicy
from hengbot.quest_knowledge import load_quest_knowledge
from hengbot.quest_strategies import load_quest_strategies

ROOT = Path(__file__).resolve().parents[1]
EDIT = Path("C:/hengband/lib/edit")
FIXTURE = ROOT / "tests" / "fixtures" / "n1b-460-q33-walk-none-hold-1218" / "stop.json.xz"
QUEST = 33
CASE = json.loads(lzma.decompress(FIXTURE.read_bytes()).decode("utf-8", "surrogateescape"))
HOLD_REASONS = ("quest-strategy:hold", "quest-strategy:retake-hold", "quest:blocked:hold")
WALK_STOP = 11          # QUEST_33 room_sweep stands[11]: [20,39], no meet_turns, after the Queens (581) dead
QUEENS = 581
DOOR = Position(13, 40)


def _policy():
    monraces = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
    return HengbotPolicy(
        quest_knowledge={QUEST: load_quest_knowledge(EDIT / "quests")[QUEST]},
        quest_strategies={QUEST: load_quest_strategies(ROOT / "strategy" / "quests")[QUEST]},
        monrace_knowledge=monraces), monraces


def _decide(policy, monraces, raw):
    snapshot = parse_snapshot(copy.deepcopy(raw), monraces)
    policy.prime(snapshot)
    policy._skill_exp_cache = (0, 0, snapshot.player.level, policy._town_visit_epoch)
    return snapshot


# TEST_FAKERY_LINT_ALLOW: recorded-mutated: the live navigator state was not recorded; a navigator on a stop with no wait, the Queens counted dead, and an engagement claim on the stair's door make the stops give no step, as the record's did
class WalkNoneOnEntryStair(unittest.TestCase):
    """The recorded boards on [13,39] with the constructed navigator (module docstring)."""

    def test_record_shows_the_retake_and_the_hold(self):
        runs = [(run["reason"], run["count"]) for run in CASE["runs"]]
        retake = next(index for index, (reason, _count) in enumerate(runs)
                      if reason == "quest-strategy:retake-hold")
        self.assertEqual(runs[retake - 1][0], "quest-strategy:sweep-walk")
        tail = [run for run in runs[retake:] if run[0] != "quest-strategy:retake-hold"]
        self.assertEqual(tail[0], ("quest-strategy:hold", 2000))

    def test_no_step_ends_the_walk_not_in_a_hold(self):
        policy, monraces = _policy()
        answers = []
        for raw in CASE["boards"]:
            snapshot = _decide(policy, monraces, raw)
            self.assertEqual(snapshot.player.position, Position(13, 39))
            navigator = quest_plan_base._navigator(policy, snapshot, QUEST)
            if not answers:
                navigator.sweep_stage, navigator.sweep_round = WALK_STOP, 3
                navigator.split_kills = {QUEENS: 10}
                left_cells.leave(policy, snapshot, {DOOR}, owner="test:constructed-door", shared=True)
            key = str(policy.choose_key(snapshot))
            policy.confirm_key_posted(key)
            answers.append((key, policy.last_reason))
            self.assertTrue(navigator.sweep_walk_ended)
        for key, reason in answers:
            self.assertNotIn(reason, HOLD_REASONS, answers)
        # The walk's end is latched: no board goes back to the plan's walk (no retake/sweep pair).
        self.assertFalse(any(reason.startswith("quest-strategy:sweep-walk") for _key, reason in answers))
        # The sweep's own end: the KILL_ALL patrol's rounds first.
        self.assertEqual(answers[0][1], "quest-patrol:walk", answers)

    def test_the_hold_hands_the_floor_back_to_the_sweeps_end(self):
        policy, monraces = _policy()
        snapshot = _decide(policy, monraces, CASE["boards"][0])
        navigator = quest_plan_base._navigator(policy, snapshot, QUEST)
        navigator.sweep_stage, navigator.sweep_round = WALK_STOP, 3
        navigator.split_kills = {QUEENS: 10}
        left_cells.leave(policy, snapshot, {DOOR}, owner="test:constructed-door", shared=True)
        self.assertTrue(quest_room_sweep.owns_floor(policy, snapshot))
        # The stops give no step: a None for the general plan's other answers (fire, blow) ...
        self.assertIsNone(quest_room_sweep.walk_key(policy, snapshot))
        self.assertFalse(navigator.sweep_walk_ended)
        # ... and at its hold the sweep's own end answers and stays the answer (latched).
        self.assertIsNotNone(quest_room_sweep.no_walk_key(policy, snapshot))
        self.assertTrue(navigator.sweep_walk_ended)
        self.assertIsNotNone(quest_room_sweep.walk_key(policy, snapshot))


if __name__ == "__main__":
    unittest.main()
