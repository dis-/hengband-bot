"""The mining kit needed now is weighed by the relief's ladder: Home's shovel keeps the set digging
(n1-a life-547, 2026-12-15).

The live record (the soak's bot-decisions.jsonl, 12:57-13:14 JST; decisions only, no board): the
``prepare`` set opened at 13:11:00 (decision 25296, 911 gold after three *Identify* scrolls) took
the five Treasure Detection the set before had left at Home (13:11:05, 25305), and at 13:11:17
(25324) settled to ``scavenge`` with ``kit_secured`` false: the Dwarven shovel (12.0 lb) and the
Orc pick the visit of 13:07 had put back at Home were never asked for.  On Yeek 1F the scavenge read
a scroll (25341, 54 buried treasures known), then walked 1039 ``fundraise:scavenge`` steps without a
dig and came back with 63 gold.  The overweight record of the visit shows the pack at the raw limit
(13:11:06 and 13:11:19: 171.9 -> 169.8 lb and 171.8 -> 170.0 lb, 170.0 lb the limit).

Cause: "can a digger be had from Home" (policy_home ``_home_digger_takeable`` ->
policy_supply ``_home_take_composable``) asked the take's own weight answer (``home_take_fits``: the
relief's ladder, ``take_departs``, no speed lost up to 203.9 lb) and also the raw limit
(``_can_add_item_without_overweight`` under the limit: weight + 12.0 lb <= 170.0 lb).  The raw
limit refused the shovel, so ``_diggerless_scavenge_allowed`` (owner 2026-10-23: no digger to be had)
turned the set into the scavenge, while the weight relief (``_weight_deposit_holds``) holds a
digger of an open set as required supply and departs with the load.  The fix: one answer to "the
mining kit is needed now" (spare_gear ``mining_kit_piece``), read by the relief's holds and by the
acquisition's weight, which weighs the kit by the relief's ladder.

DECLARED RECONSTRUCTED: the board is a recorded town board of the same life on the same morning
(fixture ``town-stops-1215-rebuy``, response line 61, 05:25: outside after the Weaponsmith sale, a
``prepare`` set open, five Treasure Detection carried, no digger, 174.8 lb of a 175.0 lb limit), a
fresh production policy primed with every recorded knowledge line, as
tests/test_n1a_547_sold_ammo_pickup_1215_recorded.py builds it.  The 13:11 boards themselves were
not captured.  DECLARED CONSTRUCTED: Home's Dwarven shovel (the record's ``ドワーフのシャベル (1d3)
(+2,+5) (+3)``, tval 20 sval 3, 12.0 lb) in the Home catalogue, and the General Store's page of this
visit (the 13:11 plan skipped the General Store on its shelf evidence; its rows are not in the
record) holding one plain Shovel (6.0 lb), which the raw limit refuses as it refused the Home's.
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

from hengbot import overweight_departure, spare_gear
from hengbot.cli import _consume_response_sequence
from hengbot.equipment_optimizer import OwnedEquipment
from hengbot.model import STORE_GENERAL, SV_DIGGING_SHOVEL, TVAL_DIGGING, StoreItem, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "town-stops-1215-rebuy"
BOARDS = ("player_turn", "store")
OUTSIDE = 61  # recorded: outside after the Weaponsmith sale, the prepare set open
SHOP_PAGE = 60
SHOVEL_ID = "home:n1a-547-dwarven-shovel:0"
SHOVEL = StoreItem(letter="a", name="ドワーフのシャベル (1d3) (+2,+5) (+3)", count=1,
                   tval=TVAL_DIGGING, sval=3, price=0, is_equipment=True, weight=120,
                   to_h=2, to_d=5, pval=3, damage_dice_num=1, damage_dice_sides=3)
SHELF_SHOVEL = StoreItem(letter="a", name="シャベル (1d2) (+0,+0) (+1)", count=1,
                         tval=TVAL_DIGGING, sval=SV_DIGGING_SHOVEL, price=74, is_equipment=True,
                         weight=60, pval=1, damage_dice_num=1, damage_dice_sides=2)


def _xz(name):
    return json.loads(lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8"))


RESPONSES = _xz("responses.json.xz")
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")


class ScavengeKit547Test(unittest.TestCase):
    def setUp(self):
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        scratch = Path(holder.name)
        policy = _policy(scratch, dict(MONRACE))
        policy._in_store_ops_enabled = True
        policy.prime(self.board(SHOP_PAGE))
        for raw in RESPONSES:
            if raw.get("type") not in BOARDS:
                with contextlib.redirect_stdout(io.StringIO()):
                    _consume_response_sequence(
                        [json.dumps(raw, ensure_ascii=False) + "\n"], policy, lambda _key: True,
                        MONRACE, parse_snapshots=False, knowledge_ledger_path=scratch / "k.jsonl")
        board = policy.with_known_skill_exp(self.board(OUTSIDE))
        policy._skill_exp_cache = (0, 0, board.player.level, policy._town_visit_epoch)
        # DECLARED CONSTRUCTED (module docstring): Home's shovel and the General Store's page.
        policy._equipment_catalog._home[SHOVEL_ID] = OwnedEquipment(SHOVEL_ID, SHOVEL, "home")
        general = replace(self.board(SHOP_PAGE).store, store_type=STORE_GENERAL,
                          items=(SHELF_SHOVEL,))
        policy._town_supplier_stock[STORE_GENERAL] = general
        policy._town_supplier_stock_observations[STORE_GENERAL] = (
            policy._effective_town_id(board), board.turn)
        self.policy, self.outside = policy, board

    @staticmethod
    def board(line):
        return parse_snapshot(copy.deepcopy(RESPONSES[line]), MONRACE)

    def shovel(self):
        return next(owned.item for owned in self.policy._equipment_catalog.items
                    if owned.id == SHOVEL_ID)

    def test_the_board(self):
        policy, board = self.policy, self.outside
        self.assertTrue(board.in_town)
        self.assertIsNone(board.store)
        self.assertEqual(policy._fundraising_mode, "prepare")
        self.assertEqual((policy._inventory_weight(board), policy._inventory_weight_limit(board)),
                         (1748, 1750))
        self.assertFalse(policy._has_digging_tool(board))
        self.assertEqual(policy._count_treasure_detection_scrolls(board), 5)
        # The raw limit refuses the shovel; the relief's ladder departs with it, no speed lost.
        self.assertGreater(1748 + SHOVEL.weight, 1750)
        self.assertLessEqual(1748 + SHOVEL.weight, overweight_departure.tolerated_weight(1750))

    def test_home_shovel_is_a_digger_to_be_had(self):
        policy, board = self.policy, self.outside
        # Unfixed: False (the raw limit), and the set may scavenge without a digger.
        self.assertTrue(policy._home_digger_takeable(board, self.shovel()))
        self.assertTrue(policy._has_withdrawable_digging_tool(board))
        self.assertFalse(policy._diggerless_scavenge_allowed(board))
        self.assertTrue(spare_gear.mining_kit_piece(policy, board, self.shovel()))

    def test_the_set_does_not_settle_to_the_scavenge(self):
        policy, board = self.policy, self.outside
        policy._settle_fundraising_detection(board)
        # Unfixed: "scavenge" with _scavenge_without_digger, the 13:11:17 settlement.
        self.assertEqual(policy._fundraising_mode, "prepare")
        self.assertFalse(policy._scavenge_without_digger)

    def test_the_relief_keeps_the_carried_kit(self):
        """Once carried, the shovel and the scrolls are no Home weight deposit: the relief reads
        the same ``mining_kit_piece`` and the load departs by its ladder."""
        policy, board = self.policy, self.outside
        letters = "abcdefghijklmnopqrstuvw"
        carried_shovel = next(item for item in board.inventory if item.weight > 0)
        carried_shovel = replace(carried_shovel, name=SHOVEL.name, tval=TVAL_DIGGING, sval=3,
                                 count=1, weight=SHOVEL.weight, is_equipment=True,
                                 inscription="")
        pack = [*board.inventory, carried_shovel]
        carried = replace(board, inventory=tuple(replace(item, slot=letters[index])
                                                 for index, item in enumerate(pack)))
        deposits, holds = policy._weight_deposit_holds(carried)
        self.assertGreater(policy._inventory_weight(carried), 1750)
        self.assertFalse([item for item in deposits
                          if item.is_digging_tool or item.is_treasure_detection_scroll], deposits)
        self.assertTrue(overweight_departure.tolerated(policy, carried))
        for item in carried.inventory:
            if item.is_treasure_detection_scroll:
                self.assertIn(item.slot, holds)


if __name__ == "__main__":
    unittest.main()
