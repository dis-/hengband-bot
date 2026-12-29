"""The visit buys its food once the pack takes it, whatever the Home holds (n1-b life-476, 2026-12-29).

Recorded (tests/extract_n1b_476_food_stop_1229_fixture.py), both town:blocked:survival:food_ready:

1. 14:10: back in town hungry with 23 of 23 stacks and no food.  The General Store's 99 Rations had
   no slot, two rounds settled the shop for the visit, and the Home then made four free slots.  From
   the first board with a free slot the visit is simulated (tests/support/town_visit_sim.py, DECLARED
   CONSTRUCTED: the stores' observable effects only): a dive's Rations are bought.
2. 12:54: 3 of a trip's 5 Rations, 99 on the open page; the Home held the Waybread the visit before
   had shed and had been given up.  Its page is read with the 14:10 visit's policy and a Home of one
   Waybread (DECLARED CONSTRUCTED: the capture has no policy checkpoint).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import json
import lzma
from unittest import mock

from hengbot import food_supply, town_pack_budget
from hengbot.model import STORE_HOME, parse_snapshot
from hengbot.policy_types import ProcurementHomeGate
import test_n1b_472_pack_full_churn_1227_recorded as n1b

FIXTURE = n1b.FIXTURE.with_name("n1b-476-food-stop-1229")
GENERAL = 0
# The rounds that settled the General Store, and the first town board with a free slot.
SETTLED_ROW, ROOM_ROW = 37, 54
RATION, WAYBREAD = "食料", "エルフの行糧"


class Visit(n1b.Visit):
    """DECLARED CONSTRUCTED: one Ration (5000) ends the hunger (PY_FOOD_ALERT 2000)."""

    def reply(self, key):
        eaten = self.events.count(("use", RATION))
        following = super().reply(key)
        if self.events.count(("use", RATION)) > eaten:
            following["player"]["food_state"] = "normal"
        return following


class _Base(n1b._Base):
    def setUp(self):
        super().setUp()
        fixture = mock.patch.object(n1b, "FIXTURE", FIXTURE)
        fixture.start()
        self.addCleanup(fixture.stop)
        self.policy, self.journal, self.steps = self.load("")


class RoomReopensTheShopTest(_Base):
    def settled(self, board):
        return self.policy._store_settled_for_visit(GENERAL, board)

    def test_the_visit_buys_the_food_when_the_pack_takes_it(self):
        self.assertEqual(self.replay(self.policy, self.steps[:SETTLED_ROW]), [])
        full = self.steps[SETTLED_ROW - 1][1]()
        self.assertEqual(town_pack_budget.free_slots(full), 0)
        self.assertTrue(self.settled(full))
        self.assertEqual(self.replay(self.policy, self.steps[SETTLED_ROW:ROOM_ROW]), [])
        raw = json.loads(self.journal[ROOM_ROW]["line"])
        roomy = parse_snapshot(raw, self.policy._monrace_knowledge)
        self.assertGreater(town_pack_budget.free_slots(roomy), 0)
        self.assertFalse(self.settled(roomy))
        # The pack it was settled with still answers the same.
        self.assertTrue(self.settled(full))
        pages, knowledge = {}, None
        for row in self.journal:
            for board in (json.loads(line) for line in [*row["inputs"], row["line"]] if line):
                store = board.get("store")
                if store and store["store_type"] != STORE_HOME and not store.get("page_top"):
                    pages.setdefault(str(store["store_type"]), store)
                if (board.get("knowledge") or {}).get("items"):
                    knowledge = knowledge or board  # the visit's first list, read at row 58
        town = Visit(self.policy, raw, pages=pages, shelf=knowledge["knowledge"]["items"],
                     home_answer=knowledge, driver=self.driver, scratch=self.scratch)
        town.reflect_worn_abilities = True
        town.run(60)
        self.assertNotIn("town:blocked", " ".join(reason or "" for _key, reason in town.rows))
        self.assertIn(("use", RATION), town.events)
        self.assertFalse(food_supply.below_trip(town.board.player, town.board.inventory),
                         (town.rows, town.events))


class HomeGivenUpTest(_Base):
    def test_the_page_in_hand_feeds_the_dive_past_a_home_given_up(self):
        self.replay(self.policy, self.steps[:ROOM_ROW])
        policy = self.policy
        page = parse_snapshot(json.loads(lzma.decompress(
            (FIXTURE / "general-store-1254.json.xz").read_bytes())), policy._monrace_knowledge)
        ration = next(item for item in page.store.items if item.name == RATION)
        self.assertTrue(food_supply.below_trip(page.player, page.inventory))
        policy._home_knowledge_items = [
            next(item for item in page.store.items if item.name == WAYBREAD)]
        policy._home_knowledge_current = True
        policy._home_knowledge_invalidated = False
        self.assertIsNotNone(policy._home_procurement_candidate(policy._procurement_class(ration)))
        for given_up, gate in ((False, ProcurementHomeGate.HOME_FIRST),
                               (True, ProcurementHomeGate.ALLOW_PURCHASE)):
            with self.subTest(given_up=given_up):
                policy._town_store_attempted.pop(STORE_HOME, None)
                if given_up:
                    policy._set_town_store_attempted(
                        STORE_HOME, page.turn, "identify-staff-reserve-terminal")
                self.assertIs(policy._evaluate_purchase_home_gate(page, ration), gate)
                self.assertIs(policy._purchase_home_gate(page, ration), gate)
