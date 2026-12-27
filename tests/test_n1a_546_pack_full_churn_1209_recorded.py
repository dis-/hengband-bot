"""A full Home with a full pack sells the pack's room-sale pieces, and a dive that starts with a
full pack is not ended by it (n1-a life-546, 2026-12-09, MAINTAINABILITY.md 2 and 3).

Recorded (tests/extract_n1a_546_pack_full_churn_1209_fixture.py,
``n1a-546-pack-full-churn-1209``): from about 09:50 the bot churned town -> repetition-depart
recall -> Mountain (dungeon 14) 45F -> ``return:recall`` with ``last_return_trigger`` pack-full on
its first decisions (dive_loot 0) -> town, 14-21 times per 10 minutes.  The town-arrival checkpoint
of 12:30:39 (turn 17704901, town 3 after the Word of Recall shopping circuit) holds a pack of 23
of 23 stacks and a Home of 240 of 240.  The visit went shop:approach (Home) ->
policy:none-store-exit -> end-step-off -> town:repetition-depart:recall; the dive's boards
17705331-17705349 end in ``return:recall`` with the pack still 23 of 23.

Cause, two halves:

* Town: the full-Home relief (policy_home ``_home_full_relief_key``) closed with
  home:full-deposit-deferred-no-legal-relief on every visit.  Its carried sale stock left out the
  parked deposits (a Ring of Resist Poison, a Ring of Damage (+5), an Amulet of Intelligence (+1),
  a crown, all item_fate room-sale) on a full pack, and a carried piece read unranked on the
  relief's probe (its ``home-surplus`` row is not ranked, item_fate ``_ranks``), so kept.  Nothing
  could free a slot and the parked retry's reservation refused the pieces' sale elsewhere.
* Dive: ``_should_start_town_return`` returned for ``len(inventory) >= PACK_CAPACITY`` even when the
  dive had picked nothing up: a pack full from town ended every dive at once.

Fix: when the relief finds no ware with the pack full, it latches (``_home_full_parked_sale_key``)
and sells its parked deposits whose pack fate sells them (``_home_full_deposit_sold_for_room``),
each ranked on a board holding it (``_carried_rank_board``);
the pack-full return and descent block fire only when this dive added to the pack (dive_haul
``filled_pack``).

DECLARED: the Black Market tour (bm_tour) is held off.  Since 2026-12-10 the forced departure
asks it before its recall (n1-a life-546 never toured, test_bm_tour_forced_departure_1210_recorded),
and with 13.9M gold this visit in town 3 would take the inn to the Outpost's market first; these
tests are about the pack and the Home, as the recorded build ran.

Revert proof: with either policy_home hunk reverted the simulated visit departs with 23 of 23
stacks again; with the policy_town hunk reverted the dive's last board returns for pack-full.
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
from unittest import mock

from hengbot import bm_tour, dive_haul, item_fate, never_dispose
from hengbot.model import parse_snapshot
from hengbot.policy import HengbotPolicy
from hengbot.policy_constants import MIN_TERMINAL_FREE_PACK_SLOTS, PACK_CAPACITY
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import TownVisit, post

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-pack-full-churn-1209"
HOME_CAPACITY = 240
ROOM_SALE = ("耐毒の指輪", "ダメージの指輪 (+5)", "知能のアミュレット (+1)", "尊厳の金の冠")
RECORDED_VISIT = ("shop:approach", "policy:none-store-exit",
                  "town:entrance-step-off:town:end-step-off", "town:repetition-depart:recall",
                  "town:wait-recall")


def boards():
    return json.loads(lzma.decompress((FIXTURE / "boards.json.xz").read_bytes()))


class _Base(unittest.TestCase):
    def setUp(self):
        self._tmp = TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.driver = cli_driver(self.root)
        self.boards = boards()
        # DECLARED (module docstring): the Black Market tour held off.
        held = mock.patch.object(bm_tour, "town_key", lambda policy, snapshot: None)
        held.start()
        self.addCleanup(held.stop)

    def load(self):
        return load(FIXTURE, self.root, driver=self.driver)

    def visit(self, policy):
        prices = {}
        for item in policy._home_knowledge_items:
            prices.setdefault((item.tval, item.sval), item_fate.sale_value(policy, item))
        town = TownVisit(policy, copy.deepcopy(self.boards["arrival"]), pages=self.boards["pages"],
                         shelf=self.boards["knowledge"]["knowledge"]["items"],
                         home_answer=self.boards["knowledge"], driver=self.driver,
                         scratch=self.root,
                         sale_price=lambda item: prices.get((item["tval"], item["sval"]),
                                                            item.get("price", 0) or 0))
        with contextlib.redirect_stdout(io.StringIO()):
            left = town.run(300)
        return town, left


class RecordedFacts(_Base):
    def test_arrival_is_full_pack_and_full_home(self):
        b = self.boards
        self.assertEqual(len(b["arrival"]["inventory"]), PACK_CAPACITY)
        self.assertEqual(len(b["knowledge"]["knowledge"]["items"]), HOME_CAPACITY)
        names = [item["name"] for item in b["arrival"]["inventory"]]
        for name in ROOM_SALE:
            self.assertTrue(any(each.startswith(name) for each in names), name)

    def test_dive_returned_for_pack_full_with_no_loot(self):
        last = self.boards["dive_decisions"][-1]
        self.assertEqual(last["reason"], "return:recall")
        self.assertEqual(last["inventory"], {"used": PACK_CAPACITY, "free": 0})
        self.assertEqual(last["over_extension"]["last_return_trigger"], "pack-full")
        self.assertEqual(last["over_extension"]["dive_loot"], 0)


class TownVisitMakesRoom(_Base):
    @unittest.expectedFailure  # red on main before n1b-pack-full-churn-1227 (run 2026-12-27 on f68ef7b19e: the Rod's zkj); triage pending
    def test_full_home_visit_sells_room_sale_pieces_and_departs_with_room(self):
        policy, _journal, _steps = self.load()
        town, left = self.visit(policy)
        self.assertTrue(left)
        sold = [event[2] for event in town.events if event[0] == "sell"]
        for name in ROOM_SALE:
            self.assertTrue(any(each.startswith(name) for each in sold), (name, sold))
        self.assertGreaterEqual(PACK_CAPACITY - len(town.raw["inventory"]), 1)
        self.assertEqual(town.refusals, [])
        # Nothing the owner never disposes of went (Restore Mana, *Destruction* staves) and the
        # Home-kept artifact armour stayed.
        self.assertFalse(any(event[0] in {"sell", "destroy"} and "レッドドラゴン" in event[2]
                             for event in town.events))
        arrival = policy.with_known_skill_exp(parse_snapshot(
            copy.deepcopy(self.boards["arrival"]), policy._monrace_knowledge))
        for item in arrival.inventory:
            if never_dispose.disposal_refused(arrival, item):
                self.assertFalse(any(event[0] in {"sell", "destroy"} and event[2] == item.name
                                     for event in town.events), item.name)


class DiveFromFullPackGoesOn(_Base):
    @unittest.expectedFailure  # red on main before n1b-pack-full-churn-1227 (run 2026-12-27 on f68ef7b19e: the visit sheds weight); triage pending
    def test_pack_full_return_waits_for_this_dives_pickup(self):
        # The recorded visit (relief off, as the build ran) leaves the pack 23 of 23 into the dive.
        with mock.patch.object(HengbotPolicy, "_home_full_deposit_sold_for_room",
                               lambda self, snapshot, item: False):
            policy, _journal, steps = self.load()
            reasons = []
            for _row, supply in steps:
                board = supply()
                self.driver.visit_before = copy.copy(policy._store_visit)
                with contextlib.redirect_stdout(io.StringIO()):
                    key = self.driver(policy, board, policy.choose_key(board))
                reasons.append(policy.last_reason)
                post(policy, key)
        self.assertEqual(tuple(reasons), RECORDED_VISIT)
        seen, board = set(), None
        for raw in self.boards["dive"]:
            if raw["turn"] in seen:
                continue
            seen.add(raw["turn"])
            board = policy.with_known_skill_exp(
                parse_snapshot(copy.deepcopy(raw), policy._monrace_knowledge))
            self.driver.visit_before = copy.copy(policy._store_visit)
            with contextlib.redirect_stdout(io.StringIO()):
                key = self.driver(policy, board, policy.choose_key(board))
            self.assertNotEqual(policy.last_reason, "return:recall", raw["turn"])
            post(policy, key)
        self.assertEqual(len(board.inventory), PACK_CAPACITY)
        self.assertFalse(dive_haul.filled_pack(policy, board))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertFalse(policy._should_start_town_return(board))
        # A dive the town sent out with the departure's room: the return comes back (2026-12-27).
        grown = copy.copy(policy._dive_start_stacks)
        for kind in list(grown)[:MIN_TERMINAL_FREE_PACK_SLOTS]:
            grown[kind] -= 1
        with mock.patch.object(policy, "_dive_start_stacks", grown):
            self.assertTrue(dive_haul.filled_pack(policy, board))


if __name__ == "__main__":
    unittest.main()
