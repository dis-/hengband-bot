"""n1-d life-029 (Magic-Eater Lv40), dungeon 14 48F, 2026-12-29 08:26:07, ``loop-detected``
(build bot-c38834aa3).

After a teleport beside a Pattern the explore and the breakout stepped onto its tiles.  The game
refuses that step from outside the Pattern, with no turn passing (pattern_seq,
floor/pattern-walk.cpp); the board sends the tiles as MOVE terrain, so every walk read them as floor
and answered the same steps until the loop detector.

Now a Pattern tile is not ``passable`` on the decoded board (model ``PATTERN_TERRAIN_IDS``), which
every walk planner reads.

Recorded: tests/fixtures/n1d-029-pattern-loop-1229
(tests/extract_n1d_029_pattern_loop_1229_fixture.py): decisions 27660-27690 with their boards.
DECLARED: the policy is fresh, primed with the first board, with the absorbed-power lists and the casts
already made on this floor visit (before the first board) of the capture's policy state; each decision
is completed with the live key and, where the replay answered another key, the live reason.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import io
import json
import lzma
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from hengbot import breeder_area_attack, material_threat, me_powers, model
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import _strip_jsonc, load_monrace_knowledge
from hengbot.policy_constants import DIRECTION_KEYS
from tests.support.recorded import EDIT, _policy

DIRECTORY = Path(__file__).with_name("fixtures") / "n1d-029-pattern-loop-1229"
REFUSED = "パターンの上を歩くにはスタート地点から歩き始めなくてはなりません"
STEPS = {key: offset for offset, key in DIRECTION_KEYS.items()}


def _xz(name):
    return lzma.decompress((DIRECTORY / name).read_bytes()).decode("utf-8")


def _pattern_ids():
    """The definitions with a ``pattern`` entry: what gives a terrain the PATTERN flag."""
    data = json.loads(_strip_jsonc((EDIT / "TerrainDefinitions.jsonc").read_text(encoding="utf-8")))
    return frozenset(int(terrain["id"]) for terrain in data["terrains"] if terrain.get("pattern"))


class PatternLoop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.pattern = _pattern_ids()
        cls.lists = json.loads(_xz("me-device-lists.json.xz"))
        cls.casts = json.loads(_xz("me-power-uses.json.xz"))
        boards = {}
        for row in map(json.loads, _xz("boards.jsonl.xz").splitlines()):
            boards.setdefault(row["turn"], []).append(row)
        seen = Counter()
        cls.live = []  # (sequence, board, reason, key): the nth decision of a turn on its nth board
        for sequence, turn, reason, key in json.loads(_xz("live-decisions.json.xz")):
            cls.live.append((sequence, boards[turn][min(seen[turn], len(boards[turn]) - 1)], reason, key))
            seen[turn] += 1

    def onto_pattern(self, raw, key):
        """Whether ``key`` steps from the board's player onto a Pattern tile."""
        if key not in STEPS:
            return False
        board = parse_snapshot(copy.deepcopy(raw), self.monrace)
        here, (dy, dx) = board.player.position, STEPS[key]
        grid = board.grid_at(Position(here.y + dy, here.x + dx))
        return grid is not None and grid.terrain_id in self.pattern

    def replay(self):
        """[(sequence, key, reason, onto the Pattern)] of one policy over every recorded board."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        start = parse_snapshot(copy.deepcopy(self.live[0][1]), self.monrace)
        policy.prime(start)
        policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
        policy._me_device_lists = {kind: (start.turn, tuple(dict(row) for row in found))
                                   for kind, (_turn, found) in self.lists.items()}
        me_powers.observe(policy, start)
        getattr(policy, me_powers.MEMORY).uses.extend(me_powers.Use(**dict(
            use, served=tuple(use["served"]), used=tuple(use["used"]), position=Position(*use["position"]),
            target=use["target"] and Position(*use["target"]))) for use in self.casts)
        answers, previous = [], None
        for count, (sequence, board, reason, live_key) in enumerate(self.live):
            # TEST_FAKERY_LINT_ALLOW: recorded-mutated: only the client's completed-operation fields (the live reason of the board before) are added; the game board is as recorded
            raw = copy.deepcopy(board)
            if previous is not None:
                raw["_completed_operation_sequence"] = count
                raw["_completed_operation_owner"] = previous
            with contextlib.redirect_stdout(io.StringIO()):
                key = policy.choose_key(policy.with_known_skill_exp(parse_snapshot(raw, self.monrace)))
            answers.append((sequence, key, policy.last_reason, self.onto_pattern(board, key)))
            policy.confirm_key_posted(live_key)
            previous = policy.last_reason if key == live_key else reason
        return answers

    def test_the_ids_are_the_definitions_pattern_terrain(self):
        self.assertEqual(model.PATTERN_TERRAIN_IDS, self.pattern)

    def test_the_record(self):
        refused = [sequence for sequence, board, _reason, key in self.live if self.onto_pattern(board, key)]
        self.assertGreaterEqual(len(refused), 20)
        self.assertTrue(any(REFUSED in message for _sequence, board, _reason, _key in self.live
                            for message in board["messages"]))

    def test_no_answer_steps_onto_the_pattern(self):
        answers = self.replay()
        self.assertEqual([each for each in answers if each[3]], [])
        self.assertIn(("2", "approach-descent"), {each[1:3] for each in answers})  # a way on, south

    def test_revert_with_the_tiles_as_floor_it_steps_onto_them(self):
        with mock.patch.object(model, "PATTERN_TERRAIN_IDS", frozenset()):
            answers = self.replay()
        self.assertTrue([each for each in answers if each[3]])

    def test_a_projection_and_a_flying_monster_still_cross_it(self):
        board = parse_snapshot(copy.deepcopy(self.live[-1][1]), self.monrace)
        tiles = [grid for grid in board.grids.values() if grid.known and grid.terrain_id in self.pattern]
        self.assertTrue(tiles)
        self.assertFalse(any(grid.passable or grid.enterable for grid in tiles))
        blocks = breeder_area_attack._blocker(board)
        for grid in tiles:
            self.assertFalse(blocks(grid.position))
            self.assertTrue(material_threat._enterable(board, grid.position, False))
        walls = [grid for grid in board.grids.values() if grid.known and grid.wall]
        self.assertTrue(walls)
        self.assertFalse(any(grid.crossable for grid in walls))


if __name__ == "__main__":
    unittest.main()
