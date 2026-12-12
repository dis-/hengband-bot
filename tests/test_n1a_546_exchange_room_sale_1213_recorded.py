"""The full Home's parked room-sale pieces are sold before the Angband exchange's named stop, and
the free-strategy slots' release sells a Home ware no band selects when the room is still short
(n1-a life-546, 2026-12-13).

Recorded (tests/extract_n1a_546_exchange_room_sale_1213_fixture.py, ``n1a-546-exchange-room-sale-
1213``): the town-arrival checkpoint of 2026-12-13 01:03:56 (turn 19990881, Amberite Rogue Lv50,
16.0M gold, build bot-8b3955274, profile ``sell_surplus_artifacts`` on), back from the Mountain 45F
with the pack 23 of 23 and the Home 240 of 240; 27 journal rows to the stop
town:blocked:angband-exchange-pack-retained of 01:04:26 (row 26, blockers
``pack-space-required:2``, the band-91 target's telepathy waiting on a net-zero exchange).

Why the room-sale pieces were not sold (read on the recorded boards):

* row 1 (the Home, ``home:full-leave-with-surplus``): the full-Home relief parked its deposits
  (policy_home ``_defer_home_full_deposit``), among them 器用さの指輪 (+3) and 焼棄の青龍刀 (fate
  room-sale, item_fate ``ROOM_SALE``: "sold when the Home needs room");
* rows 3-4 (the Magic shop): one sale, the スターライトの杖, and the visit left for the Home census;
  the parked deposits' retry owner (item_reservation ``home-full-retry``) then refused every sale of
  its pieces to the ``shop-sell`` owner;
* row 21 (the Magic shop again): the organization sale named the ring (policy_town
  ``_find_town_organization_surplus``) but the page's composer was refused it
  (``shop:observe-and-leave``);
* row 26: the inventory pass named the blade (Weaponsmith) and composed nothing, the 12-12 release
  (surplus_artifact_sale ``relief_key``) had no artifact, and the visit stopped by name.

Fix (every slot: a plain defect, the 12-09 relief's rule ``_home_full_deposit_sold_for_room``
applied at every store): while the Home stays full, the parked deposit does not hold a piece whose
fate sells it for room against the shop sale (item_reservation ``item_reserved_by_other``), and a
deposit the full Home refused stays a sale candidate when its fate sells it for room (policy_town
``_find_town_organization_surplus``: after the ring's sale the exchange's own deposit of the blade
was refused, and the blade was then never offered to the Weaponsmith).
And for n1-a/n1-b only (InstanceProfile ``sell_surplus_artifacts``): when the room is still short,
the named stops' release also takes carried non-artifacts whose fate is the Home, that no band
selects and that a store pays for (surplus_artifact_sale ``home_ware``), the lowest valued first,
one at a time; never the *Destruction* staff, the Restore Mana, the own realm books or the
owner's kept-at-Home consumables.

DECLARED CONSTRUCTED:

- the periodic character dump of row 7 is not reproduced by the replay (its dump file is the
  capture's, older than the request: ``dump-unreadable``), so after row 8 the calibration that dump
  derived (the capture's ``_character_calibration_path``) is adopted again, as at the arrival;
- the rows before ``HALT_ROW`` post the recorded keys (from row 21 the fixed policy would sell the
  ring in the Magic shop; the recorded ``Esc`` is posted);
- from ``HALT_ROW`` the visit is simulated (the every-visit test's ``RestVisit``): the town's
  recorded shop pages (the Weaponsmith, not entered this visit, shows an empty page), the Home's
  ``~9`` list from the policy's Home catalogue, sale prices from the bot's own valuation;
- (b)-(d): the halt board's pack edited: the two room-sale pieces replaced by one potion each of
  kinds the owner keeps at Home (tests/test_n1a_546_full_swap_1211_recorded.py ``_kept_potions``),
  so the exchange's room is short again with no room-sale piece; for (d) the three Home-fate
  armour pieces are replaced the same way.

Pins: (a) on the halt board the visit walks to sell the room-sale pieces instead of stopping, and
both are sold in the one visit (with the profile field on and off); (b) with the room-sale pieces
gone and the field on, a Home-fate non-artifact is released and sold (record ``artifact`` false),
nothing kept is sold; (c) the field off, no Home ware is sold and the named stop stays; (d) with
nothing sellable the release offers no ware (the *Destruction* staff, the own books, the
kept-at-Home potions, the carried supplies) and the named stop stays.

The simulation from the halt board is long (an inn trip of the Black Market tour reads the 12-12
every-visit fixture's boards of the other towns); the pins read only the sales, the releases and
whether the named stop came.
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
from hengbot import item_fate, item_need, realm_spell_book, surplus_artifact_sale
from hengbot.model import SV_STAFF_DESTRUCTION, TVAL_STAFF
from hengbot.policy_constants import ANGBAND_EXCHANGE_PACK_RETAINED
from replay_town_arrival import adopt_calibration, cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import UnknownKey, post
from test_n1a_546_food_slots_1212_recorded import post as post_recorded
from test_n1a_546_full_swap_1211_recorded import _kept_potions
from test_n1a_546_surplus_every_visit_1212_recorded import RestVisit

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-exchange-room-sale-1213"
OTHER_TOWNS = Path(__file__).with_name("fixtures") / "n1a-546-every-visit-1212"
HALT_ROW = 26
CALIBRATION_ROW = 8
STOP = "town:blocked:" + ANGBAND_EXCHANGE_PACK_RETAINED
RING, BLADE = "器用さの指輪", "焼棄の青龍刀"
HOME_WARES = ("ブルードラゴン・スケイルメイル", "ドラゴン・シールド", "守りの硬革帽子")
LIMIT = 200


def _edit(raw, policy, names):
    """Replace the pack rows named ``names`` by kept-at-Home potions the pack does not hold."""
    inventory = raw["inventory"]
    known = {(row["tval"], row["sval"]) for row in inventory}
    kept = [row for row in _kept_potions(policy) if (row["tval"], row["sval"]) not in known]
    gone = [row for row in inventory if row["name"].startswith(names)]
    assert len(kept) >= len(gone), ([row["name"] for row in gone], len(kept))
    inventory[:] = kept[:len(gone)] + [row for row in inventory if row not in gone]
    for index, row in enumerate(inventory):
        row["slot"] = "abcdefghijklmnopqrstuvw"[index]


def _visit(*, sale, remove=(), limit=LIMIT):
    """Replay the rows before the halt, then decide on the (edited) halt board and simulate on."""
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        driver = cli_driver(root)
        with contextlib.redirect_stdout(io.StringIO()):
            policy, journal, steps = load(FIXTURE, root, driver=driver)
            policy._instance_profile = replace(policy._instance_profile,
                                               sell_surplus_artifacts=sale)
            for row, (recorded, supply) in enumerate(steps[:HALT_ROW]):
                policy.choose_key(supply())
                post_recorded(policy, recorded["key"])
                if row == CALIBRATION_ROW:
                    adopt_calibration(policy, root / "town-arrival" / "sidecars"
                                      / "_character_calibration_path", root / "runtime")
        policy._home_disposal.history_path.unlink(missing_ok=True)
        boards = json.loads(lzma.decompress((FIXTURE / "boards.json.xz").read_bytes()))
        raw = json.loads(journal[HALT_ROW]["line"])
        if remove:
            _edit(raw, policy, remove)
        arrival = steps[HALT_ROW][1]()
        town_id = policy._effective_town_id(arrival)
        shelf = [staff_visit.raw_item(item) for item in policy._home_knowledge_items]
        answer = copy.deepcopy(raw)
        answer.update({"type": "knowledge",
                       "knowledge": {"category": "home", "menu_key": "9", "items": shelf}})
        prices = {}
        for item in [*policy._home_knowledge_items, *arrival.inventory]:
            prices.setdefault((item.tval, item.sval), item_fate.sale_value(policy, item))
        # The Black Market tour's other towns: the every-visit fixture's boards (12-12).
        others = json.loads(lzma.decompress((OTHER_TOWNS / "boards.json.xz").read_bytes()))
        towns = {**others["towns"], **boards["towns"]}
        town_pages = {**others["pages"], **boards["pages"]}
        town = RestVisit(
            policy, raw, pages=boards["pages"][str(town_id)], shelf=shelf, home_answer=answer,
            driver=driver, scratch=root, towns=towns, town_pages=town_pages,
            sale_price=lambda item: prices.get((item["tval"], item["sval"]), 100))
        town.capacity = len(town.shelf)
        reasons, kept, board, wares = [], {}, None, None
        with contextlib.redirect_stdout(io.StringIO()):
            for _ in range(limit):
                board, key = town.decide()
                if not reasons:
                    # The named stops' wares on the halt board (the release's own selector).
                    wares = [item.name for item in
                             surplus_artifact_sale.relief_candidates(policy, board)]
                    for item in board.inventory:
                        if (item_need.keep_reason(policy, board, item) is not None
                                or (item.tval == TVAL_STAFF and item.sval == SV_STAFF_DESTRUCTION)
                                or realm_spell_book.own_book(policy, board, item)
                                or item_fate.fate(policy, board, item, item_fate.PACK)
                                == item_fate.CARRY):
                            kept[item.name] = item.count
                reasons.append(policy.last_reason)
                if (policy.last_reason.startswith(("town:blocked:", "town:wait-recall"))
                        or town.raw["player"]["recalling"]):
                    break
                if not key:
                    continue
                try:
                    following = town.reply(key)
                except (UnknownKey, KeyError):
                    # A key the simulation does not answer (or a town without a board) ends it.
                    reasons.append("simulation-end")
                    break
                post(policy, key)
                town.raw = following
                if key.startswith("~9"):
                    town.consume_home_answer()
        return dict(reasons=reasons, events=list(town.events), kept=kept, wares=wares,
                    sales=surplus_artifact_sale.releases(policy),
                    recalling=town.raw["player"]["recalling"])


def _sold(visit):
    return [event[2] for event in visit["events"] if event[0] == "sell"]


class RoomSalePieces:
    def test_the_halt_board_walks_to_a_sale(self):
        self.assertNotEqual(self.visit["reasons"][0], STOP, self.visit["reasons"][:6])

    def test_both_room_sale_pieces_are_sold_in_the_visit(self):
        sold = _sold(self.visit)
        for name in (RING, BLADE):
            self.assertEqual(sum(1 for ware in sold if ware.startswith(name)), 1, (name, sold))
        self.assertNotIn(STOP, self.visit["reasons"], self.visit["reasons"][-12:])

    def test_nothing_kept_is_sold(self):
        sold = _sold(self.visit)
        for name in self.visit["kept"]:
            self.assertFalse(any(ware.startswith(name.split(" {")[0]) for ware in sold),
                             (name, sold))


class RoomSaleOn(RoomSalePieces, unittest.TestCase):
    """(a) the profile field on, as recorded."""

    @classmethod
    def setUpClass(cls):
        cls.visit = _visit(sale=True)


class RoomSaleOff(RoomSalePieces, unittest.TestCase):
    """(a) the profile field off: the room-sale rule is every slot's."""

    @classmethod
    def setUpClass(cls):
        cls.visit = _visit(sale=False)


