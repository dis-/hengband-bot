"""A destination-gate ability a worn piece gives is the shops' ware, and the town waits for it
instead of stopping (2026-12-21).

Recorded (tests/extract_n1a_550_conf_procure_1221_fixture.py, ``n1a-550-conf-procure-1221``):
n1-a life-550 (Amberite Chaos Warrior Lv50, 96,050 gold) in town after a restart, 12:45:55 to the
stop 12:46:14 (33 boards, turns 14272826..14273015), without confusion resistance (the Cutlass the
94F pack overflow dropped).  The calibration was present and the equipment search complete (1376
sets) but no set met the 94F band: the Home's confusion pieces (★聖騎士の首飾り, the neck of the
telepathy amulet; ★イシルドゥアのフル・プレート・メイル and ★黒のガラドリエル, the body of the shard
piece) each break another row.  No seen shelf (the Alchemist, the Black Market) had a confusion
row, the Black Market tour stayed unarmed (gold under 100,000, the row not a gate ware) and the
visit stopped on town:blocked:survival:depth_abilities.

Pins, on one policy that replayed every board in order: on the stop board (a) the tour arms for
the binding row (bm_tour ``_arming`` = ``gate-bound:resist_conf``); (b) the town end's
depth_abilities stop has an owner: the Black Market's and the Armoury's restock wait (or the route
to a released shop), never None.

DECLARED: a fresh production policy primed on line 0 (the capture holds no restorable checkpoint),
so its own rungs walk another visit and its target is the worn kit (no calibration: the search the
live visit ran is not re-run).  The stop board is read through the seams directly
(``_arming``, gate_ware_wait ``town_end_key`` with the stop's condition ``depth_abilities``).
What the wait then buys is not verified here.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import bm_tour, gate_ware_wait
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy, decide

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-conf-procure-1221" / "boards.json.xz"
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
# The capture's lines in order; the knowledge, spell-list and character responses are not boards
# (the CLI consumes them beside the decision), so the replay decides on the boards only.
BOARD_TYPES = ("player_turn", "store")
ROWS = [row for row in json.loads(lzma.decompress(FIXTURE.read_bytes()).decode("utf-8"))
        if row.get("type") in BOARD_TYPES]
STOP_BOARD = len(ROWS) - 1


class N1a550ConfProcure1221Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        holder = TemporaryDirectory()
        cls.holder = holder
        policy = _policy(Path(holder.name), dict(MONRACE))
        policy.prime(parse_snapshot(copy.deepcopy(ROWS[0]), MONRACE))
        with contextlib.redirect_stdout(io.StringIO()):
            for index in range(STOP_BOARD):
                decide(policy, copy.deepcopy(ROWS[index]))
            board = policy.with_known_skill_exp(parse_snapshot(copy.deepcopy(ROWS[STOP_BOARD]), MONRACE))
            cls.arming = bm_tour._arming(policy, board)
            cls.missing = gate_ware_wait.wares(policy, board)
            cls.wait = gate_ware_wait.town_end_key(policy, board, ("depth_abilities",))
            cls.reason = policy.last_reason

    @classmethod
    def tearDownClass(cls):
        cls.holder.cleanup()

    def test_the_stop_board_is_held_by_confusion_with_gold_under_the_tour_line(self):
        self.assertLess(ROWS[STOP_BOARD]["player"]["gold"], bm_tour.MIN_GOLD)
        self.assertEqual(self.missing, frozenset({"resist_conf"}))

    def test_the_black_market_tour_arms_for_the_binding_row(self):
        self.assertEqual(self.arming, "gate-bound:resist_conf")

    def test_the_depth_abilities_stop_waits_for_the_restock(self):
        self.assertIsNotNone(self.wait, self.reason)


if __name__ == "__main__":
    unittest.main()
