"""The free-strategy slots sell every carried surplus artifact at each town visit while the Home is
full (n1-a life-546, 2026-12-12 follow-up of tests/test_n1a_546_surplus_artifact_sale_1212_recorded.py;
coordinator 2026-12-12 under the owner's 2026-11-26 free-strategy grant for n1-a and n1-b).

Recorded (tests/extract_n1a_546_every_visit_1212_fixture.py):

* ``n1a-546-every-visit-1212``: the 12:25:56 return from the Mountain 45F (turn 19775242), pack
  23/23 at 231.3 lb of a 195.0 lb limit, Home 240/240.  Three carried artifacts no depth band
  selects (★黒のガラドリエル 29.0 lb, ★ペルセウスの金属製スモール・シールド 6.5 lb,
  ★アスクレピオスの六尺棒 16.0 lb) stayed carried: the visit sold a book, bought two purchases and
  left by recall at 22 of 23 stacks.  Every return of 11:34-12:27 repeated it (about 17 round trips).
* ``n1a-546-rebuy-loop-1212``: the 12:44:48 visit (turn 19792712), 239.7 lb of 195.0 lb: row 27
  destroyed one Ration (12 -> 11) as overweight surplus at 234.7 lb (slowdown 1, speed +25, the
  food target 12 Rations), which left 233.7 lb (slowdown 0, +26, target 13); row 30 bought one
  back and row 31 stopped town:blocked:overweight-surplus-rebuy-loop.

Rules: surplus_artifact_sale ``surplus`` (InstanceProfile ``sell_surplus_artifacts``, default off):
with the Home full every carried, known artifact no band selects and a store buys is a sale ware
(sellable_artifacts ``listed``), and the visit's ordinary organization sale offers them first, the
lowest valued first (``organization_ware``).  The food reserve reads the speed without the load's
slowdown (policy_supply ``_compute_supply_ledger``), so the weight relief's own shedding does not
move the target the purchase buys back to.

DECLARED CONSTRUCTED: from ``START`` the visit is simulated (town_visit_sim ``InnVisit``, as the
staff-acquire test's ``_visit``): the recorded shop pages, the Home's ``~9`` list from the policy's
Home catalogue, sale prices from the bot's own valuation; a rest restores HP and SP (the recorded
``town:recover`` rows end so); the Tower's recharge-all fills the carried wands
(morivant_tower ``charges_after_recharge``) at 750 gold a charge; a Rod of Recall's zap activates
the recall.  The rows before ``START`` replay
the recorded keys.  The profile field is set on the restored policy before the replay.

Pins: field on: every surplus artifact is sold, none a band selects, no *Destruction* staff,
Restore Mana or own-realm book, no kind sold or destroyed and bought back, the visit departs;
field off: nothing of the rule is sold and the first visit departs (since 2026-12-13 after selling
its parked room-sale pieces, which every slot sells while the Home is full).  The food reserve
is pinned on the recorded boards themselves (``FoodReserveAcrossTheSlowdownStep``, no simulation):
the target is the same on both sides of the slowdown step and no Ration is surplus before it.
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

import test_n1a_546_staff_acquire_1211_recorded as staff_visit
from hengbot import item_fate, item_need, morivant_tower, realm_spell_book
from hengbot.model import SV_STAFF_DESTRUCTION, TVAL_STAFF
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import post
from test_n1a_546_food_slots_1212_recorded import post as post_recorded

FIXTURES = Path(__file__).with_name("fixtures")
EVERY_VISIT = FIXTURES / "n1a-546-every-visit-1212"
REBUY_LOOP = FIXTURES / "n1a-546-rebuy-loop-1212"
SURPLUS = ("★黒のガラドリエル", "★ペルセウスの金属製スモール・シールド", "★アスクレピオスの六尺棒")
RECHARGE = re.compile(r"\d?a[yn]?\x1b?$")
LIMIT = 300


class RestVisit(staff_visit.InnVisit):
    """The inn trips of ``InnVisit``, a rest that ends recovered, and the Tower's recharge-all."""

    def reply(self, key):
        if key.startswith("R") and key.endswith("\r") and self.raw.get("store") is None:
            following = super().reply(key)
            player = following["player"]
            player["hp"], player["mp"] = player["max_hp"], player["max_mp"]
            return following
        if (self.policy.last_reason or "").endswith("recharge-all") and RECHARGE.fullmatch(key):
            following = copy.deepcopy(self.raw)
            board = {item.slot: item for item in self.board.inventory} if self.board else {}
            for row in following["inventory"]:
                item = board.get(row["slot"])
                if item is None or row["tval"] not in (TVAL_STAFF, 65):
                    continue
                filled = morivant_tower.charges_after_recharge(item)
                following["player"]["gold"] -= 750 * max(0, filled - row["charges"])
                row["charges"] = row["pval"] = filled
            self._quiet(following)
            self.events.append(("recharge",))
            return following
        zap = re.match(r"z([a-z])", key)
        if zap and self.raw.get("store") is None and self.board is not None:
            rod = next((item for item in self.board.inventory if item.slot == zap.group(1)), None)
            if rod is not None and rod.is_recall_rod:
                # The Rod of Recall's zap activates the recall as the scroll's read does.
                following = copy.deepcopy(self.raw)
                following["player"]["recalling"] = True
                self._quiet(following)
                self.events.append(("zap", rod.name))
                return following
        return super().reply(key)


