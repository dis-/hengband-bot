"""A Home ware the sale cannot tag is not taken out to be sold (n1-a life-550 and n1-d life-024,
2026-12-26, build bot-edb375544, loop-detected in town).

Since DECISIONS 2026-12-25 D3 a plain torch beside a permanent light is sold out of the Home.  Some of
the torches carried the game's pickup inscription ``@v0=g``, a command binding the sale never
overwrites (policy_shop ``_sale_tag_bindable``).  The cap tidy (n1-a) and the junk sweep (n1-d) asked
no such question: they took the torch out, the General store's page answered
``shop:sale-inscription-unavailable-leave``, and the relief walked back in with the same torch until
the bot stopped.  The leave settled the store for selling, but the relief walks as ``home-visit``,
and a settlement of selling refuses the walks of ``shop-sell`` alone (store_settlement
``REQUESTER_PURPOSE``).

1. The visit from its Home list on, simulated (tests/support/town_visit_sim.py, DECLARED CONSTRUCTED:
   the stores' observable effects only): the bound torch stays on the shelf, the visit departs, and no
   (reason, position) pair is decided twice.  n1-d sells an unbound torch on the way.
2. The composer's refusal of the bound torch is settled for the item (store_settlement
   ``settle_item``), so no sale planner offers it again this visit.

DECLARED: the rows before the Home list are replayed with the recorded keys posted
(tests/extract_home_hoard_sale_loop_1226_fixture.py); some of those decisions differ from the journal
(the entrance step-off, the equipment transaction's calls), on the looping build too, and are not
asserted.  The timer reads of the power and spell lists are held off: the simulation does not answer
them.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import json
import lzma
import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import best_case_gear, item_fate, store_settlement
from hengbot.policy_constants import LEAVE_STORE_KEY
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import TownVisit, UnknownKey, post

FIXTURES = Path(__file__).with_name("fixtures")
REFUSED = "shop:sale-inscription-unavailable-leave"
BINDING = "@v0=g"
LIMIT = 40


def quiet(call, *args):
    with contextlib.redirect_stdout(io.StringIO()):
        return call(*args)


class _TorchVisit:
    FIXTURE = ""
    START = 0         # the board whose response lines bring the Home list
    REFUSED_ROW = 0   # the first page that refused the torch

    @classmethod
    def setUpClass(cls):
        holder = TemporaryDirectory()
        cls.addClassCleanup(holder.cleanup)
        scratch, fixture = Path(holder.name), FIXTURES / cls.FIXTURE
        driver = cli_driver(scratch)
        policy, cls.journal, cls.steps = load(fixture, scratch, driver=driver)
        cls.policy = policy
        for row, supply in cls.steps[:cls.START]:
            board = supply()
            driver(policy, board, quiet(policy.choose_key, board))
            post(policy, row["key"])
        cls.board = cls.steps[cls.START][1]()
        cls.torches = [item for item in policy._home_knowledge_items
                       if item.is_torch and not item.is_ego]
        cls.fates = {item.name: quiet(item_fate.fate, policy, cls.board, item, item_fate.SHELF)
                     for item in cls.torches}
        cls.unread = [item for item in policy._home_knowledge_items
                      if best_case_gear.sold_unread(policy, item)]
        answer = [entry for row in cls.journal[:cls.START + 1]
                  for entry in map(json.loads, row["inputs"])
                  if entry.get("type") == "knowledge" and "items" in entry.get("knowledge", {})][-1]
        pages = json.loads(lzma.decompress((fixture / "pages.json.xz").read_bytes()))
        cls.visit = TownVisit(policy, json.loads(cls.journal[cls.START]["line"]), pages=pages,
                              shelf=answer["knowledge"]["items"], home_answer=answer,
                              driver=driver, scratch=scratch)
        cls.decided, cls.left = Counter(), None
        for _ in range(LIMIT):
            policy._realm_spell_refresh_pending = policy._me_power_refresh_pending = None
            try:
                recalled = cls.visit.run(1)
            except UnknownKey as unknown:
                cls.left = unknown.args[0][1]
                break
            position = cls.visit.board.player.position
            cls.decided[(policy.last_reason, position.y, position.x)] += 1
            if recalled:
                cls.left = "recalling"
                break

    def bound(self):
        return [item for item in self.torches if BINDING in item.inscription]

    def test_record(self):
        self.assertEqual(self.journal[self.REFUSED_ROW]["reason"], REFUSED)
        self.assertTrue(self.bound())
        # The torch rule alone sold here: the background worker had judged no unread piece yet.
        self.assertEqual(self.unread, [])

    def test_bound_torch_stays_on_the_shelf(self):
        for item in self.torches:
            self.assertEqual(self.fates[item.name],
                             item_fate.HOME if BINDING in item.inscription else item_fate.SELL, item.name)
        self.assertFalse([event for event in self.visit.events if BINDING in str(event)])
        self.assertNotIn(REFUSED, [reason for _key, reason in self.visit.rows])

    def test_visit_departs_and_decides_nothing_twice(self):
        self.assertEqual({pair: times for pair, times in self.decided.items() if times > 1}, {})
        self.assertIn(self.left, self.DEPARTS, [reason for _key, reason in self.visit.rows][-12:])
        self.assertEqual(self.visit.refusals, [])

    def test_composer_settles_the_refusal_for_the_item(self):
        policy, page = self.policy, self.steps[self.REFUSED_ROW][1]()
        torch = next(item for item in page.inventory if BINDING in item.inscription)
        self.assertEqual(quiet(policy._batch_sell_key, page, [torch]), LEAVE_STORE_KEY)
        self.assertEqual(policy.last_reason, REFUSED)
        self.assertTrue(store_settlement.item_settled(
            policy, store_settlement.SELL, policy._sale_item_identity(torch)))
        self.assertIsNone(policy._town_organization_sale_store(page, torch))


class N1aCapTidyTorchTest(_TorchVisit, unittest.TestCase):
    FIXTURE, START, REFUSED_ROW = "n1a-550-torch-sale-loop-1226", 30, 34
    DEPARTS = ("town:repetition-depart:recall",)   # the Rod of Recall, the live key of fd6991d9d1


class N1dJunkSweepTorchTest(_TorchVisit, unittest.TestCase):
    FIXTURE, START, REFUSED_ROW = "n1d-024-torch-sale-loop-1226", 58, 62
    DEPARTS = ("recalling",)

    def test_an_unbound_torch_is_sold(self):
        sold = [event for event in self.visit.events if event[0] == "sell"]
        self.assertEqual(len(sold), 1)
        self.assertIn("松明", sold[0][2])


if __name__ == "__main__":
    unittest.main()
