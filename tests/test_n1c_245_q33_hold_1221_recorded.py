"""Quest 33 on n1-c life-245 (2026-12-21 10:03:09-10:23:19): the holds for the hiding fire ants never ran out.

n1-c life-245 (Zombie Magic-Eater Lv46, HP 982, speed +17) stayed 20 minutes on Quest 33 until the
watcher's ``stall:floor-dwell:quest-strategy:hold``: 8,145 decisions, 6,768 of them the plan's hold.
From 10:20:45 the three queens (race 581, 1_IN_2 S_ANT) were dead and what was left was what they had
summoned, mostly 巨大火アリ (race 548: FRIENDS, ANIMAL, no spell, no MULTIPLY in
lib/edit/MonraceDefinitions.jsonc, so no breeder and breeder_quest does not hunt it).  The steps after
the disengage (quest_summon_answer ``after_key``) held for the members read as coming (``never_comes``
kept False, owner 2026-11-25 (b)-3: read again only when the wait's cap ``enemy_wait_turns`` 200 runs
out or the hiding line changes), while those ants hid by the tree columns [24..25,53..55]
(monster-sweep-grid.cpp HidingMoveGridDecider).  Every ant that did arrive was shot by the strike
(``_strike_around``), and the strike set the wait's count ``summon_hold`` back to 0: in the last 716
decisions 44 hold runs, the longest 42, the cap never reached, so the verdicts were never read again
and the members never closed on.

Now the count is the holds spent on the group and a strike does not set it back; at the cap the kept
verdicts are read again once and the members that did not come are closed on (``_lure`` with ``close``).

Recorded: tests/fixtures/n1c-245-q33-hold-1221 (tests/extract_n1c_245_q33_hold_1221_fixture.py): the
stop capture's 60 boards, its 77 decisions, the shown device lists and the Quest 33 navigator summary of
its checkpoint (10:23:00, ``summon_hold`` 72).

DECLARED CONSTRUCTED: a fresh production policy (tests.support.recorded ``_policy``) is given the
capture's device lists and its navigator restored from the checkpoint's summary (as in
tests/test_n1e_021_q33_walled_firing_1220_recorded ``_restore``).  ``TheCapRunsOut`` hand-gives
``summon_hold`` = ``enemy_wait_turns`` - 2 (198) on the first board, standing for the stay's earlier holds
(the 60 boards alone hold 39 times, short of the cap from the checkpoint's 72).  The revert-proofs put
the removed line back by wrapping ``_strike_around`` (a strike sets ``summon_hold`` to 0).
"""
from __future__ import annotations

import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import json
import lzma
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from hengbot import quest_summon_answer
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.quest_plan_base import HOLD_REASON, _navigator
from tests.support.recorded import EDIT, _policy
from tests.test_n1e_021_q33_walled_firing_1220_recorded import _restore

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-245-q33-hold-1221" / "case.json.xz"
CASE = json.loads(lzma.decompress(FIXTURE.read_bytes()).decode("utf-8", "surrogateescape"))
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
QUEST = 33
FIRE_ANT = 548
WAIT_CAP = 200  # QUEST_33.jsonc room_sweep.enemy_wait_turns
DIRECTORIES = []

_ORIGINAL_STRIKE = quest_summon_answer._strike_around
_ORIGINAL_NOTE = quest_summon_answer._note_group


def _old_strike(navigators):
    """The removed line of ``after_key``: a strike sets the wait's count back to 0."""
    def strike(policy, snapshot, board, acting):
        struck = _ORIGINAL_STRIKE(policy, snapshot, board, acting)
        if struck is not None:
            for navigator in navigators:
                navigator.summon_hold = 0
        return struck
    return strike


def _old_note(policy, snapshot, navigator):
    """The removed line of ``_note_group``: the lured member gone sets the count back to 0."""
    lured = navigator.summon_target
    _ORIGINAL_NOTE(policy, snapshot, navigator)
    if lured is not None and navigator.summon_target is None:
        navigator.summon_hold = 0


