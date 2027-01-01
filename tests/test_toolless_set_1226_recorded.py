"""A poverty set without a digger ends for the Home's wares; a fruitless Home is not walked again.

n1-b life-472 2026-12-26 17:47-18:34: under 3,000 gold with 4 free slots, the cash sale refused
the Home's rings (its batch needs six slots), the town scavenged the Yeek cave 1F without a digger
because the pack reserve refused the Home's two, and 1F, where that reserve does not bind, read
the same digger as takeable and went home on arrival: 17 round trips.
n1-a life-550 2026-12-26 18:42: 22 of 23 slots used, the Home was walked again for the same
refused take in each town of the Black Market tour.

Fixed: the sale takes one ware at a time in a pack with no batch room (policy_home
``_home_sweep_single``), the open poverty set yields to it, then to the ordinary dive
(toolless_set, fundraising_route ``dives``), 1F keeps what the town decided (policy_fundraising
``_diggerless_scavenge_allowed``), and a Home pass that composed nothing stands until the pack or
the Home changes (home_claim_settlement).

Recorded (tests/extract_toolless_set_1226_fixtures.py).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import json
import lzma
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import mock

from hengbot import (departure_shed, fundraising_route, home_cash_sale, home_claim_settlement,
                     policy as policy_module, policy_shop, toolless_set, town_pack_budget)
from hengbot.model import parse_snapshot
from hengbot.policy import staged_prompt_chain_matches
from hengbot.policy_constants import MIN_FREE_PACK_SLOTS, STORE_BLACK, STORE_HOME, STORE_MAGIC
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from test_n1b_472_pack_full_churn_1227_recorded import held_off

FIXTURES = Path(__file__).with_name("fixtures")
N1B = FIXTURES / "n1b-472-toolless-set-1226"
N1A = FIXTURES / "n1a-550-home-claim-1226"
HOME_WALK = "\x1b`n(."
RING = "耐劣化の指輪"


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


class Visit:
    def __init__(self, fixture: Path, scratch: Path):
        self.driver = cli_driver(scratch)
        self.policy, _journal, self.steps = load(fixture, scratch, driver=self.driver)
        self.output = io.StringIO()

    def decide(self, board):
        with contextlib.redirect_stdout(self.output), contextlib.redirect_stderr(io.StringIO()):
            return self.driver(self.policy, board, self.policy.choose_key(board))

    def rows(self, count):
        """(recorded row, key, reason, board) of the first rows, each recorded key posted."""
        for recorded, supply in self.steps[:count]:
            board = supply()
            key = self.decide(board)
            yield recorded, key, self.policy.last_reason, board
            post(self.policy, recorded["key"])


def unshed():
    """The departure's shed of 2026-12-28 alone held off (the n1-a visit made no other deposit)."""
    return mock.patch.object(departure_shed, "_shed", lambda *_args: [])


@contextlib.contextmanager
def no_top_up():
    """``unshed``, and the Home staff's top-up of 2027-01-01 held off: since then this rich visit's
    Home page takes a staff that piles on the carried one, so its page composes something."""
    def room(policy, snapshot, item):
        if town_pack_budget.identify_floor_reserve_use(policy, snapshot, item):
            return town_pack_budget.identify_staff_take_room(policy, snapshot, item)
        return town_pack_budget.free_slots(snapshot) > MIN_FREE_PACK_SLOTS
    with unshed(), mock.patch.object(policy_module, "identify_staff_take_room", room), \
            mock.patch.object(policy_shop, "identify_staff_take_room", room):
        yield


@contextlib.contextmanager
def visit(fixture, deposits=held_off):
    # The recorded build made none of the deposits of 2026-12-27 and 2026-12-28 (``held_off``).
    with TemporaryDirectory(ignore_cleanup_errors=True) as raw, deposits():
        yield Visit(fixture, Path(raw))


