"""n1-a life-550 (Chaos Warrior, Mana Storm), Angband 99F, 2026-12-28 18:17:39-18:17:55,
stationary:exhausted:angband-finale:hold, the third form of that day.

At (9,97) with no Stone to Mud, Oberon was shown by telepathy at (9,78), unhurt, 19 away
(``visible_hostiles`` 0: it counts what is in sight).  The stand (9,75) beyond him was drawn on every
board for a way around that needs a melt and given up on the same board, and the stalemate's rule
read the stand drawn as no stalemate: neither count was made.  Coordinator 2026-12-28: every hold
of the battle is counted at the one place it is answered (angband_finale_battle ``_hold_key``), or
names its own bound.

The record: ``fixtures/n1a-550-hold-any-1228`` (the capture's first boards; it begins inside the
hold), and the floor the policy remembered when it stopped: the boards do not show (9,75), and with
the boards alone the stand is never drawn there and the stalemate's own count runs.  DECLARED: that
floor is remembered before the first board; the policy is that of
test_n1a_550_finale_sealed_pocket_1227_recorded, the battle in
its battle phase on the first board; open-loop (the boards do not show the teleport)."""
import copy
import gzip
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import test_n1a_550_finale_sealed_pocket_1227_recorded as pocket
from hengbot import angband_finale_battle as battle
from hengbot.model import Position, game_distance
from hengbot.policy_constants import WAIT_KEY

RECORD = Path(__file__).with_name("fixtures") / "n1a-550-hold-any-1228"
SOURCE = Path(battle.__file__).parent
HERE, OBERON, STAND = Position(9, 97), Position(9, 78), (9, 75)
OBERON_CELL = (OBERON.y, OBERON.x)
HOLD, BOUND = battle.HOLD_REASON, battle.STALEMATE_BOARDS
FLOOR = 1   # TerrainDefinitions.jsonc