def _visit(fixture, start, *, sale):
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        driver = cli_driver(root)
        with contextlib.redirect_stdout(io.StringIO()):
            policy, journal, steps = load(fixture, root, driver=driver)
            policy._instance_profile = replace(policy._instance_profile,
                                               sell_surplus_artifacts=sale)
            for recorded, supply in steps[:start]:
                policy.choose_key(supply())
                post_recorded(policy, recorded["key"])
        policy._home_disposal.history_path.unlink(missing_ok=True)
        boards = json.loads(lzma.decompress((fixture / "boards.json.xz").read_bytes()))
        raw = json.loads(journal[start]["line"])
        arrival = steps[start][1]()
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
        reasons, board = [], arrival
        kept = {}
        for item in arrival.inventory:
            if (item_need.keep_reason(policy, arrival, item) is not None
                    or (item.tval == TVAL_STAFF and item.sval == SV_STAFF_DESTRUCTION)
                    or realm_spell_book.own_book(policy, arrival, item)
                    or "魔力復活" in item.name):
                kept[item.name] = item.count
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
        carried = {}
        for row in town.raw["inventory"]:
            carried[row["name"]] = carried.get(row["name"], 0) + row["count"]
        return dict(reasons=reasons, events=list(town.events), kept=kept, carried=carried,
                    pack=len(town.raw["inventory"]), arrival_pack=len(arrival.inventory),
                    load=policy._inventory_weight(board),
                    limit=policy._inventory_weight_limit(board),
                    recalling=town.raw["player"]["recalling"])


def _sold(visit):
    return [event[2] for event in visit["events"] if event[0] == "sell"]


def _rebought(visit):
    """Kinds that left the pack (sold or destroyed) and were bought again in the same visit."""
    gone, pairs = set(), []
    for event in visit["events"]:
        if event[0] == "sell":
            gone.add(event[2].split(" {")[0])
        elif event[0] == "destroy":
            gone.add(event[1].split(" {")[0])
        elif event[0] == "buy" and event[2].split(" {")[0] in gone:
            pairs.append(event[2])
    return pairs


class Assertions:
    def test_every_surplus_artifact_is_sold(self):
        sold = _sold(self.visit)
        for name in SURPLUS:
            self.assertEqual(sum(1 for ware in sold if ware.startswith(name)), 1, (name, sold))

    def test_nothing_needed_is_sold(self):
        sold = _sold(self.visit)
        for name, count in self.visit["kept"].items():
            self.assertFalse(any(ware.startswith(name.split(" {")[0]) for ware in sold),
                             (name, sold))
            self.assertGreaterEqual(self.visit["carried"].get(name, 0), min(count, 1), name)

    def test_no_kind_is_bought_back(self):
        self.assertEqual(_rebought(self.visit), [], self.visit["events"])

    def test_the_visit_departs(self):
        tail = self.visit["reasons"][-12:]
        self.assertFalse(any(reason.startswith("town:blocked:")
                             for reason in self.visit["reasons"]), tail)
        self.assertTrue(self.visit["recalling"], tail)


