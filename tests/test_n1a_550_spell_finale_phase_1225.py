"""The Mana Storm finale's preparation phase runs end to end on n1-a life-550's town.

Coordinator 2026-12-25 (n1a-550-spell-finale-prep-1225, part 2): the SPELL style's phase is the
DEVICE's (finale_prep: home, check, tidy, supplies, loadout, swap, recall) with its own rows
(spell_finale), carry, book and gates; the ammunition step is the Magic-Eater's alone (owner
2026-11-23), the food step a MANA race's.

Recorded: tests/fixtures/n1a-550-spell-finale-1225 (the town arrival of 2026-12-25 05:15:17); the
searches are the policy's own.

DECLARED CONSTRUCTED: the ``mana_storm_casts`` row forced ready (``MIN_CASTS_PER_MP`` patched to the
owned set's 4: no owned gear casts 6 at the recorded proficiency), the carry's kinds filled at the
Home, the Home cut to leave room, the pack without the stacks the tidy deposits, then with the
carry, the target set worn (the board and the catalogue), and a 95F board of the expedition.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import unittest
from dataclasses import replace
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import mock

from hengbot import (angband_cap, angband_finale, finale_descent, finale_hold, finale_prep,
                     finale_style, mana_storm, spell_finale)
from hengbot.equipment_optimizer import ABILITY_FLAG
from hengbot.home_cap import HOME_CAPACITY
from hengbot.model import AbilitySources, DUNGEON_ANGBAND, InventoryItem
from hengbot.speed_valuation import loadout_speed
from test_n1a_550_spell_finale_gear_1225_recorded import finale_search, played

SLOTS = "abcdefghijklmnopqrstuvw"


def stack(kind, count, slot="a"):
    return InventoryItem(slot=slot, name=f"finale {kind}", count=count, tval=kind[0], sval=kind[1],
                         weight=4, aware=True, known=True)


class SpellFinalePhase1225Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = TemporaryDirectory()
        cls.policy, cls.board, _answers, cls.catalog, cls.inputs = played(cls.scratch.name)
        cls.best = angband_finale.owned_set(cls.policy)

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def setUp(self):
        self.enterContext(mock.patch.object(
            finale_style, "ACTIVE_STYLES", frozenset({finale_style.DEVICE, finale_style.SPELL})))
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.town = copy.deepcopy(self.policy)
        angband_finale.memory(self.town).owned_best = self.best

    def forced(self):
        self.enterContext(mock.patch.object(mana_storm, "MIN_CASTS_PER_MP", 4))

    def supplied(self):
        """The Home with every kind of the carry, and room for the tidy's deposits."""
        targets = angband_finale.phase_targets(self.town, self.board)
        home = [item for item in self.town._home_knowledge_items
                if (item.tval, item.sval) not in targets and not item.is_equipment]
        gear = [item for item in self.town._home_knowledge_items if item.is_equipment]
        home = (gear + home)[:HOME_CAPACITY - len(targets) - 12]
        home += [stack(kind, min(count, 99)) for kind, count in targets.items() if count]
        self.town._home_knowledge_items = tuple(home)
        return targets

    def test_the_recorded_town_does_not_start_and_is_not_held(self):
        """As recorded (the casts row unmet): no step, no Black Market hold; the 95F goes on."""
        self.assertTrue(angband_finale.preparing(self.board))
        angband_finale.observe(self.town, self.board)
        self.assertIn(mana_storm.CASTS_GATE, finale_hold.short_rows(self.town))
        self.assertFalse(angband_finale.supplied(self.town))
        self.assertEqual(finale_prep.phase(self.town).step, finale_prep.IDLE)
        self.assertFalse(finale_hold.black_market_due(self.town, self.board))
        self.assertLessEqual(angband_cap.cap(DUNGEON_ANGBAND, self.town), 95)

    def test_every_supply_owned_still_waits_for_the_casts(self):
        self.supplied()
        angband_finale.observe(self.town, self.board)
        self.assertEqual(finale_hold.short_rows(self.town), [mana_storm.CASTS_GATE])
        self.assertEqual(finale_prep.phase(self.town).step, finale_prep.IDLE)
        self.assertFalse(finale_hold.black_market_due(self.town, self.board))

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the recorded town with the casts row forced, the carry owned then carried, the target worn
    def test_the_phase_runs_to_the_recall(self):
        self.forced()
        targets = self.supplied()
        self.assertEqual(targets[spell_finale.BOOK_KIND], 1)
        self.assertEqual(targets[angband_finale.RESTORE_MANA], 72)
        town, held = self.town, finale_prep.phase(self.town)
        angband_finale.observe(town, self.board)
        self.assertEqual(held.step, finale_prep.CHECK, held.log)
        preparation = finale_search(town, self.board, self.catalog, self.inputs)
        town._angband_finale_feasibility = preparation
        finale_prep.check_done(town, self.board)
        # No ammunition step: the deposit is the Magic-Eater's; the pack's room first.
        self.assertEqual((held.step, held.log[-1][2]), (finale_prep.TIDY, "no-ammo-step"), held.log)
        released = {item.slot for item in finale_prep.releases(town, self.board)}
        roomy = replace(self.board, inventory=[
            item for item in self.board.inventory if item.slot not in released])
        angband_finale.observe(town, roomy)
        self.assertEqual(held.step, finale_prep.SUPPLIES, held.log)
        self.assertIsNotNone(finale_prep._short_stack(town, roomy)[1])
        kept = [item for item in roomy.inventory if (item.tval, item.sval) not in targets]
        carried = replace(roomy, inventory=kept + [
            stack(kind, count, slot) for slot, (kind, count) in
            zip(reversed(SLOTS), targets.items()) if count])
        town._home_knowledge_items = tuple(
            item for item in town._home_knowledge_items
            if (item.tval, item.sval) not in angband_finale.home_kept(carried))
        angband_finale.observe(town, carried)
        # An Amberite eats no charges: no food step.
        self.assertEqual(held.step, finale_prep.LOADOUT, held.log)
        self.assertTrue(finale_prep.dedicated_order(town))
        finale_prep.fix_target(town, carried, preparation)
        self.assertEqual(held.step, finale_prep.SWAP, held.log)
        angband_finale.observe(town, carried)
        self.assertEqual(held.step, finale_prep.SWAP, "the everyday set is worn")
        worn = self.worn(carried)
        self.assertEqual(spell_finale.board_missing(town, worn), [])
        angband_finale.observe(town, worn)
        self.assertEqual(held.step, finale_prep.RECALL, held.log)
        self.assertTrue(angband_finale.lifted(town))
        self.assertIsNone(angband_cap.cap(DUNGEON_ANGBAND, town))  # no cap: 99F and 100F open
        down = replace(worn, town_flag=False, floor_key=(DUNGEON_ANGBAND, 95, 0))
        angband_finale.observe(town, down)
        self.assertEqual(held.step, finale_prep.DONE)
        self.assertTrue(finale_descent.applies(town, down))

    def worn(self, board):
        """The target set worn: the equipment, its abilities, stats and speed, the catalogue."""
        loadout, metrics = self.best.loadout, self.best.metrics
        self.town._equipment_catalog = SimpleNamespace(
            items=tuple(replace(owned, origin="equipped") for _slot, owned in loadout.slots),
            home_scan_complete=True)
        flags = loadout.flags
        names = {**ABILITY_FLAG, "resist_curse": 148, "resist_blind": 56}
        sources = {name: found - {"equipment"} for name, found in
                   dict(board.player.ability_sources).items()}
        sources = {name: found for name, found in sources.items() if found}
        for name, flag in names.items():
            if flag in flags:
                sources[name] = frozenset(sources.get(name, frozenset()) | {"equipment"})
        stats = list(board.player.stat_use)
        stats[1], stats[4] = metrics.finale_reading.intelligence, metrics.finale_reading.constitution
        player = replace(board.player, ability_sources=AbilitySources(sources),
                         abilities=frozenset(sources), stat_use=tuple(stats),
                         speed=loadout_speed(metrics))
        return replace(board, player=player, equipment=[
            replace(owned.item, slot=slot) for slot, owned in loadout.slots])


if __name__ == "__main__":
    unittest.main()
