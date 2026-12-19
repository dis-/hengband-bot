"""A character that dives deep goes to no 1F mining unless gold is short, whichever exit asks
(n1-a life-550, 2026-12-18 15:23:25, town:blocked:repetition).

Recorded (tests/extract_n1a_550_town_exit_1219_fixture.py, ``n1a-550-town-exit-1219``): two town
boards of n1-a life-550 (Amberite Chaos Warrior Lv47, HP 1029, 211,493 gold, recall depth 90F,
build bot-e31001af2).  At 15:23:20 (``stockout``) the Identify staff stock-out opened a 1F mining
set (``town:identify-staff-stockout-mining``, cause ``identify-staff-stockout``, a departure cause
the one gate let through at any depth).  The set had no digger and no detection
(``fundraise:fallback-exhausted-plan``); the town end held the deepest enterable dungeon
(``town:town-end-dive``, Angband 90F refused for shard resistance, the Dark cave at 71F), adopted
the open set (``town:end-mining-adopt``), closed it on its refused admission, waived Word of
Recall (3 carried, line 4), the Identify staff and the pack slots, committed the departure, and the
recall read's boundary refused it (``_departure_refusals`` / ``_dungeon_entry_allowed``): '5' under
town:blocked:repetition, the halt (``stop``).

Pins (coordinator 2026-12-19, the one rule; owner 2026-11-25 「帰還の深さ50F以上は決戦以外の資金集めも
潜る（1F採掘しない）」, 2026-11-30 「採掘が使えなければ出発（止まらない）」): (a) the stock-out exit
opens no set with this purse and depth, and the town end's own cycle is not startable; (b) the
destination is the deepest the gates allow (the Dark cave 71F, no ability missing there); (c) a
short purse keeps the 1F mining.

DECLARED RECONSTRUCTED: a fresh production policy primed on the recorded board, its target set to
Angband (the live target, ``over_extension.target_dungeon_id`` 1 in decision 13367).  The capture
has no town-arrival checkpoint and the Home list answers are not among its state lines, so the
visit itself does not replay; the exits are asked on the recorded boards.  ``test_a_short_purse``
lowers the recorded gold (marked).
"""
import copy
import io
import json
import lzma
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import fundraising_route, town_end_dive, town_terminal
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy_constants import FUNDRAISING_START_GOLD, WAIT_KEY
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-town-exit-1219"
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")


def _row(name):
    return json.loads(lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8"))


STOCKOUT = _row("stockout.json.xz")
STOP = _row("stop.json.xz")
ANGBAND = 1
DARK_CAVE = 19
DARK_CAVE_LANDING = 71


class N1a550TownExit1219Test(unittest.TestCase):
    def fresh(self, row):
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        policy = _policy(Path(holder.name), dict(MONRACE))
        with redirect_stdout(io.StringIO()):
            policy.prime(parse_snapshot(copy.deepcopy(row), MONRACE))
        policy._target_dungeon_id = ANGBAND
        return policy, parse_snapshot(copy.deepcopy(row), MONRACE)

    def test_record(self):
        for row in (STOCKOUT, STOP):
            policy, board = self.fresh(row)
            self.assertTrue(board.in_town)
            self.assertEqual(board.player.gold, 211_493)
            self.assertEqual(fundraising_route.recall_depth(board), 90)
            self.assertFalse(town_end_dive.gold_short(policy, board))
            self.assertIn("resist_shard", policy._missing_required_abilities(board, 90, owned=True))

    def test_the_stockout_exit_opens_no_1f_set(self):
        policy, board = self.fresh(STOCKOUT)
        self.assertTrue(fundraising_route.dives(policy, board,
                                                fundraising_route.IDENTIFY_STAFF_STOCKOUT))
        with redirect_stdout(io.StringIO()):
            key = policy._identify_staff_stockout_key(board)
        # Before: '5' under town:identify-staff-stockout-mining with the set in mode 'prepare'.
        self.assertIsNone(key)
        self.assertIsNone(policy._fundraising_mode)

    def test_every_departure_cause_dives_with_this_purse(self):
        # 3 Word of Recall scrolls under the dive's line 4 (``dive_can_leave``, 2026-12-19 n1-d
        # life-014): the time-pass causes keep their set, every other departure cause dives.
        policy, board = self.fresh(STOP)
        self.assertFalse(fundraising_route.dive_can_leave(policy, board))
        for cause in sorted(fundraising_route.DEPARTURE_CAUSES - {fundraising_route.RESUME}):
            self.assertEqual(fundraising_route.dives(policy, board, cause),
                             cause not in fundraising_route.TIME_PASS_CAUSES, cause)
        self.assertFalse(fundraising_route.dives(policy, board, fundraising_route.RESUME))
        self.assertFalse(fundraising_route.dives(policy, None, fundraising_route.TOWN_END_CYCLE))

    def test_the_town_end_buys_recall_before_any_cycle(self):
        # The recall dive cannot leave (3 of 4), so the town end's cycle may start, but only after
        # the recall's rescue (the Temple or the Alchemist) is spent.
        policy, board = self.fresh(STOP)
        with redirect_stdout(io.StringIO()):
            material = town_terminal.gather_town_end(policy, board)
            end = town_terminal.verdict_town_end(material)
        self.assertTrue(material.mining_startable)
        self.assertEqual(end.kind, "rescue")
        self.assertIn("recall_departure_ready", end.conditions)

    def test_the_destination_is_the_deepest_the_gates_allow(self):
        policy, board = self.fresh(STOP)
        with redirect_stdout(io.StringIO()):
            key = town_end_dive.key(policy, board, ANGBAND)
        self.assertEqual(key, WAIT_KEY)
        self.assertEqual(policy._target_dungeon_id, DARK_CAVE)
        self.assertEqual(policy._town_recall_destination(board), ("alt-dungeon", DARK_CAVE))
        landing = policy._dungeon_entry_depth(board, DARK_CAVE, via_recall=True)
        self.assertEqual(landing, DARK_CAVE_LANDING)
        self.assertFalse(policy._missing_required_abilities(board, landing, owned=True))

    def test_a_short_purse_keeps_the_mining(self):
        row = copy.deepcopy(STOCKOUT)
        row["player"]["gold"] = FUNDRAISING_START_GOLD - 1  # DECLARED CONSTRUCTED: a short purse
        policy, board = self.fresh(row)
        self.assertTrue(town_end_dive.gold_short(policy, board))
        self.assertFalse(fundraising_route.dives(policy, board,
                                                 fundraising_route.IDENTIFY_STAFF_STOCKOUT))
        with redirect_stdout(io.StringIO()):
            key = policy._identify_staff_stockout_key(board)
        self.assertEqual(key, WAIT_KEY)
        self.assertEqual(policy._fundraising_mode, "prepare")


if __name__ == "__main__":
    unittest.main()
