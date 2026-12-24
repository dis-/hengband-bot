"""An ability gate no shop can answer now sends the character to a landing it may take, instead of
resting in town for the restock (n1-b life-472, 2026-12-24 16:33:52-16:54, retired by the guard).

Recorded (tests/extract_n1b_472_gate_destination_1224_fixture.py): the town-arrival checkpoint of
n1-b life-472 (Amberite Warrior-Mage Lv29, 51,707 gold, recall depth Angband
21F, no confusion resistance) of the visit that waited, replayed through the public ``choose_key``
as the soak CLI ran.  Row 58 is the board of the visit's first rest (``town:wait-restock:
black-market``): Angband 21F, the Orc cave 22F, the Castle 21F, the Mountain 25F and the Chameleon
cave 30F all ask confusion resistance, the Forest is never a destination (owner 2026-10-26) and the
conquered Labyrinth is a forgetting maze.  The Yeek cave 13F asks nothing.

Without the fix row 58 answers the recorded rest.  Not replayed: the boards after the pick (the
recording rested there), so neither the recall being read nor the dive.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import town_end_dive
from hengbot.model import DUNGEON_YEEK_CAVE
from hengbot.policy_constants import WAIT_KEY
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-472-gate-destination-1224"
WAIT_ROW = 58


class N1b472GateDestinationTest(unittest.TestCase):
    def test_the_first_rest_board_leaves_for_the_admitted_landing(self):
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        root = Path(holder.name)
        policy, journal, steps = load(FIXTURE, root, driver=cli_driver(root))
        self.assertEqual(journal[WAIT_ROW]["reason"], "town:wait-restock:black-market")
        with contextlib.redirect_stdout(io.StringIO()):
            for index, (row, supply) in enumerate(steps[:WAIT_ROW + 1]):
                board = supply()
                key = policy.choose_key(board)
                if key:
                    policy.confirm_key_posted(key)
                if index < WAIT_ROW:
                    self.assertEqual((key, policy.last_reason), (row["key"], row["reason"]), index)
        self.assertEqual((key, policy.last_reason), (WAIT_KEY, town_end_dive.TOWN_REASON))
        self.assertIsNone(policy._town_restock_wait_until)
        # The next board's recall goes to the Yeek cave: an admitted landing, 20F or shallower.
        self.assertEqual(policy._town_recall_destination(board), ("yeek-cave", DUNGEON_YEEK_CAVE))
        landing = policy._dungeon_entry_depth(board, DUNGEON_YEEK_CAVE, via_recall=True)
        self.assertEqual(landing, 13)
        self.assertFalse(policy._missing_required_abilities(board, landing, owned=True))
        self.assertNotIn("depth_abilities", policy._departure_block_state(board)["failed"])


if __name__ == "__main__":
    unittest.main()
