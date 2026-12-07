"""n1-a life-546: Cure Critical Wounds short in town are bought, here or in another town.

n1-a life-546 (Amberite Rogue Lv50, build bot-c75349709) stopped on 2026-12-03 17:14:56 (turn
12188279) on town:blocked:survival:cure_critical_ready.  It had drunk its ten Cure Critical Wounds
at 91F and came home with 930922 gold.  The Home's restore potions came out first (19 of 23 pack
slots used); the Temple's page held only two Cure Critical Wounds (114 gold), and the purchase was
refused as a new stack against the four-slot reserve.  The town plan read that refusal as
not-on-shelf and skipped the Temple and the Alchemist; the cross-town owner saw an affordable ware
at the Temple and did not start; the town end opened a 1F mining set (row 53), whose digger came
out of the Home into the reserve (row 57), whose Treasure Detection was never bought, and the open
set turned the verdict into the stop (row 65).

The fixes: a departure supply below its departure count may fill the leaf reserve
(town_pack_budget ``supply_floor_reserve_use``); a supply this town and Home cannot complete
starts the cross-town trip (policy_town ``_cross_town_local_shortfall``, coordinator 2026-12-03
decision 1); the digger keeps out of the reserve the mandatory purchases need (decision (a));
an open mining set never ends in a stop (town_terminal ``verdict_town_end`` ``close``, decision
(c)).

Fixture ``n1a-546-cure-critical-deposit-1203`` (tests/extract_n1a_546_cure_critical_deposit_1203
_fixture.py): the arrival's checkpoint and all 66 journal rows, replayed through the public
``choose_key`` with the live CLI's rewrites, each step posting the recorded key.  With the fix the
replay follows the recording to row 52 and row 53 walks to the Temple instead of opening the
mining set.  DECLARED CONSTRUCTED below: the Temple's two potions bought (a trade on the remembered
page; the recording has no such board), and, for the property, the purse and the carried potions.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import itertools
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot.model import SV_POTION_CURE_CRITICAL, TVAL_POTION
from hengbot.policy import staged_prompt_chain_matches
from hengbot.town_terminal import TownEndMaterial, verdict_town_end
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-cure-critical-deposit-1203"
MINING_STEP = 53
STOP_STEP = 65
TEMPLE = 3
TOWN = 0
MINING = "town:end-mining-cycle"
STOP = "town:blocked:survival:cure_critical_ready"
TRAVEL = "town:cross-town-shopping:travel-"


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def decide(driver, policy, board):
    with contextlib.redirect_stdout(io.StringIO()):
        key = driver(policy, board, policy.choose_key(board))
    return key, policy.last_reason


def temple_record(policy):
    return policy._in_store_attribute("_shelf_evidence")["pages"][(TOWN, TEMPLE)]


def temple_potion(policy):
    return next(item for item in temple_record(policy)["page"].items
                if item.tval == TVAL_POTION and item.sval == SV_POTION_CURE_CRITICAL)


def buy_temple(policy, units):
    """DECLARED CONSTRUCTED: ``units`` of the Temple's Cure Critical Wounds bought from its page."""
    record = temple_record(policy)
    potion = temple_potion(policy)
    record["trades"] = list(record["trades"]) + [
        ("buy", potion.name, potion.tval, potion.sval, units)]


class CureCriticalDeposit546Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = []
        with TemporaryDirectory() as raw:
            scratch = Path(raw)
            driver = cli_driver(scratch)
            policy, _journal, steps = load(FIXTURE, scratch, driver=driver)
            cls.recorded = [recorded for recorded, _supply in steps]
            for index, (recorded, supply) in enumerate(steps):
                board = supply()
                if index == MINING_STEP:
                    cls.before = copy.deepcopy(policy)
                    cls.board = board
                key, reason = decide(driver, policy, board)
                cls.rows.append((index, key, reason))
                if index == MINING_STEP:
                    cls.approach_store = policy._shopping_approach_store_type
                    break
                post(policy, recorded["key"])
            # The Temple's two potions bought: the next decisions on the same board.
            cls.after = copy.deepcopy(cls.before)
            buy_temple(cls.after, 2)
            cls.sold_out = []
            for _ in range(3):
                key, reason = decide(driver, cls.after, cls.board)
                cls.sold_out.append((key, reason))
                post(cls.after, key)

    def test_the_recording_mines_then_stops(self):
        self.assertEqual(self.recorded[MINING_STEP]["reason"], MINING)
        self.assertEqual(self.recorded[STOP_STEP]["reason"], STOP)

    def test_the_replay_follows_the_recording_to_the_town_end(self):
        for index, key, _reason in self.rows[:MINING_STEP]:
            with self.subTest(step=index):
                self.assertEqual(key, self.recorded[index]["key"])

    def test_the_board_lacks_every_potion(self):
        cure = self.before._supply_ledger(self.board, self.before._planned_depth())["cure"]
        self.assertEqual((cure.count, cure.required_departure), (0, 10))
        self.assertEqual(len(self.board.inventory), 19)
        self.assertEqual(temple_potion(self.before).count, 2)

    def test_the_temple_potions_fit_the_pack(self):
        policy = copy.deepcopy(self.before)
        self.assertTrue(policy._store_purchase_fits_pack(self.board, temple_potion(policy)))
        with contextlib.redirect_stdout(io.StringIO()):
            entry = policy._shelf_evidence_entry(self.board, TEMPLE, "producer")
        self.assertFalse(entry["absent"], entry)

    def test_the_town_end_walks_to_the_temple(self):
        _index, key, reason = self.rows[MINING_STEP]
        self.assertNotEqual(reason, MINING)
        self.assertEqual(reason, "shop:approach")
        self.assertEqual(self.approach_store, TEMPLE)
        self.assertIsNone(self.before._fundraising_mode)

    def test_the_rest_is_bought_in_another_town(self):
        reasons = [reason for _key, reason in self.sold_out]
        self.assertTrue(any(reason.startswith(TRAVEL) for reason in reasons), reasons)
        self.assertNotIn(MINING, reasons)
        self.assertFalse(any(reason.startswith("town:blocked") for reason in reasons), reasons)
        self.assertIsNone(self.after._fundraising_mode)


