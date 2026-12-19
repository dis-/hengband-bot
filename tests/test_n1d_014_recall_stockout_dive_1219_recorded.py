"""A character that dives deep and is short only of Word of Recall top-ups departs instead of
stopping when the refused 1F set was the last answer (n1-d life-014, 2026-12-19 17:06:19,
town:blocked:departure-unsatisfiable).

Recorded (tests/extract_n1d_014_recall_stockout_dive_1219_fixture.py,
``n1d-014-recall-stockout-dive-1219``): n1-d life-014 (Zombie Magic-Eater Lv36, HP 685, 11,721
gold, recall depths Angband 50F and the Castle 44F, build bot-4d5ffe6e4).  Word of Recall 9 of the
stock target 11; the Alchemist sold none, the Temple had one (210 gold) and it was bought; the
other-town circuit was armed (target town 1) and gave no key.  The departure's only failed leaf was
recall_departure_ready.  The supply stock-out rung asked for its 1F set; the one rule
(fundraising_route ``dives``, 2026-12-19 n1a-town-exit-1219) refused it (50F, gold not short) and
the rung named town:blocked:departure-unsatisfiable.

Pins (coordinator 2026-12-19): (a) the rule's precondition is that the dive can leave by recall
(``dive_can_leave``: 9 scrolls reach the dive's line 4), and then the rung departs without the
top-up (town_terminal ``waived_departure_key``) instead of stopping; (b) under the line the
time-pass causes keep the set (owner 2026-11-30 「採掘をもう1回許す・足りなければ出発」).

DECLARED RECONSTRUCTED: a fresh production policy primed on the stop board with the live target
(the Castle, ``over_extension.target_dungeon_id`` 12) and this visit's two recorded recall shelves
(the Alchemist's and the Temple's pages, ``_town_supplier_stock``) marked tried, as the live visit
had them.  ``test_under_the_line_the_set_is_kept`` removes recorded scrolls (marked).
"""
import copy
import io
import json
import lzma
import unittest
from contextlib import redirect_stdout
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import fundraising_route, me_staff_sequence, town_end_dive
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1d-014-recall-stockout-dive-1219"
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")


def _row(name):
    return json.loads(lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8"))


STOP = _row("stop.json.xz")
SHELVES = (_row("alchemist.json.xz"), _row("temple.json.xz"))
HOME = _row("home.json.xz")
# DECLARED RESTORED: the capture's policy-state.json ``_me_staff_sequence.absorbed`` (the Magic-Eater's
# absorbed powers; the power lists are no state line).
ABSORBED = {"staff:10": 60, "staff:12": 56, "staff:13": 54, "staff:15": 45, "staff:22": 8,
            "staff:29": 5, "staff:5": 69, "staff:8": 63, "staff:9": 36, "wand:3": 12}
CASTLE = 12
BLOCKED = "town:blocked:departure-unsatisfiable"


class N1d014RecallStockoutDive1219Test(unittest.TestCase):
    def fresh(self, board_edit=None):
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        policy = _policy(Path(holder.name), dict(MONRACE))
        with redirect_stdout(io.StringIO()):
            policy.prime(parse_snapshot(copy.deepcopy(STOP), MONRACE))
        policy._target_dungeon_id = CASTLE
        me_staff_sequence.state(policy).absorbed = dict(ABSORBED)
        for row in SHELVES:
            page = parse_snapshot(copy.deepcopy(row), MONRACE).store
            policy._town_supplier_stock[page.store_type] = page
            policy._set_town_store_attempted(page.store_type, row["turn"], "recorded-page")
        home = parse_snapshot(copy.deepcopy(HOME), MONRACE).store
        policy._equipment_catalog.complete_home_scan(home.items)
        policy._home_knowledge_items = list(home.items)
        policy._home_knowledge_current = True
        board = parse_snapshot(copy.deepcopy(STOP), MONRACE)
        if board_edit is not None:
            board = board_edit(board)
        return policy, board

    def test_record(self):
        policy, board = self.fresh()
        self.assertTrue(board.in_town)
        self.assertEqual(board.player.gold, 11_721)
        self.assertEqual(policy._count_recall_scrolls(board), 9)
        self.assertEqual(fundraising_route.recall_depth(board), 50)
        self.assertFalse(town_end_dive.gold_short(policy, board))
        self.assertEqual(policy._departure_block_state(board)["failed"], ["recall_departure_ready"])

    def test_the_rung_departs_where_it_stopped(self):
        policy, board = self.fresh()
        out = io.StringIO()
        with redirect_stdout(out):
            key = policy._supply_stockout_mining_dispatch_key(board)
        # Before: town:blocked:departure-unsatisfiable (the refused set named the stop).
        # The committed departure's own key (town:blocked:repetition is its label: step off the
        # Black Market entrance, then recall), not a stop; the final boundary takes its recall.
        self.assertEqual(policy.last_reason, "town:blocked:repetition")
        depth = policy._dungeon_entry_depth(board, CASTLE, via_recall=True)
        self.assertTrue(policy._dungeon_entry_allowed(board, via_recall=True, destination_depth=depth,
                                                     minimum=True))
        self.assertNotEqual(policy._town_blocked_reason, "departure-unsatisfiable")
        self.assertTrue(key)
        self.assertIn("<town-end-waived> recall_departure_ready", out.getvalue())
        self.assertEqual(policy._visit_departure_committed, "top-up-adequate")
        self.assertIsNone(policy._fundraising_mode)
        self.assertTrue(fundraising_route.dive_can_leave(policy, board))

    def test_under_the_line_the_set_is_kept(self):
        def short(board):
            # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the stop board with all but three Word of Recall scrolls taken out (under the dive's line 4)
            return replace(board, inventory=[
                replace(item, count=3) if "帰還" in item.name else item for item in board.inventory])
        policy, board = self.fresh(short)
        self.assertEqual(policy._count_recall_scrolls(board), 3)
        self.assertFalse(fundraising_route.dive_can_leave(policy, board))
        for cause in sorted(fundraising_route.TIME_PASS_CAUSES):
            self.assertFalse(fundraising_route.dives(policy, board, cause), cause)
        self.assertTrue(fundraising_route.dives(policy, board,
                                                fundraising_route.IDENTIFY_STAFF_STOCKOUT))


if __name__ == "__main__":
    unittest.main()
