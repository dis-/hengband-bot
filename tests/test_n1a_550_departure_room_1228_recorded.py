"""The town makes the dive's pack room: what the dive can do without waits at Home (2026-12-28).

Recorded (tests/extract_n1a_550_departure_room_1228_fixture.py): n1-a life-550, Lv50 Chaos Warrior,
the finale funds' dives.  The "before" numbers are the decision log's (build bot-de91b0927, 06:03 to
06:43): 21 dives left the town with 3 free slots (17) or 4 (4), 10 of the 21 ended ``pack-full``, and
every one of the 32 departure rows had an equipment swap waiting ``pack-space-required``.  The three
recorded visits left with 3, 3 and 1 free.

Each visit is replayed to its first Home errand as recorded and simulated from there
(tests/support/town_visit_sim.py, DECLARED CONSTRUCTED: the stores' observable effects only; the
Home's list is the first visit's).  The trips to other towns are held off (DECLARED): the simulated
town has no inn.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import json
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

from hengbot import (ammo_carry, armor_smith, bm_tour, departure_shed, finale_prep,
                     food_supply, home_round_trip, realm_spell_book, wand_tower_recharge)
from hengbot.destruction_means import Means, is_scroll
from hengbot.model import TVAL_ARROW
from hengbot.policy import HengbotPolicy
from hengbot.policy_constants import MIN_FREE_PACK_SLOTS, PACK_CAPACITY
from hengbot.runtime_paths import runtime_path
from support import town_visit_sim
import test_n1b_472_pack_full_churn_1227_recorded as n1b

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-departure-room-1228"
# The recorded rows before the visit's Home and store work (the first visit rides home from town 1).
STARTS = {"first": 18, "second": 0, "third": 0}
STAR_DESTRUCTION, STAR_IDENTIFY, WAYBREAD, IDENTIFY = (70, 41), (70, 13), (80, 37), (55, 5)
AMULET = "★ボロミアの金の首飾り"
WORN_AMULET = "知能のアミュレット"


def kind(item):
    return item["tval"], item.get("sval")


class _Base(n1b._Base):
    def setUp(self):
        super().setUp()
        fixture = mock.patch.object(n1b, "FIXTURE", FIXTURE)
        fixture.start()
        self.addCleanup(fixture.stop)

    def visit(self, name):
        """The simulated visit at its first Home errand, before any decision of its own."""
        boards = n1b.packed("boards.json.xz")
        policy, journal, steps = self.load(name)
        self.assertEqual(self.replay(policy, steps[:STARTS[name]]), [])
        return n1b.Visit(policy, json.loads(journal[STARTS[name]]["line"]), pages=boards["pages"],
                         shelf=boards["knowledge"]["knowledge"]["items"],
                         home_answer=boards["knowledge"], driver=self.driver, scratch=self.scratch)

    def depart(self, name):
        town = self.visit(name)
        self.arrival = copy.deepcopy(town.raw["inventory"])
        with contextlib.ExitStack() as held:
            for module in (bm_tour, armor_smith, wand_tower_recharge):
                held.enter_context(mock.patch.object(module, "town_key", lambda *_args: None))
            held.enter_context(mock.patch.object(
                HengbotPolicy, "_town_teleport_key", lambda *_args, **_kwargs: None))
            held.enter_context(mock.patch.object(
                town_visit_sim, "MERGING_TVALS", town_visit_sim.MERGING_TVALS | {TVAL_ARROW}))
            # A book new in the pack has its list read once (no game time): no page of it here.
            held.enter_context(mock.patch.object(
                realm_spell_book, "resume_read_key", lambda _policy, _snapshot: None))
            self.assertTrue(town.run(150), (town.rows, town.events))
        return town

    def check(self, town, shed):
        """The visit left with the departure's room, the shed waits at Home, the swap is worn."""
        self.assertGreaterEqual(PACK_CAPACITY - len(town.raw["inventory"]), MIN_FREE_PACK_SLOTS,
                                (town.events, town.rows))
        deposited = {kind(item) for item in self.arrival
                     if any(event[0] == "deposit" and event[1] == item["name"]
                            for event in town.events)}
        self.assertLessEqual(shed, deposited, town.events)
        self.assertLessEqual(shed, {kind(item) for item in town.shelf})
        gone = {event[-2] for event in town.events if event[0] in ("sell", "destroy")}
        self.assertFalse(gone & {item["name"] for item in self.arrival if kind(item) in shed})
        # Not taken out again, not bought again in the visit.
        shed_names = {item["name"] for item in self.arrival if kind(item) in shed - {IDENTIFY}}
        self.assertFalse([event for event in town.events if event[0] in ("withdraw", "buy")
                          and any(name in shed_names for name in event if isinstance(name, str))])
        # The shed asks for no purchase in its place, here or in another town.
        self.assertNotIn("food", dict(town.policy._cross_town_shortages(town.board)))
        self.assertFalse([row for row in town.rows if "cross-town-shopping" in row[1]
                          or "wait-restock" in row[1]], town.rows)
        # The swap that waited for the room (``pack-space-required``) is made in the same visit.
        self.assertTrue(any(AMULET in item["name"] for item in town.raw["equipment"]), town.events)
        self.assertFalse(any(WORN_AMULET in item["name"]
                             for item in (*town.raw["inventory"], *town.raw["equipment"])))
        # The ammunition's owner keeps both stacks.
        self.assertEqual(sum(item["tval"] == TVAL_ARROW for item in town.raw["inventory"]), 2)
        self.assertEqual(town.refusals, [])


