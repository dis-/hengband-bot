"""Without a Staff of *Destruction* the town visit tours the Black Markets and buys a shelved staff
first, whatever the pack's reserve and weight; scrolls still open nothing; the heartbeat shows the
refused Angband gate; a staff that leaves the pack is recorded with its cause (n1-a life-546,
2026-12-11).

Owner 2026-12-11 (asked how to get n1-a back into Angband), the chosen option 「杖が買えるまで待つ」,
verbatim: 「11-04 の決定は変えません。杖が無い間は町に戻るたびに闇市を全部見回り、杖を最優先で買います。」

Recorded (tests/extract_n1a_546_staff_acquire_1211_fixture.py, ``n1a-546-staff-acquire-1211``): the
town-arrival checkpoint of 2026-12-11 17:21:34 (turn 19589102, town 0, Amberite Rogue Lv50,
14,693,846 gold), no staff carried or at Home since 2026-12-06, the Mountain (dungeon 14) held as
the refused landing's band (``safe_fallback``), 23 of 23 pack slots (eight retained artifacts the
240/240 Home could not take), 242.8 lb of a 185.0 lb limit.  The recorded visit sold a ring at the
Magic shop (22 of 23), looked at the Black Market (52 rows, no staff) and read Word of Recall.

DECLARED CONSTRUCTED:

- the Home's ``~9`` list is built from the checkpoint's own Home catalogue
  (``policy._home_knowledge_items``, 240 rows);
- (b) the town 0 Black Market page gets one Staff of *Destruction* (3 charges, 89,283 gold: a price
  the life paid on 2026-12-01, tests/test_n1a_546_staff_loss_1201_recorded.py) as its first row;
- (a) the other towns' first boards and pages are the ones recorded at 05:37-05:39 the same day
  (tests/fixtures/n1a-546-rod-hoard-1211/boards.json.xz), an inn trip lands there for 500 gold
  (``InnVisit``, as in tests/test_n1a_546_rod_hoard_1211_recorded.py), and the remembered Black
  Market pages of the checkpoint are aged past their restock window (the tour passes over a market
  that cannot have restocked, bm_tour ``_market_unrestocked``);
- (c) a Scroll of *Destruction* added to the pack; (b2) a ration stack added to the pack (23 of 23);
- the staff-loss boards: the recorded Angband 77F board of 2026-12-01 (turn 9995433,
  tests/fixtures/n1a-546-staff-loss-1201) and the next board with the staff gone and the game's line
  that board printed (quoted in that test's docstring).

Pins: (a) the visit with no staff arms the Black Market tour and looks at the Black Market of
every town it may shop in; (b) with the staff shelved it is the first purchase of the Black Market's
page at 22 of 23 slots and 242.8 lb (town_pack_budget ``destruction_staff_reserve_use`` /
``destruction_staff_step_admits``), and at 23 of 23 the refusal starts the inventory pass
(policy_shop ``_next_purchase``), and after the purchase the staff is the means with
``destruction`` gone from the 50F gate; (c) a scroll alone opens no 50F gate; (d) the heartbeat's
``angband_gate`` names ``destruction`` while ``next_gate`` is the Mountain's; (e) the staff-loss
record.

Revert proof (results in the commit message): each production hunk reverted makes its pin fail.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import gzip
import io
import json
import lzma
import re
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import (bm_destruction_fund, bm_tour, destruction_use, item_fate, life_records,
                     staff_loss_record, town_pack_budget, town_pack_headroom)
from hengbot.model import (DUNGEON_ANGBAND, STORE_BLACK, SV_SCROLL_STAR_DESTRUCTION,
                           SV_STAFF_DESTRUCTION, TVAL_SCROLL, TVAL_STAFF, parse_snapshot)
from hengbot.policy_constants import DESTRUCTION_GATE_LABEL
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import TownVisit, UnknownKey, post

FIXTURES = Path(__file__).with_name("fixtures")
FIXTURE = FIXTURES / "n1a-546-staff-acquire-1211"
OTHER_TOWNS = FIXTURES / "n1a-546-rod-hoard-1211" / "boards.json.xz"
STAFF_LOSS = FIXTURES / "n1a-546-staff-loss-1201" / "boards.jsonl.gz"
STAFF_NAME = "*破壊*の杖 (3回分)"
STAFF_PRICE = 89283
INN = re.compile(r"\x1b?\d?m([a-d])$")
INN_FARE = 500
LIMIT = 300
MOUNTAIN = 14
TOUR_REASON = bm_tour.TRAVEL_REASON


def raw_item(item):
    """A pack/Home row of the protocol for ``item`` (the Home list's construction)."""
    row = {"ac": item.ac, "aware": item.aware, "charges": item.charges, "charging": item.charging,
           "count": item.count, "damage_dice": {"num": item.damage_dice_num,
                                                "sides": item.damage_dice_sides},
           "fully_known": item.fully_known, "inscription": item.inscription,
           "is_artifact": item.is_artifact, "artifact_id": item.artifact_id,
           "is_bounty": item.is_bounty, "is_broken": item.is_broken, "is_cursed": item.is_cursed,
           "is_ego": item.is_ego, "is_equipment": item.is_equipment, "known": item.known,
           "known_flags": sorted(item.known_flags), "name": item.name, "pval": item.pval,
           "sval": item.sval, "to_a": item.to_a, "to_d": item.to_d, "to_h": item.to_h,
           "tval": item.tval, "weight": item.weight}
    if item.tval == 66:
        row["charging_count"] = item.charging_count or 0
    if item.light_turns is not None:
        row["light_turns"] = item.light_turns
    if item.weapon_proficiency_rank is not None:
        row["weapon_proficiency_rank"] = item.weapon_proficiency_rank
        row["weapon_proficiency"] = item.weapon_proficiency
    return row


def staff_row(template):
    row = copy.deepcopy(template)
    row.update({"tval": TVAL_STAFF, "sval": SV_STAFF_DESTRUCTION, "name": STAFF_NAME, "charges": 3,
                "pval": 3, "price": STAFF_PRICE, "weight": 50, "known_flags": [], "count": 1,
                "is_equipment": False, "is_ego": False, "is_artifact": False})
    return row


class InnVisit(TownVisit):
    """A ``TownVisit`` that follows the visit's inn trips to the towns recorded at 05:37
    (DECLARED CONSTRUCTED, tests/test_n1a_546_rod_hoard_1211_recorded.py's)."""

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


def _age_black_markets(policy):
    """The remembered Black Market pages as past their restock window (DECLARED CONSTRUCTED)."""
    pages = policy._in_store_attribute("_shelf_evidence").get("pages", {})
    for (town, store) in list(pages):
        if store == STORE_BLACK:
            del pages[(town, store)]


def _visit(*, staff=False, tour=False):
    """Run the recorded arrival through the simulated town to its departure (the recall read) or a
    stop.  After a purchase of the staff each board records the 50F+ answers (``after``)."""
    from hengbot import alternate_lease
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        driver = cli_driver(root)
        with contextlib.redirect_stdout(io.StringIO()):
            policy, journal, _steps = load(FIXTURE, root, driver=driver)
        policy._home_disposal.history_path.unlink(missing_ok=True)
        boards = json.loads(lzma.decompress((FIXTURE / "boards.json.xz").read_bytes()))
        others = json.loads(lzma.decompress(OTHER_TOWNS.read_bytes()))
        first = json.loads(journal[0]["line"])
        shelf = [raw_item(item) for item in policy._home_knowledge_items]
        answer = copy.deepcopy(first)
        answer.update({"type": "knowledge",
                       "knowledge": {"category": "home", "menu_key": "9", "items": shelf}})
        pages = copy.deepcopy(boards["pages"]["0"])
        if staff:
            market = pages[str(STORE_BLACK)]
            market["items"].insert(0, staff_row(market["items"][0]))
            market["stock_num"] = len(market["items"])
        towns = {**others["towns"], "0": boards["towns"]["0"]}
        town_pages = {**others["pages"], "0": pages}
        if tour:
            _age_black_markets(policy)
        prices = {}
        for item in policy._home_knowledge_items:
            prices.setdefault((item.tval, item.sval), item_fate.sale_value(policy, item))
        town = InnVisit(policy, first, pages=pages, shelf=shelf, home_answer=answer, driver=driver,
                        scratch=root, towns=towns, town_pages=town_pages,
                        sale_price=lambda item: prices.get((item["tval"], item["sval"]), 100))
        town.capacity = len(town.shelf)
        reasons, market_boards, after = [], [], []
        board = None
        with contextlib.redirect_stdout(io.StringIO()):
            for _ in range(LIMIT):
                board, key = town.decide()
                reason = policy.last_reason
                reasons.append((reason, key))
                if board.store is not None and board.store.store_type == STORE_BLACK:
                    market_boards.append((policy._effective_town_id(board), board, key, reason))
                if any(event[0] == "buy" and event[2].startswith("*破壊*の杖") for event in town.events):
                    after.append(dict(reason=reason, holds=destruction_use.holds_means(policy, board),
                                      qualifies=alternate_lease.angband_qualifies(policy, board),
                                      unmet=life_records.angband_gate(policy, board)["unmet"],
                                      alternate=policy._alternate_dungeon))
                if town.raw["player"]["recalling"] or reason.startswith(
                        ("town:blocked:", "town:wait-recall")):
                    break
                if not key:
                    continue
                try:
                    following = town.reply(key)
                except UnknownKey:
                    break
                post(policy, key)
                town.raw = following
                if key.startswith("~9"):
                    town.consume_home_answer()
        return dict(after=after, events=town.events, reasons=reasons, market=market_boards,
                    last=board, tour=bm_tour.facts(policy),
                    candidates=tuple(policy._cross_town_candidate_order(board)))


def _arrival():
    """(policy, first board) of the recorded arrival, the first decision made."""
    scratch = TemporaryDirectory()
    root = Path(scratch.name)
    with contextlib.redirect_stdout(io.StringIO()):
        policy, journal, _steps = load(FIXTURE, root, driver=cli_driver(root))
        # The process's Home transaction history an earlier visit wrote (as ``_visit``).
        policy._home_disposal.history_path.unlink(missing_ok=True)
        first = parse_snapshot(json.loads(journal[0]["line"]), policy._monrace_knowledge)
        policy.choose_key(first)
    return scratch, policy, first


def _buys(events):
    return [event for event in events if event[0] == "buy"]


class StaffAcquireVisit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.staff = _visit(staff=True)
        cls.scratch, cls.policy, cls.first = _arrival()

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def test_arrival_is_the_recorded_lockout(self):
        first, policy = self.first, self.policy
        self.assertEqual(len(first.inventory), 23)
        self.assertFalse(destruction_use.holds_means(policy, first))
        self.assertEqual(policy._alternate_dungeon, MOUNTAIN)
        self.assertGreater(policy._inventory_weight(first), policy._inventory_weight_limit(first))

    # (b) ------------------------------------------------------------------------------------
    def test_the_shelved_staff_is_the_markets_first_purchase(self):
        buys = _buys(self.staff["events"])
        self.assertTrue(buys, self.staff["reasons"][-12:])
        # The mandatory food the General Store sells goes first since the forced step reads the
        # relief's residual load (overweight_departure ``forced_residual``, n1a-546-packfull-food);
        # the staff is the Black Market's first purchase and ahead of every other store's.
        market = [index for index, buy in enumerate(buys) if buy[1] == STORE_BLACK]
        self.assertTrue(market, buys)
        self.assertTrue(buys[market[0]][2].startswith("*破壊*の杖"), buys)
        # 2026-12-12: the full-Home exchange may be planned before the Black Market visit (the
        # equipment search's wall-clock budget decides), and the Word of Recall scrolls its trip
        # needs are then bought first; mandatory supplies only may precede the staff.
        self.assertTrue(all(buy[1] == 0 or buy[2].startswith("帰還の詔の巻物")
                            for buy in buys[:market[0]]), buys)
        # Bought on the page the visit entered with 22 of 23 slots (the four-slot reserve left
        # none) and over the tolerated weight.
        board = self.staff["market"][0][1]
        # 21 when the full-Home exchange ran first (a stack it made surplus was sold).
        self.assertIn(len(board.inventory), (21, 22))
        self.assertGreater(self.policy._inventory_weight(board),
                           self.policy._inventory_weight_limit(board))

    def test_after_the_purchase_the_staff_is_the_means(self):
        # The 11-17 re-check of each town visit (alternate_lease.challenge / angband_hold.settle)
        # reads this answer: the bought staff is the means and "destruction" leaves the 50F gate.
        # FINDING (not pinned): the landing still misses "telepathy" -- the visit target worn at
        # the departure (chosen band 91) carries no telepathy piece although four are at Home --
        # so the Mountain stays the band until that is answered (reported, outside this change).
        after = self.staff["after"]
        self.assertTrue(after, self.staff["reasons"][-10:])
        self.assertTrue(after[-1]["holds"], after[-1])
        self.assertNotIn(DESTRUCTION_GATE_LABEL, after[-1]["unmet"], after[-1])

    def test_a_full_pack_starts_the_inventory_pass(self):
        # (b2) 23 of 23 at the Black Market's page: the staff cannot be bought, and the refusal
        # starts the inventory pass (the full-pack refusal's own relief).
        policy = self.policy
        boards = json.loads(lzma.decompress((FIXTURE / "boards.json.xz").read_bytes()))
        page = copy.deepcopy(boards["pages"]["0"][str(STORE_BLACK)])
        page["items"].insert(0, staff_row(page["items"][0]))
        page["stock_num"] = len(page["items"])
        board = parse_snapshot({**_raw_board(), "store": page}, policy._monrace_knowledge)
        self.assertEqual(len(board.inventory), 23)
        bm_destruction_fund.observe(policy, board)
        self.assertTrue(bm_destruction_fund.staff_pending(policy, board))
        policy._pack_headroom_visit = None
        # DECLARED CONSTRUCTED: the recorded arrival's open equipment swap (its Home deposit refused
        # by the full Home) is over; the inventory pass never starts beside an open swap.
        policy._equipment_transaction_session = None
        policy._shop_selection_commits = True
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertIsNone(policy._next_purchase(board))
        finally:
            policy._shop_selection_commits = False
        self.assertEqual(policy._shop_selector_diagnostics.get("pack_refusal"),
                         "full-pack-priority-ware")
        self.assertTrue(town_pack_headroom.organizing(policy, board))

    # (c) ------------------------------------------------------------------------------------
    def test_a_scroll_alone_opens_no_50f_gate(self):
        policy, first = self.policy, self.first
        scroll = replace(next(item for item in first.inventory if item.tval == TVAL_SCROLL),
                         sval=SV_SCROLL_STAR_DESTRUCTION, name="*破壊*の巻物", count=5, slot="x")
        board = replace(first, inventory=(*first.inventory, scroll))
        self.assertFalse(destruction_use.holds_means(policy, board))
        landing = policy._dungeon_entry_depth(board, DUNGEON_ANGBAND, via_recall=True)
        self.assertGreaterEqual(landing, 50)
        self.assertIn(DESTRUCTION_GATE_LABEL,
                      policy._missing_required_abilities(board, landing, owned=True))
        self.assertIn(DESTRUCTION_GATE_LABEL, life_records.angband_gate(policy, board)["unmet"])
        # The staff's reserve and step stay the staff's: the scroll gets neither.
        self.assertEqual(town_pack_budget.destruction_staff_reserve_use(policy, board, scroll), 0)

    # (d) ------------------------------------------------------------------------------------
    def test_heartbeat_shows_the_refused_angband_gate(self):
        current = life_records.current(self.policy, self.first, 0.0)
        self.assertEqual(current["next_gate"]["unmet"], [])
        self.assertIn(DESTRUCTION_GATE_LABEL, current["angband_gate"]["unmet"])
        self.assertGreaterEqual(current["angband_gate"]["depth"], 50)
        self.assertEqual(current["alternate"]["dungeon"], MOUNTAIN)


_RAW = {}


def _raw_board():
    if "first" not in _RAW:
        with lzma.open(FIXTURE / "journal.jsonl.xz", "rt", encoding="utf-8") as stream:
            _RAW["first"] = json.loads(json.loads(stream.readline())["line"])
    return copy.deepcopy(_RAW["first"])


class StaffTourVisit(unittest.TestCase):
    """(a) The visit with no staff carried tours the Black Markets."""

    @classmethod
    def setUpClass(cls):
        cls.visit = _visit(tour=True)

    def test_every_towns_black_market_is_looked_at(self):
        visit = self.visit
        towns = {town for town, _board, _key, _reason in visit["market"]}
        self.assertTrue(visit["tour"]["armed"], visit["tour"])
        self.assertLessEqual({0, *visit["candidates"]}, towns)


class StaffLossRecord(unittest.TestCase):
    """(e) staff_loss_record on the recorded acid board and constructed next boards."""

    @classmethod
    def setUpClass(cls):
        from hengbot.monrace_knowledge import load_monrace_knowledge
        from tests.support.recorded import EDIT
        monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        with gzip.open(STAFF_LOSS, "rt", encoding="utf-8") as stream:
            raws = {raw["turn"]: raw for raw in map(json.loads, stream)}
        cls.acid_raw = raws[9995433]
        cls.monrace = monrace

    def _next(self, *, messages=(), drop_staff=True, store=None):
        raw = copy.deepcopy(self.acid_raw)
        raw["turn"] += 1
        if drop_staff:
            raw["inventory"] = [row for row in raw["inventory"]
                                if not (row["tval"] == TVAL_STAFF and row["sval"] == SV_STAFF_DESTRUCTION)]
        raw["messages"] = list(messages)
        return parse_snapshot(raw, self.monrace)

    def test_the_acid_breath_is_recorded_with_its_turn_depth_and_cause(self):
        losses = staff_loss_record.StaffLosses()
        before = parse_snapshot(copy.deepcopy(self.acid_raw), self.monrace)
        losses.note(before, ";2", "explore", 0.0)
        losses.note(self._next(messages=("*破壊*の杖 (5回分)(r)が壊れてしまった！",)), "q1", "x", 1.0)
        self.assertEqual(losses.total, 1)
        row = losses.rows[0]
        self.assertEqual((row["turn"], row["depth"], row["cause"], row["units"], row["charges"]),
                         (9995434, 77, "destroyed", 1, 5))
        self.assertEqual(row["key"], ";2")

    def test_causes_without_a_message(self):
        before = parse_snapshot(copy.deepcopy(self.acid_raw), self.monrace)
        for key, cause in (("0kc", "destroyed-by-bot"), ("dc", "dropped"), (";2", "unexplained")):
            with self.subTest(key=key):
                losses = staff_loss_record.StaffLosses()
                losses.note(before, key, "r", 0.0)
                losses.note(self._next(), ";2", "r", 1.0)
                self.assertEqual(losses.rows[-1]["cause"], cause)

    def test_a_home_deposit_is_no_loss_and_the_record_survives_a_restart(self):
        losses = staff_loss_record.StaffLosses()
        before = parse_snapshot(copy.deepcopy(self.acid_raw), self.monrace)
        losses.note(before, "d", "r", 0.0)
        losses.last["store"] = 7  # the deposit's Home page (STORE_HOME)
        losses.note(self._next(), "x", "r", 1.0)
        self.assertEqual(losses.total, 0)
        restored = staff_loss_record.StaffLosses.from_record(
            json.loads(json.dumps(losses.as_record())))
        self.assertEqual(restored.last, losses.last)

    def test_used_up(self):
        losses = staff_loss_record.StaffLosses()
        before = parse_snapshot(copy.deepcopy(self.acid_raw), self.monrace)
        losses.note(before, "u", "r", 0.0)
        raw = copy.deepcopy(self.acid_raw)
        raw["turn"] += 1
        for row in raw["inventory"]:
            if row["tval"] == TVAL_STAFF and row["sval"] == SV_STAFF_DESTRUCTION:
                row["charges"] = row["pval"] = 0
        losses.note(parse_snapshot(raw, self.monrace), ";2", "r", 1.0)
        self.assertEqual(losses.rows[-1]["cause"], "used-up")

    def test_the_life_summary_keeps_the_rows(self):
        with TemporaryDirectory() as tmp:
            policy = mock.Mock(spec=[])
            policy._life_summary_path = Path(tmp) / life_records.SUMMARY_FILE
            before = parse_snapshot(copy.deepcopy(self.acid_raw), self.monrace)
            life_records.observe(policy, before, ";2", "explore", None, 0.0, 10_000)
            life_records.observe(policy, self._next(messages=(
                "*破壊*の杖 (5回分)(r)が壊れてしまった！",)), ";2", "explore", None, 1.0, 10_000)
            record = life_records.state(policy).as_record()
        self.assertEqual(record["destruction_staff_losses"]["rows"][0]["cause"], "destroyed")
        self.assertEqual(record["destruction_staff"]["destroyed"], 1)


if __name__ == "__main__":
    unittest.main()