class EveryVisitOn(Assertions, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.visit = _visit(EVERY_VISIT, 9, sale=True)

    def test_three_slots_are_freed(self):
        self.assertLessEqual(self.visit["pack"], self.visit["arrival_pack"] - 3, self.visit["events"])


class RebuyLoopOn(Assertions, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.visit = _visit(REBUY_LOOP, 0, sale=True)

    def test_the_load_is_under_the_limit(self):
        self.assertLessEqual(self.visit["load"], self.visit["limit"], self.visit["events"])


class EveryVisitOff(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.visit = _visit(EVERY_VISIT, 9, sale=False)

    def test_no_artifact_is_sold_and_the_visit_departs(self):
        # Since 2026-12-13 the parked deposits whose fate sells them for room (the broken sword
        # and the axe, room-sale) are sold at the Weaponsmith on every slot (item_reservation
        # ``home-full-retry``, tests/test_n1a_546_exchange_room_sale_1213_recorded.py), so the
        # visit leaves by its ordinary recall at 19 stacks instead of the forced
        # town:repetition-depart:recall at 22.
        sold = _sold(self.visit)
        self.assertFalse([ware for ware in sold if ware.startswith(SURPLUS)], sold)
        self.assertTrue(any(ware.startswith("アンデッドスレイヤーの折れた剣") for ware in sold), sold)
        self.assertNotIn("town:repetition-depart:recall", self.visit["reasons"])
        self.assertTrue(self.visit["recalling"], self.visit["reasons"][-6:])
        self.assertEqual(self.visit["pack"], 19)


class RebuyLoopOff(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.visit = _visit(REBUY_LOOP, 0, sale=False)

    def test_no_artifact_is_sold_and_no_ration_is_bought_back(self):
        sold = _sold(self.visit)
        self.assertFalse([ware for ware in sold if ware.startswith(SURPLUS)], sold)
        self.assertEqual(_rebought(self.visit), [], self.visit["events"])
        self.assertNotIn("town:blocked:overweight-surplus-rebuy-loop", self.visit["reasons"])


class FoodReserveAcrossTheSlowdownStep(unittest.TestCase):
    """The recorded boards of the rebuy loop (no simulation): row 26 at 234.7 lb (slowdown 1, speed
    135) and row 29 at 233.7 lb (slowdown 0, speed 136), one Ration fewer."""

    @classmethod
    def setUpClass(cls):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            with contextlib.redirect_stdout(io.StringIO()):
                policy, _journal, steps = load(REBUY_LOOP, root, driver=cli_driver(root))
                policy._instance_profile = replace(policy._instance_profile,
                                                   sell_surplus_artifacts=False)
                cls.read = {}
                for row, (recorded, supply) in enumerate(steps[:30]):
                    board = supply()
                    if row in (26, 29):
                        ration = next(item for item in board.inventory
                                      if item.tval == 80 and item.sval == 35)
                        cls.read[row] = dict(
                            speed=board.player.speed, count=ration.count,
                            target=policy._supply_ledger(
                                board, policy._planned_depth())["food"].required_departure,
                            surplus=policy._retention_surplus(board, ration))
                    policy.choose_key(board)
                    post_recorded(policy, recorded["key"])

    def test_the_boards_are_the_recorded_step(self):
        self.assertEqual((self.read[26]["speed"], self.read[26]["count"]), (135, 12), self.read)
        self.assertEqual((self.read[29]["speed"], self.read[29]["count"]), (136, 11), self.read)

    def test_the_target_does_not_follow_the_slowdown(self):
        self.assertEqual(self.read[26]["target"], self.read[29]["target"], self.read)

    def test_no_ration_is_surplus_before_the_step(self):
        self.assertEqual(self.read[26]["surplus"], 0, self.read)


if __name__ == "__main__":
    unittest.main()
