"""The melee finale's supplies are bought through the existing town paths (supervisor 2026-12-05,
melee S3).

Owner 2026-12-05 (verbatim): 「n1-a そろそろ近接戦闘での99F 100Fの戦術を決め、必要なステータスや物資を
逆算する時期」.  Stage S3 of jsonlog/n1a-melee-finale-design-1205.md: a melee-finale candidate
(melee_finale ``candidate``) buys toward the table's counts (melee_finale_table, the Serpent's
column: ``PURCHASE_TARGET``) while it keeps exploring under the 95F cap.  The Teleportation scrolls
through angband_finale's Alchemist rung and errand, the Heroism through heroism_potion's Temple
errand and rung (policy_shop ``_heroism_shortage``), the Black Market rows (*Healing*, Life,
Healing, Speed, Restore Mana, *Destruction* scrolls) through the visited market's optional
purchase on the existing 100,000-gold circuit (bm_tour).  Every one of them is optional town work:
no shortage holds the departure.

The *Destruction* row counts uses (supervisor 2026-12-05): the scrolls (pack and Home) and the
carried Staffs of *Destruction*' charges, Oberon 12 and the Serpent 30, provisional.

The hold (supervisor 2026-12-05, before landing): while the style is not played (no preparation
phase: angband_finale ``preparing``) nothing is bought ahead of the descent (melee_finale ``held``;
the simulated visit of tests/test_melee_finale_town_visit_1205.py showed the bought surplus stays
in the pack).  So on the recorded board the rows are owed (``owed``: Teleportation 25, Heroism 16,
*Healing* 32) and held (``held_purchases``): the purchases' shortage is 0, the Temple buys the
Heroism carry's 1 alone and no Alchemist finale need is routed.  The purchases below run with the
style played (``PLAYED``, Angband recall depth 95: the preparation's board), where they buy the
owed counts.

Recorded: n1-a life-546, tests/fixtures/n1a-546-melee-finale-1205 (the town-arrival checkpoint at
game turn 12767104 in Angwil; tests/test_melee_finale_readiness_1205.py has its counts).  The
town-work producer runs on the recorded board.

DECLARED CONSTRUCTED: ``ACTIVE_STYLES`` patched to play ``MELEE`` and the Angband recall depth 95
for the purchases (``played``), the store pages (the recorded board with ``store`` replaced by an Alchemist,
a Temple and a Black Market page of the wares and prices written below), the level-49 variant
(dataclasses.replace) and the Home without its Life potions (the recorded census filtered).  The
pages are asked through ``choose_key``, whose shop selector records the purchase it wants
(``_shop_selector_diagnostics['wanted_purchase']``; the arrival board's visit has its Home work
first, so the page itself is left), and the quantity is the purchase's own (``_purchase_quantity``).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from unittest import mock

from hengbot import angband_finale, finale_style, item_fate, melee_finale
from hengbot import melee_finale_table as table
from hengbot.model import (
    DUNGEON_ANGBAND, STORE_ALCHEMIST, STORE_BLACK, STORE_TEMPLE, StoreItem, StoreState,
)
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-melee-finale-1205"
TELEPORT, HEROISM, STAR_HEALING, LIFE = (70, 9), (75, 32), (75, 38), (75, 39)
SPEED, DESTRUCTION_SCROLL = (75, 29), (70, 41)

ALCHEMIST = [StoreItem("a", "テレポートの巻物", 99, 70, 9, 60),
             StoreItem("b", "帰還の詔の巻物", 20, 70, 24, 500)]
TEMPLE = [StoreItem("a", "ヒーローの薬", 40, 75, 32, 70),
          StoreItem("b", "致命傷の治療の薬", 20, 75, 36, 200)]
BLACK = [StoreItem("a", "*体力回復*の薬", 5, 75, 38, 40000),
         StoreItem("b", "スピードの薬", 5, 75, 29, 3000),
         StoreItem("c", "生命の薬", 2, 75, 39, 200000)]


PLAYED = frozenset({finale_style.DEVICE, finale_style.MELEE})


def played():
    """The style played (DECLARED: the activation is a later step of the supervisor's)."""
    return mock.patch.object(finale_style, "ACTIVE_STYLES", PLAYED)


def quiet(call):
    with contextlib.redirect_stdout(io.StringIO()):
        return call()


class MeleeFinaleSuppliesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = TemporaryDirectory()
        cls.policy, _journal, steps = load(FIXTURE, Path(cls.scratch.name))
        cls.board = steps[0][1]()
        cls.deep = replace(cls.board, dungeon_recall_depths={
            **(cls.board.dungeon_recall_depths or {}), DUNGEON_ANGBAND: 95})

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def page(self, store_type, items, *, policy=None, board=None):
        """(policy after choose_key, page board, the selector's wanted purchase)."""
        policy = copy.deepcopy(policy or self.policy)
        page = replace(board or self.board, store=StoreState(store_type=store_type, items=items))
        quiet(lambda: policy.choose_key(page))
        return policy, page, policy._shop_selector_diagnostics.get("wanted_purchase") or {}

    def test_the_shortages_of_the_recorded_board(self):
        """The Serpent's column less the owned stock: Teleportation 40 - 15, Heroism 30 - 14,
        *Healing* 60 - 28; the *Destruction* uses 39 scrolls at Home + 3 staff charges = 42.
        Not played: every owed row is held (no purchase); played: the shortage is the owed."""
        policy, board = self.policy, self.board
        owed = {name: melee_finale.owed(policy, board, kind)
                for name, kind, _counts in table.SUPPLIES}
        self.assertEqual({name: count for name, count in owed.items() if count},
                         {"teleport": 25, "heroism": 16, "star_healing": 32})
        self.assertFalse(any(angband_finale.shortage(policy, board, kind)
                             for _name, kind, _counts in table.SUPPLIES))
        self.assertEqual(melee_finale.readiness(policy, board)["held_purchases"],
                         ["star_healing", "heroism", "teleport"])
        with played():
            self.assertEqual({name: angband_finale.shortage(policy, self.deep, kind)
                              for name, kind, _counts in table.SUPPLIES
                              if angband_finale.shortage(policy, self.deep, kind)},
                             {"teleport": 25, "heroism": 16, "star_healing": 32})
            self.assertEqual(melee_finale.readiness(policy, self.deep)["held_purchases"], [])
        self.assertEqual(melee_finale.measured(policy, board, "destruction_uses", DESTRUCTION_SCROLL),
                         42)
        rows = melee_finale.supply_rows(policy, board, table.OBERON)
        self.assertEqual((rows["destruction_uses"]["required"],
                          rows["destruction_uses"]["provisional"]),
                         (12, table.DESTRUCTION_PROVISIONAL))
        self.assertEqual(melee_finale.supply_rows(policy, board, table.SERPENT)
                         ["destruction_uses"]["required"], 30)
        level49 = replace(board, player=replace(board.player, level=49))
        self.assertEqual(melee_finale.owed(policy, level49, TELEPORT), 0)

    def test_the_town_work_routes(self):
        """Not played: the Temple for the Heroism carry's 1, no Alchemist finale need (held).
        Played: the Alchemist for the Teleportation scrolls too; both optional (no departure is
        held for them)."""
        policy = copy.deepcopy(self.policy)
        needs = {(need.store_type, need.category)
                 for need in quiet(lambda: policy._town_need_candidates(self.board))}
        self.assertNotIn((STORE_ALCHEMIST, angband_finale.CATEGORY), needs)
        self.assertIn((STORE_TEMPLE, "heroism"), needs)
        with played():
            policy = copy.deepcopy(self.policy)
            needs = {(need.store_type, need.category)
                     for need in quiet(lambda: policy._town_need_candidates(self.deep))}
        self.assertIn((STORE_ALCHEMIST, angband_finale.CATEGORY), needs)
        self.assertIn((STORE_TEMPLE, "heroism"), needs)
        blocking = {spec.category: spec.departure_blocking
                    for spec in policy._town_need_registry()}
        self.assertFalse(blocking[angband_finale.CATEGORY])
        self.assertFalse(blocking["heroism"])

    def test_the_alchemist_sells_the_teleportation_scrolls(self):
        with played():
            policy, page, wanted = self.page(STORE_ALCHEMIST, ALCHEMIST, board=self.deep)
            self.assertEqual(wanted.get("letter"), "a")
            self.assertEqual(policy._purchase_quantity(page, ALCHEMIST[0]), 25)

    def test_the_temple_sells_the_heroism(self):
        """Not played: the carry's 15 - 14 = 1 (the table's rows held).  Played: the table's
        30 - 14 = 16 (the rest waits at Home, unsold: item_fate ``supply_kept``)."""
        policy, page, wanted = self.page(STORE_TEMPLE, TEMPLE)
        self.assertEqual(wanted.get("letter"), "a")
        self.assertEqual(policy._purchase_quantity(page, TEMPLE[0]), 1)
        with played():
            policy, page, wanted = self.page(STORE_TEMPLE, TEMPLE, board=self.deep)
            self.assertEqual(wanted.get("letter"), "a")
            self.assertEqual(policy._purchase_quantity(page, TEMPLE[0]), 16)
        heroism = next(item for item in self.board.inventory if (item.tval, item.sval) == HEROISM)
        self.assertTrue(item_fate.supply_kept(self.policy, self.board, heroism))
        teleport = next(item for item in self.board.inventory if (item.tval, item.sval) == TELEPORT)
        self.assertTrue(item_fate.supply_kept(self.policy, self.board, teleport))

    def test_the_black_market_buys_the_star_healing(self):
        """Not played: no finale ware is wanted (held).  Played: the *Healing* stack of 5."""
        _policy, page, _wanted = self.page(STORE_BLACK, BLACK)
        self.assertFalse(angband_finale.black_market_wanted(self.policy, page, BLACK[0]))
        with played():
            policy, page, wanted = self.page(STORE_BLACK, BLACK, board=self.deep)
            self.assertEqual(wanted.get("letter"), "a")
            self.assertEqual(policy._purchase_quantity(page, BLACK[0]), 5)
            # Speed (1845 owned) and Life (4 owned) are met: neither is a finale ware.
            for ware in BLACK[1:]:
                self.assertFalse(angband_finale.black_market_wanted(policy, page, ware))

    def test_the_black_market_buys_a_short_life(self):
        """With the Home's four Life potions gone the Life row is the shortest (0 of 4): the
        market's optional pick takes the whole stack of 2 (played)."""
        policy = copy.deepcopy(self.policy)
        policy._home_knowledge_items = tuple(
            item for item in policy._home_knowledge_items if (item.tval, item.sval) != LIFE)
        self.assertEqual(melee_finale.owed(policy, self.board, LIFE), 4)
        with played():
            self.assertEqual(angband_finale.shortage(policy, self.deep, LIFE), 4)
            policy, page, wanted = self.page(STORE_BLACK, BLACK, policy=policy, board=self.deep)
            self.assertEqual(wanted.get("letter"), "c")
            self.assertEqual(policy._purchase_quantity(page, BLACK[2]), 2)

if __name__ == "__main__":
    unittest.main()
