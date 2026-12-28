"""n1-c life-253 (Zombie Magic-Eater Lv29), Angband 38F, random quest 45, 2026-12-28 14:42:13,
``stationary:exhausted:wait`` (build bot-2b5aabf3b).

14:41:29: the hunt followed a fleeing orc from (13,145) onto shallow lava; the step off crossed to
(15,142), safe ground with lava on every open side, and there damaging_ground gave the lava up for
the floor visit.  Nothing walked off the cell any more: the explore, the loot walk and the stairs
kept off the claim, the searches ran out, and the idle fallback, which leaves only a floor with no
quest, waited ('5') to the stationary bound.  The restarted process, without the claim, walked out
over the lava with its first loot step.

Now the claim is taken back where it alone shuts the player in and safe ground lies across it
(damaging_ground ``reopen``, asked where the explore found nothing: here the stuck walk's explore,
one decision before the first wait).

Recorded: tests/fixtures/n1c-253-lava-pocket-1228 (tests/extract_n1c_253_lava_pocket_1228_fixture.py):
every decision 53163-53272 with its board.  One production policy decides every board in order; the
claim is the one its own ``choose_key`` makes.  DECLARED: the policy is fresh, primed with the first
board, with the absorbed-power lists and the casts already made on this floor visit (before the first
board) of the capture's policy state; each decision is completed with
the live key and, where the replay answered another key, the live reason.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import io
import json
import lzma
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from hengbot import damaging_ground, left_cells, me_powers
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy_constants import DIRECTION_KEYS
from tests.support.recorded import EDIT, _policy

DIRECTORY = Path(__file__).with_name("fixtures") / "n1c-253-lava-pocket-1228"
POCKET = Position(15, 142)
ARRIVED, SEARCHED_OUT, FIRST_WAIT = 53239, 53267, 53268
STEPS = {key: offset for offset, key in DIRECTION_KEYS.items()}
WALK_OUT = 60


def _xz(name):
    return lzma.decompress((DIRECTORY / name).read_bytes()).decode("utf-8")


class LavaPocket(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = {row["turn"]: row for row in map(json.loads, _xz("boards.jsonl.xz").splitlines())}
        cls.live = json.loads(_xz("live-decisions.json.xz"))
        cls.lists = json.loads(_xz("me-device-lists.json.xz"))
        cls.casts = json.loads(_xz("me-power-uses.json.xz"))

    def decide(self, policy, raw):
        board = policy.with_known_skill_exp(parse_snapshot(copy.deepcopy(raw), self.monrace))
        with contextlib.redirect_stdout(io.StringIO()):
            return board, policy.choose_key(board)

    def replay(self, last=FIRST_WAIT):
        """(the policy, {decision: (key, reason, the claim's size)}) up to ``last``."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        start = parse_snapshot(copy.deepcopy(self.boards[self.live[0][1]]), self.monrace)
        policy.prime(start)
        policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
        policy._me_device_lists = {kind: (start.turn, tuple(dict(row) for row in found))
                                   for kind, (_turn, found) in self.lists.items()}
        me_powers.observe(policy, start)
        getattr(policy, me_powers.MEMORY).uses.extend(me_powers.Use(**dict(
            use, served=tuple(use["served"]), used=tuple(use["used"]), position=Position(*use["position"]),
            target=use["target"] and Position(*use["target"]))) for use in self.casts)
        decided, previous = {}, None
        for count, (sequence, turn, reason, live_key) in enumerate(self.live):
            if sequence > last:
                break
            # TEST_FAKERY_LINT_ALLOW: recorded-mutated: only the client's completed-operation fields (the live reason of the board before) are added; the game board is as recorded
            raw = dict(self.boards[turn])
            if previous is not None:
                raw["_completed_operation_sequence"] = count
                raw["_completed_operation_owner"] = previous
            board, key = self.decide(policy, raw)
            decided[sequence] = (key, policy.last_reason, len(
                left_cells.claimed_by(policy, board, damaging_ground.STEP_REASON)))
            if sequence < last:
                policy.confirm_key_posted(live_key)
            previous = policy.last_reason if key == live_key else reason
        return policy, decided

    def turn_of(self, sequence):
        return next(turn for each, turn, _reason, _key in self.live if each == sequence)

    def test_the_record(self):
        rows = {sequence: (key, reason) for sequence, _turn, reason, key in self.live}
        cells = {sequence: Position(self.boards[turn]["player"]["y"], self.boards[turn]["player"]["x"])
                 for sequence, turn, _reason, _key in self.live}
        self.assertEqual([rows[each] for each in range(53236, 53239)],
                         [("1", "hazard:step-off"), ("1", "hazard:step-off"), ("2", "hazard:step-off")])
        self.assertEqual({cells[each] for each in cells if each >= ARRIVED}, {POCKET})
        self.assertEqual(rows[FIRST_WAIT], ("5", "wait"))

    def test_the_explore_walks_out_of_the_pocket(self):
        policy, decided = self.replay()
        self.assertGreater(decided[ARRIVED][2], 0)  # the claim is made on arrival, as live
        self.assertGreater(decided[SEARCHED_OUT - 1][2], 0)
        key, reason, claimed = decided[SEARCHED_OUT]
        self.assertEqual((reason, claimed), ("breakout:seek-frontier", 0))  # the stuck walk's explore
        self.assertIn(key, STEPS)
        self.assertNotIn(decided[FIRST_WAIT][1], ("wait",))

    def test_revert_without_the_taking_back_it_waits(self):
        with mock.patch.object(damaging_ground, "reopen", lambda policy, snapshot: False):
            _policy_, decided = self.replay()
        self.assertEqual(decided[SEARCHED_OUT][:2],
                         ("mAn", "me-power:before-secret-search:detect-doors-stairs"))  # as live
        self.assertEqual(decided[FIRST_WAIT][:2], ("5", "wait"))
        self.assertGreater(decided[FIRST_WAIT][2], 0)

    def test_the_walk_reaches_safe_ground_across(self):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: DECLARED CONSTRUCTED physics: the last board with the player moved by each answered step, a picked up item gone from its cell
        policy, _decided = self.replay(last=SEARCHED_OUT - 1)
        raw = copy.deepcopy(self.boards[self.turn_of(SEARCHED_OUT)])
        walked = []
        for count in range(WALK_OUT):
            board, key = self.decide(policy, raw)
            here = board.player.position
            walked.append((here.y, here.x, key, policy.last_reason))
            if here != POCKET and not damaging_ground.hurts_here(policy, board):
                return
            policy.confirm_key_posted(key)
            raw["turn"], raw["messages"] = raw["turn"] + 10, []
            raw["_completed_operation_sequence"] = len(self.live) + count
            raw["_completed_operation_owner"] = policy.last_reason
            if key in STEPS:
                raw["player"]["y"], raw["player"]["x"] = here.y + STEPS[key][0], here.x + STEPS[key][1]
            elif key == "g":
                for cell in raw["grid_map"]["cells"]:
                    if (cell["y"], cell["x"]) == (here.y, here.x):
                        cell.pop("o", None)
                        cell.pop("t", None)
        self.fail(walked)

    def test_the_first_left_cells_of_a_floor_visit_are_the_claim_too(self):
        # DECLARED CONSTRUCTED: the registry is empty before the arrival, as where nothing was left on the floor yet
        policy, _decided = self.replay(last=ARRIVED - 1)
        policy.confirm_key_posted(next(key for each, _turn, _reason, key in self.live if each == ARRIVED - 1))
        setattr(policy, left_cells.MEMORY, None)
        board, _key = self.decide(policy, dict(self.boards[self.turn_of(ARRIVED)]))
        self.assertGreater(len(left_cells.claimed_by(policy, board, damaging_ground.STEP_REASON)), 0)

    def test_the_claim_stays_on_the_hazard_and_with_no_safe_ground_across(self):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: DECLARED CONSTRUCTED: the recorded board with the player on the lava beside the pocket; and no cell safe
        policy, _decided = self.replay(last=SEARCHED_OUT - 1)
        raw = copy.deepcopy(self.boards[self.turn_of(SEARCHED_OUT)])
        board = policy.with_known_skill_exp(parse_snapshot(copy.deepcopy(raw), self.monrace))
        raw["player"]["y"] -= 1
        lava = parse_snapshot(raw, self.monrace)
        self.assertTrue(damaging_ground.hurts_here(policy, lava))
        self.assertFalse(damaging_ground.reopen(policy, lava))
        with mock.patch.object(damaging_ground, "_safe", lambda *_args: False):
            self.assertFalse(damaging_ground.reopen(policy, board))
        self.assertTrue(damaging_ground.reopen(policy, board))


if __name__ == "__main__":
    unittest.main()
