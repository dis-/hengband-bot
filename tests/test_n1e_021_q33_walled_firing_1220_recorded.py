"""Quest 33 on n1-e life-021 (2026-12-20 04:49:51-05:53): powerful shots through the Father Dagons' pen wall.

n1-e life-021 (Magic-Eater Lv46, HP 959, build bot-2efc0b0a6) entered Quest 33 at 04:47:05, killed most
of the floor in three minutes, and from 04:49:51 stood on [5,45] alternating two answers until the
watcher's floor-dwell guard stopped it (05:17, then 05:53 after a plain resume):

* at full HP, the room sweep's fight (quest_room_sweep ``_fight``) or the steps after a disengage
  (quest_summon_answer ``_strike_around``) shot the three 父なる『ダゴン』 (race 595) in their pen
  [20..23,44..48] by direction through Powerful Activation: ``UCy2`` / ``UCz2`` (the Acid and Lightning
  Balls rods), ``UAz`` (the staff of Power), at 05:17 ``UB32`` / ``UB42`` (the Rockets and Striking
  wands);
* each cast paid 28 HP (Powerful Activation's cost, 10 + (46 - 10) / 2, class-racial-switcher.cpp, paid
  from HP with no SP), and the steps after the disengage rested it back (``quest-strategy:summoned-rest``
  ``R&``).

No shot could land: the Dagons were known by telepathy only (``detected_monsters``, esp), and between
[5,45] and the pen the quest file's map (lib/edit/quests/033_CloningPits.jsonc) has the trees [16,45],
[18,45] and the pen's GRANITE north side [19,44..48] (TREE and GRANITE have neither LOS nor PROJECTION,
TerrainDefinitions.jsonc).  The board had never shown those grids, and the plans' enemy list
(quest_plan_base ``Board.firing``: ``fires_at_player``) read the line by the ``danger`` reading, which
opens every grid the board does not know (owner 2026-11-08 「未知のマスを壁と見ない」), so the Dagons read
as firing at the player and as a target of the plans' shot.  The Q33 plan's own reading of the same
line (quest_summon_answer ``acting_around``, over the quest's map) said they did not act on him.

Now ``fires_at_player`` closes the line on a wall of the fixed quest's own map (``_walled_off_on_map``),
except for a monster that digs (KILL_WALL).  With nothing firing and nothing in view, the steps after
the disengage rest when HP is short and the plan's end hunts the remembered Dagons (kill_all_patrol
``quest-patrol:hunt``, a walk) instead of shooting at the wall.

Recorded: tests/fixtures/n1e-021-q33-walled-firing-1220
(tests/extract_n1e_021_q33_walled_firing_1220_fixture.py): the 05:53 capture's first eight boards, every
decision of the capture, the shown device lists and the Quest 33 navigator summary of its checkpoint.

DECLARED CONSTRUCTED (the choose_key replay): a fresh production policy (tests.support.recorded
``_policy``) is given the capture's shown device lists and its Quest 33 navigator restored from the
checkpoint's summary (``_restore``: the summary's fields, lists read back as tuples; the wait's chosen
placement ``wait_goal`` and the left cells' binding are not restored).  The boards are the recorded ones.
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

from hengbot import line_of_fire, quest_plan_base, quest_summon_answer
from hengbot.me_device_attacks import POWERFUL_REASON
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.quest_plan_base import _navigator
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1e-021-q33-walled-firing-1220" / "case.json.xz"
CASE = json.loads(lzma.decompress(FIXTURE.read_bytes()).decode("utf-8", "surrogateescape"))
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
QUEST = 33
DAGON = 595
STAND = Position(5, 45)
PEN_WALL = (19, 45)       # the pen's GRANITE north side on QUEST_33's map
PEN_TREES = ((16, 45), (18, 45))
HUNT_REASON = "quest-patrol:hunt"
# The navigator summary's fields not restored (module docstring), and the ones __post_init__ owns.
_NOT_RESTORED = {"wait_goal", "left_bound", "phase", "door_searches", "opened", "floor_key", "quest_id",
                 "allow_deep_water", "allow_diagonal", "hold_turns", "sweep_turns", "post_clear_pickups"}


def _tupled(value):
    if isinstance(value, list):
        return tuple(_tupled(item) for item in value)
    if isinstance(value, dict):
        return {(int(key) if isinstance(key, str) and key.lstrip("-").isdigit() else key): _tupled(item)
                for key, item in value.items()}
    return value


def _restore(navigator, summary) -> None:
    for name, value in summary.items():
        if name in _NOT_RESTORED or not hasattr(navigator, name):
            continue
        value = _tupled(value)
        if isinstance(getattr(navigator, name), frozenset):
            value = frozenset(value or ())
        setattr(navigator, name, value)


DIRECTORIES = []


def _decide_all(boards=None):
    """(snapshot, reason, key) of each recorded board through the public choose_key."""
    directory = tempfile.TemporaryDirectory()
    DIRECTORIES.append(directory)
    policy = _policy(Path(directory.name), MONRACE)
    answers = []
    for index, raw in enumerate(CASE["boards"][:boards]):
        snapshot = parse_snapshot(copy.deepcopy(raw), MONRACE)
        if index == 0:
            policy._skill_exp_cache = (0, 0, snapshot.player.level, policy._town_visit_epoch)
        snapshot = policy._with_grid_memory(policy.with_known_skill_exp(snapshot))
        navigator = _navigator(policy, snapshot, QUEST)
        if index == 0:
            _restore(navigator, CASE["navigator"])
            policy._me_device_lists = {kind: (entry[0], entry[1]) for kind, entry in CASE["me_device_lists"].items()}
        key = str(policy.choose_key(snapshot))
        policy.confirm_key_posted(key)
        answers.append((snapshot, policy.last_reason, key))
    return policy, answers


def tearDownModule():
    for directory in DIRECTORIES:
        directory.cleanup()


class TheRecord(unittest.TestCase):
    def test_the_record_shoots_and_rests_on_one_cell(self):
        decisions = CASE["decisions"]
        self.assertEqual({tuple(row["position"]) for row in decisions}, {(STAND.y, STAND.x)})
        reasons = {row["reason"] for row in decisions}
        self.assertLessEqual(reasons, {POWERFUL_REASON, quest_summon_answer.REST_REASON,
                                       "quest-strategy:quaff-speed:absorbed-power"})
        shots = [row for row in decisions if row["reason"] == POWERFUL_REASON]
        rests = [row for row in decisions if row["reason"] == quest_summon_answer.REST_REASON]
        self.assertGreater(len(shots), 80)
        self.assertGreater(len(rests), 60)
        self.assertEqual({row["key"][:2] for row in shots}, {"UA", "UC"})

    def test_the_dagons_are_sensed_unhurt_behind_the_pen(self):
        for raw in CASE["boards"]:
            self.assertEqual(raw["visible_monsters"], [])
            self.assertEqual({(m["race_id"], m["esp"], m["health"]) for m in raw["detected_monsters"]},
                             {(DAGON, True, "unhurt")})
            self.assertEqual((raw["player"]["y"], raw["player"]["x"]), (STAND.y, STAND.x))


class TheLine(unittest.TestCase):
    def test_the_board_opens_the_pen_the_map_closes_it(self):
        policy, answers = _decide_all(boards=1)
        snapshot = answers[0][0]
        navigator = _navigator(policy, snapshot, QUEST)
        terrain = navigator.battlefield.terrain
        self.assertEqual(terrain[PEN_WALL], "wall")
        self.assertEqual({terrain[cell] for cell in PEN_TREES}, {"tree"})
        for cell in (PEN_WALL, *PEN_TREES):
            grid = snapshot.grids.get(Position(*cell))
            self.assertTrue(grid is None or not grid.known, cell)
        awake = [m for m in snapshot.detected_monsters if not m.asleep]
        self.assertEqual(len(awake), 2)
        # The board's danger reading opens the unknown grids: a line from the one within the spell
        # range (18; the other stands 19 off on [24,45]).
        self.assertEqual([m.position for m in awake if line_of_fire.danger(policy, snapshot, m)],
                         [Position(23, 45)])
        for monster in awake:
            # The quest's own map closes it: no fire at the player, as the Q33 plan's reading says.
            self.assertFalse(quest_plan_base.fires_at_player(policy, snapshot, monster), monster.position)
        self.assertEqual(quest_summon_answer.acting_around(policy, snapshot, navigator), [])

    def test_a_digger_keeps_the_boards_reading(self):
        # A KILL_WALL monster may have dug the map's walls out of view: the map does not close its line.
        policy, answers = _decide_all(boards=1)
        snapshot = answers[0][0]
        awake = [m for m in snapshot.detected_monsters if not m.asleep]
        with mock.patch.object(quest_plan_base, "race_flags", return_value=frozenset({"KILL_WALL"})):
            self.assertFalse(any(quest_plan_base._walled_off_on_map(policy, snapshot, m) for m in awake))


class TheLoopEnds(unittest.TestCase):
    def test_no_shot_at_the_pen_wall(self):
        _policy_, answers = _decide_all()
        for snapshot, reason, key in answers:
            self.assertNotEqual(reason, POWERFUL_REASON, (snapshot.turn, key))
            self.assertFalse(reason.startswith("ranged:"), (snapshot.turn, reason, key))
        full = [(reason, key) for snapshot, reason, key in answers if snapshot.player.hp >= snapshot.player.max_hp]
        short = [(reason, key) for snapshot, reason, key in answers if snapshot.player.hp < snapshot.player.max_hp]
        self.assertTrue(full and short)
        # At full HP the plan's end goes after the remembered Dagons (a step), short of it the rest.
        self.assertEqual({reason for reason, _key in full}, {HUNT_REASON})
        self.assertTrue(all(len(key) == 1 and key in "12346789" for _reason, key in full), full)
        self.assertEqual({reason for reason, _key in short}, {quest_summon_answer.REST_REASON})

    def test_reverted_the_record_comes_back(self):
        # Revert-proof: without the map's wall the boards answer the record's powerful shot again.
        with mock.patch.object(quest_plan_base, "_walled_off_on_map", return_value=False):
            _policy_, answers = _decide_all()
        full = [(reason, key) for snapshot, reason, key in answers if snapshot.player.hp >= snapshot.player.max_hp]
        self.assertTrue(full)
        self.assertEqual({reason for reason, _key in full}, {POWERFUL_REASON})


if __name__ == "__main__":
    unittest.main()
