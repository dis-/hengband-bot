"""The depth table's shard row from 80F (owner 2026-11-29 「70Fのゲートでかなり長時間停滞してない？」;
policy_constants SHARD_RESIST_DEPTH).

Recorded (tests/extract_n1c_225_shard_gate_hold_1129_fixture.py): n1-c life-225's town arrival of
2026-11-29 07:59 (zombie Magic-Eater CL41, permanent +3, Speed doses sustained, Angband recall depth
69F).  With the row at 70F the 70F gate missed resist_shard (worn and owned): the loadout search
found no set of a band from 70F (it reads the 70F speed row on the permanent speed), so the Home's
ドラゴン・ブーツ {r酸破} was never worn and the character explored 69F for about 4 hours.  The visit's
decisions are replayed through ``choose_key`` as recorded (they do not change: the departure is the
recall to 69F; the gate is the descent's below it).
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-225-shard-gate-hold-1129"
SEARCH_ROW = 4


class N1c225ShardGateHold1129RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        scratch = TemporaryDirectory()
        cls.addClassCleanup(scratch.cleanup)
        policy, recorded, steps = load(FIXTURE, Path(scratch.name))
        cls.mismatches, cls.boards = [], []
        for row, supply in steps:
            if row["row"] >= SEARCH_ROW:
                # From the search's board on the set differs from live's (supervisor 2026-11-29:
                # the search reads the speed row as the gate does and wears the shard boots,
                # tests/test_n1c_225_optimizer_speed_row_1129_recorded.py).
                break
            board = supply()
            with contextlib.redirect_stdout(io.StringIO()):
                key = policy.choose_key(board)
            entry = recorded[row["row"]]
            if (key, policy.last_reason) != (entry["key"], entry["reason"]):
                cls.mismatches.append((row["row"], key, policy.last_reason))
            cls.boards.append(board)
            if key:
                policy.confirm_key_posted(key)
        cls.policy = policy

    def test_the_70f_gate_no_longer_holds_and_80f_asks_shard_resistance(self):
        board = self.boards[0]
        for depth in (70, 79):
            self.assertNotIn("resist_shard", self.policy._missing_required_abilities(board, depth))
            self.assertNotIn("resist_shard",
                             self.policy._missing_required_abilities(board, depth, owned=True))
        self.assertIn("resist_shard", self.policy._missing_required_abilities(board, 80))
        self.assertEqual(self.mismatches, [])


if __name__ == "__main__":
    unittest.main()
