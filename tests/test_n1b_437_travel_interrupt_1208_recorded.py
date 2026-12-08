"""A walk cut after every step costs the town-residence net what a whole one costs (n1-b life-437).

n1-b life-437 (Mindflayer Magic-Eater, CL30 since shortly before, build bot-0ca4c1336) stopped in
town on turn 10476171 (2026-12-08 15:47:24): ``<loop-detected> ... town-residence reached 1500
consecutive decisions without a floor change`` (cli TOWN_RESIDENCE_STOP_LIMIT).  The visit was
working: the Home errand's full-Home sale took one stack out of the Home, walked it to the Magic
shop, sold it and walked back, some forty times.  A Mind Flayer senses minds from CL30
(src/player/race-info-table.cpp: TR_TELEPATHY at level 30), and an Ixitxachitl priest (race 328,
never killed) moved in the town's water: every move of a sensed hostile of a race never killed
stops the game's travel (monster-floor/monster-move.cpp:457-463, disturb_unknown; core/
disturbance.cpp:46-63), so each travel went one step, the next board asked
「トラベルを継続しますか？」 and the bot sent the travel again (store:entry-interrupted-replan):
956 of the visit's 1523 posted keys re-issued the travel of the key before them.

The game moves the player one step a decision whichever key the bot sends while the monster keeps
moving (a walk is one step a key too), so no key makes the trip shorter.  The net now does not
count a decision that brings its walk closer to its claim's goal than it has been
(cli ``_town_walk_advanced``): a trip costs the net what the game's whole travel costs, and a walk
that stops gaining still counts every decision.

Recorded: tests/fixtures/n1b-437-travel-interrupt-1208.json.xz
(tests/extract_n1b_437_travel_interrupt_1208_fixture.py).  The capture has no town-arrival
checkpoint, so the policy is a fresh one primed on the first board, DECLARED CONSTRUCTED: the
skill list, the worn loadout as the optimizer's answer; the visit is simulated
(tests/support/town_visit_sim.py: the stores' observable effects only, their recorded first pages,
the Home's recorded knowledge; ``disturbed_travel`` keeps the sensed priest on every board and
stops each travel after one step).  Revert: the disturbed visit's net counts every re-issued
travel (16.8 a started walk against 6.1 uncut; 3.5 fixed).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import json
import lzma
import re
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot.cli import TOWN_RESIDENCE_STOP_LIMIT
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from policy_fixtures import set_completed_equipment_optimization
from replay_town_arrival import cli_driver
from support.town_visit_sim import TownVisit
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-437-travel-interrupt-1208.json.xz"
DATA = json.loads(lzma.decompress(FIXTURE.read_bytes()))
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
REPLAN = "store:entry-interrupted-replan"
IXITXACHITL_PRIEST = 328
TRAVEL = re.compile(r"\x1b`n(.)\.")
VISIT_LIMIT = 800


def is_travel(key):
    return bool(TRAVEL.fullmatch(key or ""))


def simulate(cleanup, disturbed):
    holder = TemporaryDirectory()
    cleanup(holder.cleanup)
    scratch = Path(holder.name)
    policy = _policy(scratch, MONRACE)
    raw = DATA["boards"]["0"]
    first = parse_snapshot(copy.deepcopy(raw), MONRACE)
    policy.prime(first)
    # DECLARED CONSTRUCTED: the skill list and the worn loadout as the optimizer's answer.
    policy.consume_skill_knowledge({"player": {"level": first.player.level},
                                    "knowledge": {"skills": [{"id": 1, "exp": 0},
                                                             {"id": 3, "exp": 0}]}})
    set_completed_equipment_optimization(policy)
    policy._in_store_ops_enabled = True
    knowledge = DATA["boards"]["17"]
    shelf = [{key: value for key, value in item.items() if key not in ("letter", "slot")}
             for item in knowledge["knowledge"]["items"]]
    visit = TownVisit(policy, raw, pages=DATA["pages"], shelf=shelf,
                      home_answer=copy.deepcopy(knowledge), driver=cli_driver(scratch),
                      scratch=scratch, disturbed_travel=disturbed)
    visit.consume_home_answer()
    recalled = visit.run(VISIT_LIMIT)
    return visit, recalled


def trips(rows):
    """The walks the visit started: a travel whose previous decision was not a travel."""
    return sum(1 for index, (key, _reason) in enumerate(rows)
               if is_travel(key) and not (index and is_travel(rows[index - 1][0])))


class N1b437TravelInterrupt1208RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.whole, cls.whole_recalled = simulate(cls.addClassCleanup, False)
        cls.cut, cls.cut_recalled = simulate(cls.addClassCleanup, True)

    def test_the_recording(self):
        self.assertIn(f"town-residence reached {TOWN_RESIDENCE_STOP_LIMIT} consecutive",
                      DATA["stop"])
        # The stop board: the priest is sensed by telepathy only, three cells away.
        stop = DATA["boards"]["107"]
        priest = [monster for monster in stop["detected_monsters"]
                  if monster["race_id"] == IXITXACHITL_PRIEST]
        self.assertEqual([(monster["esp"], monster["y"], monster["x"]) for monster in priest],
                         [(True, 50, 93)])
        self.assertEqual(stop["visible_monsters"], [])
        self.assertEqual(stop["player"]["level"], 30)
        self.assertTrue(any("トラベルを継続しますか" in message for message in stop["messages"]))
        # Every recorded re-issue of the travel stood on a new cell of the route to its store.
        decisions = DATA["decisions"]
        replans = [(row, previous) for previous, row in zip(decisions, decisions[1:])
                   if row[3] == REPLAN and is_travel(row[2])]
        self.assertGreaterEqual(len(replans), 80)
        for row, previous in replans:
            self.assertEqual(row[6], previous[6], row)
            self.assertNotEqual(row[4:6], previous[4:6], row)
        # Of the visit's posted keys, the re-issued travels are most; the rest is well under the net.
        keys = DATA["residence"]
        reissued = sum(1 for previous, key in zip(keys, keys[1:]) if is_travel(key) and key == previous)
        self.assertEqual(reissued, 956)
        self.assertLess(len(keys) - reissued, TOWN_RESIDENCE_STOP_LIMIT // 2)

    def test_the_simulation_cuts_every_travel_as_the_game_did(self):
        reasons = [reason for _key, reason in self.cut.rows]
        self.assertTrue(self.whole_recalled, self.whole.rows[-10:])
        self.assertTrue(self.cut_recalled, self.cut.rows[-10:])
        self.assertNotIn(REPLAN, [reason for _key, reason in self.whole.rows])
        self.assertGreaterEqual(reasons.count(REPLAN), 100)

    def test_a_cut_walk_costs_the_net_what_a_whole_one_costs(self):
        whole_trips, cut_trips = trips(self.whole.rows), trips(self.cut.rows)
        self.assertGreater(whole_trips, 0)
        self.assertGreater(cut_trips, 0)
        whole_cost = self.whole.residence / whole_trips
        cut_cost = self.cut.residence / cut_trips
        # Unfixed: every re-issued travel is counted (16.8 a started walk against 6.1 uncut; 3.5 fixed).
        self.assertLessEqual(cut_cost, whole_cost + 1, (self.cut.residence, cut_trips,
                                                         self.whole.residence, whole_trips))
        self.assertLess(self.cut.residence, len(self.cut.rows) / 2)


class TownWalkAdvancedBoundTest(unittest.TestCase):
    """The exemption is bounded: a walk that stops gaining on its goal counts every decision."""

    def test_a_claim_advances_at_most_its_starting_distance(self):
        from hengbot.cli import _advance_town_residence_streak, _town_walk_advanced
        town = (0, 0, 0)
        goal = Position(45, 123)
        streak, best = 0, None
        # Back and forth beside the goal forever: only the first approach is free.
        cells = [Position(45, 113 + step) for step in range(9)] + [
            Position(45, 121 + step % 2) for step in range(200)]
        for cell in cells:
            advanced, best = _town_walk_advanced((7, cell.distance_to(goal)), best)
            streak = _advance_town_residence_streak(streak, town, town, advanced)
        self.assertEqual(streak, len(cells) - 9)

    def test_a_new_claim_starts_counted(self):
        from hengbot.cli import _town_walk_advanced
        self.assertEqual(_town_walk_advanced((8, 3), (7, 9)), (False, (8, 3)))
        self.assertEqual(_town_walk_advanced(None, (7, 9)), (False, (7, 9)))
        self.assertEqual(_town_walk_advanced((7, 8), (7, 9)), (True, (7, 8)))
        self.assertEqual(_town_walk_advanced((7, 9), (7, 9)), (False, (7, 9)))


if __name__ == "__main__":
    unittest.main()
