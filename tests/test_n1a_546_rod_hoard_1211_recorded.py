"""The rods past a carried rod keeper's count are surplus: the overweight visit sells them, its load
drops two slowdown steps and the rations are bought (n1-a life-546, 2026-12-11; owner 2026-11-14
「1本持ち歩く」, 2026-11-26 「50F以降は全感知のロッドを持つ」, coordinator 2026-12-11 in DECISIONS.md).

Recorded (tests/extract_n1a_546_rod_hoard_1211_fixture.py, ``n1a-546-rod-hoard-1211``): the
town-arrival checkpoint of 05:37:53 (turn 19498763, town 3, Amberite Rogue Lv50, 14,472,555 gold),
332.4 lb of a 185.0 lb limit (221.9 lb tolerated, 332.9 lb the top of its slowdown step 3), with 44
Rods of Teleport Other (66.0 lb) and 17 Rods of Detection (25.5 lb), the Home full (240/240).  Both
stacks were reserved whole (teleport_away_carry and deep_detection_rod ``retained_count`` returned
``item.count``), so nothing but one *Destruction* scroll could be shed; the forced step admitted a
ration only after one was eaten (food 15 of 19), the Black Market tour spent the buy stage's
deadline, and the visit stopped town:blocked:stage-deadline:buy at 05:39:33.

Fix: the keepers keep ``CARRY_RODS`` (1 and 3); the rods past them are surplus that the weight
relief sells (policy_home ``_overweight_surplus_sale_key``) and the Magic shop's ordinary device sale
takes at each visit (policy_shop ``_find_device_sale``), so a dive's pickups never pile up again.  The
relief's walk to the Magic shop was refused while the town end named the weight's own stop
(``survival:inventory_weight_ready``) and the rods were destroyed instead: overweight_departure
``release_home_route_terminal`` now ends that stop too.  Two more losses showed once the rods
were surplus (owner 2026-11-22: what has a sale value is sold, destroyed only when unsellable): the
sale's attempt count (policy_shop ``_store_sell_key``) was advanced on every composition, so the
inscription, a composed sale another owner's leave replaced and the re-entry's inscription spent
``SELL_ATTEMPT_LIMIT`` before the Rods of Detection were offered and the 14 were destroyed (an
attempt is now a refused sale only); and the walk to a buyer tried the first buyer alone, so the
*Destruction* scroll was destroyed when the Alchemist was unavailable (policy_home
``_overweight_surplus_sale_key`` now tries each buyer in order).

The simulation (tests/support/town_visit_sim) runs town 3, the inn trip to town 0 the visit decides
and town 0 to the next inn trip (``InnVisit``, DECLARED CONSTRUCTED: an inn trip lands on the town's
first recorded board with that town's recorded store pages and costs 500 gold; a key of nothing
leaves the board unchanged).  The recorded journal's rows after row 0 cannot be replayed: the fixed
visit leaves the recorded path at its first sale.

Revert proof: with ``CARRY_RODS`` read as the whole stack the simulated visit sheds no rod and stays at
slowdown 3; with the weight stop not released the Rods of Teleport Other are destroyed, not sold.  The
per-composition attempt count and the first-buyer walk were reverted by hand on this fixture: the 14
Rods of Detection and the scroll were destroyed.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import json
import lzma
import re
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import deep_detection_rod, item_fate, overweight_departure, teleport_away_carry
from hengbot.angband_finale import slowdown
from hengbot.model import StoreState
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import TownVisit, UnknownKey, post

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-rod-hoard-1211"
TELEPORT_OTHER, DETECTION, RATION = "テレポート・アウェイのロッド", "全感知のロッド", "食料"
STORE_MAGIC = 5
# An inn trip (bm_tour / the town travel: ``m`` and the town's letter, a count before it).
INN = re.compile(r"\x1b?\d?m([a-d])$")
# The inn trips simulated before the run ends: town 3 to town 0, and town 0's next.
INN_TRIPS = 2
INN_FARE = 500
LIMIT = 300


class InnVisit(TownVisit):
    """A ``TownVisit`` that follows the visit's inn trips across towns (DECLARED CONSTRUCTED)."""

    def __init__(self, *args, towns, town_pages, **kwargs):
        super().__init__(*args, **kwargs)
        self.towns, self.town_pages = towns, town_pages

    def reply(self, key):
        if key == "":
            following = copy.deepcopy(self.raw)
            self._quiet(following)
            return following
        match = INN.search(key)
        if match is None or self.raw.get("store") is not None:
            return super().reply(key)
        town = "abcd".index(match.group(1))
        first = self.towns[str(town)]
        following = copy.deepcopy(self.raw)
        for field in ("grid_map", "floor"):
            following[field] = copy.deepcopy(first[field])
        following["player"]["y"], following["player"]["x"] = first["player"]["y"], first["player"]["x"]
        following["player"]["gold"] -= INN_FARE
        following["store"] = None
        following["turn"] += 10
        self._quiet(following)
        self.pages = {int(store): copy.deepcopy(page)
                      for store, page in self.town_pages.get(str(town), {}).items()}
        self.cells = {(c["y"], c["x"]): c["s"] for c in following["grid_map"]["cells"] if "s" in c}
        self.entrance = {}
        for cell, store in sorted(self.cells.items()):
            self.entrance.setdefault(store, cell)
        self.events.append(("inn", town))
        return following


def _count(board, name) -> int:
    return sum(item.count for item in board.inventory if item.name.startswith(name))