def rows(name):
    with gzip.open(RECORD / name, "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream]


def remember(policy, row):
    """The remembered floor the board does not show, by a board that shows it."""
    row = copy.deepcopy(row)
    grid = row["grid_map"]
    shown = {(y, x + step) for y, x, length, _ in grid["runs"] for step in range(length)}
    floor = next(index for index, (terrain, *_rest) in enumerate(grid["palette"]) if terrain == FLOOR)
    grid["runs"] += [[y, x, 1, floor] for y, x in rows("remembered_floor.json.gz")[0]
                     if (y, x) not in shown]
    policy._with_grid_memory(pocket.parsed(policy, row))


class HoldRecorded(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.sent = rows("state.jsonl.gz"), rows("decisions.jsonl.gz")
        cls.policy, cls.answers, cls.given_up = pocket.started(cls), [], []
        for row in cls.rows[:BOUND]:
            board = pocket.parsed(cls.policy, row)
            if not cls.answers:
                pocket.began(cls.policy, board)
                remember(cls.policy, row)
            cls.answers.append(pocket.answer(cls.policy, board))
            held = getattr(cls.policy, battle.MEMORY)
            cls.given_up.append((held.stand_given_up, held.still))

    def test_the_record(self):
        for row in self.rows:
            shown = [m for m in row["detected_monsters"] if m["race_id"] == pocket.OBERON]
            self.assertEqual([(m["y"], m["x"], m["esp"], m["health"]) for m in shown],
                             [(*OBERON_CELL, True, "unhurt")])
        self.assertGreater(game_distance(HERE, OBERON), battle.POWERED_SURE)
        held = [row for row in self.sent if row["reason"] == HOLD]
        self.assertGreaterEqual(len(held), 10 * BOUND)
        for row in held:
            self.assertEqual(Position(**row["position"]), HERE)
            fight = row["battle"]
            self.assertEqual((fight["last_seen"], fight["stand"], fight["hurt_holds"],
                              fight["melt_charges"]), (list(OBERON_CELL), None, None, 0))
            self.assertEqual(fight["stand_given_up"][1:], [list(STAND), "around-melt-unavailable"])
        self.assertEqual(self.sent[-1]["reason"], f"stationary:exhausted:{HOLD}")

    def test_the_stand_is_remembered_and_not_shown(self):
        self.assertIn(list(STAND), rows("remembered_floor.json.gz")[0])
        for row in self.rows:
            self.assertFalse([run for run in row["grid_map"]["runs"]
                              if run[0] == STAND[0] and run[1] <= STAND[1] < run[1] + run[2]])

    def test_the_hold_is_counted_and_the_battle_teleports(self):
        self.assertEqual([reason for _, reason in self.answers],
                         [HOLD] * (BOUND - 1) + [pocket.TELEPORT])
        self.assertIn("stalemate-hold", getattr(self.policy, battle.MEMORY).escape["rules"])

    def test_the_stand_is_drawn_and_given_up_on_each_board(self):
        for given_up, still in self.given_up[:BOUND - 1]:
            self.assertEqual(given_up[1:], (list(STAND), "around-melt-unavailable"))
            self.assertIsNone(still)   # no stalemate to ``_stalemate_key``


class OnePlace(unittest.TestCase):
    """DECLARED CONSTRUCTED: the paths of the hold the record does not reach."""

    def setUp(self):
        self.policy = SimpleNamespace(last_reason=None)
        self.held = battle.Battle()
        self.target = SimpleNamespace(position=OBERON, hp=30000, max_hp=30000)

    def board(self, turn):
        return SimpleNamespace(turn=turn, player=SimpleNamespace(position=HERE))

    def hold(self, turns, *, target, **bound):
        with mock.patch.multiple(
                battle, target_monster=mock.Mock(return_value=target),
                _stalemate_destruction_key=mock.Mock(return_value="destruction"),
                _teleport_away=mock.Mock(return_value="teleport")):
            return [battle._hold_key(self.policy, self.board(turn), self.held, **bound)
                    for turn in turns]

    def test_the_reason_is_answered_in_one_place(self):
        text = "".join((SOURCE / name).read_text(encoding="utf-8")
                       for name in ("angband_finale_battle.py", "melee_finale_battle.py"))
        self.assertEqual(text.count("last_reason = HOLD_REASON"), 1)

    def test_at_the_bound_the_destruction_comes_before_the_teleport(self):
        self.assertEqual(self.hold(range(BOUND), target=self.target),
                         [WAIT_KEY] * (BOUND - 1) + ["destruction"])
        self.assertTrue(self.held.blast)

    def test_with_the_target_shown_nowhere_it_teleports(self):
        self.assertEqual(self.hold(range(BOUND), target=None),
                         [WAIT_KEY] * (BOUND - 1) + ["teleport"])

    def test_a_turn_is_counted_once(self):
        self.assertEqual(self.hold([1] * (2 * BOUND), target=self.target), [WAIT_KEY] * (2 * BOUND))

    def test_a_target_that_moves_on_starts_the_count_again(self):
        self.hold(range(BOUND - 1), target=self.target)
        moved = SimpleNamespace(position=Position(9, 80), hp=30000, max_hp=30000)
        self.assertEqual(self.hold([BOUND], target=moved), [WAIT_KEY])
        self.assertEqual(self.held.hurt_holds[1], 1)

    def test_a_named_bound_is_not_counted(self):
        self.assertEqual(self.hold(range(2 * BOUND), target=self.target, bound="named"),
                         [WAIT_KEY] * (2 * BOUND))
        self.assertIsNone(self.held.hurt_holds)

    def asked(self, call, **patches):
        """The ``bound`` the hold was asked with."""
        with mock.patch.multiple(battle, _hold_key=mock.Mock(return_value=WAIT_KEY),
                                 _melt_reread_key=mock.Mock(return_value=None),
                                 target_monster=mock.Mock(return_value=self.target), **patches):
            call()
            return battle._hold_key.call_args.kwargs["bound"]

    def test_the_shut_out_wait_is_counted_past_its_own_bound(self):
        def bound(decided):
            return self.asked(lambda: battle._shut_out_key(self.policy, self.board(1), self.held),
                              shut_out=mock.Mock(return_value=decided),
                              recall_permitted=mock.Mock(return_value=False),
                              shunned=mock.Mock(return_value=[]))
        self.assertIn("SHUN_DETECT_EVERY", bound(False))
        self.assertIsNone(bound(True))

    def test_the_wait_cell_is_counted_past_its_own_bound(self):
        self.held.outflank = ((HERE.y, HERE.x), (9, 90), OBERON_CELL, False)

        def bound(turn):
            return self.asked(
                lambda: battle._outflank_key(self.policy, self.board(turn), self.held, self.target),
                _stalemate_destruction_key=mock.Mock(return_value=None))
        self.assertIn("OUTFLANK_WAIT_GAME_TURNS", bound(1))
        self.assertIsNone(bound(1 + battle.OUTFLANK_WAIT_GAME_TURNS))

    def test_the_stalemate_leaves_the_holds_count_alone(self):
        self.held.hurt_holds = count = (1, 3, OBERON_CELL)
        for stands in ([], ["a stand"]):
            with mock.patch.multiple(battle, _candidates=mock.Mock(return_value=stands),
                                     _choose_stand=mock.Mock(return_value=stands or None)):
                self.assertIsNone(battle._stalemate_key(self.policy, self.board(2), self.held,
                                                        self.target))
            self.assertEqual(self.held.hurt_holds, count)

    def fight(self, still, blast):
        """The bound the hold at the fight's end is asked with."""
        self.held.still, self.held.blast = still, blast
        silent = {name: mock.Mock(return_value=None) for name in (
            "_resurvey_key", "_stand_key", "_stalemate_destruction_key", "pocket_key",
            "_close_in_key", "_survey_key", "_stalemate_key")}
        with mock.patch("hengbot.haste_read.hasted", return_value=True), \
                mock.patch("hengbot.resist_potion.covered_against_shown", return_value=True), \
                mock.patch("hengbot.line_of_fire.player_reaches", return_value=False):
            return self.asked(
                lambda: battle._fight_key(self.policy, self.board(1), self.held, self.target),
                shunned=mock.Mock(return_value=[]), _surveyed_near=mock.Mock(return_value=False),
                **silent)

    def test_the_stalemates_own_count_bounds_its_boards_up_to_its_answer(self):
        self.assertIn("STALEMATE_BOARDS", self.fight((OBERON_CELL, 3), False))
        self.assertIsNone(self.fight((OBERON_CELL, BOUND), True))
        self.assertIsNone(self.fight(None, False))

    def test_a_plan_with_no_move_is_answered_as_no_plan(self):
        self.held.still = (OBERON_CELL, BOUND - 1)
        with mock.patch.multiple(
                battle, _candidates=mock.Mock(return_value=[]),
                _outflank_plan=mock.Mock(return_value=(HERE, OBERON, False)),
                _outflank_key=mock.Mock(return_value=None),
                _stalemate_destruction_key=mock.Mock(return_value="destruction")):
            self.assertEqual(battle._stalemate_key(self.policy, self.board(1), self.held,
                                                   self.target), "destruction")
        self.assertTrue(self.held.blast)

    def test_an_open_stand_waited_out_is_not_drawn_again(self):
        cell = (HERE.y, HERE.x)
        self.held.stand = battle.Stand(cell, OBERON_CELL, (0, 1), 19, battle.OPEN_STAND_WAIT)
        with mock.patch.multiple(battle, _stand_cell=mock.Mock(return_value=True),
                                 _walls_between=mock.Mock(return_value=[])):
            self.assertIsNone(battle._stand_key(self.policy, self.board(1), self.held, self.target))
        self.assertIn((cell, OBERON_CELL), self.held.refused)


if __name__ == "__main__":
    unittest.main()
