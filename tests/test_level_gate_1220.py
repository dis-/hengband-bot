"""The level row of Angband 45-49F: Lv37 while the 50F row is unmet (level_gate, 2026-12-20).

Supervisor 2026-12-20 (C:\\hengband-backups\\pdca\\deaths-49f-1220\\gate45\\hazard45b.txt): below
Lv37, Angband 45-49F had 44 deaths per 100 h, the other dungeons' 30-49F 11.7 and Angband 30-39F 0.
A character whose 50F row is met is not held.  Held, Angband's ceiling is 44F (angband_cap
``board_ceiling``), and an Angband landing or floor of 46-49F carries the row's label in its gaps
(angband_cap ``landing_gaps`` / ``climb_gaps``).

Recorded and DECLARED CONSTRUCTED as tests/test_max_hp_gate_1220.py (the n1-b life-411 town visit
and its 99F board at the depth asked); the 50F row is unmet by taking ``telepathy`` out of the
board's abilities (``drop``), and the level is set per case.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import json
import unittest
from dataclasses import replace

from hengbot import angband_cap, arrival_record, gate_hold_record, level_gate, reset_recall
from hengbot.model import DUNGEON_ANGBAND
from hengbot.policy_constants import LEVEL_GATE_LABEL
from tests.test_max_hp_gate_1220 import DESCENT_REASONS, Gate411Base, decide

HP = 900   # the max HP row met: only the level row is read


class LevelGate1220Test(Gate411Base):
    def held_board(self, policy, depth, level=36, *, saved=None, telepathy=False):
        return self.floor_board(policy, depth, level=level, max_hp=HP, saved=saved,
                                drop=() if telepathy else ("telepathy",))

    def test_lv36_without_the_50f_row_at_44f_does_not_descend(self):
        policy = self.fresh()
        board = self.held_board(policy, 44)
        self.assertTrue(level_gate.holds(policy, board))
        decided = self.play(policy, board)
        reasons = [reason for _key, reason in decided]
        self.assertEqual(angband_cap.cap(DUNGEON_ANGBAND, policy), 44)
        self.assertFalse(DESCENT_REASONS & set(reasons), reasons)
        self.assertFalse(policy._is_descent_target(board, self.down_grid(board)))
        self.assertFalse(any(reason.startswith("return:") for reason in reasons), reasons)
        self.assertEqual(reasons[-1], "explore")

    def test_lv37_at_44f_descends(self):
        policy = self.fresh()
        board = self.held_board(policy, 44, level=37)
        self.assertFalse(level_gate.holds(policy, board))
        self.assertTrue(policy._is_descent_target(board, self.down_grid(board)))
        decided = self.play(policy, board)
        self.assertTrue(DESCENT_REASONS & {reason for _key, reason in decided}, decided)

    def test_lv36_with_the_50f_row_met_is_not_held(self):
        policy = self.fresh()
        board = self.held_board(policy, 44, telepathy=True)
        self.assertFalse(policy._missing_required_abilities(board, 50))
        self.assertFalse(level_gate.holds(policy, board))
        self.assertTrue(policy._is_descent_target(board, self.down_grid(board)))
        self.assertFalse(level_gate.gaps(policy, board, DUNGEON_ANGBAND, 49))

    def test_the_recall_depth_of_a_held_character_lands_at_44f_or_above(self):
        policy = self.fresh()
        board = self.held_board(policy, 44, saved=49)
        decide(policy, board)   # the board's ceiling is held (angband_cap ``observe``)
        deepest = angband_cap.cap(DUNGEON_ANGBAND, policy)
        self.assertEqual(deepest, 44)
        observation = copy.deepcopy(self.raw)
        observation["floor"] = {**observation["floor"], "level": 44}
        observation["progress"] = {**observation["progress"], "dungeon_recall_depths": {
            **observation["progress"]["dungeon_recall_depths"], str(DUNGEON_ANGBAND): 49}}
        # recall_player's reset question on 44F: y.
        self.assertTrue(angband_cap.reset_recall_depth(observation, deepest=deepest))
        # In the dungeon the row's label is on 46-49F only (45F is climbed from).
        self.assertIn(LEVEL_GATE_LABEL, angband_cap.landing_gaps(
            policy, board, DUNGEON_ANGBAND, 49, frozenset()))
        self.assertFalse(angband_cap.landing_gaps(policy, board, DUNGEON_ANGBAND, 45, frozenset()))
        self.assertFalse(level_gate.gaps(policy, board, 2, 49))   # Angband's row alone
        # In town (the worn kit without telepathy and nothing owned giving it, ``owned`` read):
        town = self.town_of(board)
        self.assertTrue(level_gate.holds(policy, town))
        self.assertTrue(reset_recall.wanted(policy, town))
        self.assertIn(LEVEL_GATE_LABEL, angband_cap.landing_gaps(
            policy, town, DUNGEON_ANGBAND, 49,
            policy._missing_required_abilities(town, 49, owned=True)))
        self.assertFalse(policy._recall_destination_safe(town, DUNGEON_ANGBAND))
        # Lv37: the saved 49F is kept.
        policy = self.fresh()
        board = self.held_board(policy, 44, level=37, saved=49)
        decide(policy, board)
        self.assertNotEqual(angband_cap.cap(DUNGEON_ANGBAND, policy), 44)
        self.assertFalse(angband_cap.reset_recall_depth(
            observation, deepest=angband_cap.cap(DUNGEON_ANGBAND, policy)))

    def test_lv36_on_47f_leaves_by_the_town_return(self):
        policy = self.fresh()
        board = self.held_board(policy, 47, saved=47)
        decided = self.play(policy, board, decisions=7)
        self.assertTrue(policy._returning_to_town, decided)
        self.assertEqual(policy._last_return_trigger, "resist-gap")
        self.assertFalse(any(reason.startswith("emergency") for _key, reason in decided), decided)


    def test_angband_40f_arrivals_are_recorded(self):
        from types import SimpleNamespace
        policy = self.fresh()

        def board(dungeon, depth, *, town=False, recalling=False, turn=0):
            snapshot = self.floor_board(policy, depth or 1, level=35, max_hp=500)
            snapshot = replace(snapshot, turn=turn, messages=(),
                               player=replace(snapshot.player, recalling=recalling))
            if town:
                return self.town_of(snapshot)
            return replace(snapshot, floor_key=(dungeon, depth, 0))
        self.assertTrue(arrival_record.recorded_floor(board(DUNGEON_ANGBAND, 40)))
        self.assertFalse(arrival_record.recorded_floor(board(DUNGEON_ANGBAND, 39)))
        self.assertFalse(arrival_record.recorded_floor(board(2, 45)))    # other dungeons from 50F
        self.assertTrue(arrival_record.recorded_floor(board(2, 50)))
        arrivals = arrival_record.Arrivals()
        watcher = SimpleNamespace(_returning_to_town=False, _last_return_trigger=None)
        steps = (
            (board(DUNGEON_ANGBAND, 44, turn=10), "explore", False),
            (board(DUNGEON_ANGBAND, 44, turn=20), "return:recall", True),
            (board(0, 0, town=True, turn=30), "town:recall-to-angband", False),
            (board(0, 0, town=True, recalling=True, turn=40), "town:wait-recall", False),
            (board(DUNGEON_ANGBAND, 44, turn=50), "explore", False),
        )
        for snapshot, reason, latched in steps:
            watcher._returning_to_town = latched
            watcher._last_return_trigger = "resist-gap" if latched else watcher._last_return_trigger
            arrivals.note(snapshot, "k", reason, None, float(snapshot.turn), True)
            arrivals.note_return(watcher, snapshot, reason)
        self.assertEqual(arrivals.count, 2)
        first = arrivals.closed[0]
        self.assertEqual((first["d"], first["lv"], first["mhp"]), (44, 35, 500))
        self.assertEqual(arrivals.open["how"], "recall")
        self.assertEqual(arrivals.open["pd"], "town:recall-to-angband")
        self.assertEqual(arrivals.open["pt"], "resist-gap")
        json.dumps(arrivals.as_record())


class LevelGateRecordTest(unittest.TestCase):
    """The hold record's ``lv37`` lines and the arrivals of Angband 40F+."""

    def test_the_hold_line(self):
        from types import SimpleNamespace

        class Policy:
            def __init__(self, missing):
                self.missing = missing

            def _missing_required_abilities(self, _snapshot, _depth, owned=False):
                return frozenset({"telepathy"}) if self.missing else frozenset()

        def board(level, depth, turn):
            player = SimpleNamespace(level=level, max_hp=900, status_bar=(), drained_stats=(),
                                     class_id=0)
            return SimpleNamespace(player=player, turn=turn, in_town=False,
                                   floor_key=(DUNGEON_ANGBAND, depth, 0), dungeon_level=depth,
                                   dungeon_recall_depths={DUNGEON_ANGBAND: depth})

        holds = gate_hold_record.GateHolds()
        holds.note(Policy(True), board(35, 40, 100), 1.0)     # not at 44F yet
        self.assertNotIn("lv37", holds.open)
        holds.note(Policy(True), board(35, 44, 200), 2.0)
        holds.note(Policy(True), board(36, 44, 300), 3.0)
        holds.note(Policy(True), board(37, 44, 400), 4.0)
        (line,) = holds.closed
        self.assertEqual((line["g"], line["lv"], line["elv"], line["why"], line["wt"]),
                         ("lv37", 35, 37, "met", {"1:44": 2}))


if __name__ == "__main__":
    unittest.main()