# Property (coordinator 2026-12-03): the town end never stops while (i) a mining set is open or
# (ii) a required supply is affordable and stocked in another reachable town.
LEAVES = ("cure_critical_ready", "free_pack_slots_ready", "recall_departure_ready",
          "identify_staff_ready", "home_atomic_withdraw_clear")


class TownEndOpenSetPropertyTest(unittest.TestCase):
    def test_an_open_set_never_stops(self):
        for unmet_mask, mandatory_mask, flags in itertools.product(
                range(1, 1 << len(LEAVES)), range(1 << 2), itertools.product((True, False), repeat=5)):
            unmet = tuple(name for bit, name in enumerate(LEAVES) if unmet_mask >> bit & 1)
            startable, runs_spent, rescues_spent, dives, gaps = flags
            waivable = unmet[:1] if mandatory_mask & 1 else ()
            material = TownEndMaterial(
                unmet=unmet, survival_unmet=unmet[:1] if mandatory_mask & 2 else (),
                mining_set_open=True, mining_startable=startable,
                purchase_gaps=unmet if gaps else (), departs_when_spent=waivable,
                mining_runs_spent=runs_spent, rescues_spent=rescues_spent,
                waivable=waivable, dives_for_gold=dives)
            end = verdict_town_end(material)
            with self.subTest(material=material):
                self.assertNotEqual(end.kind, "stop")
                if end.kind == "close":
                    # Closed, the verdict is read again: no set, and no second one this visit.
                    closed = verdict_town_end(replace(material, mining_set_open=False,
                                                      mining_startable=False))
                    self.assertNotIn(closed.kind, {"close", "mine"})


GOLD = (0, 400, 930922)
CARRIED = (0, 4, 8, 9, 10)
TEMPLE_LEFT = (0, 2)


def with_purse(board, potion, gold, carried):
    """DECLARED CONSTRUCTED: ``board`` with ``gold`` and ``carried`` Cure Critical Wounds."""
    inventory = [item for item in board.inventory
                 if not (item.tval == TVAL_POTION and item.sval == SV_POTION_CURE_CRITICAL)]
    if carried:
        # The carried stack: a recorded pack potion as the Temple's ware (its name and weight).
        model = next(item for item in board.inventory if item.tval == TVAL_POTION)
        letter = chr(ord("a") + len(inventory))
        inventory.append(replace(model, slot=letter, name=potion.name, count=carried,
                                 sval=SV_POTION_CURE_CRITICAL, weight=potion.weight,
                                 inscription=""))
    return replace(board, inventory=inventory, player=replace(board.player, gold=gold))


class CrossTownShortfallPropertyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with TemporaryDirectory() as raw:
            scratch = Path(raw)
            driver = cli_driver(scratch)
            policy, _journal, steps = load(FIXTURE, scratch, driver=driver)
            for index, (recorded, supply) in enumerate(steps):
                board = supply()
                if index == MINING_STEP:
                    break
                decide(driver, policy, board)
                post(policy, recorded["key"])
        cls.policy, cls.board = policy, board
        cls.potion = temple_potion(policy)
        cls.results = {}
        for gold, carried, left in itertools.product(GOLD, CARRIED, TEMPLE_LEFT):
            state = copy.deepcopy(policy)
            buy_temple(state, 2 - left)
            start = with_purse(board, cls.potion, gold, carried)
            with contextlib.redirect_stdout(io.StringIO()):
                key = state._cross_town_shopping_key(start)
            cls.results[(gold, carried, left)] = (key, state.last_reason,
                                                  state._cross_town_shopping_funds)

    def test_a_shortfall_this_town_cannot_complete_goes_to_another_town(self):
        price, _units = self.policy._observed_departure_prices["cure-critical"]
        for (gold, carried, left), (key, reason, funds) in self.results.items():
            need = 10 - carried
            local = left if gold >= self.potion.price else 0
            with self.subTest(gold=gold, carried=carried, left=left, reason=reason, funds=funds):
                if need <= 0 or local >= need:
                    # Nothing short, or this town completes it: no trip.
                    self.assertFalse(reason.startswith(TRAVEL), reason)
                    continue
                if gold >= funds["required_gold"]:
                    self.assertTrue(key, reason)
                    self.assertTrue(reason.startswith(TRAVEL), reason)
                    self.assertIn("cure-critical", funds["blocking_categories"])
                else:
                    # n1-b life-435 2026-12-07: the gold is the fundraising set's, never a hold.
                    self.assertIsNone(key, reason)
                    self.assertFalse(funds["funds_sufficient"])
                self.assertGreaterEqual(funds["shortage_costs"]["cure-critical"], price * need)
                self.assertNotIn(TOWN, funds["candidate_order"])


if __name__ == "__main__":
    unittest.main()
