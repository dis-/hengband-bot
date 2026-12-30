"""The Home's Word of Destruction book is the town's *Destruction* means (n1-a life-550, 2026-12-30
18:43).

Recorded (tests/extract_n1a_550_funds_dive_kit_1230_fixture.py): the Chaos Warrior came back from the
Gold Mine 80F without [カオス秘術] (47 copies at Home) and with three empty staves.  The gear search
read "no means": every band from 50F down was no-set, the 49F band's melee set was worn, its lost
abilities closed the 80F landing and the finale funds dive went to the Orc cave 23F.

The recorded decisions stand up to the search's board; from there the visit is simulated (tests/support/town_visit_sim.py, DECLARED CONSTRUCTED:
the stores' observable effects only; the Home's list and the shelves are the recorded ones).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import json
import unittest
from unittest import mock

from hengbot import destruction_means
import test_n1a_550_finale_prep_stall_1229_recorded as stall

n1b = stall.n1b
FIXTURE = n1b.FIXTURE.with_name("n1a-550-funds-dive-kit-1230")
HOME = 7
# The first board after the quest hall's teleport: the search asked for the melee set here.
SEARCH_ROW = 15
CHAOS_MASTERY = (93, 1)      # [カオス秘術]: Word of Destruction
GOLD_MINE, GOLD_MINE_LANDING = 15, 80


class FundsDiveKitTest(n1b._Base):
    def setUp(self):
        super().setUp()
        fixture = mock.patch.object(n1b, "FIXTURE", FIXTURE)
        fixture.start()
        self.addCleanup(fixture.stop)
        self.policy, self.journal, self.steps = self.load("")

    def visit(self):
        pages, knowledge = {}, None
        for row in self.journal:
            for board in (json.loads(line) for line in [*row["inputs"], row["line"]] if line):
                store = board.get("store")
                if store and store["store_type"] != HOME and not store.get("page_top"):
                    pages.setdefault(str(store["store_type"]), store)
                if knowledge is None and (board.get("knowledge") or {}).get("items"):
                    knowledge = board
        town = stall.Visit(self.policy, json.loads(self.journal[SEARCH_ROW]["line"]), pages=pages,
                           shelf=knowledge["knowledge"]["items"], home_answer=knowledge,
                           driver=self.driver, scratch=self.scratch)
        town.reflect_worn_abilities = True
        return town

    def test_the_dive_leaves_for_the_gold_mine_in_the_set_that_admits_it(self):
        self.assertEqual(self.replay(self.policy, self.steps[:SEARCH_ROW]), [])
        town = self.visit()
        worn = [item["name"] for item in town.raw["equipment"]]
        self.assertNotIn(CHAOS_MASTERY, stall.kinds(self.steps[SEARCH_ROW][1]().inventory))
        self.assertTrue(town.run(200), (town.rows, town.events))
        self.assertEqual(self.policy._target_dungeon_id, GOLD_MINE, (town.rows, town.events))
        self.assertIn(CHAOS_MASTERY, stall.kinds(town.board.inventory))
        self.assertEqual([item["name"] for item in town.raw["equipment"]], worn)
        self.assertTrue(destruction_means.departure_carried(
            self.policy, town.board, GOLD_MINE_LANDING))
        self.assertEqual(town.refusals, [])


if __name__ == "__main__":
    unittest.main()
