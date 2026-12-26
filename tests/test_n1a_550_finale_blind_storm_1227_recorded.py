"""n1-a life-550 (Chaos Warrior, Mana Storm), Angband 99F 2026-12-27 07:40:43-48, loop-detected.

At (23,39) Oberon was shown by telepathy alone at (11,27), 17 away on the diagonal; the board
knew (22,38)-(17,33) as floor and nothing of (16,32)-(12,28).  32 Mana Storms were cast at him (5
Restore Mana drunk for them): no hit message, his health band unhurt on every board.  Coordinator
2026-12-27: Mana Storm only at a target known now that the ball can reach; else the steps the
styles share.

The record: ``fixtures/n1a-550-finale-blind-storm-1227`` (every board and spell list of the snapshot
ring).  DECLARED: the policy is the town arrival's of ``n1a-550-finale-requirement-1227`` with the
finale's preparation marked done; the battle starts in its battle phase on the first board."""
import contextlib
import copy
import gzip
import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import angband_finale_battle, finale_prep, finale_style, line_of_fire, realm_spells
from hengbot.model import Position, game_distance, parse_snapshot
from support.town_arrival_fixture import load

FIXTURES = Path(__file__).with_name("fixtures")
RECORD = FIXTURES / "n1a-550-finale-blind-storm-1227"
FIRST_BATTLE_KEY = 24839204
FIRST_STORM = 24839227
LAST_STORM = 24839315
OBERON = Position(11, 27)
STORM = "angband-finale:mana-storm"
RESTORE = "angband-finale:restore-mana"
FLOOR, WALL = [1, 1, 416, 1], [56, 1, 163840, 1]
UNSHOWN = [Position(16 - k, 32 - k) for k in range(5)]
WAIT_KEY = "5"
STEPS = {"7": (-1, -1), "8": (-1, 0), "9": (-1, 1), "4": (0, -1), "6": (0, 1),
         "1": (1, -1), "2": (1, 0), "3": (1, 1)}


