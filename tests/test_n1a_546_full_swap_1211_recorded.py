"""After the Staff of *Destruction* is bought, the visit wears the band-91 target from the full Home
by a net-zero exchange, or stops by name when no pack slot can legally be made (n1-a life-546,
2026-12-11).

Recorded: the staff-acquire checkpoint (tests/test_n1a_546_staff_acquire_1211_recorded.py, 2026-12-11
17:21:34): Amberite Rogue Lv50, pack 23 of 23 (seven retained artifacts, owner 2026-11-20), Home 240
of 240 (234 rows the fates keep), 242.8 lb of a 185.0 lb limit, the Mountain held as the refused
Angband landing's band.  Before the fix the visit's first plan put eight carried pieces into the full
Home (the Home read as having room: the capacity fact is cleared at each visit and the current
census was not read), the first deposit was refused, and the visit's failed-deposit record discarded
the band-91 target the staff purchase decided (the Home's テレパシーのアミュレット, ドラゴン・ブーツ, ★射手
バルド王のロング・ボウ, ★ヌンチャク『龍争虎鬪』); the visit left for the Mountain with telepathy unmet.

DECLARED CONSTRUCTED:

- the staff-acquire test's own constructions (its ``_visit``): the Home's ``~9`` list from the
  checkpoint's catalogue, the Staff of *Destruction* on the town 0 Black Market page, the other
  towns' boards of 05:37 and the inn trips;
- the wear and take-off of the visit move the piece's object abilities into the player's
  ``equipment`` source (town_visit_sim ``reflect_worn_abilities``: the game recomputes them; the
  recorded board's do not move), and the Tower of Sorcery's recharge-all, which the simulation
  does not model, is answered (``_recharged``: every rechargeable stack filled, its price paid);
- (a) the exchange visit: AT the named stop of (c), with the pack at 23 of 23 and the Home at 240
  of 240, the pack's two least valued retained artifacts (☆フランベルジュ『ユーレイカ』 and
  ☆ショート・ボウ『エルヴァギル』) become 5 Scrolls of Light and 5 Scrolls of Treasure Detection,
  stacks the 2026-11-22 rule lets be sold (town_pack_headroom ``preservable``), placed after the
  pack's scrolls; the visit then goes on;
- (b) the failed-deposit memory: the visit's full-Home record set on the arrival board and two
  plans built by hand (a deposit first; a withdrawal then the deposit into its entry).

Pins: (c) the recorded pack (every stack retained, the staff bought) stops by name,
``town:blocked:angband-exchange-pack-retained``, with the carried stacks recorded, and reads no
recall; (a) from that stop with the two releasable stacks the inventory pass sells them, the
テレパシーのアミュレット is worn by a withdraw-first exchange (the Home never above its 240 entries),
the Angband gate's unmet list is empty and the departure zaps the Rod of Recall for Angband;
(b) the failed-deposit memory still blocks a plan that needs a new Home entry and keeps the
net-zero one.

Revert proof (results in the commit message): each production hunk reverted makes a pin fail.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import alternate_lease, item_fate, life_records, morivant_tower, wand_tower_recharge
from hengbot.equipment_transaction_planner import (
    PHASE_HOME_FINALIZE,
    PHASE_HOME_PREPARE,
    EquipmentTransaction,
    EquipmentTransactionPlan,
    needs_new_home_row,
)
from hengbot.model import DUNGEON_ANGBAND, STORE_BLACK, TVAL_SCROLL
from hengbot.policy_constants import ANGBAND_EXCHANGE_PACK_RETAINED, POLICY_FINAL_STOP_REASONS
from hengbot.warrior_optimization import WarriorOptimizationPreparation
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import UnknownKey, post
import test_n1a_546_staff_acquire_1211_recorded as staff_visit

FIXTURE = staff_visit.FIXTURE
TELEPATHY = "テレパシーのアミュレット"
RELEASED = ("☆フランベルジュ『ユーレイカ』", "☆ショート・ボウ『エルヴァギル』")
SCROLLS = ((24, "光の巻物"), (26, "財宝感知の巻物"))
STOP = "town:blocked:" + ANGBAND_EXCHANGE_PACK_RETAINED
# The staff visit's decisions (staff_visit.LIMIT) and the exchange visit's after its named stop.
LIMIT = 2 * staff_visit.LIMIT


def _release_two(raw):
    """(a): the two named artifacts replaced by sellable scroll stacks, placed after the pack's
    scrolls and the pack letters relabelled (DECLARED CONSTRUCTED)."""
    inventory = raw["inventory"]
    template = next(row for row in inventory if row["tval"] == TVAL_SCROLL)
    kept = [row for row in inventory if not row["name"].startswith(RELEASED)]
    assert len(kept) == len(inventory) - 2, [row["name"] for row in inventory]
    after = max(index for index, row in enumerate(kept) if row["tval"] == TVAL_SCROLL) + 1
    scrolls = []
    for sval, name in SCROLLS:
        row = copy.deepcopy(template)
        row.update({"sval": sval, "name": name, "count": 5, "inscription": ""})
        scrolls.append(row)
    inventory[:] = kept[:after] + scrolls + kept[after:]
    for index, row in enumerate(inventory):
        row["slot"] = "abcdefghijklmnopqrstuvw"[index]


def _recharged(raw, board):
    """The Tower of Sorcery's recharge-all reply (DECLARED CONSTRUCTED, as
    tests/test_n1a_545_destruction_recharge_1128_recorded.py's): every rechargeable pack stack
    filled (morivant_tower ``charges_after_recharge``), the gold less ``recharge_cost``."""
    following = copy.deepcopy(raw)
    for row, item in zip(following["inventory"], board.inventory):
        if item.tval in morivant_tower.RECHARGEABLE_TVALS and not item.is_equipment:
            row["charges"] = morivant_tower.charges_after_recharge(item)
    following["player"]["gold"] -= morivant_tower.recharge_cost(board)
    following["store"] = None
    following["turn"] += 20
    return following


def _visit(*, release=False):
    """The staff-acquire visit (its ``_visit``) to its departure or a stop; with ``release`` the
    named stop's pack is edited (``_release_two``) and the visit goes on.  Returns the events,
    reasons, the last board, the policy and (``released``) the visit at the named stop."""
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        driver = cli_driver(root)
        with contextlib.redirect_stdout(io.StringIO()):
            policy, journal, _steps = load(FIXTURE, root, driver=driver)
        policy._home_disposal.history_path.unlink(missing_ok=True)
        boards = json.loads(lzma.decompress((FIXTURE / "boards.json.xz").read_bytes()))
        others = json.loads(lzma.decompress(staff_visit.OTHER_TOWNS.read_bytes()))
        first = json.loads(journal[0]["line"])
        released = None
        shelf = [staff_visit.raw_item(item) for item in policy._home_knowledge_items]
        answer = copy.deepcopy(first)
        answer.update({"type": "knowledge",
                       "knowledge": {"category": "home", "menu_key": "9", "items": shelf}})
        pages = copy.deepcopy(boards["pages"]["0"])
        market = pages[str(STORE_BLACK)]
        market["items"].insert(0, staff_visit.staff_row(market["items"][0]))
        market["stock_num"] = len(market["items"])
        towns = {**others["towns"], "0": boards["towns"]["0"]}
        town_pages = {**others["pages"], "0": pages}
        prices = {}
        for item in policy._home_knowledge_items:
            prices.setdefault((item.tval, item.sval), item_fate.sale_value(policy, item))
        town = staff_visit.InnVisit(
            policy, first, pages=pages, shelf=shelf, home_answer=answer, driver=driver,
            scratch=root, towns=towns, town_pages=town_pages,
            sale_price=lambda item: prices.get((item["tval"], item["sval"]), 100))
        town.capacity = len(town.shelf)
        town.reflect_worn_abilities = True
        reasons, homes = [], []
        board = None
        with contextlib.redirect_stdout(io.StringIO()):
            for _ in range(LIMIT):
                board, key = town.decide()
                reason = policy.last_reason
                reasons.append((reason, key))
                homes.append(len(town.shelf))
                if release and released is None and reason == STOP:
                    # (a): at the named stop the two retained stacks become releasable ones.
                    released = dict(
                        reasons=list(reasons), events=list(town.events),
                        retained=copy.deepcopy(policy._shop_selector_diagnostics.get(
                            "angband_exchange_pack_retained")))
                    _release_two(town.raw)
                    continue
                if town.raw["player"]["recalling"] or reason.startswith(
                        ("town:blocked:", "town:wait-recall")):
                    break
                if not key:
                    continue
                try:
                    following = town.reply(key)
                except UnknownKey:
                    if reason != wand_tower_recharge.RECHARGE_REASON:
                        break
                    following = _recharged(town.raw, board)
                post(policy, key)
                town.raw = following
                if key.startswith("~9"):
                    town.consume_home_answer()
        gate = life_records.angband_gate(policy, board)
        return dict(events=town.events, reasons=reasons, board=board, policy=policy,
                    worn=[row["name"] for row in town.raw["equipment"]],
                    pack=len(town.raw["inventory"]), homes=homes, capacity=town.capacity,
                    unmet=gate["unmet"], qualifies=alternate_lease.angband_qualifies(policy, board),
                    alternate=policy._alternate_dungeon, released=released,
                    retained=policy._shop_selector_diagnostics.get(
                        "angband_exchange_pack_retained"))


class FullSwapVisit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # One visit: (c) is its recorded part up to the named stop, (a) its continuation.
        cls.exchange = _visit(release=True)
        cls.recorded = cls.exchange["released"]

    # (a) ------------------------------------------------------------------------------------
    def test_the_exchange_wears_telepathy_and_departs_for_angband(self):
        visit = self.exchange
        self.assertIsNotNone(visit["released"], visit["reasons"][-8:])
        events = visit["events"]
        tail = visit["reasons"][-12:]
        bought = [index for index, event in enumerate(events)
                  if event[0] == "buy" and event[2].startswith("*破壊*の杖")]
        self.assertTrue(bought, tail)
        worn = [index for index, event in enumerate(events)
                if event[0] == "wield" and event[1].startswith(TELEPATHY)]
        self.assertTrue(worn, (events, tail))
        self.assertTrue(any(name.startswith(TELEPATHY) for name in visit["worn"]), visit["worn"])
        # The scroll stacks the 11-22 rule releases were sold; no retained artifact was.
        sold = [event[2] for event in events if event[0] == "sell"]
        after = [event[2] for event in events[len(visit["released"]["events"]):]
                 if event[0] == "sell"]
        self.assertTrue(any(name.startswith(tuple(scroll for _sval, scroll in SCROLLS))
                            for name in after), after)
        self.assertFalse(any(name.startswith(("★", "☆")) for name in sold), sold)
        # The Home never held more than its 240 entries: the exchange was net zero.
        self.assertLessEqual(max(visit["homes"]), visit["capacity"])
        self.assertEqual(visit["unmet"], [], tail)
        self.assertTrue(visit["qualifies"], tail)
        # The departure zaps the Rod of Recall for Angband (the alternate dungeon dropped).
        self.assertEqual(visit["reasons"][-1][0], "town:recall-to-angband", tail)
        self.assertIn(visit["alternate"], (None, DUNGEON_ANGBAND), tail)

    # (c) ------------------------------------------------------------------------------------
    def test_every_stack_retained_stops_by_name(self):
        visit = self.recorded
        self.assertIsNotNone(visit, self.exchange["reasons"][-8:])
        tail = visit["reasons"][-8:]
        self.assertEqual(visit["reasons"][-1][0], STOP, tail)
        # A final stop the driver ends on (2026-12-12: before, the policy sent no key for it).
        self.assertIn(STOP, POLICY_FINAL_STOP_REASONS)
        self.assertEqual(visit["reasons"][-1][1], "5", tail)
        self.assertFalse(any(event[0] == "read" for event in visit["events"]), visit["events"])
        record = visit["retained"]
        self.assertIsNotNone(record)
        self.assertEqual(record["abilities"], ["telepathy"])
        self.assertEqual(record["pack"], 23)
        names = [entry["name"] for entry in record["retained"]]
        self.assertTrue(any(name.startswith("*破壊*の杖") for name in names), names)
        self.assertEqual(sum(1 for entry in record["retained"] if entry["artifact"]), 7, names)


class FirstPlan(unittest.TestCase):
    def test_the_first_plan_puts_nothing_into_the_known_full_home(self):
        """No Home page and no capacity fact this visit (cleared at the visit's start), so the
        page reading has room; the current census of 240 entries is full for the equipment
        plans, and the arrival's plan needs no new Home entry."""
        scratch, policy, first = staff_visit._arrival()
        self.addCleanup(scratch.cleanup)
        self.assertIsNone(policy._home_capacity_fact())
        self.assertFalse(policy._home_is_full(first))
        self.assertTrue(policy._home_knowledge_current)
        self.assertEqual(len(policy._home_knowledge_items), 240)
        preparation = policy._prepare_equipment_optimization(first)
        actions = getattr(preparation.transaction, "actions", ())
        self.assertFalse(needs_new_home_row(actions), actions)
        self.assertTrue(policy._equipment_home_full(first))


class FailedDepositMemory(unittest.TestCase):
    # (b) ------------------------------------------------------------------------------------
    def test_the_memory_blocks_only_a_new_home_entry(self):
        scratch, policy, first = staff_visit._arrival()
        self.addCleanup(scratch.cleanup)
        policy._mark_equipment_home_full_unavailable(first, block_home_route=False)
        self.assertTrue(policy._equipment_home_full_refused_this_visit())
        catalog = policy._equipment_catalog.items
        candidates = type("Candidates", (), {"catalog": catalog})()
        current = policy._equipment_catalog
        deposit = EquipmentTransaction(PHASE_HOME_PREPARE, "deposit", "pack:spare")
        withdraw = EquipmentTransaction(PHASE_HOME_PREPARE, "withdraw", "home:best")
        back = EquipmentTransaction(PHASE_HOME_FINALIZE, "deposit", "equipped:old")

        def blockers(*actions):
            preparation = WarriorOptimizationPreparation(
                current, None, EquipmentTransactionPlan(tuple(actions), (), 0), ())
            return policy._apply_selection_blockers(
                first, candidates, preparation, None, frozenset())

        net_new = blockers(deposit, withdraw)
        self.assertIsNone(net_new.transaction)
        self.assertEqual(net_new.blockers, ("equipment-transaction-failed",))
        net_zero = blockers(withdraw, back)
        self.assertIsNotNone(net_zero.transaction)
        self.assertEqual(net_zero.blockers, ())


if __name__ == "__main__":
    unittest.main()
