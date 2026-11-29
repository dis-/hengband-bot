"""The Magic-Eater staff sequence waits for the town's slot recovery as the composer does, and a
requirement it cannot meet this visit gives the stage up instead of stopping (n1-b life-424,
MAINTAINABILITY.md 2-3).

Recorded (tests/extract_n1b_424_me_staff_stop_1129_fixture.py, ``n1b-424-me-staff-stop-1129``):
the town-arrival checkpoint of 2026-11-29 18:52:04 (Klackon Magic-Eater CL15, build bot-af41eb12b,
arrival turn 874214), 123 rows.  Stage 2 (remaining staves 12, 13, 15, 9, 8) wanted the Magic
shop's Staff of Detect Doors/Stairs (row o, 657 gold; gold 2944, pack 14 slots: the staff fits,
``_pack_takes``).  The town's slot recovery pass was open with actionable work
(town_pack_headroom ``acquisition_waits``), so the composer (``_next_purchase``) yielded the
purchase and the page composed nothing (rows 113 and 121, shop:observe-and-leave); the second
page settled the shop (observed-operation-uncomposable), and on row 122 the sequence's approach
found no route and stopped: quest:blocked:me-staff, failure store-5-route-unavailable.

The fix: the sequence asks the composer's own answer on the pack (``_purchase_waits_for_room``)
and waits for the recovery; a requirement it cannot meet now (route, pack, gold after its runs,
the inn's leg, the rumors) gives the stage up for the town visit (``_yield_visit``).

Rows 0-121 replay through the public ``choose_key`` posting the recorded key (they reproduce).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import me_staff_sequence
from hengbot.latch_onset_capture import checkpoint_bytes, restore_checkpoint_bytes
from hengbot.policy import HengbotPolicy, staged_prompt_chain_matches
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-424-me-staff-stop-1129"
STOP_ROW = 122
STOP = ("", "quest:blocked:me-staff")
FAILURE = "store-5-route-unavailable"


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


def no_wait():
    return mock.patch.object(me_staff_sequence, "_purchase_waits_for_room", lambda *_a: False)


def old_stop():
    return mock.patch.object(me_staff_sequence, "_yield_visit", me_staff_sequence._stop)


class MeStaffStop424RecordedTest(unittest.TestCase):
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
        self.assertEqual(self.recorded(STOP_ROW), STOP)
        self.assertEqual([row for row, decided in enumerate(self.decided)
                          if decided != self.recorded(row)], [])
        self.assertEqual(self.board.player.gold, 2944)

    def test_the_sequence_waits_for_the_slot_recovery(self):
        policy = self.restored()
        self.assertTrue(me_staff_sequence._purchase_waits_for_room(policy, self.board))
        key, reason, _ = decide(policy, self.board)
        self.assertTrue(key, reason)
        self.assertFalse(reason.startswith(("quest:blocked", "town:blocked")), reason)
        record = me_staff_sequence.state(policy)
        self.assertIsNone(record.failure)

    def test_without_the_wait_the_stage_is_given_up_for_the_visit(self):
        policy = self.restored()
        with no_wait():
            key, reason, out = decide(policy, self.board)
        self.assertTrue(key, reason)
        self.assertFalse(reason.startswith(("quest:blocked", "town:blocked")), reason)
        record = me_staff_sequence.state(policy)
        self.assertIsNone(record.failure)
        self.assertEqual(record.yielded, (policy._town_visit_epoch, FAILURE))
        self.assertIn(f"<me-staff-yield> {FAILURE}", out)

    def test_revert_both_stops_as_recorded(self):
        policy = self.restored()
        with no_wait(), old_stop():
            key, reason, _ = decide(policy, self.board)
        self.assertEqual((key, reason), STOP)
        self.assertEqual(me_staff_sequence.state(policy).failure, FAILURE)


if __name__ == "__main__":
    unittest.main()
