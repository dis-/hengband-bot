"""A supplier circuit of an earlier stay does not close this one's, and a sold-out supply waits at the
town end whatever kept the router from it (n1-b life-476, 2027-01-01 06:43:07,
town:blocked:survival:cure_critical_ready with 1 Cure Critical of 10 and 62,020 gold).

Recorded (tests/extract_n1b_476_cure_stop_0101_fixture.py): the visit from the arrival in town 3 to the
stop, replayed through the public ``choose_key`` as the soak CLI ran.  At the arrival the policy holds
the circuit of the stay before (opened in town 2, towns 0 and 1 tried, bought out in town 3).

DECLARED CONSTRUCTED:
* ``OneLegATownTest``: the arrivals in the other towns are the last board with another town's id and
  that town's two shops observed without the potion.
* ``WaitTest``: every other town marked tried in this stay's circuit before the last board; the boards
  after it are ``Town``'s (test_n1c_250_cure_wait_1326_recorded).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import restock_wait
from hengbot.model import STORE_ALCHEMIST, STORE_TEMPLE, SV_SCROLL_TELEPORT, TVAL_SCROLL
from hengbot.policy_constants import RESTOCK_WAIT_MACRO
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from test_n1c_250_cure_wait_1326_recorded import STOP, WAIT, Town

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-476-cure-stop-0101"
LEG = "town:cross-town-shopping:travel-"
HERE = 3
CURE = "cure-critical"


def quiet(call, *args):
    with contextlib.redirect_stdout(io.StringIO()):
        return call(*args)


def replayed(case, *, until_last=False):
    """(policy, board, row, rows) at the first decision that differs from the record, or with
    ``until_last`` before the last recorded board (the stop) is decided."""
    directory = TemporaryDirectory()
    case.addCleanup(directory.cleanup)
    root = Path(directory.name)
    policy, journal, steps = load(FIXTURE, root, driver=cli_driver(root))
    case.assertEqual(journal[-1]["reason"], STOP)
    held = policy._cross_town_shopping
    case.assertEqual((held.trigger_town_id, held.candidate_order, held.tried_towns), (2, (0, 1, 3), [0, 1]))
    for index, (row, supply) in enumerate(steps):
        board = supply()
        if until_last and index == len(steps) - 1:
            return policy, board, index, len(steps)
        key = quiet(policy.choose_key, board)
        if (key, policy.last_reason) != (row["key"], row["reason"]) and not until_last:
            return policy, board, index, len(steps)
        if row["key"]:
            policy.confirm_key_posted(row["key"])
    return policy, board, index, len(steps)


class StaleCircuitTest(unittest.TestCase):
    def test_the_visit_goes_to_a_town_whose_shelf_can_have_changed(self):
        policy, _board, row, rows = replayed(self)
        # After the town's own shops, on the board before the stop.
        self.assertEqual((policy.last_reason, row), (LEG + "1", rows - 2))
        circuit = policy._cross_town_shopping
        self.assertEqual((circuit.trigger_town_id, circuit.candidate_order), (HERE, (0, 1, 2)))
        # Town 0's Temple and Alchemist were seen sold out 4,100 game turns ago: no leg is paid.
        self.assertEqual(circuit.tried_towns, [0])


class OneLegATownTest(unittest.TestCase):
    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: arrivals in the other towns (the module docstring)
    def test_no_town_is_asked_twice_in_a_stay(self):
        policy, board, _row, _rows = replayed(self)
        legs = [policy._cross_town_shopping.target_town_id]
        for _ in range(12):
            target = policy._cross_town_shopping.target_town_id
            if target is None:
                break
            board = replace(board, town_id=target, turn=board.turn + 11000)  # past every restock
            policy._observed_town_id = target
            for store in (STORE_TEMPLE, STORE_ALCHEMIST):
                policy._town_visit_ledger.shelf_observations[(store, CURE)] = ()
            quiet(policy._cross_town_shopping_key, board)
            if policy._cross_town_shopping.target_town_id is not None:
                legs.append(policy._cross_town_shopping.target_town_id)
        # Every shelf seen before is past its window by now; the stay still asks each town once.
        self.assertEqual(legs, [1, 2])
        self.assertIsNone(quiet(policy._cross_town_shopping_key, board))


class WaitTest(unittest.TestCase):
    def town(self, **kwargs):
        policy, board, _row, _rows = replayed(self, until_last=True)
        self.assertEqual(policy._identification_need, "full")
        circuit = policy._cross_town_shopping
        circuit.tried_towns, circuit.target_town_id = list(circuit.candidate_order), None
        town = Town(copy.deepcopy(policy), board, **kwargs)
        town.pages = {store: record["page"] for (where, store), record in
                      policy._in_store_attribute("_shelf_evidence")["pages"].items() if where == HERE}
        return town

    def test_the_town_end_waits_for_the_restock(self):
        town = self.town(stocked=False, rest=3000)
        self.assertEqual(town.step(), (RESTOCK_WAIT_MACRO, WAIT))
        self.assertEqual(restock_wait.wait_ware(town.policy), restock_wait.CURE)

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the pack without its Teleport scrolls, the Alchemist without any
    def test_another_supply_takes_the_same_wait_when_the_purse_pays(self):
        town = self.town(stocked=False, rest=3000)
        policy, stop = town.policy, ("teleport_ready",)
        board = replace(town.board, inventory=[
            item for item in town.board.inventory
            if (item.tval, item.sval) != (TVAL_SCROLL, SV_SCROLL_TELEPORT)])
        policy._town_visit_ledger.shelf_observations[(STORE_ALCHEMIST, "teleport")] = ()
        policy._town_store_attempted[STORE_ALCHEMIST] = board.turn
        policy._town_supplier_stock.pop(STORE_ALCHEMIST, None)  # that page had some
        policy._observed_departure_prices["teleport"] = (60, 1)
        poor = replace(board, player=replace(board.player, gold=50))
        self.assertIsNone(quiet(restock_wait.supply_town_end_key, policy, poor, stop))
        self.assertIsNone(quiet(restock_wait.supply_town_end_key, policy, board, (*stop, "depth_abilities")))
        self.assertEqual(quiet(restock_wait.supply_town_end_key, policy, board, stop), RESTOCK_WAIT_MACRO)
        self.assertIsNone(restock_wait.wait_ware(policy))

    def test_the_ware_bought_ends_the_wait(self):
        town = self.town(stocked=True, rest=3000)
        while not town.bought:
            self.assertLess(len(town.reasons), 60, town.reasons)
            self.assertNotEqual(town.step()[1], STOP, town.reasons)
        self.assertEqual(town.bought, 9, town.reasons)

    def test_no_restock_ends_at_the_stage_bound(self):
        town = self.town(stocked=False, rest=3000)
        while town.step()[1] != STOP:
            self.assertLess(len(town.reasons), 400, town.reasons[-12:])
        self.assertFalse(restock_wait.wait_bound_left(town.policy))
        self.assertGreater(town.board.turn - town.start, 10000)


if __name__ == "__main__":
    unittest.main()
