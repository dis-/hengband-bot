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
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import angband_finale, mana_storm, spell_finale
from hengbot.equipment_optimizer import finale_missing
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
        # The worn board as recorded, the owned set short of the casts alone.
        self.assertIn(mana_storm.INT_LINE_LABEL, report["equipment_worn"]["missing"])
        self.assertEqual(report["equipment_owned"]["missing"], [mana_storm.CASTS_GATE])

    def test_the_owned_set_meets_the_int_line_and_every_gear_gate(self):
        best = angband_finale.owned_set(self.policy)
        self.assertEqual(finale_missing(best), (mana_storm.CASTS_GATE,))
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


if __name__ == "__main__":
    unittest.main()
