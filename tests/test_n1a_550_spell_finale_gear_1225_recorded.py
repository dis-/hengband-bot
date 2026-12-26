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
import lzma
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import (angband_finale, best_case_gear, caster_mana, item_need, loadout_memory,
                     loadout_worker, mana_storm, spell_finale, warrior_optimization)
from hengbot.equipment_optimizer import finale_missing
from hengbot.model import DUNGEON_ANGBAND
from hengbot.speed_valuation import loadout_speed
from hengbot.warrior_optimization import prepare_warrior_optimization
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-spell-finale-1225"
# The set's six pieces lying at the Home, by the start of their names.
HOME_PIECES = ("★革グローブ『カンミスリム』", "王者の加護の指輪", "蝙蝠のクローク",
               "★ものまねの始祖ゴゴのペンダント", "★イシルドゥアのフル・プレート・メイル", "★八咫鏡")


def adopt_memory(policy, scratch) -> Path:
    """The background search's answer for this board (loadout_worker ``run_job`` on the job
    ``compose_jobs`` made of it, 2026-12-25) as the policy's memory file."""
    path = Path(scratch) / loadout_memory.MEMORY_FILE
    path.write_bytes(lzma.decompress((FIXTURE / "remembered-finale.xz").read_bytes()))
    policy._loadout_memory_path = path
    return path


def played(scratch):
    """(policy, the searched board, [(recorded (key, reason), replayed)], the search's inputs, the
    finale searches the town ran)."""
    policy, _journal, steps = load(FIXTURE, Path(scratch))
    path = adopt_memory(policy, scratch)
    # The entry names the build that remembered it; the replay reads it as that build.
    code = loadout_memory.read_entries(path)[-1].parts["code"]
    answers, searches, seeds = [], [], warrior_optimization.finale_seed_loadouts

    def counted(*args, **kwargs):
        searches.append(policy._decision_sequence)
        return seeds(*args, **kwargs)

    with mock.patch.object(loadout_memory, "CODE_DIGEST", code), \
            mock.patch.object(warrior_optimization, "finale_seed_loadouts", counted):
        for recorded, supply in steps:
            with contextlib.redirect_stdout(io.StringIO()):
                key = policy.choose_key(supply())
            answers.append(((recorded["key"], recorded["reason"]), (key, policy.last_reason)))
            if key:
                policy.confirm_key_posted(key)
    _sequence, board, _signature, catalog, inputs, _order, _lifted = policy._equipment_shelf_search
    return policy, board, answers, catalog, inputs, searches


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
        (cls.policy, cls.board, cls.answers, cls.catalog, cls.inputs,
         cls.searches) = played(cls.scratch.name)

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def test_the_rows_as_recorded(self):
        for recorded, replayed in self.answers:
            self.assertEqual(replayed, recorded)

    def test_the_town_reads_the_background_searchs_answer(self):
        """The one reader of the played finales (finale_owned_answer, owner 2026-12-17: computed in
        the background, remembered): the visit judges the owned set and searches nothing for it."""
        self.assertEqual(self.searches, [])
        report = spell_finale.readiness(self.policy, self.board)["equipment_owned"]
        self.assertEqual((report["judged"], report["missing"]), ("owned-search", []))
        self.assertIn(report["source"], ("exact", "newest"))
        # The worn board as recorded: short of the INT line.
        self.assertIn(mana_storm.INT_LINE_LABEL,
                      spell_finale.board_missing(self.policy, self.board))

    def test_the_owned_set_meets_every_row_as_the_game_counts_it(self):
        best = angband_finale.owned_set(self.policy)
        self.assertEqual(finale_missing(best), ())
        # The rank's gates and the figures with its gloves and armour weight agree: the search leaves
        # out gloves that take a quarter of the MP (it chose ドラゴン・グローブ: 322 MP, 3 casts).
        self.assertEqual(spell_finale.set_gates(self.policy, self.board, best), set())
        self.assertGreaterEqual(best.metrics.finale_reading.intelligence, mana_storm.INT_LINE)
        self.assertGreaterEqual(loadout_speed(best.metrics), 135)
        figures = spell_finale.set_figures(self.policy, self.board, best)
        self.assertEqual((figures.max_mp, figures.cost, figures.casts, figures.fail),
                         (430, 92, 4, 10))
        self.assertEqual((figures.target, figures.carry), (36, 72))

    def test_the_gloves_that_take_the_casts_are_left_out(self):
        left_out = mana_storm.cumbering_glove_ids(self.catalog, mana_storm.StormInputs(50, 118, 0))
        names = {owned.item.name.split(" ")[0]: owned.id in left_out for owned in self.catalog
                 if owned.item.tval == caster_mana.TVAL_GLOVES}
        self.assertTrue(names["ドラゴン・グローブ"], names)
        self.assertFalse(names["★革グローブ『カンミスリム』"], names)
        # At a proficiency whose cost leaves 4 casts with them on, they are candidates.
        self.assertEqual(mana_storm.cumbering_glove_ids(
            self.catalog, mana_storm.StormInputs(50, 118, 0, exp=1400)), frozenset())

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: an unread pair of gloves made of the recorded cast-cutting pair
    def test_an_unread_pair_is_not_judged_against_gloves_the_finale_leaves_out(self):
        """best_case_gear ``finale_frontier`` leaves out what the finale's search leaves out
        (warrior_optimization ``finale_left_out_ids``, coordinator 2026-12-26): a best case that
        casts is not dominated by ドラゴン・グローブ, which no finale set can wear."""
        cutting = next(owned for owned in self.catalog if owned.item.name.startswith("ドラゴン・グローブ"))
        dexterity = min(caster_mana.GLOVE_EXEMPT_PVAL_FLAGS)
        unread = replace(cutting, id="home:unread~0", item=replace(
            cutting.item, name="unread gloves", ac=0, to_a=0, pval=2, fully_known=True,
            known_flags=frozenset({dexterity})))
        job = {"snapshot": self.board, "items": (cutting, unread), "inputs": self.inputs}
        left_out = warrior_optimization.finale_left_out_ids(
            self.board, job["items"], self.inputs["calibration"], self.inputs["storm_cost"])
        self.assertEqual(left_out, {cutting.id})
        self.assertEqual(best_case_gear.finale_frontier(job, job["items"]), {unread.id})
        # Without the shared answer the pair the finale never wears stood over it (sold unread).
        with mock.patch.object(warrior_optimization, "finale_left_out_ids", lambda *_args: frozenset()):
            self.assertEqual(best_case_gear.finale_frontier(job, job["items"]), {cutting.id})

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
        """item_need ``keep_reason``, which the sales, the destructions and the fund ask: the
        six pieces of the set lying at the Home (two are no named artifact, so nothing else is sure to
        hold them), and no other piece by this reason."""
        best = angband_finale.owned_set(self.policy)
        pieces = [owned.item for _slot, owned in best.loadout.slots if owned.origin == "home"]
        self.assertEqual(len(pieces), len(HOME_PIECES))
        for start in HOME_PIECES:
            self.assertTrue(any(item.name.startswith(start) for item in pieces), start)
        for item in pieces:
            self.assertEqual(spell_finale.gear_keep_reason(self.policy, self.board, item),
                             "spell-finale-gear", item.name)
            self.assertIsNotNone(item_need.keep_reason(self.policy, self.board, item), item.name)
        kept = [item for item in self.policy._home_knowledge_items
                if spell_finale.gear_keep_reason(self.policy, self.board, item)]
        # Two equal rings of protection are owned: equal pieces are kept alike.
        self.assertEqual({item.name for item in kept}, {item.name for item in pieces})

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
