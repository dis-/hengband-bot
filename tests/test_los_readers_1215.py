"""The danger readers read an unexplored grid as open (los-readers-1215, coordinator 2026-12-15).

Owner 2026-11-08 「未知のマスを壁と見ない」 (the danger reading).  n1-c life-171, n1-b life-416 and
n1-a life-547 each died of one reader that read an unknown grid as a wall; each time that one
reader was fixed and its siblings left.  This branch classified every line-of-fire reader
(line_of_fire ``SIDES``: danger = can the enemy hurt / reach / see the player, unknown grids
open; action = can the player hit / reach / see it) and fixed the danger readers that still read
unknown grids as walls; scripts/line_of_fire_lint.py now fails a danger reader without an open
reading and a line of sight walked by hand outside line_of_fire.

Recorded (tests/extract_n1a_deaths_1215_fixture.py ``death547``, ``n1a-deaths-1215-death547``),
the boards UNMODIFIED: n1-a life-547 (Angband 47F, 2026-12-15 14:12) with 忍耐強きもの『イブ=ツトゥル』
(race 706, NEVER_MOVE, BR_NUKE / BR_CHAO) awake at (9,41), known by telepathy, the grids between
it and the player's walk unexplored.
- (a) the board of turn 5356913 (the player at (3,31), the death's step): the survival gate's
  "under fire" (line_of_fire ``fire_reaches``) reads the line; before, it read the straight line
  alone (the unknown grids walls) and answered no.
- (b) the board of turn 5356908 (at (4,32)): the game's warning forecast for a step onto (3,32)
  (trap_warning ``_monster_could_warn``, warning.cpp:362 projectable) counts the summoner; before,
  the private sight over known grids read the unexplored grids as rock and the warning would be
  blamed on a trap (and walked across with its 'y').

Recorded (``n1d-011-stair-pocket-1215``, tests/test_n1d_011_stair_pocket_1215_recorded.py's
replay, boards unmodified): the pocket's down stair leads back to the explored 49F, the descent
deferred.  (c) immobile_ranged_kill's "a way down" (``_way_on_reached``) reads the stair the
stuck ladder takes (ladder_idle ``leaves_floor_by``), as sealed_pocket and ladder_idle now do.

DECLARED CONSTRUCTED (each named at its test): (d) the 547 summoner given HOLD (a paralysing
caster behind unexplored grids, paralyzer_contact ``spell_contact``); (e) the n1d-011 floor read
as quest-locked (``_floor_navigation_exit_locked``) for the remembered exit stairs; (f) the lint
cases on temporary source trees.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

import line_of_fire_lint
from hengbot import immobile_ranged_kill, ladder_idle, line_of_fire, paralyzer_contact, trap_warning
from hengbot.model import Position, parse_snapshot
from tests.support.recorded import _policy
from tests.test_n1a_547_ybb_zone_unknown_1215_recorded import MONRACE, RESPONSES, YIBB, YIBB_AT, _line_of
from tests.test_n1d_011_stair_pocket_1215_recorded import (
    ARRIVAL, FIRST_WANDER, FLASH, HELD, LAST_WANDER, STAIR, _Base)

DEATH_TURN = 5356913      # at (3,31)
LAVA_STEP_TURN = 5356908  # at (4,32)
WARNED_CELL = Position(3, 32)


class Death547Test(unittest.TestCase):
    def board(self, turn):
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        policy = _policy(Path(holder.name), dict(MONRACE))
        board = parse_snapshot(copy.deepcopy(RESPONSES[_line_of(turn)]), MONRACE)
        policy.prime(board)
        summoner = next(monster for monster in (*board.visible_monsters, *board.detected_monsters)
                        if monster.race_id == YIBB)
        self.assertEqual((summoner.position, summoner.asleep), (YIBB_AT, False))
        return policy, board, summoner

    # (a) ----------------------------------------------------------------------------------
    def test_the_survival_gate_reads_the_summoner_under_fire(self):
        policy, board, summoner = self.board(DEATH_TURN)
        here = board.player.position
        self.assertEqual(here, Position(3, 31))
        # The old reading: the board's straight line, an unexplored grid a wall.
        self.assertFalse(line_of_fire.straight_line(policy, board, summoner.position, here))
        self.assertTrue(line_of_fire.fire_reaches(policy, board, summoner, here))

    # (b) ----------------------------------------------------------------------------------
    def test_the_warning_forecast_blames_the_summoner_not_a_trap(self):
        policy, board, summoner = self.board(LAVA_STEP_TURN)
        self.assertEqual(board.player.position, Position(4, 32))
        # The old reading: every grid between known and allowing LOS (the private helper).
        self.assertFalse(line_of_fire.known_sight(board, summoner.position, WARNED_CELL))
        self.assertTrue(trap_warning._monster_could_warn(policy, board, WARNED_CELL))

    # (d) ----------------------------------------------------------------------------------
    def test_a_paralysing_caster_behind_unexplored_grids_is_in_contact(self):
        policy, board, summoner = self.board(DEATH_TURN)
        # DECLARED CONSTRUCTED: the summoner's race given HOLD (a paralysing spell).
        knowledge = policy._monrace_knowledge[YIBB]
        policy._monrace_knowledge[YIBB] = replace(
            knowledge, abilities=frozenset(knowledge.abilities) | {"HOLD"})
        self.assertFalse(line_of_fire.straight_line(
            policy, board, summoner.position, board.player.position))
        self.assertTrue(paralyzer_contact.spell_contact(policy, board, summoner))


class StairPocketTest(_Base):
    def replayed(self):
        policy = self.policy()
        for turn in (ARRIVAL, FLASH, FIRST_WANDER):
            self.choose(policy, turn)
        return policy, self.board(LAST_WANDER)

    # (c) ----------------------------------------------------------------------------------
    def test_the_stair_back_is_no_way_down(self):
        with HELD:
            policy, board = self.replayed()
        self.assertEqual(board.player.position, STAIR)
        # DECLARED CONSTRUCTED: the player one step off the stair, at the pocket's (15,28) (the
        # live wander stood there, board 3015190); the walk's start is never its own way on.
        board = replace(board, player=replace(board.player, position=Position(15, 28)))
        self.assertTrue(board.grid_at(STAIR).has_down_stairs)
        # The old reading: any down stair the walk reaches.  The stair leads back to the explored
        # 49F with the descent deferred: the stuck ladder does not take it.
        self.assertFalse(ladder_idle.leaves_floor_by(
            policy, board, board.grid_at(STAIR), allow_descent=not policy._descent_is_blocked(board),
            exit_locked=False))
        self.assertFalse(immobile_ranged_kill._way_on_reached(policy, board, frozenset()))

    # (e) ----------------------------------------------------------------------------------
    def test_a_quest_locked_floor_has_no_remembered_exit_stair(self):
        with HELD:
            policy, board = self.replayed()
        remembered = policy._remembered_stair_goals(board, not policy._descent_is_blocked(board))
        self.assertTrue(remembered)
        self.assertEqual(ladder_idle.remembered_exit_stairs(policy, board), remembered)
        # DECLARED CONSTRUCTED: the floor read as quest-locked.
        with mock.patch.object(type(policy), "_floor_navigation_exit_locked", return_value=True):
            self.assertEqual(ladder_idle.remembered_exit_stairs(policy, board), set())


# (f) --------------------------------------------------------------------------------------
LINE_OF_FIRE = (
    "READERS = {\n"
    "    ('listed', 'walk', 'own_line'): 'why',\n"
    "    ('reader', 'hurt', 'straight_line'): 'why',\n"
    "    ('reader', 'hit', 'straight_line'): 'why',\n"
    "}\n"
    "SIDES = {('listed', 'walk'): 'map', ('reader', 'hurt'): %r, ('reader', 'hit'): 'action'}\n"
    "OPEN_READINGS = frozenset({'danger', 'projectable'})\n"
)
WALK = ("def walk(snapshot, a, b):\n"
        "    y, x = a\n"
        "    while (y, x) != b:\n"
        "        y += 1\n"
        "        x += 1\n"
        "        if not snapshot.grid_at((y, x)).allows_los:\n"
        "            return False\n"
        "    return True\n")
READER = ("from hengbot import line_of_fire\n"
          "def hurt(policy, snapshot, monster):\n"
          "    return line_of_fire.straight_line(policy, snapshot, monster.position, snapshot.here)\n"
          "def hit(policy, snapshot, monster):\n"
          "    return line_of_fire.straight_line(policy, snapshot, snapshot.here, monster.position)\n")


def _lint(modules: dict, hurt_side: str = "action") -> list[str]:
    with TemporaryDirectory() as raw:
        root = Path(raw)
        (root / "line_of_fire.py").write_text(LINE_OF_FIRE % hurt_side, encoding="utf-8")
        for name, source in modules.items():
            (root / f"{name}.py").write_text(source, encoding="utf-8")
        return line_of_fire_lint.findings(root, root / "no-tests")


class LintTest(unittest.TestCase):
    def test_the_source_has_no_finding_and_every_reader_has_a_side(self):
        self.assertEqual(line_of_fire_lint.findings(), [])
        readers = {(module, function) for module, function, _ in line_of_fire.READERS}
        self.assertEqual(readers, set(line_of_fire.SIDES))

    def test_the_listed_walk_and_the_action_reader_pass(self):
        self.assertEqual(_lint({"listed": WALK, "reader": READER}), [])

    def test_a_private_line_walk_fails(self):
        lines = _lint({"listed": WALK, "reader": READER, "other": WALK.replace("walk", "sight")})
        self.assertEqual(len(lines), 1, lines)
        self.assertIn("other.py:1 sight walks a line of sight of its own", lines[0])

    def test_a_danger_reader_on_the_straight_line_fails(self):
        lines = _lint({"listed": WALK, "reader": READER}, hurt_side="danger")
        self.assertEqual(len(lines), 1, lines)
        self.assertIn("reader.py hurt is a danger reader", lines[0])

    def test_a_reader_without_a_side_fails(self):
        source = READER + ("def see(policy, snapshot, monster):\n"
                           "    return line_of_fire.straight_line(policy, snapshot, snapshot.here, monster.position)\n")
        with TemporaryDirectory() as raw:
            root = Path(raw)
            (root / "line_of_fire.py").write_text(
                (LINE_OF_FIRE % "action").replace(
                    "}\nSIDES", "    ('reader', 'see', 'straight_line'): 'why',\n}\nSIDES"),
                encoding="utf-8")
            (root / "listed.py").write_text(WALK, encoding="utf-8")
            (root / "reader.py").write_text(source, encoding="utf-8")
            lines = line_of_fire_lint.findings(root, root / "no-tests")
        self.assertEqual(len(lines), 1, lines)
        self.assertIn("('reader', 'see') has no row in line_of_fire.SIDES", lines[0])


if __name__ == "__main__":
    unittest.main()
