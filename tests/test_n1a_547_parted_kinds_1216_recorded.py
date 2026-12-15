"""What the town visit sold on purpose is one ledger for the purchases and the town floor, and the
kit needed now beats it (n1-a life-547, review 2026-12-15).

827b3788ed kept the relief's sold rounds off the town floor (``_town_pile_of_sold_ammunition``)
for the worn launcher's ammunition only: the relief's sale reached the purchases only through the
rounds' carry target (``_ammo_procurement_target``), and the ordinary sale
(``_town_visit_sale_signatures``) reached the purchases (``_purchase_churn_rejected``) but never the
floor.  Now town_parted_kinds answers both for every kind, and a kind the kit needed now asks for
(the mining kit of an open set) is bought back whatever the visit sold.

The boards: the recorded town boards of fixture ``town-stops-1215-rebuy`` (line 60, the
Weaponsmith page after the relief's second sale of plain bolts; line 61, outside, a potion pile and
the fired bolt on the town floor), read by a fresh production policy primed with every recorded
knowledge line, as tests/test_n1a_547_sold_ammo_pickup_1215_recorded.py builds it.

DECLARED CONSTRUCTED: the visit's sale records, which the live process kept in runtime state the
capture does not hold: the relief's ledger of the plain bolts (as the 1215 test reads lines 7 and
60), an ordinary sale of the kind of a carried potion, and an ordinary sale of the plain Shovel's
kind; and the General Store's page holding one plain Shovel (as
tests/test_n1a_547_scavenge_kit_1215_recorded.py builds it).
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

from hengbot.cli import _consume_response_sequence
from hengbot.model import (STORE_GENERAL, STORE_WEAPON, SV_DIGGING_SHOVEL, TVAL_DIGGING,
                           TVAL_POTION, StoreItem, parse_snapshot)
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "town-stops-1215-rebuy"
BOARDS = ("player_turn", "store")
SALE_PAGE = 60      # the Weaponsmith page after the relief's second sale (35 -> 27)
OUTSIDE = 61        # outside: the potion pile and the fired bolt on the town floor
PLAIN_BOLT = "クロスボウの矢 (1d5) (+0,+0)"
RESPONSES = json.loads(lzma.decompress((FIXTURE / "responses.json.xz").read_bytes()).decode())
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")


def _board(line):
    return parse_snapshot(copy.deepcopy(RESPONSES[line]), MONRACE)


class PartedKinds547Test(unittest.TestCase):
    def setUp(self):
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        scratch = Path(holder.name)
        policy = _policy(scratch, dict(MONRACE))
        policy._in_store_ops_enabled = True
        first = _board(SALE_PAGE)
        policy.prime(first)
        for raw in RESPONSES:
            if raw.get("type") not in BOARDS:
                with contextlib.redirect_stdout(io.StringIO()):
                    _consume_response_sequence(
                        [json.dumps(raw, ensure_ascii=False) + "\n"], policy, lambda _key: True,
                        MONRACE, parse_snapshots=False, knowledge_ledger_path=scratch / "k.jsonl")
        policy._skill_exp_cache = (0, 0, first.player.level, policy._town_visit_epoch)
        self.policy = policy

    def relief_sold_the_bolts(self, board):
        bolt = next(item for item in board.inventory if item.name.startswith(PLAIN_BOLT))
        identity = self.policy._sale_item_identity(bolt)
        self.policy._overweight_surplus_ledger = {
            "epoch": self.policy._town_visit_epoch, "sold": [identity],
            "sold_counts": [[list(identity), 36], [list(identity), 27]]}
        return bolt

    def test_the_relief_sold_kind_is_not_bought_back(self):
        """Unfixed: () -- the relief's ledger reached the purchases only through the rounds'
        carry target."""
        policy = self.policy
        board = policy.with_known_skill_exp(_board(SALE_PAGE))
        self.assertEqual(board.store.store_type, STORE_WEAPON)
        bolt = self.relief_sold_the_bolts(board)
        shelf = [item for item in board.store.items
                 if (item.tval, item.sval) == (bolt.tval, bolt.sval)]
        self.assertTrue(shelf)
        self.assertEqual(set(policy._purchase_churn_rows(board)), set(shelf))

    def test_a_pile_of_an_ordinarily_sold_kind_is_not_loot(self):
        """Unfixed: False -- the ordinary sale never reached the town floor."""
        policy = self.policy
        board = policy.with_known_skill_exp(_board(OUTSIDE))
        self.relief_sold_the_bolts(board)
        piles = [grid for grid in board.grids.values()
                 if grid.object_count > 0 and set(grid.object_tvals) == {TVAL_POTION}]
        self.assertTrue(piles)
        self.assertFalse([grid for grid in piles if policy._floor_pile_is_junk(board, grid)])
        potion = next(item for item in board.inventory if item.tval == TVAL_POTION)
        policy._town_visit_sale_signatures.add((potion.tval, potion.sval))
        self.assertEqual([grid for grid in piles if policy._floor_pile_is_junk(board, grid)],
                         piles)

    def test_the_kit_needed_now_beats_the_ledger(self):
        """Unfixed: the Shovel is a sell-then-rebuy while the ``prepare`` set needs a digger."""
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the General Store's page of one plain Shovel
        shelf_shovel = StoreItem(letter="a", name="シャベル (1d2) (+0,+0) (+1)", count=1,
                                 tval=TVAL_DIGGING, sval=SV_DIGGING_SHOVEL, price=74,
                                 is_equipment=True, weight=60, pval=1, damage_dice_num=1,
                                 damage_dice_sides=2)
        policy = self.policy
        recorded = policy.with_known_skill_exp(_board(SALE_PAGE))
        self.assertEqual(policy._fundraising_mode, "prepare")
        self.assertFalse(policy._has_digging_tool(recorded))
        board = replace(recorded, store=replace(recorded.store, store_type=STORE_GENERAL,
                                                items=(shelf_shovel,)))
        policy._town_visit_sale_signatures.add((shelf_shovel.tval, shelf_shovel.sval))
        self.assertEqual(policy._purchase_churn_rows(board), ())
        # Without the open set the same sale refuses the rebuy.
        policy._fundraising_mode = None
        rich = replace(board, player=replace(board.player, gold=10 ** 7))
        self.assertEqual(policy._purchase_churn_rows(rich), (shelf_shovel,))


if __name__ == "__main__":
    unittest.main()
