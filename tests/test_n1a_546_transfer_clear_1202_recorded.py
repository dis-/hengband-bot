"""n1-a life-546: the town end hands an open equipment swap its turn, or closes it.

n1-a life-546 (Rogue Lv50) stopped on 2026-12-02 10:46:52 (build bot-06975e862, turn 11112100) on
town:blocked:survival:equipment_transfer_clear, a minute after the 10:45 resume.  After the
character dump (row 34) the equipment search planned the feet swap again (takeoff, wear,
deposit; 19 of 23 slots); its takeoff was refused (town-pack-budget, the executor's own exception,
fixed in 71c25f177), the swap's rung gave no key, and the town end asked the departure minimum with
the session open.  Its leaf ``equipment_transfer_clear`` had an empty rescue row
(departure_rescues: "settles on its own board"), so the visit stopped (row 36).  The same leaf
stopped n1-b life-411 on 2026-11-21 01:09.

The fix (departure_rescues ``equipment-transfer``): the leaf's rescue asks the swap's own town key
first; a session that gives no step on the board is closed for the departure
(equipment_capacity ``close_for_departure``: an unstarted one dropped, a started one abandoned to
its restoration) and a carried depth piece is worn back (``abort_rewear_key``).

Fixture ``n1a-546-transfer-clear-1202`` (tests/extract_n1a_546_transfer_clear_1202_fixture.py): the
resume's town-arrival checkpoint and all 37 journal rows, replayed through the public
``choose_key`` with the live CLI's rewrites, each step posting the recorded key.  The arrival's
calibration was invalidated (``dump-requested``) and is read again from the dump at row 34; the
replay keeps the arrival's state and adopts the recorded calibration file after that dump (rows
0-34 then match the recording on 06975e862 and on main).

On main the replay leaves the recording at row 35 (main composes its own Home deposit there where
the recorded build stepped off for the town end), so the halt board is asked at the town end itself
(``town_terminal.town_end_key``, the seam the stop came from) with that unposted deposit cleared
(DECLARED CONSTRUCTED below): the verdict is the recorded one, a stop on equipment_transfer_clear
alone, and the swap's town key gives no step on that board.  Reverted, the town end stops there.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import optional_stock, town_terminal
from hengbot.policy import staged_prompt_chain_matches
from hengbot.town_terminal import gather_town_end, verdict_town_end
from replay_town_arrival import adopt_calibration, cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-transfer-clear-1202"
DUMP_STEP = 34
HALT_STEP = 36
STOP = "town:blocked:survival:equipment_transfer_clear"


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def quiet(call):
    with contextlib.redirect_stdout(io.StringIO()):
        return call()


class TransferClear546Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = []
        # DECLARED HELD: the optional Black Market buy as the recorded build made it (row 26's
        # Potion of Speed); since 2026-12-02 optional_stock refuses it past the Home's stock.
        with TemporaryDirectory() as raw,                 mock.patch.object(optional_stock, "purchase_allowance", lambda *_args: None),                 mock.patch.object(optional_stock, "carry_shortage", lambda *_args: None):
            scratch = Path(raw)
            driver = cli_driver(scratch)
            policy, _journal, steps = load(FIXTURE, scratch, driver=driver,
                                           adopt_recorded_calibration=False)
            cls.recorded = [recorded for recorded, _supply in steps]
            for index, (recorded, supply) in enumerate(steps):
                if index == DUMP_STEP + 1:
                    adopt_calibration(
                        policy, scratch / "town-arrival" / "sidecars" / "_character_calibration_path",
                        scratch / "runtime")
                board = supply()
                if index == HALT_STEP:
                    cls.before = copy.deepcopy(policy)
                    cls.board = board
                    cls.drivers = [driver]
                key = quiet(lambda: driver(policy, board, policy.choose_key(board)))
                cls.rows.append((index, key, policy.last_reason))
                if index == HALT_STEP:
                    break
                post(policy, recorded["key"])

    def test_the_recording_is_the_stop(self):
        self.assertEqual(self.recorded[HALT_STEP]["reason"], STOP)
        self.assertEqual(len(self.board.inventory), 19)

    def test_the_replay_follows_the_recording_to_the_dump(self):
        for index, key, reason in self.rows[:DUMP_STEP + 1]:
            with self.subTest(step=index):
                self.assertEqual((key, reason), (self.recorded[index]["key"],
                                                 self.recorded[index]["reason"]))

    def test_the_halt_board_has_the_swap_open(self):
        session = self.before._equipment_transaction_session
        self.assertIsNotNone(session)
        self.assertEqual([action.kind for action in session.plan.actions],
                         ["takeoff", "equip", "deposit"])

    def test_the_town_end_hands_the_open_swap_its_answer(self):
        policy = copy.deepcopy(self.before)
        board = self.board
        # DECLARED CONSTRUCTED: main composed its own Home deposit on row 35 (an unposted errand
        # and its store visit); the recording sent the town end's step-off there.  Both are
        # cleared, which leaves the recorded situation: only the swap open.
        policy._home_atomic_deposit_pending = None
        policy._store_visit = None
        end = verdict_town_end(gather_town_end(policy, board))
        self.assertEqual((end.kind, end.conditions), ("stop", ("equipment_transfer_clear",)))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            key = town_terminal.town_end_key(policy, board)
        self.assertNotEqual(policy.last_reason, STOP)
        self.assertFalse(policy.last_reason.startswith("town:blocked"), policy.last_reason)
        self.assertTrue(key, policy.last_reason)
        self.assertIn("leaf=equipment_transfer_clear action=equipment-transfer", out.getvalue())
        # The swap gave no step here: it is closed and the carried boots are worn back.
        self.assertIsNone(policy._equipment_transaction_session)
        self.assertEqual((key, policy.last_reason), ("wq", "equipment-transaction:abort-rewear"))


if __name__ == "__main__":
    unittest.main()
