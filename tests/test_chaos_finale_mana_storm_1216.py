"""The Mana Storm finale's figures, the fourth book and the study (chaos-finale-mana-storm-1216, a).

Owner 2026-12-16: 「n1-a 混沌の戦士(カオス)は最終戦を魔力の嵐で戦う方が条件を満たしやすいことが多い。
最終戦用の準備をしておいて」.  The figures are the game's formulas (mana_storm's module text names
the source lines); these pins hold them to the hand computation from the same lines and the game
data files.  The study, the book and the readiness are pinned on n1-a life-550's recorded boards
(tests/test_n1a_550_chaos_finale_mana_storm_1216_recorded.py).

Pins: (a) the cost at each proficiency and with DEC_MANA (mod_need_mana); (b) the failure at Lv45
and Lv50 for INT 18/120-18/200 with the class cap (spell_chance); (c) the maximum MP against n1-a
life-550's recorded 278 (Lv40, INT 18/169, Amberite) and 284 (Lv41), the glove and weight cuts;
(d) the INT line is the derivation's, and the Lv50 plan; (e) the data rows (learn level, mana,
difficulty, the book's kind and IGNORE_FIRE).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import json
import unittest

from hengbot.model import TVAL_CHAOS_BOOK
from hengbot.monrace_knowledge import _strip_jsonc

try:  # the module of this change: on a main without it the pins fail by assertion
    from hengbot import mana_storm
except ImportError:  # pragma: no cover
    mana_storm = None

from tests.support.recorded import EDIT


def _edit(name):
    return json.loads(_strip_jsonc((EDIT / name).read_text(encoding="utf-8-sig")))


class FiguresTest(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(mana_storm, "hengbot.mana_storm is missing")

    def test_a_cost(self):
        # 58 * (2400 + 1400 - exp) + 2399, * 4 (3 with DEC_MANA), / 9600.
        self.assertEqual([mana_storm.cost(exp) for exp in (0, 900, 1200, 1400, 1600)],
                         [92, 71, 63, 58, 54])
        self.assertEqual([mana_storm.cost(exp, dec_mana=True) for exp in (0, 1400, 1600)],
                         [69, 44, 40])

    def test_b_failure(self):
        index = mana_storm.int_index
        # 85 - 3 * (lev - 45) - 3 * (adj_mag_stat - 1): adj_mag_stat 10 / 13 / 14 / 15 / 18 at
        # 18/120 / 18/150 / 18/160 / 18/170 / 18/200; floor max(5, adj_mag_fail).
        self.assertEqual([mana_storm.failure(50, index(value)) for value in (138, 168, 178, 188, 218)],
                         [43, 34, 31, 28, 19])
        self.assertEqual([mana_storm.failure(45, index(value)) for value in (138, 188, 218)],
                         [58, 43, 34])
        self.assertEqual(mana_storm.failure(50, index(188), 1400), 27)   # EXPERT -1
        self.assertEqual(mana_storm.failure(50, index(188), 1600), 26)   # MASTER -1 more
        self.assertEqual(mana_storm.failure(50, index(188), dec_mana=True), 25)  # -2 then -1

    def test_c_max_mana(self):
        # n1-a life-550 (Amberite Chaos Warrior, INT 18/169) on the server: 278 at Lv40 (the
        # coordinator's 18:04 reading), 284 at Lv41 (state.jsonl 2026-12-16 evening).
        self.assertEqual(mana_storm.max_mana(40, mana_storm.int_index(187)), 278)
        self.assertEqual(mana_storm.max_mana(41, mana_storm.int_index(187)), 284)
        self.assertEqual(mana_storm.max_mana(50, mana_storm.int_index(187)), 344)
        self.assertEqual(mana_storm.max_mana(50, mana_storm.int_index(187), glove_cumbers=True), 258)
        self.assertEqual(mana_storm.max_mana(50, mana_storm.int_index(187), armour_weight=570), 310)

    def test_d_int_line_and_plan(self):
        self.assertEqual(mana_storm.derived_int_line(), mana_storm.INT_LINE)
        row = mana_storm.projected(50, mana_storm.int_index(mana_storm.INT_LINE), 1400)
        self.assertEqual((row.max_mp, row.cost, row.casts, row.fail, row.damage),
                         (358, 58, 6, 27, 500))
        below = mana_storm.projected(50, mana_storm.int_index(mana_storm.INT_LINE - 10), 1400)
        self.assertEqual(below.casts, 5)
        self.assertGreater(below.target, row.target)
        self.assertEqual(row.carry, 2 * row.target)

    def test_e_game_data(self):
        realms = _edit("SpellDefinitions.jsonc")
        realms = realms["realms"] if isinstance(realms, dict) else realms
        chaos = next(realm for realm in realms if realm["name"] == "CHAOS")
        spell = chaos["books"][3]["spells"][5]
        self.assertEqual((spell["spell_tag"], spell["learn_level"], spell["mana_cost"],
                          spell["difficulty"]), ("Mana_Storm", 45, 58, 85))
        self.assertEqual((mana_storm.LEARN_LEVEL, mana_storm.BASE_MANA, mana_storm.BOOK), (45, 58, 3))
        items = _edit("BaseitemDefinitions.jsonc")
        items = items["baseitems"] if isinstance(items, dict) else items
        book = next(item for item in items if item.get("id") == 386)
        self.assertEqual((book["itemkind"]["type_value"], book["itemkind"]["subtype_value"]),
                         (TVAL_CHAOS_BOOK, 3))
        self.assertIn("IGNORE_FIRE", book["flags"])


if __name__ == "__main__":
    unittest.main()
