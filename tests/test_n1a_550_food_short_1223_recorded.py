"""A Home the visit has settled holds no purchase for a deposit into it (n1-a life-550,
2026-12-23 11:30:48, town:blocked:survival:food_ready).

n1-a life-550 (Amberite Chaos Warrior Lv50, 525,568 gold, build bot-6d9667e47) came home by recall
with 10 Rations' worth of food (7 Rations, 5 Slime Molds) where one planned trip eats 11
(food_supply ``trip_rations`` at speed +29 with regeneration; the target 12), 3 free pack slots of
the pack-room pass's 5, and the pack-room pass of this visit open (town_pack_headroom
``organizing``).  The Home was entered twice at one gold, pack and listing and settled for the visit
at decision 77181 (policy_shop ``_note_home_entry`` / ``_store_settled_for_visit``).  On the General
Store's page (decision 77183) 99 Rations stood at 3 gold, stacking on the carried pile (no new
slot), but ``_town_space_deposit_actionable`` still read a Home deposit of the scroll of
Enchant To-Hit as actionable, so ``acquisition_waits`` held every unstarted purchase: the page was
left (shop:observe-and-leave), its shelf evidence recorded the food as not on the shelf
(``_shelf_dry_run_absent``), the town plan skipped the General Store as latched, and the town end
named town:blocked:survival:food_ready (decision 77185).  No shop was sold out.

Fix: the deposit is not actionable into a Home this visit has settled (no route walks into it
again until the gold or the pack changes), as it was not into a full Home (2026-12-07).

1. Recorded (tests/extract_n1a_550_food_short_1223_fixture.py): the town-arrival checkpoint's
   rows 0-15 replay through the public ``choose_key`` as the soak CLI ran, key and reason equal to
   the journal; row 16 (decision 77183), the General Store's page, now buys the two Rations.
2. The visit from row 16 on, simulated (tests/support/town_visit_sim.py, DECLARED CONSTRUCTED: the
   stores' observable effects only) until it leaves the town: the food reaches its target, the
   visit goes on with its other work and no decision names a stop; the town's own work ends in the
   inn walk to the next town (the key the simulator does not answer).  Since DECISIONS 2026-12-25 D3
   the visit first sells the finished quest's {Q34} sword.  The walk is the cross-town shopping's (a
   Recall scroll short here): the recorded circuit, its three towns tried in an earlier stay, is
   forgotten on the arrival since 2026-12-28 (n1b-cure-critical-stop-1228); until then it was the
   Black Market tour's, to the same town.

DECLARED CONSTRUCTED:
* the simulation's first board is row 16's recorded store page with the grid map of row 15's
  board (the same town, three game turns before; an open store page carries no map);
* the Home list of the simulation is the last one the visit read (row 12's answer).
* rows 0-15 are replayed with the settled Home still a stop of the town plan, as in the recorded
  build (``_settled_plan_stops``, 2026-12-29: row 15 would walk to the Magic shop first);
* the deposits of 2026-12-27 and the pack's shed of 2026-12-28 (departure_shed) are held off: the
  recorded build did not make them, and row 10 would make one more deposit.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import food_supply, town_pack_headroom
from hengbot.model import STORE_GENERAL, STORE_HOME
from hengbot.policy import HengbotPolicy
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import TownVisit, UnknownKey, post
from test_n1b_472_pack_full_churn_1227_recorded import held_off

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-food-short-1223"
SHELF_ROW = 16      # decision 77183: the General Store's page
STOP_ROW = 18       # decision 77185: town:blocked:survival:food_ready
HOME_LIST_ROW = 12  # the last Home list answer before SHELF_ROW
MAP_ROW = 15        # the last outside board before SHELF_ROW
STOP = "town:blocked:survival:food_ready"
BUY_RATIONS = "pc2\r\r"  # buy item c (食料, 3 gold) x2 on the open page
RATION = (80, 35)
LIMIT = 600
LEAVING = "town:cross-town-shopping:travel-0"
STOPPING = ("livelock", "halt", "stage-deadline", "town:blocked", "town:stop", "deadline")


def _replay(scratch: Path):
    driver = cli_driver(scratch)
    policy, journal, steps = load(FIXTURE, scratch, driver=driver)
    for row, supply in steps[:SHELF_ROW]:
        board = supply()
        with contextlib.redirect_stdout(io.StringIO()), mock.patch.object(
                HengbotPolicy, "_settled_plan_stops", lambda *_args: set()):
            key = driver(policy, board, policy.choose_key(board))
        assert (key, policy.last_reason) == (row["key"], row["reason"]), (
            row["row"], key, policy.last_reason)
        post(policy, row["key"])
    return policy, journal, steps, driver


class N1a550FoodShort1223RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.addClassCleanup(held_off().close)
        holder = TemporaryDirectory()
        cls.addClassCleanup(holder.cleanup)
        scratch = Path(holder.name)
        cls.policy, cls.journal, steps, driver = _replay(scratch)
        policy = cls.policy
        cls.board = steps[SHELF_ROW][1]()
        board = cls.board
        cls.settled = policy._store_settled_for_visit(STORE_HOME, board)
        cls.organizing = town_pack_headroom.organizing(policy, board)
        cls.deposit = policy._find_home_deposit(board)
        cls.actionable = policy._town_space_deposit_actionable(board)
        cls.waits = town_pack_headroom.acquisition_waits(policy, board)
        cls.absent = policy._shelf_dry_run_absent(board, board.store)
        cls.food_adequate = policy._food_adequate(board)
        # The simulated rest of the visit, from the General Store's page.
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: row 16's store page takes row 15's grid map (declared in the module docstring)
        raw = json.loads(cls.journal[SHELF_ROW]["line"])
        raw["grid_map"] = json.loads(cls.journal[MAP_ROW]["line"])["grid_map"]
        answer = next(json.loads(line) for line in cls.journal[HOME_LIST_ROW]["inputs"]
                      if json.loads(line).get("type") == "knowledge")
        pages = json.loads(lzma.decompress((FIXTURE / "pages.json.xz").read_bytes()))
        cls.visit = TownVisit(policy, raw, pages=pages, shelf=answer["knowledge"]["items"],
                              home_answer=answer, driver=driver, scratch=scratch)
        cls.left = None
        try:
            cls.recalled = cls.visit.run(LIMIT)
        except UnknownKey as unknown:
            cls.recalled = False
            cls.left = unknown.args[0]

    def test_record(self):
        journal = self.journal
        self.assertEqual(journal[SHELF_ROW]["reason"], "shop:observe-and-leave")
        self.assertEqual(journal[STOP_ROW]["reason"], STOP)
        board = self.board
        self.assertEqual(board.store.store_type, STORE_GENERAL)
        rations = [item for item in board.store.items if (item.tval, item.sval) == RATION]
        self.assertEqual([(item.count, item.price) for item in rations], [(99, 3)])
        self.assertEqual(board.player.gold, 525568)
        player = board.player
        self.assertEqual(food_supply.carried_rations(board.inventory), 10)
        self.assertEqual(food_supply.trip_rations(player), 11)
        self.assertFalse(self.food_adequate)
        # The premises of the hold: the Home settled, the pack-room pass open, a deposit filed.
        self.assertTrue(self.settled)
        self.assertTrue(self.organizing)
        self.assertIsNotNone(self.deposit)

    def test_the_settled_home_holds_no_purchase(self):
        # Before the fix the deposit read as actionable and the page composed nothing.
        self.assertFalse(self.actionable)
        self.assertFalse(self.waits)
        self.assertFalse(self.absent)

    def test_the_shelf_page_buys_the_rations(self):
        key, reason = self.visit.rows[0]
        self.assertEqual((key, reason), (BUY_RATIONS, "shop:in-store-buy"))
        self.assertEqual(self.visit.events[0][:2], ("buy", STORE_GENERAL))
        carried = sum(item["count"] * food_supply.FOOD_VALUE_BY_SVAL.get(item["sval"], 0)
                      for item in self.visit.raw["inventory"] if item["tval"] == RATION[0])
        self.assertEqual(carried // food_supply.RATION_FOOD_VALUE, 12)

    def test_the_visit_leaves_the_town_without_a_stop(self):
        reasons = [reason for _key, reason in self.visit.rows]
        self.assertFalse([reason for reason in reasons
                          if any(word in (reason or "") for word in STOPPING)])
        self.assertNotIn(STOP, reasons)
        self.assertEqual(self.visit.refusals, [])
        # Bounded: the town's work ends in the walk to the next town within LIMIT decisions.
        self.assertIsNotNone(self.left, reasons[-20:])
        self.assertEqual(self.left[1], LEAVING)
        self.assertLess(len(reasons), LIMIT)


if __name__ == "__main__":
    unittest.main()
