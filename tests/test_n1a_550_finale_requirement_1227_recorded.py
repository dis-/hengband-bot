"""The finale's preparation counts its Restore Mana for one set, and a supply short is bought.

n1-a life-550 (Amberite Chaos Warrior Lv50, 2026-12-27 03:49:33-03:52:08, Angband recall depth 96F):
the owned set of the Mana Storm finale (430 MP, 4 casts at 10%) asks 72 Restore Mana and 99 were
owned, so the preparation began.  In its tidy step the ordinary identification read *Identify* on
the bow of that set (row 73); the bow's catalogue id changed, no answer named an owned set any more
(finale_owned_answer ``none``) and the plan became the worn ordinary set's (330 MP, 3 casts at 35%):
134.  The supplies step took the 99, found no more at Home and stopped as
``supplies:not-at-home:75-40``; the ordinary Home pass put the supplies back and the town stopped,
Angband's recall being refused for its depth.

Recorded: tests/fixtures/n1a-550-finale-requirement-1227
(tests/extract_n1a_550_finale_requirement_1227_fixture.py): the arrival policy, its rows 0-2 replayed,
and the recorded boards of rows 74 (the bow read, the ordinary set worn), 87 (the stop's) and 99.

DECLARED CONSTRUCTED: the visit's rows between are not replayed (their equipment searches end on a
wall-clock limit, so the ordinary set they choose differs from run to run); the catalogue takes the
read bow from row 74's board, and the preparation's step is set to the recorded one.  The refused
town's search runs (up to 30 s) without the visit's ordinary search beside it.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import mock

from hengbot import (
    angband_finale, finale_hold, finale_owned_answer, finale_prep, policy_equipment,
    spell_finale, warrior_optimization,
)
from hengbot.equipment_optimizer import current_loadout, equipment_identity
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import post

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-finale-requirement-1227"
REPLAYED = 3
READ_ROW, STOP_ROW, BLOCKED_ROW = 74, 87, 99
RESTORE_MANA = angband_finale.RESTORE_MANA


def bow_of(board):
    return next(item for item in board.equipment if item.slot == "bow")


def restore_mana_row(policy, board):
    return spell_finale.supply_rows(policy, board)["restore_mana"]


class FinaleRequirement1227Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        holder = TemporaryDirectory(ignore_cleanup_errors=True)
        cls.addClassCleanup(holder.cleanup)
        scratch = Path(holder.name)
        driver = cli_driver(scratch)
        cls.policy, cls.journal, steps = load(FIXTURE, scratch, driver=driver)
        for row, supply in steps[:REPLAYED]:
            board = supply()
            with contextlib.redirect_stdout(io.StringIO()):
                driver(cls.policy, board, cls.policy.choose_key(board))
            post(cls.policy, row["key"])
        cls.boards = {index: steps[index][1]() for index in (0, READ_ROW, STOP_ROW, BLOCKED_ROW)}
        cls.catalog = tuple(cls.policy._equipment_catalog.items)
        cls.best = angband_finale.owned_set(cls.policy)

    def setUp(self):
        policy = self.policy
        held, phase = copy.copy(angband_finale.memory(policy)), copy.copy(finale_prep.phase(policy))
        phase.log = []
        for name, value in ((angband_finale.MEMORY, held), (finale_prep.STATE, phase),
                            ("_angband_finale_feasibility", None)):
            patcher = mock.patch.object(policy, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        held.owned_best, self.held, self.phase = self.best, held, phase

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the catalogue piece takes row 74's recorded read bow
    def read_catalog(self):
        """The catalogue with the set's bow as row 74 shows it: read by *Identify*."""
        bow = bow_of(self.boards[READ_ROW])
        self.assertTrue(bow.fully_known)
        items = []
        for owned in self.catalog:
            if (owned.item.tval, owned.item.name) == (bow.tval, bow.name.replace("{射, .}", "{.}")):
                self.assertFalse(owned.item.fully_known)
                owned = replace(owned, item=bow, id=f"equipped:{equipment_identity(bow)}:0")
            items.append(owned)
        self.assertNotEqual([owned.id for owned in items], [owned.id for owned in self.catalog])
        return tuple(items)

    def answer(self, catalog, newest=None):
        with mock.patch.object(finale_owned_answer, "newest_finale_set", return_value=newest):
            finale_owned_answer.keep_visit_answer(
                self.policy, self.boards[READ_ROW], SimpleNamespace(result=None),
                SimpleNamespace(key="another key"), catalog)

    def test_the_recorded_visit_stopped_on_the_worn_sets_count(self):
        self.assertEqual(self.journal[73]["reason"], "identify:full-equipped")
        self.assertIn("finale-prep-stopped:supplies:not-at-home:75-40", self.journal[99]["reason"])
        board = self.boards[READ_ROW]
        self.assertEqual(restore_mana_row(self.policy, board)["required"], 72)
        with mock.patch.object(self.held, "owned_best", None):
            self.assertEqual(restore_mana_row(self.policy, board)["required"], 134)

    def test_a_piece_identified_since_is_the_same_piece(self):
        self.answer(self.read_catalog())
        self.assertEqual(self.held.owned_source, "kept")
        worn = dict(self.held.owned_best.loadout.slots)
        self.assertTrue(worn["bow"].item.fully_known)
        self.assertEqual({slot: owned.id for slot, owned in worn.items() if slot != "bow"},
                         {slot: owned.id for slot, owned in self.best.loadout.slots if slot != "bow"})
        self.assertEqual(restore_mana_row(self.policy, self.boards[READ_ROW])["required"], 72)

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the read bow with another enchantment
    def test_another_bow_is_not_the_piece(self):
        """Constructed: the read bow's enchantment differs, so the set's bow is gone."""
        catalog = tuple(
            replace(owned, item=replace(owned.item, to_h=owned.item.to_h + 1))
            if owned.item.tval == bow_of(self.boards[READ_ROW]).tval and owned.item.fully_known else owned
            for owned in self.read_catalog())
        self.answer(catalog)
        self.assertEqual((self.held.owned_source, self.held.owned_best), ("none", None))

    def test_the_running_preparation_keeps_the_set_its_check_chose(self):
        other = object()
        for step, expected in ((finale_prep.IDLE, "newest"), (finale_prep.TIDY, "kept")):
            with self.subTest(step=step):
                self.phase.step, self.held.owned_best = step, self.best
                self.answer(self.read_catalog(), newest=other)
                self.assertEqual(self.held.owned_source, expected)

    def supplies_step(self, best, board=None):
        """The supplies step on the stop's board, its Home census read and without Restore Mana."""
        policy, board = self.policy, board or self.boards[STOP_ROW]
        home = [item for item in policy._home_knowledge_items if (item.tval, item.sval) != RESTORE_MANA]
        self.held.owned_best = best
        self.phase.step, self.phase.lifted, self.phase.since = finale_prep.SUPPLIES, False, policy._decision_sequence
        self.phase.in_town = True
        for name, value in (("_home_knowledge_items", home), ("_home_knowledge_current", True)):
            patcher = mock.patch.object(policy, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        # Only the Restore Mana is asked: the other kinds the pack of the board lacks are the
        # Home's, whose errands are not this test's.
        patcher = mock.patch.object(angband_finale, "phase_targets", lambda policy, snapshot: {
            RESTORE_MANA: angband_finale.restore_mana_carry(policy, snapshot)})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.held.report = angband_finale.readiness(policy, board)
        return policy, board

    def test_a_buyable_supply_short_sends_the_phase_back_to_idle(self):
        policy, board = self.supplies_step(None)
        self.assertEqual(restore_mana_row(policy, board),
                         {"measured": 99, "required": 134, "ready": False})
        self.assertIsNone(finale_prep.town_key(policy, board))
        self.assertEqual((self.phase.step, self.phase.stopped), (finale_prep.IDLE, None))
        self.assertEqual(self.phase.log[-1][1:], (finale_prep.IDLE, "supplies:restore_mana"))

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: 60 of the 99 Restore Mana carried, none at Home
    def test_the_refused_town_then_goes_to_the_black_markets(self):
        recorded = self.boards[STOP_ROW]
        board = replace(recorded, inventory=[
            replace(item, count=60) if (item.tval, item.sval) == RESTORE_MANA else item
            for item in recorded.inventory])
        policy, board = self.supplies_step(self.best, board)
        self.assertEqual(restore_mana_row(policy, board),
                         {"measured": 60, "required": 72, "ready": False})
        self.assertTrue(finale_hold.applies(policy, board))
        self.assertIsNone(finale_prep.town_key(policy, board))
        with mock.patch.object(finale_hold, "_black_market_key", return_value="circuit") as circuit:
            self.assertEqual(finale_hold.town_key(policy, board), "circuit")
        self.assertEqual(circuit.call_args.args[2], ["restore_mana"])

    def test_the_home_steps_census_short_of_a_buyable_supply_too(self):
        policy, board = self.supplies_step(None)
        rows = copy.deepcopy(self.held.report)
        self.phase.step = finale_prep.HOME
        for row in (*rows["owned"].values(), *rows["spell"].values()):
            row["ready"] = True
        rows["owned"]["teleport"]["ready"] = False
        self.held.report = rows
        with mock.patch.object(finale_prep, "_home_current", return_value=True):
            finale_prep.observe(policy, board, rows)
            self.assertEqual((self.phase.step, self.phase.stopped), (finale_prep.IDLE, None))
            # A row no shop fills keeps the named stop.
            self.phase.step, self.phase.since = finale_prep.HOME, policy._decision_sequence
            rows["spell"]["mana_storm_casts"]["ready"] = False
            finale_prep.observe(policy, board, rows)
        self.assertEqual(self.phase.stopped, "home:supplies-not-owned")

    def test_a_refused_town_without_an_answer_searches_the_set(self):
        """The blocked board after a restart (constructed: no set kept, no remembered answer that
        still fits): the readiness judged the worn gear and the town stopped again."""
        policy = self.policy
        board = policy._with_cached_skill_exp(self.boards[BLOCKED_ROW])   # as choose_key fills it
        self.held.owned_best, self.held.owned_searched = None, False
        self.phase.step = finale_prep.IDLE
        search = policy_equipment.prepare_warrior_optimization

        def finale_only(*args, **kwargs):
            if not kwargs["finale"]:
                return warrior_optimization.WarriorOptimizationPreparation(
                    None, None, None, ("optimization-timeout",))
            return search(*args, **kwargs)

        with mock.patch.object(finale_owned_answer, "newest_finale_set", return_value=None), \
                mock.patch.object(policy_equipment, "prepare_warrior_optimization", finale_only), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(finale_hold.applies(policy, board))
            calibration = policy._validated_character_calibration(board)
            current = current_loadout(policy._equipment_catalog.items)
            candidates = policy._collect_equipment_candidates(board, None, calibration, current)
            policy._run_equipment_search(
                board, candidates, policy._equipment_optimizer_inputs(board, candidates, calibration))
        self.assertIsNotNone(self.held.owned_best)
        self.assertEqual(restore_mana_row(policy, board)["required"], 72)


if __name__ == "__main__":
    unittest.main()