def _visit():
    """Run the recorded arrival to its ``INN_TRIPS``-th inn trip, a departure or a stop."""
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        driver = cli_driver(root)
        boards = json.loads(lzma.decompress((FIXTURE / "boards.json.xz").read_bytes()))
        policy, journal, _steps = load(FIXTURE, root, driver=driver)
        policy._home_disposal.history_path.unlink(missing_ok=True)
        # The store's price of a sold ware (DECLARED CONSTRUCTED: the known sale value).
        prices = {}
        for item in policy._home_knowledge_items:
            prices.setdefault((item.tval, item.sval), item_fate.sale_value(policy, item))
        knowledge = boards["knowledge"]
        shelf = [{k: v for k, v in item.items() if k != "slot"}
                 for item in knowledge["knowledge"]["items"]]
        town = InnVisit(policy, json.loads(journal[0]["line"]), pages=copy.deepcopy(boards["pages"]["3"]),
                        shelf=shelf, home_answer=knowledge, driver=driver, scratch=root,
                        sale_price=lambda item: prices.get((item["tval"], item["sval"]), 100),
                        towns=boards["towns"], town_pages=boards["pages"])
        town.capacity = len(town.shelf)
        first = board = device_sale = None
        trips = 0
        with contextlib.redirect_stdout(io.StringIO()):
            for _ in range(LIMIT):
                board, key = town.decide()
                if first is None:
                    first = board
                    # The Magic shop's ordinary device sale, read on the arrival board.
                    ware = policy._find_device_sale(replace(board, store=StoreState(STORE_MAGIC)))
                    device_sale = ware.name if ware is not None else None
                reason = policy.last_reason
                trips += bool(INN.search(key or ""))
                if (trips >= INN_TRIPS or reason.startswith(
                        ("town:blocked:", "town:recall-to-", "town:repetition-depart:", "town:depart"))):
                    break
                try:
                    following = town.reply(key)
                except UnknownKey:
                    break
                post(policy, key)
                town.raw = following
                if key.startswith("~9"):
                    town.consume_home_answer()
        limit = policy._inventory_weight_limit(board)
        return dict(device_sale=device_sale, first=first, last=board, reason=policy.last_reason, events=town.events,
                    rows=town.rows, weight=policy._inventory_weight(board), limit=limit,
                    first_weight=policy._inventory_weight(first))


class RodHoardVisit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixed = _visit()

    def test_arrival_is_the_recorded_load(self):
        first = self.fixed["first"]
        self.assertEqual((_count(first, TELEPORT_OTHER), _count(first, DETECTION)), (44, 17))
        self.assertEqual(slowdown(self.fixed["first_weight"], self.fixed["limit"]), 3)

    def test_surplus_rods_are_sold_and_the_kept_rods_stay(self):
        sold = [event for event in self.fixed["events"] if event[0] == "sell"]
        self.assertIn(("sell", STORE_MAGIC, TELEPORT_OTHER, 43), sold)
        self.assertIn(("sell", STORE_MAGIC, DETECTION, 14), sold)
        last = self.fixed["last"]
        self.assertEqual(_count(last, TELEPORT_OTHER), teleport_away_carry.CARRY_RODS)
        self.assertEqual(_count(last, DETECTION), deep_detection_rod.CARRY_RODS)

    def test_nothing_is_destroyed(self):
        # Every ware the relief shed had a buyer in town 3 (owner 2026-11-22).
        self.assertEqual([event for event in self.fixed["events"] if event[0] == "destroy"], [])

    def test_magic_shop_takes_the_surplus_rods_at_any_visit(self):
        # Not only under the weight relief: the ordinary device sale sells what a dive picked up.
        self.assertIn(self.fixed["device_sale"], (TELEPORT_OTHER, DETECTION))

    def test_load_drops_two_slowdown_steps(self):
        self.assertLessEqual(slowdown(self.fixed["weight"], self.fixed["limit"]), 1)

    def test_rations_are_bought_and_the_visit_leaves_without_a_stop(self):
        bought = sum(event[3] for event in self.fixed["events"]
                     if event[0] == "buy" and event[2].startswith(RATION))
        self.assertGreaterEqual(bought, 3)
        self.assertFalse(any(reason.startswith("town:blocked:") for _, reason in self.fixed["rows"]))
        self.assertFalse(self.fixed["reason"].startswith("town:blocked:"))

    def test_revert_whole_stack_keeps_every_rod(self):
        with mock.patch.object(teleport_away_carry, "CARRY_RODS", 10**6), \
                mock.patch.object(deep_detection_rod, "CARRY_RODS", 10**6):
            reverted = _visit()
        last = reverted["last"]
        self.assertEqual((_count(last, TELEPORT_OTHER), _count(last, DETECTION)), (44, 17))
        self.assertEqual(slowdown(reverted["weight"], reverted["limit"]), 3)
        self.assertNotIn(reverted["device_sale"], (TELEPORT_OTHER, DETECTION))

    def test_revert_weight_stop_destroys_the_rods(self):
        def home_terminal_only(policy):
            if policy._town_blocked_reason == overweight_departure.HOME_ROUTE_TERMINAL:
                policy._town_blocked_reason = None
        with mock.patch.object(overweight_departure, "release_home_route_terminal", home_terminal_only):
            reverted = _visit()
        self.assertNotIn(("sell", STORE_MAGIC, TELEPORT_OTHER, 43), reverted["events"])
        self.assertEqual(_count(reverted["last"], TELEPORT_OTHER), teleport_away_carry.CARRY_RODS)


if __name__ == "__main__":
    unittest.main()
