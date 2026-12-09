"""n1-b life-443 2026-12-09 20:20-20:43 (build bot-8cd837ccb): the Home junk sweep sold one Home
ware a round trip until the server retired the character on its 20-minute surface rule.

The recording (tests/fixtures/n1b-443-junk-sweep-1209, tests/extract_n1b_443_junk_sweep_1209
_fixture.py): the Magic-Eater (Lv34) reached the Outpost at 20:20:09 with 8,260 gold and a Home of
200 of 240 stacks.  At 20:20:52 (journal row 93) the Black Market shelved a Staff of *Destruction*
at 77,921; the fund (bm_destruction_fund, owner 2026-11-07/11-15 「所持金が足りなければ自宅の予備の
装備を…売ってでも購入する」) planned 32 Home weapons and body armours for the 71,633 it was short,
and the junk sweep, whose stay bound (item_fate.SWEEP_LIMIT_PER_STAY) the fund lifts, took them
out one at a time: a Home census (``~9``), one take, the walk to the buyer, inscribe, sell, leave
-- 22 sales in 21 minutes, gold 8,525 -> 33,536, the staff never bought.  The walls were the bot's
own time, not the game's: the decision row's facts (cli ``_capture_decision_facts``, which asks the
departure leaf ``staff_pending`` -> ``_fundable`` -> ``plan``) re-planned the fund on every row,
1,050 s of the 1,379 s, and each choice after a census planned it once more (309 s).

Since 2026-12-09 the sweep takes its sale wares in batches (the cap tidy's batch, home_cap
``take_done``/``drain``: one census a batch), the fund's piece before junk, at most
item_fate.SWEEP_URGENT_LIMIT_PER_VISIT wares a visit -- then the fund ends for the stay and the
departure goes on -- and the fund's plan is read again only when the census, the gold or the pack
changed (bm_destruction_fund ``_remembered_plan``).

The rows up to the census (journal rows 0-94) replay through the public chooser and the live CLI's
rewrites as recorded.  DECLARED CONSTRUCTED from row 95 on: the simulated visit
(tests/support/town_visit_sim.py) from the board of row 95, its Home the census of row 95, the
stores' pages the last the journal shows; a sale pays the fund's own lower bound
(bm_destruction_fund ``sale_estimate``) a unit.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import json
import lzma
import unittest
from collections import Counter
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import bm_destruction_fund, cli, item_fate
from hengbot.model import STORE_BLACK
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import TownVisit, post

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-443-junk-sweep-1209"
RECORDED = json.loads(lzma.decompress((FIXTURE / "decisions.json.xz").read_bytes()))
JOURNAL = [json.loads(line) for line in
           lzma.decompress((FIXTURE / "journal.jsonl.xz").read_bytes()).splitlines()]
BLACK_MARKET_ROW = 93
CENSUS_ROW = 95
STAFF_PRICE = 77921
LIMIT = 400
TAKE_REASONS = ("home-errand:atomic-withdraw:full-home-sale",
                "home-errand:atomic-withdraw:full-home-discard")


def board_of(entry):
    return json.loads(entry["line"] if entry["line"] is not None else entry["inputs"][-1])


def census_answer(entry):
    answers = [json.loads(line) for line in entry["inputs"]]
    return [answer for answer in answers
            if answer.get("type") == "knowledge" and "items" in (answer.get("knowledge") or {})][-1]


def last_pages():
    pages = {}
    for entry in JOURNAL[:CENSUS_ROW + 1]:
        store = board_of(entry).get("store")
        if store is not None and store["store_type"] != 7:
            pages[store["store_type"]] = store
    return pages


def visit(patches=()):
    """(policy, town, recorded reasons replayed, plan calls) of the visit from the arrival."""
    with TemporaryDirectory(prefix="n1b-443-") as scratch, contextlib_stack(patches):
        scratch = Path(scratch)
        driver = cli_driver(scratch)
        policy, _rows, pairs = load(FIXTURE, scratch, driver=driver)
        replayed = []
        for row, (recorded, supply) in enumerate(pairs):
            board = supply()
            if row == CENSUS_ROW:
                break
            key = driver(policy, board, policy.choose_key(board))
            replayed.append((recorded["reason"], policy.last_reason))
            post(policy, key)
        answer = census_answer(JOURNAL[CENSUS_ROW])
        prices = {}

        def price(item):  # DECLARED CONSTRUCTED (module docstring): the pack item's estimate
            if item["name"] not in prices:
                carried = next(it for it in town.board.inventory if it.name == item["name"])
                prices[item["name"]] = max(1, bm_destruction_fund.sale_estimate(policy, carried)
                                           // max(1, carried.count))
            return prices[item["name"]]
        town = TownVisit(policy, board_of(JOURNAL[CENSUS_ROW]), pages=last_pages(),
                         shelf=answer["knowledge"]["items"], home_answer=answer, driver=driver,
                         scratch=scratch, sale_price=price)
        calls = Counter()
        real_plan = bm_destruction_fund._plan

        def counted(*args, **kwargs):
            calls["plan"] += 1
            return real_plan(*args, **kwargs)
        with mock.patch.object(bm_destruction_fund, "_plan", counted):
            for _ in range(LIMIT):
                board, key = town.decide()
                calls["decisions"] += 1
                if town.raw["player"]["recalling"]:
                    break
                if not key:
                    continue
                following = town.reply(key)
                post(policy, key)
                town.raw = following
                if key.startswith("~9"):
                    town.consume_home_answer()
            town.facts_plan_calls = _facts_plan_calls(policy, board, counted, calls)
        return policy, town, replayed, calls


def _facts_plan_calls(policy, board, counted, calls):
    """The fund plans the decision row's facts ask on the last board (cli
    ``_capture_decision_facts``, outside any decision)."""
    before = calls["plan"]
    cli._capture_decision_facts(board, policy)
    cli._capture_decision_facts(board, policy)
    return calls["plan"] - before


class contextlib_stack:
    def __init__(self, patches):
        self.patches = tuple(patches)

    def __enter__(self):
        for patch in self.patches:
            patch.__enter__()

    def __exit__(self, *exc):
        for patch in reversed(self.patches):
            patch.__exit__(*exc)


def sweep_takes(town):
    return [(index, reason) for index, (_key, reason) in enumerate(town.rows)
            if reason in TAKE_REASONS]


class N1b443JunkSweepRecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy, cls.town, cls.replayed, cls.calls = visit()

    def test_the_recording(self):
        """21 Home takes (13 junk wares of a few gold before the fund's 8 pieces), each sold on its
        own trip after a census; the walls are the bot's."""
        reasons = [row["reason"] for row in RECORDED]
        takes = [index for index, reason in enumerate(reasons) if reason in TAKE_REASONS]
        self.assertEqual(Counter(reasons[index] for index in takes),
                         Counter({TAKE_REASONS[1]: 13, TAKE_REASONS[0]: 8}))
        fund = [index for index in takes if RECORDED[index]["time"] >= "2026-12-09T20:20:58"]
        for first, second in zip(fund, fund[1:]):
            between = reasons[first:second]
            self.assertEqual(between.count("home:request-knowledge-scan"), 1, between)
            self.assertEqual(between.count("shop:in-store-sell"), 1, between)
        start, end = (datetime.fromisoformat(RECORDED[index]["time"]) for index in (0, -1))
        wall = (end - start).total_seconds()
        facts = sum(row["facts_ms"] or 0 for row in RECORDED) / 1000
        choices = sum(row["choose_key_ms"] or 0 for row in RECORDED) / 1000
        self.assertEqual(wall, 1379)
        self.assertGreater(facts, 1000)
        self.assertGreater(choices, 300)
        self.assertEqual((RECORDED[-1]["gold"], RECORDED[-1]["inventory"]),
                         (33536, {"used": 9, "free": 14}))
        # The Black Market page of the journal: the staff, out of reach.
        page = board_of(JOURNAL[BLACK_MARKET_ROW])["store"]
        self.assertEqual(page["store_type"], STORE_BLACK)
        self.assertTrue(any(item["price"] == STAFF_PRICE for item in page["items"]))

    def test_the_rows_before_the_census_replay_as_recorded(self):
        self.assertEqual(len(self.replayed), CENSUS_ROW)
        self.assertEqual([new for _recorded, new in self.replayed],
                         [recorded for recorded, _new in self.replayed])

    def test_the_sweep_takes_its_wares_in_batches(self):
        """Several takes between two censuses, the fund's pieces first, each batch sold after its
        takes.  DECLARED: the batch also ends where the next piece would overweight the pack
        (``_can_add_item_without_overweight``): the Magic-Eater carries 2-5 of these weapons."""
        rows = [reason for _key, reason in self.town.rows]
        takes = sweep_takes(self.town)
        self.assertEqual({reason for _index, reason in takes}, {TAKE_REASONS[0]}, rows)
        censuses = [index for index, reason in enumerate(rows)
                    if reason == "home:request-knowledge-scan"]
        batches = Counter(sum(1 for census in censuses if census < index) for index, _ in takes)
        self.assertGreaterEqual(max(batches.values()), 5, (batches, rows))
        # One census per batch, never one per ware (DECLARED: a batch of five wares spends the
        # store entry's operation budget, policy_instore STORE_STUCK_LIMIT, and its last sale
        # re-enters after a census request of two rows).
        self.assertLessEqual(len(censuses), len(batches) + 1, rows)
        self.assertLessEqual(len(censuses) * 2, len(takes), rows)
        sold = [event for event in self.town.events if event[0] == "sell"]
        self.assertEqual(len(sold), len(takes), (self.town.events, rows))

    def test_the_visit_bound_ends_the_fund_and_the_visit_departs(self):
        """The visit's sweep stops at SWEEP_URGENT_LIMIT_PER_VISIT wares (the 2 junk wares of the
        ordinary sweep before the census among them), the fund ends for the stay and the visit
        reads its recall."""
        takes = sweep_takes(self.town)
        policy, board = self.policy, self.town.board
        self.assertEqual(policy._home_junk_sweep_swept(), item_fate.SWEEP_URGENT_LIMIT_PER_VISIT)
        self.assertEqual(len(takes), item_fate.SWEEP_URGENT_LIMIT_PER_VISIT - 2)
        self.assertEqual(policy._bm_fund_sweep_ended, policy._town_visit_epoch)
        self.assertFalse(bm_destruction_fund.staff_pending(policy, board))
        self.assertTrue(bm_destruction_fund.settled(policy, board))
        self.assertLess(self.calls["decisions"], LIMIT, self.town.rows[-12:])
        self.assertTrue(any(event[0] == "read" and "帰還" in event[1]
                            for event in self.town.events), self.town.events)
        # The staff stays unbought on this visit: the rest is sold on a later one.
        self.assertFalse(any(event[0] == "buy" and "*破壊*" in event[2]
                             for event in self.town.events), self.town.events)

    def test_nothing_protected_is_sold(self):
        sold = [event[2] for event in self.town.events if event[0] in ("sell", "destroy")]
        self.assertFalse(any("*破壊*" in name for name in sold), sold)
        self.assertFalse(any("魔力復活" in name for name in sold), sold)

    def test_the_fund_plans_once_per_census_gold_and_pack(self):
        """At most one plan per take or sale, none for the decision row's facts."""
        changes = sum(1 for event in self.town.events if event[0] in ("withdraw", "sell"))
        self.assertLessEqual(self.calls["plan"], changes + 4, self.calls)
        self.assertEqual(self.town.facts_plan_calls, 0)


if __name__ == "__main__":
    unittest.main()
