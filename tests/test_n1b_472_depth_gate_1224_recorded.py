"""The destination's depth gate waits for the missing ware's restock once the town end closed the
visit's 1F mining set, instead of stopping the bot (n1-b life-472, 2026-12-24 15:21:12 and
15:28:37, town:blocked:depth-gate:destination-21:missing-resist_conf).

Recorded (tests/extract_n1b_472_depth_gate_1224_fixture.py): the town-arrival checkpoint of n1-b
life-472 (Amberite Warrior-Mage Lv29, recall depth Angband 21F, no confusion resistance) written
by the process restarted on the board of the second stop, replayed through the public
``choose_key`` as the soak CLI ran.  Row 16 is the gate's board: every shop visited, no dungeon to
enter instead, ``fundraising:no-safe-destination`` opened.

In both stopped visits the town end had closed that set as unfinishable and waited for the restock
(``<town-end-mining-close>``, ``<gate-ware-restock> wait``); after a shop errand the gate opened
the set again, its plan was spent (``fundraise:fallback-exhausted-plan``, the set left in
``prepare``) and the next board was the stop.

DECLARED CONSTRUCTED: the stopped processes' checkpoints were not retained, so the closed set is
made on row 16 of the restarted visit (the real ``close_unfinishable``).  Without the fix the gate
opens the set again there, the record's first step to the stop; the stop itself (two boards later)
is not replayed, nor what follows the rest.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import gate_ware_wait, town_end_mining
from hengbot.policy_constants import RESTOCK_WAIT_MACRO
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-472-depth-gate-1224"
GATE_ROW = 16
STEP_OFF = "town:entrance-step-off:"
GATE = "depth-gate:destination-21:missing-resist_conf"
WAIT_REASON = "town:wait-restock:black-market"


class N1b472DepthGateTest(unittest.TestCase):
    def replay(self, *, closed):
        """The reasons and keys of the gate's board and the one after it."""
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        root = Path(holder.name)
        policy, journal, steps = load(FIXTURE, root, driver=cli_driver(root))
        self.assertEqual(journal[GATE_ROW]["reason"],
                         f"{STEP_OFF}fundraising:no-safe-destination:{GATE}")
        answers = []
        with contextlib.redirect_stdout(io.StringIO()):
            for index, (_row, supply) in enumerate(steps[:GATE_ROW + 2]):
                board = supply()
                if index == GATE_ROW and closed:
                    town_end_mining.close_unfinishable(policy, board)
                key = policy.choose_key(board)
                if key:
                    policy.confirm_key_posted(key)
                if index >= GATE_ROW:
                    answers.append((key, policy.last_reason))
            self.assertEqual(gate_ware_wait.wares(policy, board), frozenset({"resist_conf"}))
        return answers

    def test_the_gate_waits_for_the_restock_after_the_closed_set(self):
        answers = self.replay(closed=True)
        self.assertEqual(answers, [(RESTOCK_WAIT_MACRO, WAIT_REASON)] * 2)

    def test_an_unclosed_visit_still_opens_the_set(self):
        (_step, first), _next = self.replay(closed=False)
        self.assertEqual(first, f"{STEP_OFF}fundraising:no-safe-destination:{GATE}")


if __name__ == "__main__":
    unittest.main()