class ToollessSetTest(unittest.TestCase):
    def test_the_first_town_visit_sells_the_home_wares(self):
        with visit(N1B) as replayed:
            policy = replayed.policy
            rows = list(replayed.rows(3))
            self.assertEqual([(row[0]["key"], row[0]["reason"]) for row in rows], [
                (HOME_WALK, "shop:travel"), ("\x1b", "home:route-claim-unfulfilled"),
                ("\x1b`n>.", "town:travel-entrance")])
            self.assertEqual(replayed.steps[3][0]["reason"], "descend")
            self.assertEqual([row[1:3] for row in rows], [
                (HOME_WALK, "shop:travel"), ("\x1b", "home:junk-sweep-withdraw"),
                ("5 pB\x1b", "home-errand:atomic-withdraw:full-home-sale")])
            self.assertIn("<mining-set-closed> toolless next=home-sale gold=1161",
                          replayed.output.getvalue())
            self.assertIsNone(policy._fundraising_mode)
            ware = next(item for item in policy._home_knowledge_items
                        if policy._item_signature(item) == policy._home_full_relief.sale[0])
            self.assertIn(RING, ware.name)
            self.assertEqual(policy._home_full_relief.sale[1], STORE_MAGIC)
            # One ware at a time: with it in hand no other is taken before its sale.
            relief, board = policy._home_full_relief, rows[2][3]
            self.assertTrue(policy._home_sweep_batch_grows(board, relief))
            self.assertFalse(policy._home_sweep_batch_grows(
                board, SimpleNamespace(remaining=relief.remaining, carried=[ware])))

    def test_the_wares_gone_the_set_yields_to_the_dive_and_does_not_reopen(self):
        with visit(N1B) as replayed:
            policy = replayed.policy
            board = replayed.steps[0][1]()
            home_cash_sale.end(policy)
            with contextlib.redirect_stdout(replayed.output):
                self.assertTrue(toolless_set.toolless(policy, board))
                policy._fundraising_mode = "scavenge"  # the set the town had open (row 0, live)
                policy._home_cash_sale["ended"] = policy._town_visit_epoch
                self.assertTrue(toolless_set.settle(policy, board))
                self.assertIn("next=dive", replayed.output.getvalue())
                self.assertFalse(policy._start_fundraising(board, fundraising_route.POVERTY))
            self.assertIsNone(policy._fundraising_mode)

    def test_a_home_page_that_composes_nothing_is_recorded(self):
        with visit(N1B) as replayed, mock.patch.object(home_cash_sale, "due", lambda *_args: False):
            policy = replayed.policy
            self.assertIsNone(vars(policy)["_home_claim_settled"])   # an older checkpoint's defaults
            self.assertIsNone(vars(policy)["_fundraising_cause"])
            rows = list(replayed.rows(3))
            self.assertIn("<mining-set-closed> toolless next=dive", replayed.output.getvalue())
            self.assertEqual(rows[1][2], "home:route-claim-unfulfilled")
            self.assertTrue(home_claim_settlement.settled(policy, rows[2][3]))
            self.assertNotIn(rows[2][1], (HOME_WALK, "\x1b`n>."))

    def test_a_dive_that_cannot_leave_keeps_the_scavenge(self):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the Word of Recall stack removed
        with visit(N1B) as replayed:
            policy = replayed.policy
            board = replayed.steps[0][1]()
            board = replace(board, inventory=[
                item for item in board.inventory if not item.is_recall_scroll])
            policy._home_cash_sale["ended"] = policy._town_visit_epoch
            policy._fundraising_mode = "scavenge"
            self.assertFalse(fundraising_route.dive_can_leave(policy, board))
            self.assertFalse(toolless_set.settle(policy, board))
            self.assertEqual(policy._fundraising_mode, "scavenge")

    def test_a_set_opened_for_another_cause_stays(self):
        with visit(N1B) as replayed:
            policy = replayed.policy
            board = replayed.steps[0][1]()
            policy._fundraising_mode = None
            self.assertTrue(fundraising_route.open_set(
                policy, board, fundraising_route.IDENTIFICATION_RETRY))
            self.assertEqual(policy._fundraising_cause, fundraising_route.IDENTIFICATION_RETRY)
            self.assertFalse(toolless_set.settle(policy, board))
            self.assertEqual(policy._fundraising_mode, "prepare")
            # The departure's own shortage yields to the Home's wares (n1-b life-476 2026-12-30)
            # and stays once the sale has ended: it does not turn into a dive.
            policy._fundraising_cause = fundraising_route.DEPARTURE_SHORTAGE
            ended = policy._home_cash_sale["ended"]
            policy._home_cash_sale["ended"] = policy._town_visit_epoch
            self.assertFalse(toolless_set.settle(policy, board))
            policy._home_cash_sale["ended"] = ended
            self.assertTrue(toolless_set.settle(policy, board))
            self.assertIsNone(policy._fundraising_mode)

    def test_the_floor_keeps_the_scavenge_the_town_chose(self):
        with visit(N1B) as replayed:
            policy = replayed.policy
            raw = json.loads(lzma.decompress((N1B / "floor.jsonl.xz").read_bytes()))
            floor = parse_snapshot(raw, policy._monrace_knowledge)
            self.assertEqual(floor.floor_key[:2], (2, 1))
            # What the town decided live on row 0 before this trip.
            policy._fundraising_mode, policy._scavenge_without_digger = "scavenge", True
            policy._returning_to_town = False
            # The Home's digger still reads as takeable off town; the town's answer stands.
            self.assertTrue(policy._has_withdrawable_digging_tool(floor))
            key = replayed.decide(floor)
            self.assertNotEqual((key, policy.last_reason), ("<", "fundraise:ascend"))
            self.assertEqual(policy._fundraising_mode, "scavenge")


class HomeClaimSettlementTest(unittest.TestCase):
    def test_the_same_pack_and_home_are_not_walked_again_in_the_next_town(self):
        with visit(N1A, no_top_up) as replayed:
            policy = replayed.policy
            rows, stores = [], []
            for row in replayed.rows(43):
                rows.append(row)
                stores.append(policy._shopping_approach_store_type)
            live = [row[0] for row in rows]
            self.assertEqual(live[32]["reason"], "home:identify-staff-reserve-no-pack-space")
            self.assertEqual(live[34]["reason"], "shop:approach")       # back to the Home
            self.assertEqual(live[35]["reason"], live[32]["reason"])    # the same answer
            self.assertEqual(live[42]["key"], HOME_WALK)                # the next town: again
            self.assertEqual(rows[32][2], live[32]["reason"])
            # The rest of the town's work instead, without the Home.
            # (Since the plan leaves a settled Home out, 2026-12-29, the walk to the Black Market.)
            self.assertEqual((rows[33][2], stores[33]), ("shop:approach", STORE_BLACK))
            self.assertNotEqual(rows[42][1], HOME_WALK)
            self.assertEqual(rows[42][2], "shop:travel")
            self.assertIn(STORE_HOME, policy._town_store_attempted)
            # A changed pack opens it again.
            board = rows[42][3]
            self.assertTrue(home_claim_settlement.settled(policy, board))
            # TEST_FAKERY_LINT_ALLOW: recorded-mutated: one stack less in the pack
            lighter = replace(board, inventory=board.inventory[:-1])
            self.assertFalse(home_claim_settlement.settled(policy, lighter))


if __name__ == "__main__":
    unittest.main()