def _decide_all(*, hold=None, old=False):
    """(reason, key, summon_hold after it) of each recorded board through the public choose_key."""
    directory = tempfile.TemporaryDirectory()
    DIRECTORIES.append(directory)
    policy = _policy(Path(directory.name), MONRACE)
    navigators = []
    answers = []
    with mock.patch.object(quest_summon_answer, "_strike_around",
                           _old_strike(navigators) if old else _ORIGINAL_STRIKE), \
            mock.patch.object(quest_summon_answer, "_note_group", _old_note if old else _ORIGINAL_NOTE):
        for index, raw in enumerate(CASE["boards"]):
            snapshot = parse_snapshot(copy.deepcopy(raw), MONRACE)
            if index == 0:
                policy._skill_exp_cache = (0, 0, snapshot.player.level, policy._town_visit_epoch)
            snapshot = policy._with_grid_memory(policy.with_known_skill_exp(snapshot))
            navigator = _navigator(policy, snapshot, QUEST)
            if index == 0:
                _restore(navigator, CASE["navigator"])
                policy._me_device_lists = {kind: (entry[0], entry[1])
                                           for kind, entry in CASE["me_device_lists"].items()}
                if hold is not None:
                    navigator.summon_hold = hold
                navigators.append(navigator)
            key = str(policy.choose_key(snapshot))
            policy.confirm_key_posted(key)
            answers.append((policy.last_reason, key, navigator.summon_hold))
    return answers


def tearDownModule():
    for directory in DIRECTORIES:
        directory.cleanup()


class TheRecord(unittest.TestCase):
    def test_holds_between_shots_at_fire_ants(self):
        self.assertEqual(CASE["navigator"]["summon_state"], "luring")
        self.assertEqual(CASE["navigator"]["summon_hold"], 72)
        self.assertEqual(CASE["navigator"]["split_kills"]["581"], 3)  # the three queens dead
        for raw in CASE["boards"]:
            self.assertEqual({m["race_id"] for m in raw["visible_monsters"]}, {FIRE_ANT})
        reasons = [row["reason"] for row in CASE["decisions"]]
        self.assertGreater(reasons.count(HOLD_REASON), 40)
        self.assertTrue(any(reason.startswith("ranged:magic-eater") for reason in reasons))

    def test_the_replay_is_the_record(self):
        recorded = {row["turn"]: (row["reason"], row["key"]) for row in CASE["decisions"]}
        answers = _decide_all(old=True)
        for raw, (reason, key, _hold) in zip(CASE["boards"], answers):
            if raw["turn"] in recorded and recorded[raw["turn"]][0] == HOLD_REASON:
                self.assertEqual((reason, key), recorded[raw["turn"]], raw["turn"])


class TheCount(unittest.TestCase):
    def test_a_shot_does_not_set_the_wait_back(self):
        answers = _decide_all()
        holds = [hold for _reason, _key, hold in answers]
        self.assertEqual(holds, sorted(holds))
        self.assertEqual(holds[-1], 72 + sum(reason == HOLD_REASON for reason, _key, _hold in answers))

    def test_reverted_each_shot_sets_it_back(self):
        answers = _decide_all(old=True)
        self.assertIn(("ranged:magic-eater-device", "mCv4", 0), answers[:2])
        self.assertLess(max(hold for _reason, _key, hold in answers), 72)


class TheCapRunsOut(unittest.TestCase):
    def test_past_the_cap_no_more_holds(self):
        answers = _decide_all(hold=WAIT_CAP - 2)
        reasons = [reason for reason, _key, _hold in answers]
        self.assertEqual(reasons.count(HOLD_REASON), 2, reasons)
        self.assertTrue(all(hold >= WAIT_CAP - 2 for _reason, _key, hold in answers))

    def test_reverted_the_holds_go_on(self):
        answers = _decide_all(hold=WAIT_CAP - 2, old=True)
        reasons = [reason for reason, _key, _hold in answers]
        self.assertGreater(reasons.count(HOLD_REASON), 30)


if __name__ == "__main__":
    unittest.main()
