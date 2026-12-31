"""The finale's gold is not spent on *Identify* the Home holds, nor on a Black Market restore potion.

n1-a life-550 (Chaos-Warrior Lv50, the Mana Storm finale's supplies short) 2026-12-31 06:22-12:06
bought about 188 *Identify* (about 370,000 gold) and six stat restore potions at the Black Market
(about 290,000), while the Potions of Healing it dived for cost about 143,000 each.

*Identify*: the departure's shed (departure_shed, 2026-12-28) shelves the carried scrolls, the
buyer asked the pack alone, bought five more and the shed shelved them again: four purchases in
the visit of 12:09, with 339 on the Home's shelves.  Restore Wisdom: any page's was bought.

Fixed: home_identify_backlog ``purchase_wanted`` is every buyer's one answer (the Home as last seen
while its catalogue is stale); policy_shop ``_restore_potion_waits_for_alchemist``.

Recorded (tests/extract_n1a_550_finale_funds_treadmill_1231_fixture.py).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import gzip
import json
import unittest
from unittest import mock

from hengbot import departure_shed, finale_bm_tour, home_identify_backlog
from hengbot.model import (
    STORE_ALCHEMIST, STORE_BLACK, SV_POTION_RESTORE_WIS, TVAL_POTION, parse_snapshot,
)
from test_toolless_set_1226_recorded import post
import test_n1a_550_finale_prep_stall_1229_recorded as stall

n1b = stall.n1b
FIXTURE = n1b.FIXTURE.with_name("n1a-550-finale-funds-treadmill-1231")
HALT = FIXTURE.with_name("n1a-550-home-deadline-1231")
TAKEN = 51              # HALT: the scroll just taken out for the live need
SHED = 33           # the Home page that shelves the four carried scrolls
ALCHEMIST = 35          # the first Alchemist page: from here on the recording buys
PURCHASES = (41, 46, 54, 61)


def scrolls(items):
    return [item for item in items if home_identify_backlog.is_star_identify(item)]


class _Base(n1b._Base):
    FIXTURE = FIXTURE

    def setUp(self):
        super().setUp()
        fixture = mock.patch.object(n1b, "FIXTURE", self.FIXTURE)
        fixture.start()
        self.addCleanup(fixture.stop)
        self.policy, self.journal, self.steps = self.load("")

    def visit(self, start):
        """DECLARED CONSTRUCTED from row ``start`` on (tests/support/town_visit_sim.py)."""
        pages, knowledge = {}, None
        for row in self.journal:
            for board in (json.loads(line) for line in [*row["inputs"], row["line"]] if line):
                store = board.get("store")
                if store and store["store_type"] != stall.HOME and not store.get("page_top"):
                    pages.setdefault(str(store["store_type"]), store)
                if knowledge is None and (board.get("knowledge") or {}).get("items"):
                    knowledge = board
        town = stall.Visit(self.policy, json.loads(self.journal[start]["line"]), pages=pages,
                           shelf=knowledge["knowledge"]["items"], home_answer=knowledge,
                           driver=self.driver, scratch=self.scratch)
        town.reflect_worn_abilities = True
        return town

    def answer(self, town, key):
        if not key:
            return
        following = town.reply(key)
        post(self.policy, key)
        town.raw = following
        if key.startswith("~9"):
            town.consume_home_answer()


class IdentifyTest(_Base):
    def test_no_identify_is_bought_with_the_homes_in_stock(self):
        policy = self.policy
        self.assertEqual(self.replay(policy, self.steps[:SHED]), [])
        board = self.steps[SHED][1]()
        carried = scrolls(board.inventory)[0]
        self.assertTrue(home_identify_backlog.dive_does_without(policy, board, carried))
        with mock.patch.object(policy, "_identification_need", "full"):
            # Taken out for a live need, the scroll is not shelved again.
            self.assertFalse(home_identify_backlog.dive_does_without(policy, board, carried))
            self.assertNotIn(carried, departure_shed.shed_stacks(policy, board))
        for index, (recorded, supply) in enumerate(self.steps):
            if index < SHED:
                continue
            board = supply()
            if index == SHED:
                setattr(policy, home_identify_backlog.SEEN, False)
            key = self.decide(policy, board)
            if index < ALCHEMIST:
                self.assertEqual((key, policy.last_reason), (recorded["key"], recorded["reason"]))
                # The posted deposit is remembered until the next catalogue.
                self.assertFalse(policy._home_knowledge_current)
                self.assertTrue(home_identify_backlog.home_holds(policy, board))
                # A town without a Home (Zul) cannot take it out: its Alchemist serves.
                with mock.patch.object(policy, "_current_town_has_home", return_value=False):
                    self.assertFalse(home_identify_backlog.home_holds(policy, board))
            if index in PURCHASES:
                self.assertEqual(board.store.store_type, STORE_ALCHEMIST)
                self.assertTrue(scrolls(board.store.items))
                self.assertEqual(recorded["key"][:1], "p")
                self.assertEqual((key, policy.last_reason), ("\x1b", "shop:observe-and-leave"), index)
            if index == PURCHASES[0]:
                self.assertTrue(policy._home_knowledge_current)
                stock = policy._home_knowledge_items
                self.assertGreater(sum(item.count for item in scrolls(stock)), 300)
                # CONSTRUCTED: the Home's list without its *Identify* rows; the scroll is then bought.
                policy._home_knowledge_items = tuple(
                    item for item in stock if not home_identify_backlog.is_star_identify(item))
                self.assertTrue(home_identify_backlog.is_star_identify(policy._next_purchase(board)))
                policy._home_knowledge_items = stock
            if index == PURCHASES[-1]:
                break
            post(policy, recorded["key"])

    def test_a_home_without_an_attempt_left_leaves_the_need_to_the_alchemist(self):
        """CONSTRUCTED: a live need on the recorded Alchemist page.  It is the Home's while the
        Home can be visited; with this visit's attempts spent it is the Alchemist's.  (A full
        Home: test_n1a_550_home_identify_1221_recorded, the town end's row 28.)"""
        self.assertEqual(self.replay(self.policy, self.steps[:ALCHEMIST - 1]), [])
        board = self.steps[PURCHASES[0]][1]()
        with mock.patch.object(self.policy, "_identification_need", "full"):
            self.assertTrue(home_identify_backlog.home_serves(self.policy, board))
            self.assertFalse(home_identify_backlog.purchase_wanted(self.policy, board))
            spent = mock.Mock(attempts_used=3, attempt_limit=3)
            with mock.patch.object(self.policy, "_home_visit", spent):
                self.assertFalse(home_identify_backlog.home_serves(self.policy, board))
                self.assertTrue(home_identify_backlog.purchase_wanted(self.policy, board))

    def test_the_visit_goes_on_to_its_next_errands(self):
        self.assertEqual(self.replay(self.policy, self.steps[:ALCHEMIST - 1]), [])
        town = self.visit(ALCHEMIST - 1)
        # The recorded visit's next errand after its shops: the Black Market circuit's first leg.
        for _ in range(40):
            _board, key = town.decide()
            if self.policy.last_reason.startswith("town:cross-town-bm-tour"):
                break
            self.assertNotIn("town:blocked", self.policy.last_reason, town.rows)
            self.answer(town, key)
        else:
            self.fail((town.rows, town.events))
        bought = [event[2] for event in town.events if event[0] == "buy"]
        self.assertTrue(bought)
        self.assertEqual([name for name in bought if "*鑑定*" in name], [])
        self.assertEqual(town.refusals, [])


class HomeDeadlineTest(_Base):
    """The visit of 12:45:56, stopped at 12:48:26 under town:blocked:stage-deadline:home: the
    scroll the errand took out was shelved by the shed and taken out again, five times."""
    FIXTURE = HALT

    def test_the_scroll_taken_out_stays_and_the_visit_goes_on(self):
        # Earlier rows differ from the recording (other errands first); each recorded key is posted.
        self.replay(self.policy, self.steps[:TAKEN])
        taken = self.steps[TAKEN][1]()
        self.assertEqual(sum(item.count for item in scrolls(taken.inventory)), 1)
        self.assertEqual(self.steps[TAKEN][0]["reason"], "home:atomic-deposit")
        self.assertEqual(self.policy._identification_need, "full")
        town = self.visit(TAKEN)
        for _ in range(100):
            _board, key = town.decide()
            reason = self.policy.last_reason
            self.assertNotIn("town:blocked", reason, (town.rows, town.events))
            if reason.startswith("town:cross-town-bm-tour"):
                break
            self.answer(town, key)
        else:
            self.fail((town.rows, town.events))
        self.assertEqual([event for event in town.events if "*鑑定*" in str(event)], [])


class RestorePotionTest(_Base):
    def test_the_black_markets_restore_wisdom_waits_for_the_alchemist(self):
        policy = self.policy
        with gzip.open(FIXTURE / "black-market-1036.jsonl.gz", "rt", encoding="utf-8") as lines:
            board = parse_snapshot(json.loads(next(lines)))
        self.assertEqual(board.store.store_type, STORE_BLACK)
        ware = next(item for item in board.store.items
                    if (item.tval, item.sval) == (TVAL_POTION, SV_POTION_RESTORE_WIS))
        self.assertIn("wis", board.player.drained_stats)
        self.assertEqual(ware.price, 48807)
        self.assertLessEqual(ware.price, board.player.gold)
        self.assertTrue(finale_bm_tour.supplies_first(policy, board))
        self.assertIsNone(policy._restore_potion_purchase(board))
        self.assertNotEqual(getattr(policy._next_purchase(board), "name", None), ware.name)
        with mock.patch.object(finale_bm_tour, "supplies_first", return_value=False):
            # The supplies owned: bought as before.
            self.assertIs(policy._restore_potion_purchase(board), ware)


if __name__ == "__main__":
    unittest.main()
