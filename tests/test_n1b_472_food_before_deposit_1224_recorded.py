"""A starving visit waits for no pack-room deposit nobody makes (n1-b life-472, 2026-12-24 09:53:32,
09:53:55 and 09:54:12, town:blocked:survival:food_ready).

n1-b life-472 (Amberite Warrior-Mage Lv29, 10,912 gold, build bot-ea5302717) came home hungry with
nothing edible and 22 of 23 pack slots used.  The General Store's page held 73 Rations at 4 gold.
Three owners waited for each other:

* the food purchase waits for the Home list (``survival:ration-home-before-purchase``: a Ration at
  Home is taken before one is bought), and the list was not read yet this visit;
* the request of the list (``~9``) waits for a pack-room deposit that is still to be made
  (``not _town_space_deposit_actionable``);
* the deposit's owner (town_pack_headroom ``eligible``) makes none while the player is hungry with
  nothing edible: the food comes first.

So the list was never requested, the General Store was left twice and settled for the visit, and
the town end named the food.  The deposit read as actionable on every board of the visit.

Fix: ``_town_space_deposit_actionable`` reads the same answer as the pass
(``town_pack_headroom.food_comes_first``), as it does for a full Home (2026-12-07) and a settled one
(2026-12-23).

Recorded (tests/extract_n1b_472_food_before_deposit_1224_fixture.py): the town-arrival checkpoint the
live process saved, its first board (decision 8057), and the whole visit from it simulated
(tests/support/town_visit_sim.py).

DECLARED CONSTRUCTED:
* the simulator's store answers; its Home list is the last one the same life read, at 08:28;
* a Ration eaten turns the food state ``normal`` (5,000 food on a hungry 1,000-2,000, below the
  10,000 of ``full``: player/digestion-processor.h).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import town_pack_headroom
from hengbot.model import STORE_GENERAL
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import TownVisit, UnknownKey

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-472-food-before-deposit-1224"
STOP = "town:blocked:survival:food_ready"
RATION = "食料"
LIMIT = 300


class EatingVisit(TownVisit):
    """The visit whose eaten Ration ends the hunger (module docstring)."""

    def reply(self, key):
        eaten = len(self.events)
        following = super().reply(key)
        if any(event == ("use", RATION) for event in self.events[eaten:]):
            following["player"]["food_state"] = "normal"
        return following


class N1b472FoodBeforeDeposit1224RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        holder = TemporaryDirectory()
        cls.addClassCleanup(holder.cleanup)
        scratch = Path(holder.name)
        driver = cli_driver(scratch)
        policy, cls.journal, steps = load(FIXTURE, scratch, driver=driver)
        cls.board = board = steps[0][1]()
        cls.shortage = policy._town_pack_space_shortage(board)
        cls.deposit = policy._find_home_deposit(board)
        cls.scan_owed = policy._home_catalogue_scan_owed()
        cls.edible = policy._find_edible(board)
        cls.eligible = town_pack_headroom.eligible(policy, board)
        cls.actionable = policy._town_space_deposit_actionable(board)
        rest = json.loads(lzma.decompress((FIXTURE / "rest.json.xz").read_bytes()))
        cls.pages = rest["pages"]
        cls.visit = EatingVisit(
            policy, json.loads(cls.journal[0]["line"]), pages=cls.pages,
            shelf=rest["home"]["knowledge"]["items"], home_answer=rest["home"], driver=driver,
            scratch=scratch)
        cls.left = None
        try:
            cls.recalled = cls.visit.run(LIMIT)
        except UnknownKey as unknown:
            cls.recalled = False
            cls.left = unknown.args[0]

    def test_record(self):
        self.assertEqual(self.journal[-1]["reason"], STOP)
        self.assertFalse([row for row in self.journal if (row["key"] or "").startswith("~9")])
        self.assertEqual((self.board.player.gold, self.board.player.food_state), (10912, "hungry"))
        rations = [item for item in self.pages[str(STORE_GENERAL)]["items"] if item["name"] == RATION]
        self.assertEqual([(item["count"], item["price"]) for item in rations], [(73, 4)])
        # The premises of the wait: a full pack, a deposit filed, the list owed, nothing to eat, and
        # the deposit's owner standing back.
        self.assertTrue(self.shortage)
        self.assertIsNotNone(self.deposit)
        self.assertTrue(self.scan_owed)
        self.assertIsNone(self.edible)
        self.assertFalse(self.eligible)

    def test_the_deposit_nobody_makes_is_not_actionable(self):
        self.assertFalse(self.actionable)

    def test_the_visit_reads_the_home_list_first(self):
        self.assertEqual(self.visit.rows[0], ("~9\x1b\x1b", "home:request-knowledge-scan"))

    def test_the_visit_buys_and_eats_its_food(self):
        events = [event for event in self.visit.events if event[0] in {"buy", "use"}]
        self.assertEqual(events[0][:3], ("buy", STORE_GENERAL, RATION))
        self.assertEqual(events[1], ("use", RATION))

    def test_the_visit_leaves_the_town_without_a_stop(self):
        reasons = [reason for _key, reason in self.visit.rows]
        self.assertNotIn(STOP, reasons)
        self.assertFalse([reason for reason in reasons if "town:blocked" in (reason or "")])
        # The simulator answers no walk to the dungeon entrance: the visit ended there.
        self.assertIsNotNone(self.left, reasons[-20:])
        self.assertEqual(self.left[1], "town:travel-entrance")


if __name__ == "__main__":
    unittest.main()
