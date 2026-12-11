"""No walk back and forth on the recorded fixed-quest floors while nothing on the board changes.

n1-c life-231 stopped on 2026-12-05 01:32 (Quest 33, livelock:exhausted): the lure of the steps after a
summon (``quest-strategy:summoned-lure-walk``) walked the player from [14,51] to [14,52] and the room
sweep (``quest-strategy:sweep-walk``) walked him back, on boards with nothing on them.  The same kind of
stop had come on Quest 33 before, each time owned by another pair of the plan's walks (n1-a life-537
2026-11-25: the lure, the fire answer and the hold; n1-b life-418: a member read afresh on each cell).

This property is the 50F+ one (tests/test_deep_no_alternation_property.py) on the quest floors: the
same recorder (``_Recorder``, with its position feedback) and the same detectors (``alternations``:
A->B, B->A twice each; ``cycles``: a closed cycle of 2 to MAX_PERIOD steps twice) over every decision
on a fixed-quest floor (``floor_key`` with a quest) of the replays below, through the real
``choose_key``.  The detector reads no reason, so any two of the plan's walks (lure, sweep, hunt, fire
answer, breeder hunt, wake walk, ...) that send the player A->B and B->A are caught.

The facts of a quest board: the floor and the hostiles shown on it, by index and cell (a lure and a
wait legitimately step with a monster that moves); an HP drop ends a stretch too.

Covered (each recorded test's own replay, its fixture and declared constructions): n1-c life-231
(test_n1c_231_q33_oscillation_1205_recorded, the stop walked on from [15,52]), n1-b life-424
(test_n1b_424_q33_sleepers_1201_recorded, 30 decisions of its stop board), n1-a life-537
(test_n1a_537_q33_shore_1125_recorded: the shore, the lure wait and the hiding pack processes;
test_n1a_537_q33_nothing_left_1125_recorded: the last round) and n1-a life-546
(test_n1a_546_q33_breeder_hunt_1203_recorded, to the first hold) and n1-c life-235
(test_n1c_235_q33_lure_approach_1211_recorded, the stop walked on from [1,39]: the lure and the fire
answer's closing on a member in view from [1,38] only).
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from hengbot.policy import HengbotPolicy
from tests import test_n1a_537_q33_nothing_left_1125_recorded as nothing_left_537
from tests import test_n1a_537_q33_shore_1125_recorded as shore_537
from tests import test_n1a_546_q33_breeder_hunt_1203_recorded as breeder_546
from tests import test_n1b_424_q33_sleepers_1201_recorded as sleepers_424
from tests import test_n1c_231_q33_oscillation_1205_recorded as oscillation_231
from tests import test_n1c_235_q33_lure_approach_1211_recorded as lure_approach_235
from tests.test_deep_no_alternation_property import _Recorder, alternations, cycles


def quest_board(snapshot) -> bool:
    """A board on a fixed-quest floor."""
    return bool(snapshot.floor_key[2]) and not snapshot.in_town


def quest_facts(policy, snapshot):
    """The floor and the hostiles shown on it (index and cell)."""
    return (snapshot.floor_key,
            frozenset((monster.index, monster.position.y, monster.position.x)
                      for monster in (*snapshot.visible_monsters, *snapshot.detected_monsters) if monster.hostile))


def run_replays(*, reverted=False, reverted_235=False):
    """The recorder's rows of the quest replays; ``reverted``: n1-c life-231's change taken out (its replay
    only); ``reverted_235``: n1-c life-235's change taken out (its replay only)."""
    recorder = _Recorder(applies=quest_board, facts=quest_facts)

    def choose_key(policy, snapshot):
        return recorder.choose_key(policy, snapshot)

    with contextlib.ExitStack() as stack:
        for patch in (mock.patch.object(HengbotPolicy, "choose_key", choose_key),
                      contextlib.redirect_stdout(io.StringIO()),
                      *(oscillation_231.revert() if reverted else ()),
                      *(lure_approach_235.revert() if reverted_235 else ())):
            stack.enter_context(patch)
        if reverted_235:
            lure_approach_235.walk(8)
            return recorder
        oscillation_231.walk(12)
        if not reverted:
            lure_approach_235.walk(14)
            with tempfile.TemporaryDirectory() as scratch:
                sleepers_424.Walk(sleepers_424.restarted(Path(scratch))).run(30)
            shore_537.drive()
            shore_537.drive_second()
            shore_537.drive_third()
            nothing_left_537.drive(nothing_left_537.policy(), nothing_left_537.CASE["boards"])
            breeder_546.decide_through(breeder_546.FIRST_HOLD)
    return recorder


class QuestNoAlternationPropertyTest(unittest.TestCase):

    def test_no_walk_back_and_forth_under_the_same_facts(self):
        recorder = run_replays()
        rows = recorder.rows
        self.assertGreaterEqual(len(rows), 7)
        self.assertGreaterEqual(sum(len(decided) for decided in rows.values()), 300)
        # The plan's walks are in the rows.
        walks = {row[4] for decided in rows.values() for row in decided if row[1] is not None}
        self.assertIn("quest-strategy:sweep-walk", walks)
        self.assertIn("quest-strategy:summoned-lure-walk", walks)
        found = [stretch for decided in rows.values() for stretch in alternations(decided)]
        self.assertEqual(found, [])
        found = [stretch for decided in rows.values() for stretch in cycles(decided)]
        self.assertEqual(found, [])

    def test_the_reverted_lure_walks_back_and_forth(self):
        """n1-c life-231 without the change (the lure closing on an off-board member's shooting cells):
        the property finds the walk between [14,51] and [14,52], owned by the lure and the sweep."""
        recorder = run_replays(reverted=True)
        found = [stretch for decided in recorder.rows.values() for stretch in alternations(decided)]
        self.assertTrue(found)
        pairs = {((cell.y, cell.x), (aim.y, aim.x)) for cell, aim, *_rest in found}
        self.assertTrue(pairs & {((14, 51), (14, 52)), ((14, 52), (14, 51))}, pairs)
        reasons = {reason for *_head, stretch_reasons in found for reason in stretch_reasons}
        self.assertEqual(reasons, {"quest-strategy:summoned-lure-walk", "quest-strategy:sweep-walk"})

    def test_the_reverted_closing_walks_back_and_forth(self):
        """n1-c life-235 without the change (a member in view closed on while the lure has another): the
        property finds the walk between [1,39] and [1,38], owned by the lure and the fire answer."""
        recorder = run_replays(reverted_235=True)
        found = [stretch for decided in recorder.rows.values() for stretch in alternations(decided)]
        self.assertTrue(found)
        pairs = {((cell.y, cell.x), (aim.y, aim.x)) for cell, aim, *_rest in found}
        self.assertTrue(pairs & {((1, 39), (1, 38)), ((1, 38), (1, 39))}, pairs)
        reasons = {reason for *_head, stretch_reasons in found for reason in stretch_reasons}
        self.assertEqual(reasons, {"quest-strategy:summoned-lure-walk", "quest-strategy:fire-approach"})


if __name__ == "__main__":
    unittest.main()
