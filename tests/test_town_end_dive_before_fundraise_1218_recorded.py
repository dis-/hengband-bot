"""The depth gate's dive goes before its no-safe-destination 1F fundraising unless gold is short
(n1-a life-550, 2026-12-18 13:11:49, town:blocked:depth-gate:destination-90:missing-resist_shard).

Recorded (tests/extract_town_end_dive_before_fundraise_1218_fixture.py,
``town-end-dive-before-fundraise-1218``): the stop board of n1-a life-550 (Amberite Chaos Warrior
Lv47, 163,497 gold, build bot-56907914e).  The dive to dungeon 19 came back pack-full; at 13:11:45
the depth gate (Angband 90F, no shard resistance) opened fundraising:no-safe-destination, which had
nothing to buy, ended on fundraise:fallback-exhausted-plan, and the visit stopped on the gate.

Pins (coordinator 2026-12-18): (a) with the gold far above any price the dive answers
(``before_fundraise`` and the gate in ``_town_special_key``); (b) gold under the fundraising's own
start keeps the 1F fundraising.

DECLARED RECONSTRUCTED: a fresh production policy primed on the stop board, its target set to
Angband (the live target).
"""
import copy
import io
import json
import lzma
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import town_end_dive
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy_constants import FUNDRAISING_START_GOLD, WAIT_KEY
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "town-end-dive-before-fundraise-1218"
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
STOP = json.loads(lzma.decompress((FIXTURE / "stop.json.xz").read_bytes()).decode("utf-8"))
ANGBAND = 1
DEEPEST_ENTERABLE = 19


class TownEndDiveBeforeFundraise1218Test(unittest.TestCase):
    def fresh(self, row):
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        policy = _policy(Path(holder.name), dict(MONRACE))
        with redirect_stdout(io.StringIO()):
            policy.prime(parse_snapshot(copy.deepcopy(row), MONRACE))
        policy._target_dungeon_id = ANGBAND
        return policy, parse_snapshot(copy.deepcopy(row), MONRACE)

    def test_record(self):
        policy, board = self.fresh(STOP)
        self.assertTrue(board.in_town)
        self.assertEqual(board.player.gold, 163_497)
        self.assertIn("resist_shard", policy._missing_required_abilities(board, 90, owned=True))
        self.assertFalse(town_end_dive.gold_short(policy, board))

    def test_the_gold_takes_the_dive_before_the_fundraising(self):
        policy, board = self.fresh(STOP)
        with redirect_stdout(io.StringIO()):
            answer = town_end_dive.before_fundraise(policy, board, ANGBAND)
        self.assertEqual(answer, WAIT_KEY)
        self.assertEqual(policy._target_dungeon_id, DEEPEST_ENTERABLE)
        self.assertIsNone(policy._fundraising_mode)

    def test_a_short_purse_keeps_the_fundraising(self):
        row = copy.deepcopy(STOP)
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the purse under the fundraising's own start is the condition under test
        row["player"]["gold"] = FUNDRAISING_START_GOLD - 1
        policy, board = self.fresh(row)
        self.assertTrue(town_end_dive.gold_short(policy, board))
        with redirect_stdout(io.StringIO()):
            self.assertIsNone(town_end_dive.before_fundraise(policy, board, ANGBAND))
        self.assertEqual(policy._target_dungeon_id, ANGBAND)


if __name__ == "__main__":
    unittest.main()