class HomeWareOn(unittest.TestCase):
    """(b) the room-sale pieces gone, the room still short, the field on."""

    @classmethod
    def setUpClass(cls):
        cls.visit = _visit(sale=True, remove=(RING, BLADE))

    def test_a_home_ware_is_released_and_sold(self):
        sold = _sold(self.visit)
        self.assertTrue(self.visit["sales"], self.visit["reasons"][-12:])
        first = self.visit["sales"][0]
        self.assertFalse(first["artifact"], first)
        self.assertTrue(first["name"].startswith(HOME_WARES), first)
        self.assertTrue(any(ware.startswith(first["name"].split(" {")[0]) for ware in sold),
                        (first, sold))

    def test_nothing_kept_is_sold(self):
        sold = _sold(self.visit)
        for name in self.visit["kept"]:
            self.assertFalse(any(ware.startswith(name.split(" {")[0]) for ware in sold),
                             (name, sold))

    def test_the_named_stop_is_not_reached_before_the_sale(self):
        self.assertNotEqual(self.visit["reasons"][0], STOP, self.visit["reasons"][:6])


class HomeWareOff(unittest.TestCase):
    """(c) the same board, the field off."""

    @classmethod
    def setUpClass(cls):
        cls.visit = _visit(sale=False, remove=(RING, BLADE))

    def test_no_home_ware_is_sold_and_the_named_stop_stays(self):
        self.assertEqual(self.visit["reasons"][-1], STOP, self.visit["reasons"][-12:])
        self.assertFalse([ware for ware in _sold(self.visit) if ware.startswith(HOME_WARES)],
                         self.visit["events"])
        self.assertEqual(self.visit["sales"], [])


class NothingSellable(unittest.TestCase):
    """(d) the field on, no room-sale piece and no Home ware left to sell."""

    @classmethod
    def setUpClass(cls):
        cls.visit = _visit(sale=True, remove=(RING, BLADE, *HOME_WARES))

    def test_no_ware_is_offered(self):
        # The *Destruction* staff, the own books, the kept-at-Home potions and the carried
        # supplies are none of the release's wares.
        self.assertEqual(self.visit["wares"], [])

    def test_the_named_stop_stays(self):
        self.assertEqual(self.visit["reasons"][-1], STOP, self.visit["reasons"][-12:])
        self.assertEqual(self.visit["sales"], [])


if __name__ == "__main__":
    unittest.main()
