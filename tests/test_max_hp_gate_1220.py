"""The permanent max HP row of Angband 80F: 800 (max_hp_gate, supervisor 2026-12-20).

Owner 2026-12-20 「80階以降の門に、レベルか最大HPの下限を足す」 (the kind and the value the supervisor's
measurement chose: C:\\hengband-backups\\pdca\\gate80-measure-1220\\).  The row is one more label of
the one depth-gate answer (``_missing_required_abilities``) and, short of it, the ceiling of the
speed rows' kind (angband_cap ``board_ceiling``: 79F), so the stairs, the recall reset question,
the Scroll of Reset Recall, the conquest's ``depth_gated`` and the floor's own ``resist-gap``
return read it.

Recorded: the n1-b life-411 town-arrival checkpoint and its 99F board
(tests/test_n1b_411_angband_cap_1119_recorded.py, ``n1b-411-angband-cap-1119``; Lv50
Magic-Eater that met every ability row to 99F), the town visit replayed with its recorded keys.

DECLARED CONSTRUCTED (``floor_board``, as in the 411 test): the recorded 99F board at the depth
asked, its monsters removed, the 9x9 cells around the player opened and in view, a down
staircase 3 cells west, the whole floor trap-detected (``unsafe_rows`` clear); the player's level, max HP and drained stats set per case (the facts the
row reads), and the saved Angband recall depth for the reset cases.  Each following board of a
floor advances the game turn by 10 and carries the decided reason as the completed operation.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import ast
import contextlib
import copy
import io
import json
import lzma
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import (angband_cap, angband_hold, gate_hold_record, max_hp_gate,
                     permanent_max_hp, reset_recall)
from hengbot.model import DUNGEON_ANGBAND, GridState, Position, parse_snapshot
from hengbot.policy import staged_prompt_chain_matches
from hengbot.policy_constants import MAX_HP_GATE_LABEL
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-411-angband-cap-1119"
SRC = Path(__file__).resolve().parents[1] / "src" / "hengbot"
DESCENT_REASONS = {"seek-downstairs", "descend"}


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def decide(policy, board):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        key = policy.choose_key(board)
    return key, policy.last_reason


class Gate411Base(unittest.TestCase):
    """The 411 town visit replayed and the constructed floor boards (no tests of its own; the
    level row's tests, tests/test_level_gate_1220.py, share it)."""

    @classmethod
    def setUpClass(cls):
        cls.scratch = TemporaryDirectory()
        cls.arrival, _journal, steps = load(FIXTURE, Path(cls.scratch.name))
        cls.policy = copy.deepcopy(cls.arrival)
        for recorded, supply in steps:
            decide(cls.policy, supply())
            post(cls.policy, recorded["key"])
        cls.raw = json.loads(lzma.decompress((FIXTURE / "angband-99f-board.json.xz").read_bytes()))

    @classmethod
    def tearDownClass(cls):
        cls.policy._home_disposal.history_path.unlink(missing_ok=True)
        cls.arrival._home_disposal.history_path.unlink(missing_ok=True)
        cls.scratch.cleanup()

    def fresh(self):
        policy = copy.deepcopy(self.policy)
        # The town's equipment work the replay left half done (the 411 test's note).
        policy._home_errand.release_stopped()
        policy._set_equipment_transaction_session(None)
        return policy

    def floor_board(self, policy, depth, *, level, max_hp, drained=(), saved=None, drop=()):
        """DECLARED CONSTRUCTED (the module docstring)."""
        raw = copy.deepcopy(self.raw)
        raw["floor"] = {**raw["floor"], "level": depth}
        raw["detected_monsters"], raw["visible_monsters"] = [], []
        if saved is not None:
            raw["progress"] = {**raw["progress"], "dungeon_recall_depths": {
                **raw["progress"]["dungeon_recall_depths"], str(DUNGEON_ANGBAND): saved}}
        board = parse_snapshot(raw, policy._monrace_knowledge)
        here = board.player.position
        grids = dict(board.grids)
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                cell = Position(here.y + dy, here.x + dx)
                base = grids.get(cell) or GridState(cell, True, True, False, False, False, False, False)
                grids[cell] = replace(
                    base, known=True, passable=True, wall=False, has_up_stairs=False,
                    has_down_stairs=False, can_dig=False, tunnel=False, permanent=False,
                    is_closed_door=False, is_door=False, trap=False, marked=True, in_view=True,
                    lit=True)
        down = Position(here.y, here.x - 3)
        grids[down] = replace(grids[down], has_down_stairs=True)
        # ``max_hp`` is the permanent max HP asked: the recorded status bar's timed additions are
        # added on top (permanent_max_hp).
        bonus = permanent_max_hp.timed_bonus(board.player)
        player = replace(board.player, level=level, max_hp=max_hp + bonus, hp=max_hp + bonus,
                         drained_stats=tuple(drained),
                         abilities=frozenset(board.player.abilities) - frozenset(drop))
        # The whole floor trap-detected (the deep fall guard's area), so the Magic-Eater's
        # step detection settles and the floor's own decisions are read.
        rows = board.unsafe_rows or ()
        detected = tuple(tuple(False for _ in row) for row in rows) or None
        return replace(board, grids=grids, player=player, unsafe_rows=detected,
                       unsafe_rows_malformed=False)

    @staticmethod
    def town_of(board):
        """The same character on a town board (DECLARED CONSTRUCTED: the floor and the town flag)."""
        return replace(board, floor_key=(0, 0, 0), town_flag=True)

    def play(self, policy, board, decisions=6):
        decided = []
        for _ in range(decisions):
            key, reason = decide(policy, board)
            decided.append((key, reason))
            post(policy, key)
            board = replace(board, turn=board.turn + 10, completed_operation_owner=reason)
        return decided

    def down_grid(self, board):
        here = board.player.position
        return board.grid_at(Position(here.y, here.x - 3))


class MaxHpGate1220Test(Gate411Base):
    # -- the stairs at 79F -----------------------------------------------------------------
    def test_hp_799_at_79f_does_not_descend_and_explores(self):
        policy = self.fresh()
        board = self.floor_board(policy, 79, level=45, max_hp=799)
        self.assertIn(MAX_HP_GATE_LABEL, policy._missing_required_abilities(board, 80))
        self.assertNotIn(MAX_HP_GATE_LABEL, policy._missing_required_abilities(board, 79))
        decided = self.play(policy, board)
        reasons = [reason for _key, reason in decided]
        self.assertFalse(DESCENT_REASONS & set(reasons), reasons)
        self.assertFalse(policy._is_descent_target(board, self.down_grid(board)))
        # The held floor is worked: the cap is the row's ceiling, and the floor is explored.
        self.assertEqual(angband_cap.cap(DUNGEON_ANGBAND, policy), 79)
        self.assertFalse(any(reason.startswith("return:") for reason in reasons), reasons)
        self.assertEqual(reasons[-1], "explore")
        # The conquest target gives way to the hold (angband_hold ``depth_gated``).
        town = self.town_of(board)
        self.assertTrue(angband_hold.depth_gated(policy, replace(
            town, dungeon_recall_depths={**town.dungeon_recall_depths, DUNGEON_ANGBAND: 79})))

    def test_hp_800_at_79f_descends(self):
        policy = self.fresh()
        board = self.floor_board(policy, 79, level=45, max_hp=800)
        self.assertNotIn(MAX_HP_GATE_LABEL, policy._missing_required_abilities(board, 80))
        self.assertTrue(policy._is_descent_target(board, self.down_grid(board)))
        decided = self.play(policy, board)
        self.assertTrue(DESCENT_REASONS & {reason for _key, reason in decided}, decided)

    def test_a_timed_heroism_does_not_meet_the_row(self):
        policy = self.fresh()
        board = self.floor_board(policy, 79, level=45, max_hp=805)
        board = replace(board, player=replace(
            board.player, status_bar=(*board.player.status_bar, "heroism")))
        self.assertIn(MAX_HP_GATE_LABEL, policy._missing_required_abilities(board, 80))

    # -- the recall depth -------------------------------------------------------------------
    def test_the_recall_depth_of_a_held_character_lands_at_79f_or_above(self):
        policy = self.fresh()
        board = self.floor_board(policy, 79, level=45, max_hp=700, saved=85)
        decide(policy, board)   # the board's ceiling is held (angband_cap ``observe``)
        deepest = angband_cap.cap(DUNGEON_ANGBAND, policy)
        self.assertEqual(deepest, 79)
        observation = copy.deepcopy(self.raw)
        observation["floor"] = {**observation["floor"], "level": 79}
        observation["progress"] = {**observation["progress"], "dungeon_recall_depths": {
            **observation["progress"]["dungeon_recall_depths"], str(DUNGEON_ANGBAND): 85}}
        # recall_player's reset question on 79F: y, the next dive lands on 79F.
        self.assertTrue(angband_cap.reset_recall_depth(observation, deepest=deepest))
        # In town the Scroll of Reset Recall is wanted for the saved 85F (it sets the cap, 79F).
        town = self.town_of(board)
        self.assertTrue(reset_recall.wanted(policy, town))
        # The saved 85F landing is refused; the 80F landing is the one floor climbed from.
        self.assertIn(MAX_HP_GATE_LABEL, angband_cap.landing_gaps(
            policy, town, DUNGEON_ANGBAND, 85,
            policy._missing_required_abilities(town, 85, owned=True)))
        self.assertNotIn(MAX_HP_GATE_LABEL, angband_cap.landing_gaps(
            policy, town, DUNGEON_ANGBAND, 80,
            policy._missing_required_abilities(town, 80, owned=True)))
        # Met: the cap is the 95F one again and the deepest floor is kept.
        policy = self.fresh()
        board = self.floor_board(policy, 79, level=45, max_hp=820, saved=85)
        decide(policy, board)
        self.assertEqual(angband_cap.cap(DUNGEON_ANGBAND, policy), 95)
        self.assertFalse(angband_cap.reset_recall_depth(
            observation, deepest=angband_cap.cap(DUNGEON_ANGBAND, policy)))

    # -- the exception ------------------------------------------------------------------------
    def test_lv50_hp_780_undrained_passes(self):
        policy = self.fresh()
        board = self.floor_board(policy, 79, level=50, max_hp=780)
        self.assertTrue(max_hp_gate.exempt(board))
        self.assertNotIn(MAX_HP_GATE_LABEL, policy._missing_required_abilities(board, 80))
        self.assertTrue(policy._is_descent_target(board, self.down_grid(board)))
        # A drained CON is restored first: the row holds until then.
        drained = self.floor_board(policy, 79, level=50, max_hp=780, drained=("con",))
        self.assertFalse(max_hp_gate.exempt(drained))
        self.assertIn(MAX_HP_GATE_LABEL, policy._missing_required_abilities(drained, 80))
        self.assertFalse(policy._is_descent_target(drained, self.down_grid(drained)))

    # -- already deep -------------------------------------------------------------------------
    def test_at_85f_with_hp_dropped_to_700_leaves_by_the_town_return(self):
        policy = self.fresh()
        board = self.floor_board(policy, 85, level=45, max_hp=700, drained=("con",), saved=85)
        self.assertIn(MAX_HP_GATE_LABEL, policy._missing_required_abilities(board, 85))
        decided = self.play(policy, board, decisions=7)
        self.assertTrue(policy._returning_to_town, decided)
        self.assertEqual(policy._last_return_trigger, "resist-gap")
        # The ordinary return, no emergency escape.
        self.assertFalse(any(reason.startswith("emergency") for _key, reason in decided), decided)
        # With the max HP the floor's own rows met, the same board starts no return.
        policy = self.fresh()
        board = self.floor_board(policy, 85, level=45, max_hp=900, saved=85)
        self.play(policy, board, decisions=7)
        self.assertNotEqual(policy._last_return_trigger, "resist-gap")


class GateHoldRecordTest(unittest.TestCase):
    """The hold record (gate_hold_record): one line per hold, and the exception's pass."""

    def board(self, *, level, max_hp, depth=79, saved=79, in_town=False, turn=100):
        from types import SimpleNamespace
        player = SimpleNamespace(level=level, max_hp=max_hp, status_bar=(), drained_stats=(),
                                 class_id=0)
        return SimpleNamespace(player=player, turn=turn, in_town=in_town,
                               floor_key=(0, 0, 0) if in_town else (DUNGEON_ANGBAND, depth, 0),
                               dungeon_level=0 if in_town else depth,
                               dungeon_recall_depths={DUNGEON_ANGBAND: saved})

    def test_a_hold_is_one_line_from_start_to_met(self):
        holds = gate_hold_record.GateHolds()
        holds.note(None, self.board(level=40, max_hp=700, depth=60, saved=60), 1.0)   # not there yet
        self.assertEqual(holds.open, {})
        holds.note(None, self.board(level=41, max_hp=760, turn=200), 10.0)
        holds.note(None, self.board(level=41, max_hp=770, depth=78, turn=300), 20.0)
        holds.note(None, self.board(level=42, max_hp=760, in_town=True, turn=400), 30.0)
        stored = gate_hold_record.GateHolds.from_record(json.loads(json.dumps(holds.as_record())))
        stored.note(None, self.board(level=43, max_hp=801, turn=500), 40.0)
        self.assertEqual(stored.open, {})
        (line,) = stored.closed
        self.assertEqual((line["g"], line["t"], line["lv"], line["mhp"], line["d"]),
                         ("hp800", 200, 41, 760, 79))
        self.assertEqual((line["et"], line["elv"], line["emhp"], line["why"]),
                         (500, 43, 801, "met"))
        self.assertEqual(line["wt"], {"1:79": 1, "1:78": 1, "0:0": 1})

    def test_the_exception_is_noted_once(self):
        holds = gate_hold_record.GateHolds()
        holds.note(None, self.board(level=50, max_hp=780), 1.0)
        holds.note(None, self.board(level=50, max_hp=780, turn=200), 2.0)
        self.assertEqual([line["ev"] for line in holds.closed], ["exempt"])
        self.assertEqual(holds.open, {})

    def test_no_decision_module_imports_the_record(self):
        readers = []
        for path in SRC.glob("*.py"):
            if path.name in {"gate_hold_record.py", "life_records.py"}:
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                names = ([alias.name for alias in node.names]
                         if isinstance(node, (ast.Import, ast.ImportFrom)) else [])
                module = getattr(node, "module", "") or ""
                if "gate_hold_record" in module or "gate_hold_record" in names:
                    readers.append(path.name)
        self.assertEqual(readers, [])


if __name__ == "__main__":
    unittest.main()
