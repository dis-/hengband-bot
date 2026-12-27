"""The Mana Storm finale does not lift while a drain lowers INT's or CON's table index, and carries
their Restore potions (supervisor 2026-12-27, n1a-finale-drained-stat-1227).

n1-a life-550 (Amberite Chaos Warrior Lv50) stood in town after Angband 99F with INT 243 of 248 and
WIS below its maximum: the finale's rows read the failure and the casts of the board as it is, no row
read a drain, and the pack carried no Restore potion on purpose (the reserve was the Magic-Eater's).

Recorded: the board of row 9 of tests/fixtures/n1a-550-dump-loop-1227, its policy, store pages and
Home list (test_n1a_550_dump_loop_1227_recorded), decided by the public ``choose_key`` through the CLI
driver.  INT 243 and 248 share the index 37 (player-basic-statistics.cpp ``update_index_status``).

DECLARED CONSTRUCTED: the lowered INT (232: index 36) and CON; the preparation phase put back to its
start; the Alchemist's page (it was not shown in the visit) with or without the Restore potions at the
435 gold of the life's earlier page; a drunk Restore potion returns the stat to the undrained value.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import json
import re
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import (
    angband_finale, angband_finale_battle, casting_stat_drain, finale_prep, finale_teleport_tour,
    spell_finale, warrior_optimization,
)
from hengbot.model import (
    RESTORE_POTION_SVAL_BY_STAT, STORE_ALCHEMIST, SV_POTION_RESTORE_CON, SV_POTION_RESTORE_INT,
    TVAL_POTION, InventoryItem, parse_snapshot,
)
from test_n1a_550_dump_loop_1227_recorded import (
    CAPS, REFUSED_ROW, REPEATED_ROW, SHOWN, Visit, replay,
)

LOWERED_INT = 232
STAT_BY_SVAL = {sval: stat for stat, sval in RESTORE_POTION_SVAL_BY_STAT.items()}


class RestoringVisit(Visit):
    """The recorded visit whose drunk Restore potions restore their stat."""

    def reply(self, key):
        drunk = re.fullmatch(r"q([a-zA-Z])", key)
        potion = self._pack_item(copy.deepcopy(self.raw), drunk.group(1)) if drunk else None
        following = super().reply(key)
        if potion and potion["tval"] == TVAL_POTION and potion.get("sval") in STAT_BY_SVAL:
            stat = following["player"]["stats"][STAT_BY_SVAL[potion["sval"]]]
            stat["use"], stat["drained"] = stat["top"], False
            self.events.append(("restore", STAT_BY_SVAL[potion["sval"]]))
        return following


def alchemist(stats):
    """The Alchemist's page with one Restore potion row for each of ``stats``."""
    template = next(item for item in SHOWN["pages"]["6"]["items"] if item["tval"] == TVAL_POTION)
    wares = [dict(copy.deepcopy(template), tval=TVAL_POTION, sval=RESTORE_POTION_SVAL_BY_STAT[stat],
                  name=f"{stat} restore", price=435, count=3, letter=letter)
             for letter, stat in zip("abcdef", stats)]
    return dict(copy.deepcopy(SHOWN["pages"]["5"]), store_type=STORE_ALCHEMIST, page_top=0,
                items=wares, stock_num=len(wares))


