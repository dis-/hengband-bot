"""Home's spent route for an overweight character is no stop: the weight's one answer waives the
load that costs no speed and the visit goes on (n1-c life-226, MAINTAINABILITY.md 2).

Recorded (tests/extract_n1c_226_overweight_home_1129_fixture.py, ``n1c-226-overweight-home-1129``):
the town-arrival checkpoint of 2026-11-29 21:04:44 (Zombie Magic-Eater CL7, build bot-8ae816022,
arrival turn 86393), 90 rows.  Row 81 picked up Q1's reward (a Long Sword): 134.4 lb on a 130.0 lb
limit, within the load that costs no speed (overweight_departure ``tolerated``).  Home's passes
were spent without a deposit (row 85, the equipment transaction's retain-reserved; row 88, a
Home scan: 4 unsatisfied passes against the bound of 3), so on row 89, on Home's entrance, the
claims' weight-overload need named Home's terminal and the town stopped:
town:blocked:overweight-home-unreachable.  The weight relief's route was ``home-unreachable``
(spent): its answer (``relief_spent_key``) was never asked by the stop.  The same replay with each
of 32cd75b168, 684c7443f2, 580af1ccb6, 13732ba27e, 6a447b6e1c reverted stops the same way.

The fix: ``_town_blocked_key`` asks ``relief_spent_key`` for Home's terminal (sale, shed, or the
waiver at no speed lost, then the departure's own flow).

Rows 0-88 replay through the public ``choose_key`` posting the recorded key (they reproduce).
DECLARED CONSTRUCTED: the boards after row 89 are row 89's with the position moved by each posted
step.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import overweight_departure
from hengbot.latch_onset_capture import checkpoint_bytes, restore_checkpoint_bytes
from hengbot.model import Position
from hengbot.policy import HengbotPolicy, staged_prompt_chain_matches
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-226-overweight-home-1129"
STOP_ROW = 89
STOP_REASON = "town:blocked:overweight-home-unreachable"
STEP = {"1": (1, -1), "2": (1, 0), "3": (1, 1), "4": (0, -1),
        "6": (0, 1), "7": (-1, -1), "8": (-1, 0), "9": (-1, 1)}
DRIVE = 8


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def decide(policy, board):
    with contextlib.redirect_stdout(io.StringIO()) as out:
        key = policy.choose_key(board)
    return key, policy.last_reason, out.getvalue()


class OverweightHome226RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = TemporaryDirectory()
        policy, cls.journal, steps = load(FIXTURE, Path(cls.scratch.name))
        cls.decided = []
        for row, (recorded, supply) in enumerate(steps):
            board = supply()
            if row == STOP_ROW:
                cls.board, cls.checkpoint = board, checkpoint_bytes(policy)
                break
            key, reason, _ = decide(policy, board)
            cls.decided.append((key, reason))
            post(policy, recorded["key"])

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def recorded(self, row):
        return self.journal[row]["key"], self.journal[row]["reason"]

    def restored(self):
        return restore_checkpoint_bytes(HengbotPolicy, self.checkpoint)

    def test_the_replay_follows_the_record_to_the_stop(self):
        self.assertEqual(self.recorded(STOP_ROW)[1], STOP_REASON)
        self.assertEqual([row for row, decided in enumerate(self.decided)
                          if decided != self.recorded(row)], [])
        policy = self.restored()
        self.assertEqual((policy._inventory_weight(self.board),
                          policy._inventory_weight_limit(self.board)), (1344, 1300))
        self.assertTrue(overweight_departure.tolerated(policy, self.board))
        self.assertEqual(policy._weight_relief_selection(self.board).route, "home-unreachable")

    def test_the_load_is_waived_and_the_visit_goes_on(self):
        policy, board = self.restored(), self.board
        reasons = []
        for _ in range(DRIVE):
            key, reason, out = decide(policy, board)
            reasons.append(reason)
            self.assertFalse(reason.startswith(("town:blocked", "quest:blocked")), reasons)
            post(policy, key)
            if key and key[0] in STEP:
                dy, dx = STEP[key[0]]
                here = board.player.position
                board = replace(board, player=replace(
                    board.player, position=Position(here.y + dy, here.x + dx)),
                    turn=board.turn + 10)
            else:
                board = replace(board, turn=board.turn + 10)
        self.assertIsNotNone(overweight_departure.waiver(policy, self.board))

    def test_revert_stops_as_recorded(self):
        policy = self.restored()
        # Since 2026-12-01 the ladder's last step (``blocked_relief``'s own give-way) answers when
        # ``relief_spent_key`` gives nothing (n1-a life-546 03:38:54): the revert takes it out too.
        with mock.patch.object(overweight_departure, "relief_spent_key", lambda *_a, **_k: None),                 mock.patch.object(overweight_departure, "give_way", lambda *_a, **_k: False):
            _key, reason, _ = decide(policy, self.board)
        self.assertEqual(reason, STOP_REASON)


if __name__ == "__main__":
    unittest.main()
