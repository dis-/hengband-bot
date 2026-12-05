"""n1-c life-231 2026-12-06 01:07:13: the 99F/100F finale's preparation stopped the town one
Teleportation scroll short of the 40, for want of gold (recorded).

Recorded: tests/fixtures/n1c-231-finale-teleport-short-1206 (the 01:06:40 town arrival, turn
6205172, Angband's recall refused for its 96F+ depth so the town's departure is finale_hold's;
tests/extract_n1c_231_finale_teleport_short_1206_fixture.py).  The character owned 39 of the 40
Teleportation scrolls and every other supply.  The purchase rung buys them from the gold above the
full departure resupply only (policy_shop ``_angband_finale_purchase_units``): 7,851 then 7,411
gold under the 8,389 reserve, so the Alchemist (31 on its shelf at 58) sold none, the errand never
routed to the General Store (``_angband_finale_errand_store``'s own funds rule), the other towns'
circuit was never due (finale_teleport_tour ``due``: every supplier tried) and finale_hold
``town_key`` named the stop ``town:blocked:finale-supplies-short:teleport:not-due:1:0``.

Fixed: short of the gold for any unit of the town stores' finale supplies, the town takes the
finale's one gold line (finale_bm_tour ``funds_key``: Home's cash wares, then the dive to the
deepest other dungeon, owner 2026-11-18 / 2026-11-25), as the Black Markets' supplies do.

Rows 0-2 replay as recorded.  From row 3 the replay does not resume the arrival's equipment swap
(the recorded row 3 reads ``in-flight-session-return``, a session the checkpoint does not hold),
so it reaches the departure on row 8 instead of row 44: the recorded boards and keys of rows 3-40
are still answered and posted (their decisions are the replay's own).  From row 41 (the Home list
just answered) the visit is simulated (tests/support/town_visit_sim.py, DECLARED CONSTRUCTED: the
store pages are the ones this arrival recorded, the Home the row-40 list; the simulated visit stops
at the departure's own first step, the *Destruction* recharge rest, whose recovery the simulator
does not model).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import angband_finale, finale_bm_tour, finale_teleport_tour
from hengbot.model import STORE_HOME
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import TownVisit, post

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-231-finale-teleport-short-1206"
MATCHED = 3       # rows 0-2 replay as recorded
SIM_START = 41    # the board after the Home list (row 40's answer)
LIMIT = 60
STOP = "town:blocked:finale-supplies-short"
RESERVE = 8389    # the recorded full departure resupply reserve
# The cheapest Teleportation price remembered (the Alchemist's 75%-off stack of 4 at 14; its
# regular 31 at 58): finale_teleport_tour ``_category_cost``.
TELEPORT_PRICE = 14


def _pages(journal):
    """The last first page each store but the Home showed in the visit's inputs."""
    pages = {}
    for row in journal:
        for line in [*row["inputs"], row["line"]]:
            store = (json.loads(line) if line else {}).get("store")
            if store and store["store_type"] != STORE_HOME and not store.get("page_top"):
                pages[str(store["store_type"])] = store
    return pages


def _teleports(raw):
    return sum(item["count"] for item in raw["inventory"]
               if (item["tval"], item["sval"]) == angband_finale.TELEPORT)


class FinaleTeleportShortRecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = TemporaryDirectory()
        scratch = Path(cls._tmp.name)
        driver = cli_driver(scratch)
        policy, journal, steps = load(FIXTURE, scratch, driver=driver)
        cls.replayed = []
        for row, supply in steps[:SIM_START]:
            board = supply()
            with contextlib.redirect_stdout(io.StringIO()):
                key = driver(policy, board, policy.choose_key(board))
            if row["row"] < MATCHED:
                assert (key, policy.last_reason) == (row["key"], row["reason"]), (row, key)
            cls.replayed.append((row["row"], key, policy.last_reason))
            post(policy, row["key"])
        steps[SIM_START][1]()
        answer = next(json.loads(line) for line in journal[40]["inputs"]
                      if json.loads(line).get("type") == "knowledge")
        visit = TownVisit(policy, json.loads(journal[SIM_START]["line"]), pages=_pages(journal),
                          shelf=answer["knowledge"]["items"], home_answer=answer, driver=driver,
                          scratch=scratch)
        cls.board = None
        for _ in range(LIMIT):
            cls.board, key = visit.decide()
            reason = policy.last_reason or ""
            if reason.startswith("depart:") or STOP in reason or visit.raw["player"]["recalling"]:
                break
            if key:
                following = visit.reply(key)
                post(policy, key)
                visit.raw = following
                if key.startswith("~9"):
                    visit.consume_home_answer()
        cls.policy, cls.visit = policy, visit

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_the_short_gold_is_no_stop(self):
        stops = [entry for entry in self.replayed if STOP in (entry[2] or "")]
        stops += [entry for entry in self.visit.rows if STOP in (entry[1] or "")]
        self.assertEqual(stops, [])

    def test_the_town_dives_for_the_gold(self):
        """The departure is the finale's gold dive: the deepest other dungeon (policy_town
        ``_finale_funds_dive_key``), chosen on the replay's first departure board (row 8)."""
        reasons = [reason for _row, _key, reason in self.replayed]
        self.assertIn(finale_bm_tour.DIVE_TOWN_REASON, reasons[8] or "", reasons[:10])
        self.assertEqual(self.policy._alternate_dungeon_reason, finale_bm_tour.DIVE_REASON)
        self.assertTrue(finale_bm_tour.diving(self.policy, self.board))
        self.assertEqual(finale_bm_tour.record(self.policy).dive_target,
                         RESERVE + TELEPORT_PRICE)

    def test_the_simulated_visit_departs(self):
        """From row 41 the visit buys at the Alchemist (the 2 Word of Recall, as recorded) and
        reaches the departure; the Teleportation stays 39, the gold under the reserve."""
        self.assertEqual(self.visit.refusals, [])
        self.assertEqual(self.visit.rows[-1][1], "depart:destruction-rest", self.visit.rows)
        self.assertIn(("ph2\r\r", "shop:in-store-buy"), self.visit.rows)
        self.assertEqual(_teleports(self.visit.raw), 39)
        self.assertTrue(finale_teleport_tour.funds_short(self.policy, self.board))
        self.assertEqual(self.board.store, None)
        self.assertNotEqual(self.policy._target_dungeon_id, 1)  # not Angband's refused recall


if __name__ == "__main__":
    unittest.main()