class FinaleDrainedStatTest(unittest.TestCase):
    def setUp(self):
        holder = TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(holder.cleanup)
        self.root = Path(holder.name)
        for name, value in CAPS:
            patcher = mock.patch.object(warrior_optimization, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.policy, self.driver, self.journal, _rows, _board = replay(self.root, REPEATED_ROW)
        self.raw = json.loads(self.journal[REPEATED_ROW]["line"])

    # DECLARED CONSTRUCTED: row 9's board with one stat's drain lowered
    def board(self, **uses):
        raw = copy.deepcopy(self.raw)
        for stat, use in uses.items():
            raw["player"]["stats"][{"intelligence": "int", "constitution": "con"}[stat]].update(
                use=use, drained=True)
        return raw, parse_snapshot(copy.deepcopy(raw), self.policy._monrace_knowledge)

    def visit(self, raw, stock):
        finale_prep._reset(finale_prep.phase(self.policy))
        character = next(json.loads(line) for line in self.journal[REFUSED_ROW]["inputs"]
                         if "character" in json.loads(line))
        pages = dict(copy.deepcopy(SHOWN["pages"]), **{str(STORE_ALCHEMIST): alchemist(stock)})
        return RestoringVisit(
            self.policy, raw, pages=pages, shelf=SHOWN["home"]["knowledge"]["items"],
            home_answer=SHOWN["home"], driver=self.driver, scratch=self.root, known=SHOWN["known"],
            character=character)

    def unowned(self):
        return angband_finale.unowned(angband_finale.memory(self.policy).report)

    def test_a_drain_inside_the_index_or_of_wisdom_holds_nothing(self):
        _raw, board = self.board()
        self.assertEqual(board.player.drained_stats, ("int", "wis"))
        rows = spell_finale.spell_rows(self.policy, board)
        self.assertEqual(rows["int_undrained"], {"measured": 37, "required": 37, "ready": True})
        self.assertEqual(rows["con_undrained"], {"ready": True})
        self.assertFalse([name for name in rows if "wis" in name])
        self.assertEqual(finale_teleport_tour._stat_shortages(self.policy, board), {})
        visit = self.visit(self.raw, ())
        visit.step()
        self.assertNotEqual(finale_prep.phase(self.policy).step, finale_prep.IDLE)
        self.assertEqual(self.unowned(), [])

    def test_a_lowered_index_waits_for_the_potion_the_town_buys(self):
        raw, _board = self.board(intelligence=LOWERED_INT)
        visit = self.visit(raw, ("int",))
        for _ in range(60):
            visit.step()
            if finale_prep.phase(self.policy).step != finale_prep.IDLE:
                break
            self.assertFalse(finale_prep.phase(self.policy).lifted)
            self.assertIn("int_undrained", self.unowned())
        self.assertIn(("restore", "int"), visit.events)
        self.assertEqual(self.unowned(), [])
        self.assertNotEqual(finale_prep.phase(self.policy).step, finale_prep.IDLE)
        self.assertIn("wis", visit.board.player.drained_stats)

    def test_a_lowered_constitution_holds_too(self):
        _raw, board = self.board(constitution=237)
        self.assertEqual(spell_finale.spell_rows(self.policy, board)["con_undrained"],
                         {"measured": 36, "required": 37, "ready": False})

    def test_with_no_potion_here_the_other_towns_are_visited(self):
        raw, _board = self.board(intelligence=LOWERED_INT)
        visit = self.visit(raw, ())
        for _ in range(80):
            visit.step()
            if finale_teleport_tour.circuit(self.policy) is not None or not visit.rows[-1][0] \
                    or visit.rows[-1][1].startswith("town:blocked"):
                break
        circuit = finale_teleport_tour.circuit(self.policy)
        self.assertIsNotNone(circuit, visit.rows[-6:])
        self.assertEqual(circuit.blocking_categories, ("stat-restore:int",))
        self.assertEqual(finale_prep.phase(self.policy).step, finale_prep.IDLE)
        self.assertIsNone(self.policy._town_blocked_reason)

    def test_the_circuit_asks_the_alchemist_alone_at_the_potions_price(self):
        self.assertEqual(finale_teleport_tour._suppliers("stat-restore:int"), (STORE_ALCHEMIST,))
        self.policy._observed_departure_prices.pop("stat-restore:int", None)
        price = self.policy._baseitem_costs[(TVAL_POTION, SV_POTION_RESTORE_INT)]
        self.assertGreater(price, 0)
        self.assertEqual(finale_teleport_tour._category_cost(self.policy, "stat-restore:int", 1), price)

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: a Home row of Restore Constitution made for the reserve's reader
    def test_the_finale_carries_the_restore_potions(self):
        _raw, board = self.board()
        reserve = {sval: casting_stat_drain.reserve(board, sval) for sval in STAT_BY_SVAL}
        self.assertEqual({sval: count for sval, count in reserve.items() if count},
                         {SV_POTION_RESTORE_INT: 3, SV_POTION_RESTORE_CON: 2})
        home = InventoryItem(slot="z", name="耐久力復活の薬", count=11, tval=TVAL_POTION,
                             sval=SV_POTION_RESTORE_CON, aware=True, known=True)
        self.assertEqual(casting_stat_drain.home_missing(self.policy, board, home), 2)
        with mock.patch.object(angband_finale, "preparing", return_value=False):
            self.assertEqual(casting_stat_drain.reserve(board, SV_POTION_RESTORE_INT), 0)

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: row 9's pack with one Restore Intelligence
    def test_the_battle_drinks_it_once_the_index_is_lowered(self):
        raw = copy.deepcopy(self.raw)
        potion = copy.deepcopy(next(item for item in raw["inventory"] if item["tval"] == TVAL_POTION))
        potion.update(sval=SV_POTION_RESTORE_INT, name="知能復活の薬", count=1, slot="z")
        raw["inventory"].append(potion)
        for use, key in ((243, None), (LOWERED_INT, "qz")):
            raw["player"]["stats"]["int"]["use"] = use
            board = parse_snapshot(copy.deepcopy(raw), self.policy._monrace_knowledge)
            with self.subTest(use=use):
                self.assertEqual(angband_finale_battle._restore_potion(self.policy, board), key)


if __name__ == "__main__":
    unittest.main()
