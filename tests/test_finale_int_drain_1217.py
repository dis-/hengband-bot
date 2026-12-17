"""The finale's INT line by sustain INT, and the finale's carry of Restore Intelligence and
Constitution (coordinator 2026-12-17, finale-int-drain-1217).

n1-e life-013 (Zombie Magic-Eater, Angband 100F, 2026-12-17 11:04, death) began the Serpent's
fight at INT 18/128 (stat_use 146, the Rockets 85%) with no sustain INT.  19 INT drains (each -5
of the stat, status/base-status.cpp dec_stat) took the stat to 18 at the death; 64 of its 226
Rockets failed (about 34 expected at 85% throughout, about 43 with the drains, about 63 with the
drains and the INT-4 mutation of its dump).  It carried one Restore Intelligence (the Magic-Eater's
reserve of two, one drunk on the way) and no Restore Constitution.

1. ``finale_int_minimum``: 18/150 (168) without sustain INT, 18/120 (138) with it, one reading
   for the equipment search (warrior_loadout_search, which builds the same key), the readiness
   (finale_missing) and the swap (finale_rank).
2. casting_stat_drain ``reserve``: while the finale is prepared, three Restore Intelligence and
   two Restore Constitution carried -- the retention, the Home take and the regular shop's top-up
   of the reserve, wanted and never a departure leaf.

DECLARED CONSTRUCTED: the catalog items (one light, rings with the flags each case names), the
evaluator's metrics, the search's figures, and the Home's Restore Constitution stack.  RECORDED:
n1-e life-013's board 5216423 (fixture finale-leave-n1e-013-1217): the Magic-Eater on 100F with
one Restore Intelligence and no Restore Constitution in the pack.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import unittest

from hengbot import angband_finale, casting_stat_drain
from hengbot import equipment_optimizer as optimizer
from hengbot.equipment_optimizer import (
    FINALE_REQUIRED_RESISTANCES, SLOT_MAIN_RING,
    EvaluatedLoadout, FinaleReading, Loadout, LoadoutMetrics, OwnedEquipment, finale_missing,
    optimize_loadout,
)
from hengbot.model import (
    SV_POTION_RESTORE_CON, SV_POTION_RESTORE_INT, TVAL_POTION, InventoryItem, parse_snapshot,
)
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support import finale_416
from tests.support.recorded import EDIT

TR_INT, TR_TELEPATHY, TR_RES_CURSE, TR_RES_BLIND, TR_SUST_INT = 1, 79, 148, 56, 33
GATES = frozenset({TR_RES_CURSE, TR_TELEPATHY, TR_RES_BLIND}) | FINALE_REQUIRED_RESISTANCES


def gear(item_id, flags=(), tval=45, pval=0):
    item = InventoryItem(slot=item_id, name=item_id, count=1, tval=tval, sval=1, aware=True,
                         known=True, fully_known=True, is_equipment=True, pval=pval,
                         known_flags=frozenset(flags))
    return OwnedEquipment(item_id, item, "home")


def metrics(*, intelligence, success, hp=1150, speed=135, constitution=218):
    return LoadoutMetrics(expected_dps=10, survival_turns=10, combat_margin=10,
                          player_speed=speed, finale_power_success=success,
                          finale_reading=FinaleReading(hp, intelligence, constitution))


class FinaleIntLineTest(unittest.TestCase):
    def setUp(self):
        self.light = gear("light", tval=39)

    def entry(self, ring, score):
        return EvaluatedLoadout(Loadout((("light", self.light), (SLOT_MAIN_RING, ring)), "empty"),
                                score)

    def test_the_line_reads_sustain_int(self):
        """18/130 (148): missing 18/150 without sustain INT, met with it; 18/150 (168) met
        without (main: 18/120 met by both, the gate named finale_int_18/120)."""
        plain = self.entry(gear("plain", GATES), metrics(intelligence=148, success=88))
        self.assertEqual(finale_missing(plain), (optimizer.FINALE_INT_GATE,))
        self.assertEqual(optimizer.FINALE_INT_GATE, "finale_int_18/150")
        sustained = self.entry(gear("sustained", GATES | {TR_SUST_INT}),
                               metrics(intelligence=148, success=88))
        self.assertEqual(finale_missing(sustained), ())
        low = self.entry(gear("low", GATES | {TR_SUST_INT}), metrics(intelligence=137, success=85))
        self.assertEqual(finale_missing(low), (optimizer.FINALE_INT_GATE_SUSTAINED,))
        clever = self.entry(gear("clever", GATES), metrics(intelligence=168, success=94))
        self.assertEqual(finale_missing(clever), ())

    def test_the_swap_takes_the_sustained_set(self):
        """Of two otherwise ready sets at 18/130 and 18/140, the one with sustain INT is the only
        ready one and is chosen though the other has the higher INT."""
        sustained = gear("sustained", GATES | {TR_SUST_INT})
        sharper = gear("sharper", GATES)
        scores = {"sustained": metrics(intelligence=148, success=88),
                  "sharper": metrics(intelligence=158, success=91)}
        for rings in ((sustained, sharper), (sharper, sustained)):
            with self.subTest(first=rings[0].id):
                result = optimize_loadout(
                    (self.light, *rings), lambda loadout: scores[loadout.item_at(SLOT_MAIN_RING).id],
                    depth=1, finale=True,
                    candidate_loadouts=tuple(self.entry(ring, None).loadout for ring in rings))
                self.assertEqual(result.best.loadout.item_at(SLOT_MAIN_RING).id, "sustained")

    def test_the_search_reads_the_same_line(self):
        """warrior_loadout_search: the INT ring (+3: 18/150) and the sustain ring (18/120 with it)
        each meet the gate alone; a plain ring at 18/120 does not.  The search keeps the sustain
        flag (``relevant``) so its key is the swap's."""
        from hengbot.warrior_loadout_search import FinaleFigures, finale_exhaustive_search
        figures = FinaleFigures(
            base_speed=135, intrinsic_flags=frozenset(),
            intelligence=lambda bonus: 138 + 10 * bonus,
            constitution=lambda bonus: 218, max_hp=lambda bonus: 1150,
            power_success=lambda bonus, flags: 85 + 3 * bonus)
        light = gear("light", GATES, tval=39)
        sustain = gear("sustain", {TR_SUST_INT})
        found = finale_exhaustive_search((light, sustain), figures, require_light=True)
        self.assertTrue(found.complete)
        self.assertIn(TR_SUST_INT, found.loadouts[0].flags)
        self.assertIs(figures.rank_key(0, 0, 0, found.loadouts[0].flags)[0], True)
        self.assertIs(figures.rank_key(0, 0, 0, light.flags)[0], False)
        self.assertIs(figures.rank_key(0, 3, 0, light.flags)[0], True)


class FinaleRestoreCarryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = finale_416.boards("finale-leave-n1e-013-1217.jsonl.gz")[0]
        monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.board = parse_snapshot(copy.deepcopy(raw), monrace)

    def potion(self, sval, count):
        return InventoryItem(slot="z", name="restore", count=count, tval=TVAL_POTION, sval=sval,
                             aware=True, known=True)

    def test_the_finale_carry(self):
        """On 100F (preparing): three Restore Intelligence (one carried: two more wanted) and two
        Restore Constitution (none carried: a Home stack of five gives two)."""
        board = self.board
        self.assertTrue(angband_finale.preparing(board))
        carried = next(item for item in board.inventory
                       if (item.tval, item.sval) == (TVAL_POTION, SV_POTION_RESTORE_INT))
        self.assertEqual(carried.count, 1)
        self.assertEqual(casting_stat_drain.reserve(board, SV_POTION_RESTORE_INT), 3)
        self.assertEqual(casting_stat_drain.reserve(board, SV_POTION_RESTORE_CON), 2)
        self.assertEqual(casting_stat_drain.reserve_shortage(board, carried), 2)
        home_con = self.potion(SV_POTION_RESTORE_CON, 5)
        self.assertEqual(casting_stat_drain.home_missing(None, board, home_con), 2)
        self.assertEqual(casting_stat_drain.retained_count(board, self.potion(SV_POTION_RESTORE_CON, 4)), 2)

    def test_before_the_finale_the_reserve_is_unchanged(self):
        """Not preparing: the Magic-Eater's two Restore Intelligence, no Restore Constitution."""
        from unittest import mock
        with mock.patch.object(angband_finale, "preparing", return_value=False):
            self.assertEqual(casting_stat_drain.reserve(self.board, SV_POTION_RESTORE_INT), 2)
            self.assertEqual(casting_stat_drain.reserve(self.board, SV_POTION_RESTORE_CON), 0)
            self.assertEqual(casting_stat_drain.home_missing(
                None, self.board, self.potion(SV_POTION_RESTORE_CON, 5)), 0)


if __name__ == "__main__":
    unittest.main()
