"""The town stops with 20,203 gold and two Teleportation scrolls to buy (n1-a life-550, 2026-12-27 10:02:41).

``town:blocked:finale-supplies-short:healing,resistance,teleport:not-due:2:0``: at 10:02:39 the second
entry of the Home at one gold, pack and listing queued a Potion of Healing's take (made at the next
entry) and left for it.  The entries' count settled the Home for the visit: the router refused the walk back,
and the queued take kept every other stop waiting, the Alchemist's (the scrolls') among them.  A
take gets its entry (policy_shop ``_untried_home_takes``), and a settled Home releases it
(policy_home ``_release_unservable_home_latches``).

Recorded: tests/fixtures/n1a-550-finale-supplies-short-1227
(tests/extract_n1a_550_finale_supplies_short_1227_fixture.py).  Its rows replay up to the first decision
that differs; the visit then goes on simulated (tests/support/town_visit_sim.py) with the Home its own
census lists and the shelves the visit before saw.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import angband_finale, finale_bm_tour
from hengbot.model import STORE_ALCHEMIST, STORE_HOME
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import TownVisit, post
from test_n1b_472_pack_full_churn_1227_recorded import held_off

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-finale-supplies-short-1227"
START = 19  # the first decision that differs
STOP = "town:blocked:finale-supplies-short:healing,resistance,teleport:not-due:2:0"
HEALING = ("体力回復の薬 {25%引き}", 75, 37)
LIMIT = 30


def quiet(call, *args):
    with contextlib.redirect_stdout(io.StringIO()):
        return call(*args)


class FinaleSuppliesShort1227Test(unittest.TestCase):
    def setUp(self):
        holder = TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(holder.cleanup)
        # The recorded pack kept the books and scrolls the Home takes since 2026-12-27; held off: this
        # pins the Potion of Healing's take.
        self.enterContext(held_off())
        self.scratch = Path(holder.name)
        self.driver = cli_driver(self.scratch)
        self.policy, self.journal, steps = load(FIXTURE, self.scratch, driver=self.driver)
        self.differ = []
        for row, supply in steps[:START]:
            board = supply()
            key = self.driver(self.policy, board, quiet(self.policy.choose_key, board))
            if (key, self.policy.last_reason) != (row["key"], row["reason"]):
                self.differ.append((row["reason"], key, self.policy.last_reason))
            post(self.policy, row["key"])
        self.home = board
        self.board = steps[START][1]()

    def visit(self):
        census = [entry for row in self.journal for entry in map(json.loads, row["inputs"])
                  if entry.get("type") == "knowledge" and "items" in entry.get("knowledge", {})][-1]
        return TownVisit(
            self.policy, json.loads(self.journal[START]["line"]),
            pages=json.loads(lzma.decompress((FIXTURE / "pages.json.xz").read_bytes())),
            shelf=census["knowledge"]["items"], home_answer=census, driver=self.driver,
            scratch=self.scratch)

    def play(self, visit):
        """The reasons up to the dive's choice (the night board shows no floor beside the Black
        Market to step onto, so the simulation ends there)."""
        reasons = []
        for _ in range(LIMIT):
            self.policy._realm_spell_refresh_pending = self.policy._me_power_refresh_pending = None
            quiet(visit.run, 1)
            reasons.append(self.policy.last_reason)
            if finale_bm_tour.DIVE_TOWN_REASON in reasons[-1] or "town:blocked" in reasons[-1]:
                break
        return reasons

    def test_the_recorded_visit_stopped(self):
        self.assertEqual(self.differ, [])
        self.assertEqual(self.journal[-1]["reason"], STOP)
        self.assertEqual(self.board.player.gold, 20203)
        self.assertEqual(self.policy._home_pending_item, HEALING)
        self.assertEqual(angband_finale.shortage(
            self.policy, self.board, angband_finale.TELEPORT), 2)
        self.assertEqual(self.policy._angband_finale_errand_store(self.board), STORE_ALCHEMIST)

    def test_the_take_is_made_the_scrolls_bought_then_the_dive(self):
        visit = self.visit()
        reasons = self.play(visit)
        self.assertEqual(visit.events[0], ("withdraw", HEALING[0], 1))
        bought = [event[1:] for event in visit.events if event[0] == "buy"]
        self.assertIn((STORE_ALCHEMIST, "テレポートの巻物", 2), bought)
        self.assertEqual(angband_finale.shortage(
            self.policy, visit.board, angband_finale.TELEPORT), 0)
        # Only the Black Market's Resistance is short now: the gold for it by the dive.
        self.assertIn(finale_bm_tour.DIVE_TOWN_REASON, reasons[-1], reasons)
        self.assertTrue(finale_bm_tour.diving(self.policy, visit.board))
        self.assertFalse([reason for reason in reasons if "town:blocked" in reason])

    def test_a_take_tried_and_refused_settles_the_home_and_the_visit_goes_on(self):
        """DECLARED CONSTRUCTED: the entry for the take is noted as made and refused."""
        policy = self.policy
        ledger = policy._town_visit_ledger
        self.assertFalse(policy._store_settled_for_visit(STORE_HOME, self.board))
        state, count, tried = ledger.observed_without_operation[STORE_HOME]
        ledger.observed_without_operation[STORE_HOME] = (state, count, tried | {HEALING})
        self.assertTrue(policy._store_settled_for_visit(STORE_HOME, self.board))
        visit = self.visit()
        reasons = self.play(visit)
        self.assertIn(HEALING, policy._deferred_home_items)
        self.assertIsNone(policy._home_pending_item)
        self.assertIn(("buy", STORE_ALCHEMIST, "テレポートの巻物", 2), visit.events)
        self.assertFalse([reason for reason in reasons if "town:blocked" in reason], reasons)

    def test_the_entry_for_the_take_is_not_a_repeat_and_a_second_one_is(self):
        policy = self.policy
        ledger = policy._town_visit_ledger
        entered = ledger.observed_without_operation[STORE_HOME]
        self.assertEqual(entered[1], 2)
        self.assertEqual(policy._untried_home_takes(entered), {HEALING})
        # A checkpoint of before: no takes kept with the count.
        self.assertEqual(policy._untried_home_takes(entered[:2]), {HEALING})
        for count in (2, 3):
            ledger.home_page_open = False
            quiet(policy._note_home_entry, self.home)
            self.assertEqual(ledger.observed_without_operation[STORE_HOME][1:],
                             (count, frozenset({HEALING})))
            self.assertTrue(policy._store_settled_for_visit(STORE_HOME, self.board))


if __name__ == "__main__":
    unittest.main()
