"""The free-strategy slots sell a carried artifact no band wears when the full Home and the load
refuse the visit's mandatory supplies (n1-a life-546, 2026-12-12; coordinator 2026-12-12 under the
owner's 2026-11-26 free-strategy grant for n1-a and n1-b).

Recorded: the food-slots checkpoint (tests/test_n1a_546_food_slots_1212_recorded.py,
``n1a-546-food-slots-1212``): pack 23 of 23, Home 240 of 240, 258.2 lb of a 185.0 lb limit, seven
carried artifacts (105.5 lb) that no depth band's set wears; the visit stopped at 02:40:31 (row
101) without the Rations and Teleport scrolls it needed.

Rule (surplus_artifact_sale, InstanceProfile ``sell_surplus_artifacts``, default off): when the
Home is full and the visit needs pack slots or weight it cannot otherwise make, carried artifacts
whose fate is the Home, that no band's set selects, and that sell for gold are sold, lowest value
first, only as many as needed.  The Staff of *Destruction*, Restore Mana, a selected piece and the
character's own books are never sold; with nothing sellable the named stops remain.

Widened the same day (tests/test_n1a_546_surplus_every_visit_1212_recorded.py): with the Home full
every visit sells every such artifact at its ordinary sell stage, so the supplies' stop is no longer
reached and its release (``relief_key``) records nothing on this visit.

DECLARED CONSTRUCTED: the visit from row 101 is simulated (the every-visit test's ``RestVisit``, an
``InnVisit`` as the staff-acquire test's ``_visit``): the town's recorded shop pages
(``boards.json.xz``), the Home's ``~9`` list from the policy's Home catalogue, sale prices from the
bot's own valuation, the inn's waits, the Tower's recharge and the Rod of Recall's zap; the field is
set on the replayed policy's profile.

Pins: field on: ★黒のガラドリエル and the other surplus artifacts are sold, the Rations and Teleport
scrolls are bought, and the visit departs by recall with no named stop; field off: the visit stops
town:blocked:supply-load-retained:food_ready and sells nothing.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import json
import lzma
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

import test_n1a_546_staff_acquire_1211_recorded as staff_visit
from hengbot import item_fate, surplus_artifact_sale
from hengbot.model import TVAL_FOOD, TVAL_SCROLL
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import post
from test_n1a_546_food_slots_1212_recorded import FIXTURE, STOP_ROW, SV_RATION, SV_TELEPORT
from test_n1a_546_food_slots_1212_recorded import post as post_recorded
from test_n1a_546_surplus_every_visit_1212_recorded import RestVisit

GALADRIEL = "★黒のガラドリエル"
STOP = "town:blocked:supply-load-retained:food_ready"
LIMIT = 250


def _visit(*, sale):
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        driver = cli_driver(root)
        with contextlib.redirect_stdout(io.StringIO()):
            policy, journal, steps = load(FIXTURE, root, driver=driver)
            for recorded, supply in steps[:STOP_ROW]:
                policy.choose_key(supply())
                post_recorded(policy, recorded["key"])
        policy._home_disposal.history_path.unlink(missing_ok=True)
        policy._instance_profile = replace(policy._instance_profile, sell_surplus_artifacts=sale)
        boards = json.loads(lzma.decompress((FIXTURE / "boards.json.xz").read_bytes()))
        raw = json.loads(journal[STOP_ROW]["line"])
        arrival = steps[STOP_ROW][1]()
        town_id = policy._effective_town_id(arrival)
        shelf = [staff_visit.raw_item(item) for item in policy._home_knowledge_items]
        answer = copy.deepcopy(raw)
        answer.update({"type": "knowledge",
                       "knowledge": {"category": "home", "menu_key": "9", "items": shelf}})
        prices = {}
        for item in [*policy._home_knowledge_items, *arrival.inventory]:
            prices.setdefault((item.tval, item.sval), item_fate.sale_value(policy, item))
        town = RestVisit(
            policy, raw, pages=boards["pages"][str(town_id)], shelf=shelf, home_answer=answer,
            driver=driver, scratch=root, towns=boards["towns"], town_pages=boards["pages"],
            sale_price=lambda item: prices.get((item["tval"], item["sval"]), 100))
        town.capacity = len(town.shelf)
        reasons = []
        with contextlib.redirect_stdout(io.StringIO()):
            for _ in range(LIMIT):
                board, key = town.decide()
                reasons.append(policy.last_reason)
                if (policy.last_reason.startswith(("town:blocked:", "town:wait-recall"))
                        or town.raw["player"]["recalling"]):
                    break
                if not key:
                    continue
                following = town.reply(key)
                post(policy, key)
                town.raw = following
                if key.startswith("~9"):
                    town.consume_home_answer()
        counts = {(row["tval"], row["sval"]): row["count"] for row in town.raw["inventory"]}
        return dict(
            reasons=reasons, events=list(town.events),
            sales=surplus_artifact_sale.releases(policy),
            rations=counts.get((TVAL_FOOD, SV_RATION), 0),
            teleports=counts.get((TVAL_SCROLL, SV_TELEPORT), 0),
            arrival=({(item.tval, item.sval): item.count for item in arrival.inventory}),
            recalling=town.raw["player"]["recalling"])


class SaleOn(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.visit = _visit(sale=True)

    def test_the_surplus_artifacts_are_sold_at_the_ordinary_sale(self):
        sold = [event[2] for event in self.visit["events"]
                if event[0] == "sell" and event[2].startswith("★")]
        self.assertEqual(sum(1 for name in sold if name.startswith(GALADRIEL)), 1, sold)
        self.assertGreaterEqual(len(sold), 2, sold)
        # The supplies' stop is never reached: its release records nothing.
        self.assertEqual(self.visit["sales"], [])

    def test_the_supplies_are_bought_and_the_visit_departs(self):
        visit, tail = self.visit, self.visit["reasons"][-12:]
        arrival = visit["arrival"]
        self.assertGreater(visit["rations"], arrival.get((TVAL_FOOD, SV_RATION), 0), tail)
        self.assertGreater(visit["teleports"], arrival.get((TVAL_SCROLL, SV_TELEPORT), 0), tail)
        self.assertFalse(any(reason.startswith("town:blocked:") for reason in visit["reasons"]),
                         tail)
        self.assertTrue(visit["recalling"], tail)


class SaleOff(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.visit = _visit(sale=False)

    def test_the_named_stop_remains(self):
        self.assertEqual(self.visit["reasons"][-1], STOP, self.visit["reasons"][-12:])
        self.assertFalse([event for event in self.visit["events"] if event[0] == "sell"])
        self.assertEqual(self.visit["sales"], [])


if __name__ == "__main__":
    unittest.main()
