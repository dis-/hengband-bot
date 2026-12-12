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

2026-12-12 (the visit's first divergence): with the worn pieces' stats reflected (below) the
visit's own exchanges (★ヌンチャク, ★射手バルド王のロング・ボウ, before the staff) keep the
character's calibration, so the search runs again after the purchase and plans the band-91
target.  Until then the simulation left the displayed stats as recorded, the calibration read
``visible-current-changed`` at the bow's take-off, every later search answered
``calibration-required`` and the visit left by town:repetition-depart:recall with telepathy unmet
(the same on the pre-rebase commit c4a5681df1).  The target then takes one of the Home's five
テレパシーのアミュレット: the stack's entry stays, so the full Home has no entry for the worn
★ファラミアのアミュレット; the planner shelved it anyway, the deposit was refused and the visit
stopped town:blocked:repetition.  Fixed: a withdrawal opens a Home entry only when it takes the
entry's last piece (equipment_transaction_planner ``opens_home_row``), and a full Home's plan keeps
a deposit only into an opened entry (``_full_home_deposits``); the displaced piece stays carried.

DECLARED CONSTRUCTED:

- the staff-acquire test's own constructions (its ``_visit``): the Home's ``~9`` list from the
  checkpoint's catalogue, the Staff of *Destruction* on the town 0 Black Market page, the other
  towns' boards of 05:37 and the inn trips;
- the wear and take-off of the visit move the piece's object abilities into the player's
  ``equipment`` source and recompute the displayed stats and max HP from the calibration
  (town_visit_sim ``reflect_worn_abilities``, ``_reflect_worn_stats``: the game recomputes them;
  the recorded board's do not move); a Word of Recall read while recalling cancels it and the
  dungeon menu's letter sets the recall's dungeon (town_visit_sim); the Tower of Sorcery's
  recharge-all, which the simulation does not model, is answered (``_recharged``: every
  rechargeable stack filled, its price paid);
- (c) the full pack: right after the staff purchase the pack is filled to 23 stacks with one potion
  each of kinds the owner keeps at Home and never sells, copies of the Home's stacks
  (``_fill_pack``);
- (b) the failed-deposit memory: the visit's full-Home record set on the arrival board and two
  plans built by hand (a deposit first; a withdrawal then the deposit into its entry).

Pins: (a) after the staff purchase the テレパシーのアミュレット is taken from the Home's stack and
worn, ★ファラミアのアミュレット stays carried, no artifact is sold, the Home never holds more than
its 240 entries, the Angband gate's unmet list is empty and the departure reads Word of Recall for
Angband; (c) with the pack filled the exchange needs two slots and has one, nothing can be
released, and the visit stops by name, ``town:blocked:angband-exchange-pack-retained``, with the
carried stacks recorded and no recall read (the free-strategy sale off); with the sale on
(surplus_artifact_sale, widened to every visit 2026-12-12) a carried surplus artifact is sold
at the visit's ordinary sale, no named stop is reached and the visit departs; (b) the
failed-deposit memory still blocks a plan that needs a new Home entry and keeps the net-zero one.

Revert proof (results in the commit message): each production hunk reverted makes a pin fail.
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

from hengbot import (alternate_lease, consumable_policy, item_fate, life_records, morivant_tower,
                     surplus_artifact_sale, wand_tower_recharge)
from hengbot.equipment_transaction_planner import (
    PHASE_HOME_FINALIZE,
    PHASE_HOME_PREPARE,
    EquipmentTransaction,
    EquipmentTransactionPlan,
    needs_new_home_row,
)
from hengbot.model import DUNGEON_ANGBAND, STORE_BLACK, TVAL_POTION
from hengbot.policy_constants import ANGBAND_EXCHANGE_PACK_RETAINED, POLICY_FINAL_STOP_REASONS
from hengbot.warrior_optimization import WarriorOptimizationPreparation
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import UnknownKey, post
import test_n1a_546_staff_acquire_1211_recorded as staff_visit

FIXTURE = staff_visit.FIXTURE
TELEPATHY = "テレパシーのアミュレット"
FARAMIR = "★ファラミアのアミュレット"
STOP = "town:blocked:" + ANGBAND_EXCHANGE_PACK_RETAINED
# The staff visit's decisions (staff_visit.LIMIT) and the exchange's after them.
LIMIT = 2 * staff_visit.LIMIT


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


def _kept_potions(policy):
    """One potion of each kind the arrival's Home holds that the owner keeps at Home and never
    sells (consumable_policy ``shelved_at_home``: *Healing*, Life, Restore Mana, ...)."""
    rows, kinds = [], set()
    for item in policy._home_knowledge_items:
        if (item.tval == TVAL_POTION and item.aware and consumable_policy.shelved_at_home(item)
                and item.sval not in kinds):
            kinds.add(item.sval)
            rows.append(dict(staff_visit.raw_item(item), count=1, inscription=""))
    return rows


def _fill_pack(raw, kept):
    """(c): right after the staff purchase the pack is filled to 23 stacks with ``kept``
    (``_kept_potions``) the pack does not hold, copies of the Home's own stacks (DECLARED
    CONSTRUCTED: the Home keeps its stacks)."""
    inventory = raw["inventory"]
    known = {(row["tval"], row["sval"]) for row in inventory}
    added = [row for row in kept if (row["tval"], row["sval"]) not in known]
    free = 23 - len(inventory)
    assert len(added) >= free, (free, [row["name"] for row in added])
    added = added[:free]
    after = max(index for index, row in enumerate(inventory) if row["tval"] == TVAL_POTION) + 1
    inventory[:] = inventory[:after] + added + inventory[after:]
    for index, row in enumerate(inventory):
        row["slot"] = "abcdefghijklmnopqrstuvw"[index]


def _visit(*, fill=False, surplus_sale=False):
    """The staff-acquire visit (its ``_visit``) to its departure or a stop; with ``fill`` the pack
    is filled right after the staff purchase (``_fill_pack``), with ``surplus_sale`` the instance
    profile turns surplus_artifact_sale on.  Returns the events, reasons, the last board, the
    policy and the Angband gate's answers."""
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        driver = cli_driver(root)
        with contextlib.redirect_stdout(io.StringIO()):
            policy, journal, _steps = load(FIXTURE, root, driver=driver)
        policy._home_disposal.history_path.unlink(missing_ok=True)
        if surplus_sale:
            policy._instance_profile = replace(policy._instance_profile,
                                               sell_surplus_artifacts=True)
        boards = json.loads(lzma.decompress((FIXTURE / "boards.json.xz").read_bytes()))
        others = json.loads(lzma.decompress(staff_visit.OTHER_TOWNS.read_bytes()))
        first = json.loads(journal[0]["line"])
        filled = None
        kept = _kept_potions(policy)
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
                if reason.startswith(("town:blocked:", "town:wait-recall")) or (
                        town.raw["player"]["recalling"]
                        and not reason.startswith("town:cancel-")):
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
                if fill and filled is None and any(
                        event[0] == "buy" and event[2].startswith("*破壊*の杖")
                        for event in town.events):
                    _fill_pack(town.raw, kept)
                    filled = len(town.events)
        gate = life_records.angband_gate(policy, board)
        return dict(events=town.events, reasons=reasons, board=board, policy=policy,
                    worn=[row["name"] for row in town.raw["equipment"]],
                    pack=[row["name"] for row in town.raw["inventory"]], homes=homes,
                    capacity=town.capacity, filled=filled, unmet=gate["unmet"],
                    recall=(town.raw.get("progress") or {}).get("recall_dungeon_id"),
                    qualifies=alternate_lease.angband_qualifies(policy, board),
                    alternate=policy._alternate_dungeon,
                    retained=policy._shop_selector_diagnostics.get(
                        "angband_exchange_pack_retained"),
                    sales=surplus_artifact_sale.releases(policy))


class FullSwapVisit(unittest.TestCase):
    # (a) ------------------------------------------------------------------------------------
    @classmethod
    def setUpClass(cls):
        cls.visit = _visit()

    def test_the_exchange_wears_telepathy_and_departs_for_angband(self):
        visit = self.visit
        events = visit["events"]
        tail = visit["reasons"][-12:]
        bought = next((index for index, event in enumerate(events)
                       if event[0] == "buy" and event[2].startswith("*破壊*の杖")), None)
        self.assertIsNotNone(bought, tail)
        # After the purchase the Home's テレパシーのアミュレット (one of its stack of five) is taken
        # out and worn; the worn ★ファラミアのアミュレット stays in the pack (the stack's entry
        # stays, so the full Home has no entry for it).
        after = events[bought:]
        self.assertIn(("withdraw", TELEPATHY, 1), after, (after, tail))
        self.assertIn(("wield", TELEPATHY, "neck"), after, (after, tail))
        self.assertTrue(any(name.startswith(TELEPATHY) for name in visit["worn"]), visit["worn"])
        self.assertTrue(any(name.startswith(FARAMIR) for name in visit["pack"]), visit["pack"])
        self.assertFalse(any(event[0] == "deposit" and event[1].startswith(FARAMIR)
                             for event in events), after)
        # No artifact was sold, and the Home never held more than its 240 entries.
        sold = [event[2] for event in events if event[0] == "sell"]
        self.assertFalse(any(name.startswith(("★", "☆")) for name in sold), sold)
        self.assertLessEqual(max(visit["homes"]), visit["capacity"])
        self.assertEqual(visit["unmet"], [], tail)
        self.assertTrue(visit["qualifies"], tail)
        self.assertIn(visit["alternate"], (None, DUNGEON_ANGBAND), tail)
        # The departure reads Word of Recall for Angband, the band's piece worn.
        self.assertEqual([reason for reason, _key in visit["reasons"][-2:]],
                         ["town:repetition-depart:recall", "town:wait-recall"], tail)
        self.assertEqual(visit["recall"], DUNGEON_ANGBAND, tail)


class FullPackStop(unittest.TestCase):
    # (c) ------------------------------------------------------------------------------------
    @classmethod
    def setUpClass(cls):
        # The free-strategy rule off (InstanceProfile default): the named stop.
        cls.visit = _visit(fill=True, surplus_sale=False)

    def test_every_stack_retained_stops_by_name(self):
        visit = self.visit
        self.assertIsNotNone(visit["filled"])
        tail = visit["reasons"][-8:]
        self.assertEqual(visit["reasons"][-1][0], STOP, tail)
        # A final stop the driver ends on (2026-12-12: before, the policy sent no key for it).
        self.assertIn(STOP, POLICY_FINAL_STOP_REASONS)
        self.assertEqual(visit["reasons"][-1][1], "5", tail)
        self.assertFalse(any(event[0] == "read" for event in visit["events"]), visit["events"])
        record = visit["retained"]
        self.assertIsNotNone(record)
        self.assertEqual(record["abilities"], ["telepathy"])
        # One slot free of 23: the exchange takes two (the withdrawal and the take-off).
        self.assertEqual((record["pack"], record["blockers"]), (22, ["pack-space-required:2"]))
        names = [entry["name"] for entry in record["retained"]]
        self.assertTrue(any(name.startswith("*破壊*の杖") for name in names), names)
        self.assertFalse(any(name.startswith(TELEPATHY) for name in visit["worn"]), visit["worn"])
        self.assertEqual(visit["sales"], [])


class FullPackSurplusSale(unittest.TestCase):
    # (c) with surplus_artifact_sale on --------------------------------------------------------
    @classmethod
    def setUpClass(cls):
        cls.visit = _visit(fill=True, surplus_sale=True)

    def test_the_carried_surplus_artifact_is_sold_and_the_visit_departs(self):
        visit = self.visit
        tail = visit["reasons"][-8:]
        sold = [event[2] for event in visit["events"] if event[0] == "sell"]
        # A fixed artifact (★) or a random one (『』); which one goes first depends on the
        # equipment search's wall-clock budget on this board.
        self.assertTrue(any(name.startswith("★") or "『" in name for name in sold), sold)
        self.assertFalse(any(reason[0].startswith("town:blocked:") for reason in visit["reasons"]),
                         tail)
        self.assertTrue(any(event[0] == "read" for event in visit["events"]), visit["events"])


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
