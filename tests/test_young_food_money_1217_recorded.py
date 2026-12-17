"""A young character spends its food money, and a grown one is refused its adopted 1F mining:
both stood in town on town:blocked:survival:food_ready (2026-12-17).

Recorded (tests/extract_young_food_money_1217_fixture.py, ``young-food-money-1217``):

``n1e`` -- n1-e life-016 (Zombie Magic-Eater Lv8, build bot-92234b835).  12:26:22 a thief stole
the staple 謎の魔法棒 (22回分) in town.  The food purchases (悪臭雲の魔法棒 928; then アイテム感知の杖
341 and 軽傷の治癒の杖 807, 20 gold left) were each absorbed on the Yeek Cave 1F a few boards later
(me_device_policy ``absorb_candidate`` protected the food only beside a carried staple).  Back in
town with 20 gold, nothing edible and food "normal" (not hungry), the town end adopted the open
set, its admission refused it with ``fundraising-no-food`` alone (the waiver was the first run's,
and the stale life latch ``_fundraising_affordable_food_seen`` read the 341-gold shelf as
affordable), the adoption was spent, the set closed and the visit stopped; two restarts repeated it.

``n1a`` -- n1-a life-550 (Amberite Chaos Warrior Lv44, 24,247 gold), 12:34:56: food 5 of 9,
Recall 8 of 11, Teleport 14 of 15, 22 of 23 slots.  The town end adopted the 1F set, its admission
refused it (``fundraising-no-digging-tool``, ``fundraising-no-detection``), the set closed, and
the mandatory TOP_UP food stopped the visit.

Pins: (a) the carried food of a staple-less zombie Magic-Eater is not absorbed (board 72, the 1F
run with the two food staffs); (b) with the food store's page of this visit showing nothing the
purse pays, the not-hungry 1F run leaves without food (boards 83 and 103), whatever the life's
latch says; (c) a fundraising staff purchase leaves the unmet survival supplies' price
(``staffs_funded``, the one answer of the walk and the page); (d) after a refused adoption the
town end departs without the mandatory TOP_UP leaves below their line (the n1-a stop board), but
not without the food of a hungry character.

DECLARED RECONSTRUCTED: fresh production policies primed on the named boards; the captures hold no
town-arrival checkpoint.  The visit's state the decisions read is declared per test (the Home
known empty of food, the life latch, the runs started, the closed adoption).  What the game does
with the departure key (the walk to the stairs, the hunger on the run) is not verified here.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import json
import lzma
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import departure_leaf_classes, me_device_policy, me_staff_sequence
from hengbot import town_end_mining, town_terminal
from hengbot.model import TVAL_STAFF, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy_constants import STORE_MAGIC
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "young-food-money-1217"
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")


def _rows(case):
    return json.loads(lzma.decompress((FIXTURE / f"{case}.json.xz").read_bytes()).decode("utf-8"))


N1E = _rows("n1e")
N1A = _rows("n1a")
# n1e lines (0-based): 72 the second 1F run with both food staffs (turn 412840), 83 the Magic shop's
# page with 20 gold (turn 413309), 103 the stop board (turn 413772).
RUN_BOARD, MAGIC_PAGE, N1E_STOP = 72, 83, 103
N1A_LEAVES = ("food_ready", "recall_departure_ready", "teleport_ready", "free_pack_slots_ready")


class YoungFoodMoney1217Test(unittest.TestCase):
    def fresh(self, row):
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        policy = _policy(Path(holder.name), dict(MONRACE))
        policy.prime(parse_snapshot(copy.deepcopy(row), MONRACE))
        policy._skill_exp_cache = (0, 0, 99, None)
        policy._skill_exp_at_max = (True, True)
        return policy, parse_snapshot(copy.deepcopy(row), MONRACE)

    @staticmethod
    def quiet(call):
        with contextlib.redirect_stdout(io.StringIO()):
            return call()

    def after_adoption(self, policy, board):
        """The n1-e visit after the town end's adoption: the Home known (no food in it), the stores
        the adoption re-armed (``_town_store_attempted`` cleared), two runs started this life, and
        the life latch of an affordable food shelf seen once."""
        policy._home_knowledge_current = True
        policy._town_store_attempted = set()
        policy._fundraising_runs_started = 2
        policy._fundraising_affordable_food_seen = True

    # (a) ------------------------------------------------------------------------------------
    def test_record(self):
        _policy_, run = self.fresh(N1E[RUN_BOARD])
        self.assertFalse(run.in_town)
        self.assertEqual([item.tval for item in run.inventory if item.tval in {55, 65}],
                         [TVAL_STAFF, TVAL_STAFF])
        _policy_, page = self.fresh(N1E[MAGIC_PAGE])
        self.assertEqual(page.store.store_type, STORE_MAGIC)
        self.assertEqual(page.player.gold, 20)
        self.assertTrue(all(item.price > 20 for item in page.store.items))
        _policy_, stop = self.fresh(N1E[N1E_STOP])
        self.assertTrue(stop.in_town)
        self.assertFalse(stop.player.hungry)
        self.assertEqual(stop.player.gold, 20)

    def test_the_staple_less_zombie_keeps_its_food_staffs(self):
        policy, board = self.fresh(N1E[RUN_BOARD])
        self.assertIsNotNone(policy._find_edible(board))
        self.assertIsNone(me_device_policy.absorb_candidate(policy, board))

    # (b) ------------------------------------------------------------------------------------
    def test_the_open_page_settles_the_food_and_the_run_leaves(self):
        policy, board = self.fresh(N1E[MAGIC_PAGE])
        self.after_adoption(policy, board)
        self.assertIsNone(policy._find_edible(board))
        facts = policy._fundraising_facts(board)
        self.assertTrue(facts.procurement_exhausted)
        self.assertTrue(policy._fundraising_food_ready(board))
        codes = town_terminal.verdict_fundraising(
            town_terminal.gather_fundraising(policy, board)).codes
        self.assertNotIn("fundraising-no-food", codes)

    def test_the_stop_board_reads_this_visits_page(self):
        policy, board = self.fresh(N1E[N1E_STOP])
        self.after_adoption(policy, board)
        _unused, page = self.fresh(N1E[MAGIC_PAGE])
        policy._town_supplier_stock[STORE_MAGIC] = page.store
        policy._town_supplier_stock_observations[STORE_MAGIC] = (
            policy._effective_town_id(board), page.turn)
        self.assertTrue(policy._fundraising_facts(board).procurement_exhausted)
        self.assertTrue(policy._fundraising_food_ready(board))

    def test_a_hungry_character_still_buys_or_returns(self):
        policy, board = self.fresh(N1E[MAGIC_PAGE])
        self.after_adoption(policy, board)
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the same board hungry
        board = replace(board, player=replace(board.player, food_state="hungry"))
        self.assertTrue(board.player.hungry)
        self.assertFalse(policy._fundraising_food_ready(board))

    # (c) ------------------------------------------------------------------------------------
    def test_staff_purchase_leaves_the_supplies(self):
        policy, board = self.fresh(N1E[MAGIC_PAGE])
        offer = board.store.items[0]
        spendable = me_staff_sequence._spendable_gold(policy, board)
        patches = (
            mock.patch.object(me_staff_sequence, "applies", return_value=True),
            mock.patch.object(me_staff_sequence, "read_powers", return_value=True),
            mock.patch.object(me_staff_sequence, "_phase", return_value="buy"),
            mock.patch.object(me_staff_sequence, "buy_target", return_value=spendable),
            mock.patch.object(me_staff_sequence, "remaining_svals", return_value=[offer.sval]),
            mock.patch.object(me_staff_sequence, "offers",
                              return_value={offer.sval: (STORE_MAGIC, offer)}),
        )
        with contextlib.ExitStack() as stack:
            for patch in patches:
                stack.enter_context(patch)
            with mock.patch.object(me_staff_sequence, "supply_cost", return_value=0):
                self.assertEqual(me_staff_sequence._page_purchase(policy, board), offer)
            with mock.patch.object(me_staff_sequence, "supply_cost", return_value=300):
                self.assertIsNone(me_staff_sequence._page_purchase(policy, board))
                self.assertFalse(me_staff_sequence.staffs_funded(policy, board, spendable))

    # (d) ------------------------------------------------------------------------------------
    def refused(self):
        policy, board = self.fresh(N1A[-1])
        policy._town_visit_ledger.rearmed_work_signatures.add(town_end_mining.CLOSED_UNFINISHABLE)
        return policy, board

    def test_n1a_record(self):
        _policy_, board = self.fresh(N1A[-1])
        self.assertTrue(board.in_town)
        self.assertEqual(board.player.gold, 24247)
        self.assertFalse(board.player.hungry)
        self.assertEqual(len(board.inventory), 22)

    def test_the_refused_adoption_departs(self):
        policy, board = self.refused()
        departs = departure_leaf_classes.departs_after_refused_adoption(policy, board, N1A_LEAVES)
        self.assertEqual(departs, N1A_LEAVES)
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the town end's material at the recorded stop (food the survival leaf, the rest unmet, the set closed, rescues spent)
        material = replace(town_terminal.gather_town_end(policy, board),
                           unmet=N1A_LEAVES[1:], survival_unmet=("food_ready",),
                           mining_set_open=False, mining_startable=False, rescues_spent=True,
                           adoption_departs=departs)
        self.assertEqual(town_terminal.verdict_town_end(material).kind, "waive")
        # Without the refused adoption the mandatory leaves keep their stop (owner 2026-11-30).
        self.assertEqual(town_terminal.verdict_town_end(
            replace(material, adoption_departs=())).kind, "stop")

    def test_the_gathered_material_reads_the_refused_adoption(self):
        policy, board = self.refused()
        material = town_terminal.gather_town_end(policy, board)
        for leaf in (*material.survival_unmet, *material.unmet):
            if departure_leaf_classes.class_of(leaf) == "top-up":
                self.assertIn(leaf, material.adoption_departs)

    def test_the_waiver_holds_the_forced_minimum(self):
        policy, board = self.refused()
        departure_leaf_classes.waive_for_visit(
            policy, N1A_LEAVES, kinds=departure_leaf_classes.TOP_UP_LEAVES)
        minimum = policy._departure_minimum(board, 1)
        self.assertNotIn("food_ready", minimum["failed"])

    def test_a_hungry_character_keeps_the_food(self):
        policy, board = self.refused()
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the same board hungry
        board = replace(board, player=replace(board.player, food_state="hungry"))
        departs = departure_leaf_classes.departs_after_refused_adoption(policy, board, N1A_LEAVES)
        self.assertNotIn("food_ready", departs)


if __name__ == "__main__":
    unittest.main()