class TownMakesTheRoomTest(_Base):
    def test_the_visit_with_twenty_stacks(self):
        self.check(self.depart("first"), {STAR_DESTRUCTION, WAYBREAD})

    def test_the_visit_with_loot(self):
        self.check(self.depart("second"), {STAR_DESTRUCTION, WAYBREAD})

    def test_the_visit_that_left_with_one_free_slot(self):
        town = self.depart("third")
        self.check(town, {STAR_DESTRUCTION, WAYBREAD, STAR_IDENTIFY, IDENTIFY})
        # The staff the visit shed is not replaced: no Identify staff is taken or bought.
        self.assertFalse([event for event in town.events
                          if event[0] in ("withdraw", "buy") and "鑑定の杖" in str(event)])
        self.assertEqual([owner for owner, _name in departure_shed.visit_shed(town.policy)],
                         ["destruction-scroll", "spare-food", "star-identify",
                          departure_shed.IDENTIFY_STAFF])


class OwnersAnswerTest(_Base):
    """The questions on the board that left with one free slot."""

    def setUp(self):
        super().setUp()
        self.town = self.visit("third")
        self.policy = self.town.policy
        self.board, _key = self.town.decide()

    def names(self, board=None):
        return [(item.tval, item.sval) for item in departure_shed.shed_stacks(
            self.policy, board or self.board)]

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the recorded board first; then it with 3, 4 and 5 stacks taken out of the pack (constructed)
    def test_the_order_and_only_as_many_as_short(self):
        self.assertEqual(self.names(), [STAR_DESTRUCTION, WAYBREAD, STAR_IDENTIFY, IDENTIFY])
        for free, count in ((3, 2), (4, 1), (5, 0)):
            dropped = [item for item in self.board.inventory
                       if (item.tval, item.sval) not in
                       {STAR_DESTRUCTION, WAYBREAD, STAR_IDENTIFY, IDENTIFY}
                       and item.tval != 80][:free]
            board = replace(self.board, inventory=tuple(
                item for item in self.board.inventory if item not in dropped))
            self.assertEqual(self.names(board),
                             [STAR_DESTRUCTION, WAYBREAD, STAR_IDENTIFY, IDENTIFY][:count])

    def test_the_scrolls_stay_without_a_means(self):
        with mock.patch.object(Means, "carried", lambda _means: False):
            self.assertNotIn(STAR_DESTRUCTION, self.names())

    def test_the_food_stays_when_the_dive_needs_it(self):
        with mock.patch.object(food_supply, "below_trip", lambda *_args: True):
            self.assertNotIn(WAYBREAD, self.names())

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the recorded board with one of its two Identify staves taken out (constructed)
    def test_one_identify_staff_stays(self):
        staves = [item for item in self.board.inventory if (item.tval, item.sval) == IDENTIFY]
        self.assertEqual(len(staves), 2)
        one = replace(self.board, inventory=tuple(
            item for item in self.board.inventory if item is not staves[0]))
        self.assertNotIn(IDENTIFY, self.names(one))

    def test_the_ammunition_owner_is_asked(self):
        with mock.patch.object(ammo_carry, "dive_does_without",
                               lambda _policy, _board, item: item.tval == TVAL_ARROW), \
                mock.patch.object(Means, "carried", lambda _means: False):
            self.assertIn(TVAL_ARROW, [tval for tval, _sval in self.names()])

    def test_the_finale_preparation_has_its_own_question(self):
        with mock.patch.object(finale_prep, "running", lambda _policy: True):
            self.assertEqual(self.names(), [])

    def test_a_shed_stack_is_not_taken_out_again_in_the_visit(self):
        scroll = next(item for item in self.board.inventory if is_scroll(item))
        self.assertFalse(home_round_trip.take_refused(self.policy, scroll))
        home_round_trip.note(self.policy, self.policy._item_signature(scroll),
                             home_round_trip.DEPOSIT)
        self.assertTrue(home_round_trip.take_refused(self.policy, scroll))


class RecordTest(_Base):
    def test_every_dive_writes_its_free_slots_and_the_shed(self):
        town = self.visit("third")
        policy, board = town.policy, town.decide()[0]
        policy._departure_shed = [("destruction-scroll", "x")]
        with contextlib.redirect_stdout(io.StringIO()):
            departure_shed.record_dive_start(policy, board)
        row = json.loads(runtime_path("keep-running-events.jsonl").read_text(
            encoding="utf-8").splitlines()[-1])
        self.assertEqual((row["outcome"], row["free_pack_slots"], row["shed"], row["gold"]),
                         ("dive-start", PACK_CAPACITY - len(board.inventory),
                          [["destruction-scroll", "x"]], board.player.gold))
        self.assertEqual(departure_shed.visit_shed(policy), [])


if __name__ == "__main__":
    unittest.main()
