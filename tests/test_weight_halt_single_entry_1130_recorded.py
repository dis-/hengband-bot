"""Every weight-caused town halt passes the weight's one entry (maintainability review 2026-11-30).

``overweight_departure.halt_or_relief`` names a weight halt and hands it to ``_town_blocked_key``,
which asks ``overweight_departure.blocked_relief`` (sell, shed, or depart at no speed lost) before it
names any stop.  Three captured boards of the six stops in three days replay through the public
``choose_key`` to their recorded stop row, with no weight halt on any row, and decide the stop
board again with no town halt:

* ``n1c-226-overweight-home-1129`` row 89 (24091cc3af): Home's terminal named by the need router
  (``_town_claims_active``, now ``overweight_departure.name_halt``), retired through
  ``_town_blocked_key``;
* ``n1a-545-overweight-halt-1127`` row 98 (2fd370ac32): Home's terminal held over an unreserved
  sale;
* ``n1b-424-q34-reward-1129`` row 21 (580af1ccb6): Q34 finished over the weight limit (1450 of
  1350), the town end held by the reward.

``n1a-545-weight-ready-1128`` and ``n1a-545-withdraw-overweight-1127`` no longer replay on main
(their own recorded tests fail the same way on an untouched copy of main 5a897b608, diverging at
rows before any weight halt), so they are not used here.

The routing of these sites is a refactor: the recorded decisions are unchanged.  The behaviour that
changes is the departure minimum's halt (``departure-unsatisfiable``) over the limit: it now asks
``relief_spent_key`` like Home's terminal (a spent route whose load costs no speed gives way) where
it used to read ``_weight_relief_selection`` directly (sale, or ``overweight-retained-only``) and
left a spent ``home-unreachable`` route unanswered.  The revert tests take the entry out and get
the old outcome back.

DECLARED CONSTRUCTED: the departure-minimum tests set that halt on the recorded n1-c 226 stop
board (the visit's departure committed, so no forced departure hides the naming).
DECLARED HELD OFF: the n1-b 424 replay holds off the character dump's publication, as
tests/test_n1b_424_q34_reward_1129_recorded.py does.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import overweight_departure
from hengbot.latch_onset_capture import checkpoint_bytes, restore_checkpoint_bytes
from hengbot.policy import HengbotPolicy, staged_prompt_chain_matches
from support.town_arrival_fixture import load

FIXTURES = Path(__file__).with_name("fixtures")
HOME_226 = "n1c-226-overweight-home-1129"
SALE_545 = "n1a-545-overweight-halt-1127"
Q34_424 = "n1b-424-q34-reward-1129"
# fixture -> (stop row, recorded stop reason)
STOPS = {
    HOME_226: (89, "town:blocked:overweight-home-unreachable"),
    SALE_545: (98, "town:blocked:overweight-home-full-no-legal-relief"),
    Q34_424: (21, "town:blocked:quest-reward-first"),
}
# n1a-545-overweight-halt-1127: the row-9 character dump is restored at row 10 as the live game
# wrote it (tests/test_n1a_545_overweight_halt_1127_recorded.py).
DUMP_ROW = 10
DUMP_FILE = "character-dump-row9.txt.xz"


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


def weight_halt(reason):
    return reason.startswith("town:blocked:") and "weight" in reason


def held_off(name):
    """The n1-b 424 replay's held-off dump publication (module docstring)."""
    if name != Q34_424:
        return contextlib.nullcontext()
    return mock.patch.object(HengbotPolicy, "_publish_character_dump", lambda *a, **k: None)


class WeightHaltSingleEntryRecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = TemporaryDirectory()
        cls.stops, cls.mismatches, cls.halts = {}, {}, {}
        for name, (stop_row, _reason) in STOPS.items():
            with held_off(name):
                with contextlib.redirect_stdout(io.StringIO()):
                    policy, journal, steps = load(FIXTURES / name, Path(cls.scratch.name) / name)
                mismatches, halts = [], []
                for recorded, supply in steps[:stop_row]:
                    if name == SALE_545 and recorded["row"] == DUMP_ROW:
                        Path(policy._character_dump_path).write_bytes(
                            lzma.decompress((FIXTURES / name / DUMP_FILE).read_bytes()))
                    decided = decide(policy, supply())
                    if decided != (recorded["key"], recorded["reason"]):
                        mismatches.append(recorded["row"])
                    if weight_halt(decided[1]):
                        halts.append((recorded["row"], decided[1]))
                    post(policy, recorded["key"])
                cls.stops[name] = (steps[stop_row][1](), checkpoint_bytes(policy),
                                   journal[stop_row]["reason"])
                cls.mismatches[name], cls.halts[name] = mismatches, halts

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def restored(self, name):
        board, checkpoint, _ = self.stops[name]
        return restore_checkpoint_bytes(HengbotPolicy, checkpoint), board

    def test_the_replays_reach_their_recorded_stops_without_a_weight_halt(self):
        for name, (_row, reason) in STOPS.items():
            with self.subTest(name):
                self.assertEqual(self.stops[name][2], reason)
                self.assertEqual(self.halts[name], [])
        # The n1-c 226 and n1-a 545 visits reproduce row by row; the n1-b 424 visit is decided on
        # its recorded boards (its fix changed rows before the stop, as its own test says).
        self.assertEqual(self.mismatches[HOME_226], [])
        self.assertEqual(self.mismatches[SALE_545], [])

    def test_no_captured_stop_board_halts_for_the_weight(self):
        for name in STOPS:
            with self.subTest(name):
                policy, board = self.restored(name)
                # The board's load is over the limit (a waiver the relief gave earlier on the
                # replay may already answer it: n1-a 546 2026-11-30, Home's spent route).
                self.assertGreater(policy._inventory_weight(board),
                                   policy._inventory_weight_limit(board))
                with held_off(name):
                    key, reason = decide(policy, board)
                self.assertFalse(weight_halt(reason), reason)
                self.assertFalse(reason.startswith("town:blocked:"), reason)
                self.assertTrue(key)

    def test_revert_home_terminal_without_the_entry_stops_as_recorded(self):
        policy, board = self.restored(HOME_226)
        with mock.patch.object(overweight_departure, "blocked_relief",
                               lambda *_a, **_k: overweight_departure.UNANSWERED):
            _key, reason = decide(policy, board)
        self.assertEqual(reason, STOPS[HOME_226][1])

    def departure_minimum_halt(self, *patches):
        policy, board = self.restored(HOME_226)
        self.assertEqual(policy._weight_relief_selection(board).route, "home-unreachable")
        self.assertTrue(overweight_departure.tolerated(policy, board))
        policy._visit_departure_committed = "departure-unsatisfiable"  # DECLARED
        policy._town_blocked_reason = "departure-unsatisfiable"
        with contextlib.ExitStack() as stack:
            for patcher in patches:
                stack.enter_context(patcher)
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            policy._town_blocked_key(board)
        return policy, board

    def test_the_departure_minimum_halt_asks_the_same_answer(self):
        policy, board = self.departure_minimum_halt()
        self.assertFalse(weight_halt(policy.last_reason), policy.last_reason)
        held = overweight_departure.waiver(policy, board)
        self.assertEqual(held["cause"], "departure-unsatisfiable")
        self.assertFalse(policy._inventory_overweight(board))

    def test_revert_departure_minimum_without_the_answer_stays_overweight(self):
        # Since 2026-12-01 the ladder's last step (``blocked_relief``'s own give-way) also answers
        # when ``relief_spent_key`` gives nothing (n1-a life-546 03:38:54), so the revert takes the
        # whole ladder out.
        policy, board = self.departure_minimum_halt(mock.patch.object(
            overweight_departure, "blocked_relief",
            lambda *_a, **_k: overweight_departure.UNANSWERED))
        self.assertIsNone(overweight_departure.waiver(policy, board))
        self.assertTrue(policy._inventory_overweight(board))


if __name__ == "__main__":
    unittest.main()
