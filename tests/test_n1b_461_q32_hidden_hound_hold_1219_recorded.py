"""Quest 32 on n1-b life-461 (2026-12-19 13:42-13:48:58): the hold on the stair for a fire hound that hid.

n1-b life-461 (Golem Magic-Eater Lv38, HP 708/708, build bot-04309ce5d) stood on QUEST_32's hold, the
entry stair [19,4], past the opening hold (``_quest_strategy_initial_hold_turns`` 30 of 30).  The last
200 decisions were 151 ``quest-strategy:hold`` '5' and 48 ``quest:blocked:hold`` '5' (the navigator's
hold budget, 2,000), then the watcher's ``stationary:exhausted:quest:blocked:hold``.  On every one of
the 140 recorded boards telepathy showed two 閾に棲む者 (263, NEVER_MOVE, a race the plan walks to) at
(10,3) and (11,3) and one awake ファイア・ハウンド (307: FRIENDS, ANIMAL, BR_FIRE, summoned) going
(17,3) <-> (17,4), behind the granite [18,3..5] that closes the stair from the north, never in view
(``visible_monsters`` empty on every board).  The kept verdict (quest_sweep_target ``hold_kept``) named
it from an earlier board (``_quest_hold_threats`` = (32, 307)); no board's list (the verdict's hostiles,
those in view) showed it to release it, and telepathy renewed its lifetime on every board, so it was
neither released nor gone (nor ``served``).  It never came either: a pack animal within 10 by the flow hides while the open cells
round the player are fewer than 8 x (HP + SP) / (max HP + max SP) (monster-sweep-grid.cpp:477-480,
HidingMoveGridDecider :188-227); the stair has two, [19,3] and [19,5], against 8 at full HP.

Now a kept hostile shown by telepathy only is released when, by the game's moves, it does not come to
the hold (quest_hold_owner ``_sensed_not_coming``, quest_wait_placement ``will_come``): the sweep owns
movement and steps off the stair to [19,3] ('4', ``quest-strategy:placement-sweep``) toward the south
room, the plan's first area.  At HP 200 (hiding line 2) the hound would come, and the hold stays.

Recorded: tests/fixtures/n1b-461-q32-hidden-hound-hold-1219
(tests/extract_n1b_461_q32_hidden_hound_hold_1219_fixture.py): the capture's 140 boards, its 200
decisions and the hold's fields of its policy state (13:48:41).

DECLARED GIVEN BY HAND (each asserted equal to the capture's policy state): the capture keeps a policy
summary, not a restorable policy.  A fresh production policy (the quest's knowledge and approved plan)
is given the live ``_quest_strategy_initial_hold_turns`` {32: 30}, ``_quest_hold_threats`` (floor,
{(32, 307)}) and ``_quest_hold_served`` (floor, {(29, 307), (36, 307)}), and the hound's entry in the
retreat veto's lifetime (retreat_veto_life ``claim`` of the hound on the first board).  The summary does
not record that memory; it is the live one by the game's own bookkeeping: ``hold_kept`` drops every kept
key the lifetime has ended on each board, so the live ``_quest_hold_threats`` naming (32, 307) at
13:48:41 means the lifetime still held it.  The boards are the recorded ones, in their order.
"""
from __future__ import annotations

import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import json
import lzma
import unittest
from pathlib import Path

from hengbot import quest_sweep_target, retreat_veto_life
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy import HengbotPolicy
from hengbot.quest_knowledge import load_quest_knowledge
from hengbot.quest_strategies import load_quest_strategies

ROOT = Path(__file__).resolve().parents[1]
EDIT = Path("C:/hengband/lib/edit")
FIXTURE = ROOT / "tests" / "fixtures" / "n1b-461-q32-hidden-hound-hold-1219" / "stop.json.xz"
QUEST = 32
FLOOR = (0, 25, 32)
HOLD = Position(19, 4)
HOUND = 307
HOLD_REASONS = ("quest-strategy:hold", "quest:blocked:hold", "quest-strategy:retake-hold")
CASE = json.loads(lzma.decompress(FIXTURE.read_bytes()).decode("utf-8", "surrogateescape"))
LIVE = CASE["policy_state"]


def _keys(raw) -> frozenset:
    return frozenset((int(index), int(race)) for index, race in raw)