def rows(name):
    with gzip.open(RECORD / name, "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream]


def first_storm_row():
    return next(row for row in rows("state.jsonl.gz")
                if row["type"] != "spell_list" and row["turn"] == FIRST_STORM)


def played(until=None):
    """(the policy, [(board, key, reason)]) over the record, boards before ``until``."""
    directory = TemporaryDirectory(ignore_cleanup_errors=True)
    policy, _, _ = load(FIXTURES / "n1a-550-finale-requirement-1227", Path(directory.name))
    policy._test_directory = directory
    phase = finale_prep.phase(policy)
    phase.step, phase.lifted, phase.stopped = finale_prep.DONE, True, None
    answers = []
    for row in rows("state.jsonl.gz"):
        if row["type"] == "spell_list":
            realm_spells.observe_list(policy, row)
            continue
        if until is not None and row["turn"] >= until:
            break
        answers.append(answer(policy, row, first=not answers))
    return policy, answers


def answer(policy, row, *, first=False):
    board = policy.with_known_skill_exp(parse_snapshot(copy.deepcopy(row), policy._monrace_knowledge))
    if first:
        policy.prime(board)
        angband_finale_battle.battle(policy, board).phase = angband_finale_battle.BATTLE
    with contextlib.redirect_stdout(io.StringIO()):
        key = policy.choose_key(board)
    if key:
        policy.confirm_key_posted(key)
    return board, key, policy.last_reason


class Floor:
    """The recorded floor going on from the first storm's board.  DECLARED: the unshown grids of
    the diagonal (``walls`` of them granite, the rest dark floor); a grid is shown once within the
    recorded light (game distance 9: (17,33) from (23,39)) with no wall before it; Stone to Mud
    melts the first wall on its way, with its message only when that wall is shown; Oberon stays,
    as on every recorded board."""

    def __init__(self, row, walls):
        self.row = copy.deepcopy(row)
        self.truth = {cell: WALL if cell in walls else FLOOR for cell in UNSHOWN}
        self.at = Position(row["player"]["y"], row["player"]["x"])
        self.lit = False
        self.messages = []

    def shown(self, cell):
        for before in UNSHOWN:
            if before == cell:
                break
            if self.truth[before] is WALL:
                return False
        return self.lit or game_distance(self.at, cell) <= 9

    def board(self):
        row = copy.deepcopy(self.row)
        row["player"]["y"], row["player"]["x"] = self.at.y, self.at.x
        row["messages"] = list(self.messages)
        grid_map = row["grid_map"]
        for cell in UNSHOWN:
            if self.shown(cell):
                grid_map["palette"].append(self.truth[cell])
                grid_map["runs"].append([cell.y, cell.x, 1, len(grid_map["palette"]) - 1])
        return row

    def play(self, key):
        self.row["turn"] += 3
        self.messages = []
        if key == WAIT_KEY:
            return True
        if key in STEPS:
            step = STEPS[key]
            to = Position(self.at.y + step[0], self.at.x + step[1])
            assert self.truth.get(to) is not WALL, to
            self.at = to
            return True
        if key == "as7":
            assert self.at.y - self.at.x == OBERON.y - OBERON.x, self.at
            for cell in UNSHOWN:
                if self.truth[cell] is WALL:
                    if self.shown(cell):
                        self.messages = ["壁が溶けて泥になった！"]
                    self.truth[cell] = FLOOR
                    break
            return True
        return False


class BlindStorm(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy, cls.answers = played()
        cls.storms = [(board, key, reason) for board, key, reason in cls.answers
                      if FIRST_STORM <= board.turn <= LAST_STORM]

    @classmethod
    def tearDownClass(cls):
        cls.policy._test_directory.cleanup()

    def test_the_record(self):
        live = [row for row in rows("decisions.jsonl.gz")
                if FIRST_STORM <= (row["turn"] or 0) <= LAST_STORM]
        reasons = [row["reason"] for row in live]
        self.assertEqual((reasons.count(STORM), reasons.count(RESTORE)), (32, 5))
        for board, _, _ in self.storms:
            target = angband_finale_battle.target_monster(board)
            self.assertEqual((target.position, target.health), (OBERON, "unhurt"))
            self.assertFalse(board.visible_monsters)
            self.assertFalse(any(board.grid_at(cell).known for cell in UNSHOWN
                                 if board.grid_at(cell) is not None))

    def test_no_storm_and_no_restore_mana_down_the_unshown_line(self):
        self.assertTrue(self.storms)
        for board, key, reason in self.storms:
            with self.subTest(turn=board.turn):
                self.assertEqual((key, reason), ("7", "angband-finale:stand-walk"))

    def test_the_battle_answers_before_the_first_storm_are_the_recorded_ones(self):
        live = {row["turn"]: row["key"] for row in rows("decisions.jsonl.gz")}
        before = [(board.turn, key) for board, key, _ in self.answers
                  if FIRST_BATTLE_KEY <= board.turn < FIRST_STORM and board.turn in live]
        self.assertTrue(before)
        self.assertEqual(before, [(turn, live[turn]) for turn, _ in before])

    def test_the_readings_of_the_unshown_line(self):
        board = self.storms[0][0]
        target = angband_finale_battle.target_monster(board)
        self.assertEqual(finale_style.finale_style(board), finale_style.SPELL)
        self.assertTrue(line_of_fire.player_reaches(self.policy, board, target))
        self.assertFalse(line_of_fire.player_line_shown(self.policy, board, target))

    def test_the_storm_is_cast_down_the_line_once_shown(self):
        """DECLARED: the first storm's board with the five unshown grids shown as floor."""
        policy, _ = played(until=FIRST_STORM)
        self.addCleanup(policy._test_directory.cleanup)
        floor = Floor(first_storm_row(), [])
        floor.lit = True
        _, key, reason = answer(policy, floor.board())
        self.assertEqual((key, reason), ("mcf@11,27", STORM))

    def test_the_battle_goes_on_by_its_own_steps(self):
        """The simulated continuation from the first storm's board: the stand, its hold (先手), the
        way back out and its wait, then the stalemate's *Destruction*; no Mana Storm and no Restore
        Mana, and no hold without end."""
        policy, _ = played(until=FIRST_STORM)
        self.addCleanup(policy._test_directory.cleanup)
        floor = Floor(first_storm_row(), UNSHOWN)
        reasons = []
        for _ in range(200):
            _, key, reason = answer(policy, floor.board())
            if not reasons or reasons[-1] != reason:
                reasons.append(reason)
            if not floor.play(key):
                break
        else:
            self.fail(reasons)
        self.assertEqual(reasons[:4], ["angband-finale:stand-walk", "angband-finale:hold",
                                       "angband-finale:outflank-walk", "angband-finale:hold"])
        self.assertIn("angband-finale-stalemate", reasons[-1], reasons)
        self.assertFalse({STORM, RESTORE} & set(reasons), reasons)


if __name__ == "__main__":
    unittest.main()
