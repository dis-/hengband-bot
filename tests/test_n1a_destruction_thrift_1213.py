"""The *Destruction* thrift: with no spare staff use, a sensed group asks no *Destruction*
(supervisor 2026-12-13, n1-a life-546; destruction_means ``thrift_holds``).

Recorded (n1-a life-546, Amberite Rogue CL50, HP 1129, one Staff of *Destruction* recharged to 5
charges in town, Angband 51-59F where the depth table asks 5;
tests/extract_n1a_destruction_thrift_1213_fixture.py):

- ``group`` 56F 20410138 (17:51:28): the sensed rung (threat_tiers.sensed_t1_destruction_key) used
  the staff on the 11-22 unprofitable group: five 魔力ハウンド awake 24-30 off (T3 alone, 200 each
  from contact), nine ドラウグル・ワイト asleep 5-9 off (T3, 12 each), a sleeping 溶岩ゴーレム outside
  its sensing radius and 跳ねる火の玉 -- 16 members, T3 alone each, read together from contact at
  2364 against HP 1129.  5 uses owned, 5 required: no spare.  With the thrift no group is named and
  the ladder goes on (the replay explores).
- ``lone`` 54F 20415921 (17:59:14): 死天使『アズリエル』 asleep at 17, T1 alone from contact: the
  sensed use stays.
- ``emergency`` 57F 20408421 (17:50:14, HP 906): the HP emergency rung
  (policy_combat._emergency_item) uses the staff with no spare use as before.

DECLARED CONSTRUCTED: a fresh production policy primed with each window's first board (the floor's
first board); each
decision is completed with the live key.  The spare case sets the carried staff's charges on the
decision board to 6 (one above the table's 5 for 56F).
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

from hengbot import destruction_means, threat_tiers
from hengbot.model import SV_STAFF_DESTRUCTION, TVAL_STAFF, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

DIRECTORY = Path(__file__).with_name("fixtures") / "n1a-destruction-thrift-1213"
GROUP, LONE, EMERGENCY = 20410138, 20415921, 20408421
AZRIEL = 765
DESTRUCTION = ("emergency:destruction", "ur")


def _xz(name):
    return json.loads(lzma.decompress((DIRECTORY / name).read_bytes()).decode("utf-8"))


def _with_staff_charges(raw, charges):
    raw = copy.deepcopy(raw)
    for item in raw["inventory"]:
        if (item.get("tval"), item.get("sval")) == (TVAL_STAFF, SV_STAFF_DESTRUCTION):
            item["charges"] = charges
    return raw


class N1aDestructionThriftTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = _xz("boards.json.xz")
        cls.live = {turn: (reason, key) for turn, reason, key in _xz("live-decisions.json.xz")}

    def drive(self, window, last, *, charges=None):
        """(policy, the decision board, (reason, key)) of ``last`` after replaying ``window``."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        rows = self.boards[window]
        start = parse_snapshot(copy.deepcopy(rows[0]), self.monrace)
        policy.prime(start)
        policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
        previous = None
        for count, raw in enumerate(rows):
            raw = copy.deepcopy(raw)
            if raw["turn"] == last and charges is not None:
                raw = _with_staff_charges(raw, charges)
            if previous is not None:
                raw["_completed_operation_sequence"] = count
                raw["_completed_operation_owner"] = previous
            board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
            with contextlib.redirect_stdout(io.StringIO()):
                key = policy.choose_key(board)
            if board.turn == last:
                return policy, board, (policy.last_reason, key)
            live_reason, live_key = self.live[board.turn]
            policy.confirm_key_posted(live_key or key)
            previous = live_reason
        raise AssertionError(f"{last} not in {window}")

    def test_the_record(self):
        self.assertEqual(self.live[GROUP], DESTRUCTION)
        self.assertEqual(self.live[LONE], DESTRUCTION)
        self.assertEqual(self.live[EMERGENCY], DESTRUCTION)

    def test_a_no_spare_use_and_a_weak_group_asks_no_destruction(self):
        policy, board, decided = self.drive("group", GROUP)
        self.assertEqual((board.dungeon_level, board.player.hp), (56, 1129))
        self.assertEqual(destruction_means.owned_uses(policy, board), 5)
        self.assertTrue(destruction_means.thrift_holds(policy, board))
        self.assertEqual(threat_tiers._sensed_strong(policy, board)[1], [])
        self.assertNotEqual(decided[0], DESTRUCTION[0])
        self.assertFalse(decided[0].startswith("sensed-t1:"), decided)

    def test_b_no_spare_use_and_a_lone_t1_uses_it(self):
        policy, board, decided = self.drive("lone", LONE)
        self.assertTrue(destruction_means.thrift_holds(policy, board))
        strong = threat_tiers._sensed_strong(policy, board)[1]
        self.assertIn(AZRIEL, [monster.race_id for monster in strong])
        self.assertEqual(decided, DESTRUCTION)

    def test_c_a_spare_use_and_the_same_group_uses_it(self):
        policy, board, decided = self.drive("group", GROUP, charges=6)
        self.assertEqual(destruction_means.owned_uses(policy, board), 6)
        self.assertFalse(destruction_means.thrift_holds(policy, board))
        self.assertEqual(len(threat_tiers._sensed_strong(policy, board)[1]), 16)
        self.assertEqual(decided, DESTRUCTION)

    def test_d_the_hp_emergency_uses_it_with_no_spare_use(self):
        policy, board, decided = self.drive("emergency", EMERGENCY)
        self.assertEqual((board.dungeon_level, board.player.hp), (57, 906))
        self.assertTrue(destruction_means.thrift_holds(policy, board))
        self.assertEqual(decided, DESTRUCTION)


if __name__ == "__main__":
    unittest.main()