class Deciding:
    """DECLARED GIVEN BY HAND: a fresh policy with the live hold fields (module docstring)."""

    monraces = None

    def __init__(self):
        if Deciding.monraces is None:
            Deciding.monraces = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        self.policy = HengbotPolicy(
            quest_knowledge={QUEST: load_quest_knowledge(EDIT / "quests")[QUEST]},
            quest_strategies={QUEST: load_quest_strategies(ROOT / "strategy/quests")[QUEST]},
            monrace_knowledge=Deciding.monraces,
        )
        self.given = False

    def decide(self, raw):
        snapshot = parse_snapshot(copy.deepcopy(raw), Deciding.monraces)
        self.policy.prime(snapshot)
        # The capture has no knowledge rows (the ~f skill list): an empty cache, as n1e-017's test.
        self.policy._skill_exp_cache = (0, 0, snapshot.player.level, self.policy._town_visit_epoch)
        if not self.given:
            # DECLARED GIVEN BY HAND, after the first board's floor arrival (module docstring).
            self.given = True
            self.policy._quest_strategy_initial_hold_turns[QUEST] = 30
            setattr(self.policy, quest_sweep_target.HOLD_ATTRIBUTE, (FLOOR, frozenset({(32, HOUND)})))
            setattr(self.policy, quest_sweep_target.SERVED_ATTRIBUTE,
                    (FLOOR, frozenset({(29, HOUND), (36, HOUND)})))
            hound = next(m for m in snapshot.detected_monsters if m.race_id == HOUND)
            retreat_veto_life.claim(self.policy, snapshot, (), (hound,))
        key = str(self.policy.choose_key(snapshot))
        self.policy.confirm_key_posted(key)
        return snapshot, key, self.policy.last_reason


class _Quest(unittest.TestCase):
    def setUp(self):
        if not (EDIT / "quests").is_dir():
            self.skipTest("the Hengband quest data is not available")


class TheRecordingTest(unittest.TestCase):

    def test_the_record_holds_on_the_stair_with_the_hound_in_view_on_every_board(self):
        reasons = [row["reason"] for row in CASE["recorded"]]
        self.assertEqual(reasons.count("quest-strategy:hold"), 151)
        self.assertEqual(reasons.count("quest:blocked:hold"), 48)
        self.assertEqual(reasons[-1], "stationary:exhausted:quest:blocked:hold")
        self.assertTrue(all(row["position"] == [19, 4] and row["key"] == "5" and row["hp"] == 708
                            for row in CASE["recorded"]))
        self.assertEqual(len(CASE["boards"]), 140)
        for raw in CASE["boards"]:
            hounds = [m for m in raw["detected_monsters"] if m["race_id"] == HOUND]
            self.assertEqual(len(hounds), 1)
            self.assertIn((hounds[0]["y"], hounds[0]["x"]), {(17, 3), (17, 4)})
            self.assertFalse(hounds[0]["asleep"])

    def test_the_given_fields_are_the_live_ones(self):
        self.assertEqual(LIVE["_quest_strategy_initial_hold_turns"], {"32": 30})
        self.assertEqual(LIVE["_quest_hold_threats"][0], list(FLOOR))
        self.assertEqual(_keys(LIVE["_quest_hold_threats"][1]), {(32, HOUND)})
        self.assertEqual(LIVE["_quest_hold_served"][0], list(FLOOR))
        self.assertEqual(_keys(LIVE["_quest_hold_served"][1]), {(29, HOUND), (36, HOUND)})
        self.assertEqual(LIVE["_quest_strategy_post_wave_light_attempted"], [])
        hound = next(m for m in CASE["boards"][-1]["detected_monsters"] if m["race_id"] == HOUND)
        self.assertEqual(hound["index"], 32)


class TheHiddenHoundTest(_Quest):

    def test_the_hound_that_hides_from_the_stair_is_no_reason_to_hold(self):
        deciding = Deciding()
        rows = [deciding.decide(raw) for raw in CASE["boards"]]
        answers = [(snapshot.turn, key, reason) for snapshot, key, reason in rows]
        # bot-04309ce5d held on every board ('5', ``quest-strategy:hold``); now none holds.
        self.assertFalse([row for row in answers if row[2] in HOLD_REASONS], answers)
        # The sweep owns movement: its step off the stair to [19,3] ('4'), toward the south room.
        self.assertEqual(answers[0][1:], ("4", "quest-strategy:placement-sweep"), answers[0])
        self.assertTrue(all(row[1:] == answers[0][1:] for row in answers), answers)

    def test_the_hound_does_not_come_to_the_stair_by_the_games_moves(self):
        from hengbot import quest_hold_owner

        deciding = Deciding()
        snapshot = parse_snapshot(copy.deepcopy(CASE["boards"][0]), Deciding.monraces)
        deciding.policy.prime(snapshot)
        profile = deciding.policy.approved_quest_strategy(QUEST)
        hound = next(m for m in snapshot.detected_monsters if m.race_id == HOUND)
        self.assertEqual(snapshot.player.position, HOLD)
        self.assertFalse(quest_hold_owner._comes_to_hold(deciding.policy, snapshot, profile, hound, HOLD))

    def test_a_hound_that_would_come_keeps_the_hold(self):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the first board's HP 708 lowered to 200 (the game's hiding line 8 x 200 // 708 = 2, not above the stair's 2 open cells: the pack animal no longer hides)
        raw = copy.deepcopy(CASE["boards"][0])
        raw["player"]["hp"] = 200
        _snapshot, key, reason = Deciding().decide(raw)
        self.assertEqual((key, reason), ("5", "quest-strategy:hold"))


if __name__ == "__main__":
    unittest.main()
