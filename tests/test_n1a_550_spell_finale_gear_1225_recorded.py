"""The Mana Storm finale's equipment is judged on the owned gear, by its own gates.

Coordinator 2026-12-25 (n1a-550-spell-finale-prep-1225), after the owner's 2026-12-25 「装備がまったく
最適でないことも調査対象」: n1-a life-550 (Amberite Chaos Warrior Lv50, recall depth 95) reported
``equipment_owned:spell_int_18/170`` judged on the worn gear (INT 18/150, 330 MP, 3 casts, 35%
failure) with INT pieces lying at the Home: no search asked for the SPELL style's gates.  The
finale's one search (warrior_optimization ``finale=True``) now asks them for a SPELL character.

Recorded: tests/fixtures/n1a-550-spell-finale-1225 (the town arrival of 2026-12-25 05:15:17,
tests/extract_n1a_550_spell_finale_1225_fixture.py), its first rows replayed to the visit's search.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import (angband_finale, item_need, loadout_memory, loadout_worker, mana_storm,
                     spell_finale)
from hengbot.equipment_optimizer import finale_missing
from hengbot.model import DUNGEON_ANGBAND
from hengbot.speed_valuation import loadout_speed
from hengbot.warrior_optimization import prepare_warrior_optimization
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-spell-finale-1225"


def played(scratch):
    """(policy, the searched board, [(recorded (key, reason), replayed)], the search's inputs)."""
    policy, _journal, steps = load(FIXTURE, Path(scratch))
    answers = []
    for recorded, supply in steps:
        with contextlib.redirect_stdout(io.StringIO()):
            key = policy.choose_key(supply())
        answers.append(((recorded["key"], recorded["reason"]), (key, policy.last_reason)))
        if key:
            policy.confirm_key_posted(key)
    _sequence, board, _signature, catalog, inputs, _order, _lifted = policy._equipment_shelf_search
    return policy, board, answers, catalog, inputs


def finale_search(policy, board, catalog, inputs):
    return prepare_warrior_optimization(
        board, catalog, policy._monrace_knowledge,
        **{**inputs, "loadout_report_path": None}, finale=True, cap_lifted=True)


def search_parts(board, items, knowledge, inputs) -> dict:
    """The memory key's inputs of one search; the search itself is stopped at the memory's read."""
    class KeyRead(Exception):
        pass

    class KeyOnly(loadout_memory.SearchMemory):
        def exact(self, key, parts, mode, items):
            self.parts = dict(parts)
            raise KeyRead

    memory = KeyOnly(Path("unread"))
    with contextlib.suppress(KeyRead):
        prepare_warrior_optimization(
            board, items, knowledge,
            **{**inputs, "loadout_report_path": None, "search_memory": memory})
    return memory.parts


class SpellFinaleGear1225Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = TemporaryDirectory()
        cls.policy, cls.board, cls.answers, cls.catalog, cls.inputs = played(cls.scratch.name)

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def test_the_rows_as_recorded(self):
        for recorded, replayed in self.answers:
            self.assertEqual(replayed, recorded)

    def test_the_visit_searches_the_owned_gear(self):
        """The visit's own read-only search (angband_finale ``owned_report_due``) kept its set."""
        self.assertIsNotNone(angband_finale.owned_set(self.policy))
        report = spell_finale.readiness(self.policy, self.board)
        self.assertEqual(report["equipment_owned"]["judged"], "owned-search")
        # The worn board as recorded, the owned set short of nothing.
        self.assertIn(mana_storm.INT_LINE_LABEL, report["equipment_worn"]["missing"])
        self.assertEqual(report["equipment_owned"]["missing"], [])

    def test_the_owned_set_meets_the_int_line_and_every_gear_gate(self):
        best = angband_finale.owned_set(self.policy)
        self.assertEqual(finale_missing(best), ())
        self.assertEqual(best.metrics.finale_reading.intelligence, 238)  # 18/220
        self.assertGreaterEqual(loadout_speed(best.metrics), 135)
        figures = spell_finale.set_figures(self.policy, self.board, best)
        self.assertEqual((figures.max_mp, figures.cost, figures.casts, figures.fail),
                         (420, 92, 4, 10))
        self.assertEqual((figures.target, figures.carry), (36, 72))

    def test_the_ordinary_search_reads_no_storm(self):
        """Only the finale's search carries the storm's inputs: the exploration's order is as it was."""
        ordinary = prepare_warrior_optimization(
            self.board, self.catalog, self.policy._monrace_knowledge,
            **{**self.inputs, "loadout_report_path": None})
        reading = ordinary.result.best.metrics.finale_reading
        self.assertIsNone(reading.intelligence)
        self.assertIsNone(reading.spell_casts)
        self.assertIsNone(ordinary.result.best.metrics.finale_power_success)

    def test_the_sets_home_pieces_are_kept_from_every_sale(self):
        """item_need ``keep_reason``, which the sales, the destructions and the fund ask: the eight
        pieces of the set lying at the Home (three are no named artifact, so nothing else is sure to
        hold them), and no other piece by this reason."""
        best = angband_finale.owned_set(self.policy)
        pieces = [owned.item for _slot, owned in best.loadout.slots if owned.origin == "home"]
        self.assertEqual(len(pieces), 8)
        for item in pieces:
            self.assertEqual(spell_finale.gear_keep_reason(self.policy, self.board, item),
                             "spell-finale-gear", item.name)
            self.assertIsNotNone(item_need.keep_reason(self.policy, self.board, item), item.name)
        kept = [item for item in self.policy._home_knowledge_items
                if spell_finale.gear_keep_reason(self.policy, self.board, item)]
        self.assertEqual(sorted(item.name for item in kept), sorted(item.name for item in pieces))

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the recorded town board read as a 95F board, which composes the worker's jobs
    def test_the_dungeons_worker_answers_the_towns_search(self):
        """The background worker's finale job (loadout_worker ``compose_jobs``, the DEVICE's) has the
        key of the town's own finale search, so its answer is remembered for the town."""
        down = replace(self.board, town_flag=False, floor_key=(DUNGEON_ANGBAND, 95, 0))
        jobs = {job["mode"]: job for job in loadout_worker.compose_jobs(self.policy, down)}
        self.assertIn("finale", jobs, loadout_worker.COMPOSE_SKIPS)
        job = jobs["finale"]
        self.assertEqual(
            search_parts(job["snapshot"], job["items"], job["knowledge"], job["inputs"]),
            search_parts(self.board, self.catalog, self.policy._monrace_knowledge,
                         {**self.inputs, "finale": True, "cap_lifted": True}))


if __name__ == "__main__":
    unittest.main()
