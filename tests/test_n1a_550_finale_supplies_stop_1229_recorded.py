"""A settled Home at the head of the town plan stops the visit (n1-a life-550, 2026-12-29 12:51:17).

``town:blocked:finale-supplies-short:healing,resistance,teleport:not-due:1:0`` with 30,994 gold: the
Home was entered twice at one gold, pack and listing (the catalogue's read, then the cap tidy's take)
and settled for the visit.  The town plan (Home, Alchemist, Home, Temple, General Store, Black Market)
went on naming it first; no route walks into a settled store, so the Alchemist with the finale's last
Teleportation scroll was never entered and the finale's hold named the stop.

Recorded: tests/fixtures/n1a-550-finale-supplies-stop-1229
(tests/extract_n1a_550_finale_supplies_stop_1229_fixture.py).  The rows replay up to the board of the
stop; the visit then goes on simulated (tests/support/town_visit_sim.py, DECLARED CONSTRUCTED: the
stores' observable effects only) with the Home its own census lists and the shelves the resumed bot
saw in the same town two minutes later.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import json
import lzma
import unittest
from unittest import mock

from hengbot import angband_finale, finale_teleport_tour
from hengbot.model import STORE_ALCHEMIST, STORE_HOME
from support.town_visit_sim import TownVisit
import test_n1b_472_pack_full_churn_1227_recorded as n1b

FIXTURE = n1b.FIXTURE.with_name("n1a-550-finale-supplies-stop-1229")
STOP_ROW = 12  # the board after the Home's second entry: the first decision that differs
STOP = "town:blocked:finale-supplies-short:healing,resistance,teleport:not-due:1:0"
TOUR = "town:cross-town-bm-tour:travel"
LIMIT = 40


class FinaleSuppliesStop1229Test(n1b._Base):
    def setUp(self):
        super().setUp()
        fixture = mock.patch.object(n1b, "FIXTURE", FIXTURE)
        fixture.start()
        self.addCleanup(fixture.stop)
        self.policy, self.journal, self.steps = self.load("")
        self.differ = self.replay(self.policy, self.steps[:STOP_ROW])
        self.board = self.steps[STOP_ROW][1]()

    def test_the_recorded_visit_stopped_behind_the_settled_home(self):
        policy, board = self.policy, self.board
        self.assertEqual(self.differ, [])
        self.assertEqual(self.journal[-1]["reason"], STOP)
        self.assertEqual(board.player.gold, 30994)
        self.assertTrue(policy._store_settled_for_visit(STORE_HOME, board))
        self.assertEqual(policy._angband_finale_errand_store(board), STORE_ALCHEMIST)

    def test_the_scroll_is_bought_then_the_black_markets_are_toured(self):
        census = [entry for row in self.journal for entry in map(json.loads, row["inputs"])
                  if entry.get("type") == "knowledge" and "items" in entry.get("knowledge", {})][-1]
        visit = TownVisit(
            self.policy, json.loads(self.journal[STOP_ROW]["line"]),
            pages=json.loads(lzma.decompress((FIXTURE / "pages.json.xz").read_bytes())),
            shelf=census["knowledge"]["items"], home_answer=census, driver=self.driver,
            scratch=self.scratch)
        for _ in range(LIMIT):
            visit.run(1)
            if TOUR in self.policy.last_reason or "town:blocked" in self.policy.last_reason:
                break
        self.assertFalse([row for row in visit.rows if "town:blocked" in row[1]], visit.rows)
        # On the Alchemist's one page, the Recall and the scroll: the cap tidy's take waits.
        self.assertEqual(visit.events[:2], [("buy", STORE_ALCHEMIST, "帰還の詔の巻物", 3),
                                            ("buy", STORE_ALCHEMIST, "テレポートの巻物", 1)])
        self.assertEqual(angband_finale.shortage(
            self.policy, visit.board, angband_finale.TELEPORT), 0)
        # Only Healing and Resistance are short (39,510 and 32,925 here): the other towns' Black
        # Markets (the walk to the inn ends the simulation), then the dive for gold, as the resumed
        # bot went on at 12:53:50.
        self.assertIn(TOUR, self.policy.last_reason, visit.rows)


class FinaleSuppliesNoLeg1229Test(n1b._Base):
    """The same visit's name with the other tail, 2026-12-29 13:43:19 (build bot-162675fb1).

    A Teleportation scroll once seen (and sold) at 13 gold was the remembered price, so the circuit
    paid the inn 500 of 3,851 gold for a shelf of 42 scrolls at 53, of which the purchase rung, which
    keeps the departure resupply's 3,304, buys none: neither short of gold nor a leg to go.  The
    replay follows the record's keys; the equipment search's rows before STAY_ROW decide otherwise
    offline, the rows from it to the stop as recorded."""
    LEG_ROW = 155  # the leg to the Outpost
    STAY_ROW = 159  # the Outpost's Alchemist
    STOP_ROW = 165
    STOP = "town:blocked:finale-supplies-short:healing,resistance,teleport:no-leg"

    def setUp(self):
        super().setUp()
        fixture = mock.patch.object(n1b, "FIXTURE", FIXTURE.with_name("n1a-550-finale-supplies-no-leg-1229"))
        fixture.start()
        self.addCleanup(fixture.stop)

    def test_no_leg_is_paid_and_the_dive_for_gold_answers(self):
        policy, journal, steps = self.load("")
        self.assertEqual(journal[-1]["reason"], self.STOP)
        self.replay(policy, steps[:self.LEG_ROW])
        funds = policy._cross_town_shopping_funds
        self.assertEqual((funds["gold"], funds.get("why"), funds.get("needed")),
                         (3851, "funds", 3304 + 6 * 13 + 500))
        self.assertIsNone(policy._cross_town_shopping)

        self.replay(policy, steps[self.LEG_ROW:self.STAY_ROW])
        self.assertEqual(self.replay(policy, steps[self.STAY_ROW:self.STOP_ROW]), [])
        board = steps[self.STOP_ROW][1]()
        self.assertEqual(board.player.gold, 3351)
        self.assertEqual(finale_teleport_tour._cost_here(policy, board, "teleport", 1), 53)
        self.assertEqual(finale_teleport_tour._category_cost(policy, "teleport", 1), 13)
        self.assertTrue(finale_teleport_tour.funds_short(policy, board))
        reasons = []
        for row, supply in steps[self.STOP_ROW:]:
            self.replay(policy, [(row, supply)])
            reasons.append(policy.last_reason)
        self.assertFalse([reason for reason in reasons if "town:blocked" in reason], reasons)
        self.assertEqual(reasons[-1], "town:recall-to-alt-dungeon")


if __name__ == "__main__":
    unittest.main()
