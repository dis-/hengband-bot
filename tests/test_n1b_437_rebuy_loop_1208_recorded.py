"""A sold kind is not taken back from the Home in the same visit (n1-b life-437, recorded).

n1-b life-437 (Mindflayer Magic-Eater CL29, build bot-cf1e6a8e6) arrived at the Home of the outpost
on turn 6626243 carrying 1192 of a 1100 limit, with a Home take of 11 {@0} crossbow bolts queued
before the trip (``_home_pending_item``, life scope).  The take ran at once ('5  pH11'), the
overweight weight relief then sold 32 {@0} bolts and 3 slime molds at the Weaponsmith and the
General Store (1196 -> 1100, 1105 -> 1090), and later the ammo demand, asked again on the lighter
board, took 5 {@0} bolts back from the Home ('5  pJ5', 1095).  A Restore Constitution potion bought
at the Black Market put the pack over again (1104) and the relief chose the bolts it had sold:
``town:blocked:overweight-surplus-rebuy-loop`` (04:13:45).  The Home held 145 of 240 stacks; it was
not full.

The rule (policy_home ``_ammo_procurement_target``): the ammo carry target is answered on the board
of the take, and the visit's weight-relief sale trims the demand for the sold ammo to what is
carried; a Home take of a kind the relief sold this visit is refused (home_take_admission
``SOLD_THIS_VISIT``).

Recorded: tests/fixtures/n1b-437-rebuy-loop-1208.json.xz
(tests/extract_n1b_437_rebuy_loop_1208_fixture.py).  The capture has no town-arrival checkpoint, so
the policy is a fresh one primed on the board, DECLARED RECONSTRUCTED: the pending take from the
04:12:52 checkpoint (the arrival); the sale ledger of the visit from its disposal records (the
carried count after the sale from board 31) as a restart reads it.  DECLARED CONSTRUCTED: the skill
list, the worn loadout as the optimizer's answer; the visit is simulated
(tests/support/town_visit_sim.py: the stores' observable effects only, their recorded first pages,
the Home's recorded knowledge).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import home_take_admission
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from policy_fixtures import set_completed_equipment_optimization
from replay_town_arrival import cli_driver
from support.town_visit_sim import TownVisit, sold_kind
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-437-rebuy-loop-1208.json.xz"
DATA = json.loads(lzma.decompress(FIXTURE.read_bytes()))
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
STOP = "town:blocked:overweight-surplus-rebuy-loop"
BOLT_TVAL = 18
HOME_CAPACITY = 240


def raw(index):
    row = copy.deepcopy(DATA["boards"][str(index)])
    row.setdefault("grid_map", DATA["boards"]["8"]["grid_map"])
    return row


def board(index):
    return parse_snapshot(raw(index), MONRACE)


def sold_bolts(snapshot):
    return next(item for item in snapshot.inventory
                if item.tval == BOLT_TVAL and "{@0}" in item.name)


def fresh_policy(test):
    holder = TemporaryDirectory()
    test.addCleanup(holder.cleanup)
    scratch = Path(holder.name)
    policy = _policy(scratch, MONRACE)
    return policy, scratch


def ready(policy, first):
    # DECLARED CONSTRUCTED: the skill list and the worn loadout as the optimizer's answer.
    policy.consume_skill_knowledge({"player": {"level": first.player.level},
                                    "knowledge": {"skills": [{"id": 1, "exp": 0},
                                                             {"id": 3, "exp": 0}]}})
    set_completed_equipment_optimization(policy)
    policy._in_store_ops_enabled = True


def home_shelf():
    return [{key: value for key, value in item.items() if key not in ("letter", "slot")}
            for item in DATA["home_knowledge"]["knowledge"]["items"]]


def simulate(policy, scratch, index, sold=()):
    visit = TownVisit(policy, raw(index), pages=DATA["pages"], shelf=home_shelf(),
                      home_answer=copy.deepcopy(DATA["home_knowledge"]),
                      driver=cli_driver(scratch), scratch=scratch)
    visit.sold.update(sold)
    visit.consume_home_answer()
    return visit


class N1b437RebuyLoopRecordedTest(unittest.TestCase):
    def test_the_recording(self):
        decisions = DATA["decisions"]
        keys = [(key, reason) for _sequence, _turn, key, reason in decisions]
        self.assertEqual(keys[1], ("5  pH11\r\x1b", "home:atomic-withdraw"))
        self.assertIn(("5  pJ5\r\x1b", "home:atomic-withdraw"), keys)
        self.assertEqual(keys[-1][1], STOP)
        self.assertEqual([(record["count"], record["weight_before"], record["weight_after"],
                           record["home_stock"]) for record in DATA["disposals"]],
                         [(32, 1196, 1100, 145), (3, 1105, 1090, 145)])
        self.assertEqual(DATA["checkpoint"]["_home_pending_quantity"], 11)
        self.assertEqual(DATA["checkpoint"]["_home_pending_item"][1:], [BOLT_TVAL, 1])
        # The Home was not full: 145 stacks of 240 on its three pages.
        pages = [DATA["boards"][str(index)]["store"]["items"] for index in (9, 13, 14)]
        self.assertEqual(sum(map(len, pages)), 145)
        self.assertLess(sum(map(len, pages)), HOME_CAPACITY)
        policy, _scratch = fresh_policy(self)
        for index, weight in ((8, 1192), (31, 1100), (85, 1104)):
            snapshot = board(index)
            self.assertEqual((policy._inventory_weight(snapshot),
                              policy._inventory_weight_limit(snapshot)), (weight, 1100), index)

    def test_the_queued_take_is_answered_on_the_arrival_board(self):
        policy, scratch = fresh_policy(self)
        first = board(9)
        policy.prime(first)
        ready(policy, first)
        # DECLARED RECONSTRUCTED from the 04:12:52 checkpoint: the take queued before the trip.
        checkpoint = DATA["checkpoint"]
        signature = tuple(checkpoint["_home_pending_item"])
        policy._home_pending_item = signature
        policy._home_pending_quantity = checkpoint["_home_pending_quantity"]
        policy._home_pending_quantities[signature] = checkpoint["_home_pending_quantity"]
        policy._home_withdrawal_queued = True
        visit = simulate(policy, scratch, 9)
        visit.run(4)
        # Unfixed: '5  pH11' (home:atomic-withdraw), the 11 bolts on a 1192 of 1100 pack.
        self.assertNotIn("home:atomic-withdraw", [reason for _key, reason in visit.rows])
        self.assertIn("town:entrance-step-off:home:atomic-withdraw-no-longer-needed",
                      [reason for _key, reason in visit.rows], visit.rows)
        self.assertIsNone(policy._home_pending_item)

    def test_the_sold_bolts_are_not_taken_back(self):
        policy, scratch = fresh_policy(self)
        first = policy.with_known_skill_exp(board(85))
        # DECLARED RECONSTRUCTED from the visit's disposal records, as a restart reads the ledger:
        # the kinds sold and the carried count each sale left (board 31 after the bolt sale).
        sold = [list(policy._sale_signature_identity(tuple(record["item"])))
                for record in DATA["disposals"]]
        carried = sold_bolts(board(31)).count
        self.assertEqual(policy._sale_item_identity(sold_bolts(first)), tuple(sold[0]))
        ledger = {"epoch": DATA["checkpoint"]["_town_visit_epoch"], "sold": sold,
                  "sold_counts": [[sold[0], carried], [sold[1], 0]]}
        path = policy._overweight_surplus_ledger_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(ledger, ensure_ascii=False), encoding="utf-8")
        policy.prime(first)
        self.assertEqual([list(kind) for kind in policy._overweight_surplus_ledger["sold"]], sold)
        ready(policy, first)
        # Unfixed: None; the sold kind is a Home take like any other.
        self.assertEqual(home_take_admission.refusal(policy, first, sold_bolts(first), 5),
                         home_take_admission.SOLD_THIS_VISIT)
        visit = simulate(policy, scratch, 85, sold=(sold_kind(*kind) for kind in sold))
        # Unfixed: '5  pJ5' takes the sold bolts back (support.town_visit_sim.SaleReacquired).
        recalled = visit.run(100)
        reasons = [reason for _key, reason in visit.rows]
        self.assertTrue(recalled, visit.rows)
        self.assertNotIn(STOP, reasons)
        self.assertFalse([reason for reason in reasons if reason.startswith("town:blocked")])
        final = parse_snapshot(visit.raw, MONRACE)
        self.assertLessEqual(policy._inventory_weight(final), policy._inventory_weight_limit(final))
        self.assertEqual(sold_bolts(final).count, sold_bolts(first).count)


if __name__ == "__main__":
    unittest.main()
