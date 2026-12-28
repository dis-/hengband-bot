"""The Identify staff's top-up charges give their pack slot to the dive's food (n1-a life-550,
2026-12-26 14:03:04, build bot-2b5dd9bf0, town:blocked:supply-load-retained:food_ready).

Pack 22 of 23, 14 Slime Molds (8 Rations' worth; one trip eats 11, the target is 12), 943,994 gold and
91 Rations on the General Store's shelf.  Two Identify staves (18 and 17 charges) held two slots: no
retention row keeps them (fate "home"), but either one's leaving brings the total under the 20-charge
target, so no deposit offered them, while the departure itself needs 5 charges.

1. The recorded visit: its rows replay with the recorded keys and reasons up to the General Store's page.
2. The visit from there, simulated (tests/support/town_visit_sim.py, DECLARED CONSTRUCTED: the stores'
   observable effects only): the 17-charge staff goes Home, the Rations are bought, the 18-charge staff
   stays, and the visit reaches its recall.  The recall read first opens the Black Market tour (gold
   over 100,000); its inn leg is not simulated, so the tour is closed there (DECLARED CONSTRUCTED).
3. Controls on the same board: free slots, room for the food, no gold, one staff, a staff bought this
   visit, a shelf without food, or food for one trip keep
   both staves; with free slots the Home identification runs with the same keys with and without the
   rule.
4. The same visit with the deposits of 2026-12-27 (the *Remove Curse*), simulated from the board before
   the Home list is read: the process has not read the Home yet, so its list (``~9``) comes before the
   space deposit (policy ``outside-scan``), the deposit is made and the stop is not reached.
5. The same start with the pack's shed of 2026-12-28 (departure_shed): the visit leaves with three free
   slots, every stack left refused by its owner.

In 1 to 3 the deposits of 2026-12-27 (the uncast books, the *Remove Curse*) and that shed are held off
(DECLARED): they make the room first, and these pin the rule for a pack
they leave alone.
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
from unittest.mock import patch

from hengbot import bm_tour, departure_leaf_classes, departure_shed, item_fate, town_pack_headroom
from hengbot.departure_readiness import readiness_table
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import TownVisit, UnknownKey, post
from test_n1b_472_pack_full_churn_1227_recorded import held_off

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-identify-staff-stranded-1226"
STOP = "town:blocked:supply-load-retained:food_ready"
START = 10        # the first board outside after the General Store's page
UNREAD_HOME = 5   # the board whose recorded key reads the Home list
GENERAL = 0
STAFF = "鑑定の杖"
RATION = "食料"
TOUR = "town:cross-town-bm-tour"
LIMIT = 45


def deposits_held_off(case):
    held = held_off()
    (case.addClassCleanup if isinstance(case, type) else case.addCleanup)(held.close)


def quiet(call, *args):
    with contextlib.redirect_stdout(io.StringIO()):
        return call(*args)


def arrive(case, start=START):
    """(policy, journal, board at ``start``, a TownVisit factory, the rows that differ from the journal)."""
    holder = TemporaryDirectory()
    (case.addClassCleanup if isinstance(case, type) else case.addCleanup)(holder.cleanup)
    scratch = Path(holder.name)
    driver = cli_driver(scratch)
    policy, journal, steps = load(FIXTURE, scratch, driver=driver)
    differ = []
    for index, (row, supply) in enumerate(steps[:start]):
        board = supply()
        key = driver(policy, board, quiet(policy.choose_key, board))
        if (key, policy.last_reason) != (row["key"], row["reason"]):
            differ.append((index, row["key"], row["reason"], key, policy.last_reason))
        post(policy, row["key"])
    board = steps[start][1]()
    answer = [entry for row in journal[:START + 1] for entry in map(json.loads, row["inputs"])
              if entry.get("type") == "knowledge" and "items" in entry.get("knowledge", {})][-1]
    pages = json.loads(lzma.decompress((FIXTURE / "pages.json.xz").read_bytes()))

    def visit(raw):
        return TownVisit(policy, raw, pages=pages, shelf=answer["knowledge"]["items"],
                         home_answer=answer, driver=driver, scratch=scratch)
    return policy, journal, board, visit, differ


def step(visit):
    """One decision; True once the recall is read, the refused key's reason when the simulation has
    no answer for it."""
    visit.policy._realm_spell_refresh_pending = visit.policy._me_power_refresh_pending = None
    try:
        return visit.run(1)
    except UnknownKey:
        return visit.policy.last_reason


class StrandedStaffTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        deposits_held_off(cls)
        cls.policy, cls.journal, cls.board, visit, cls.differ = arrive(cls)
        policy, board = cls.policy, cls.board
        cls.staves = policy._carried_identify_staves(board)
        cls.fates = [quiet(item_fate.fate, policy, board, item, item_fate.PACK)
                     for item in cls.staves]
        cls.offered = quiet(town_pack_headroom.find_deposit, policy, board)
        cls.controls = quiet(cls.control_answers)
        cls.visit = visit(json.loads(cls.journal[START]["line"]))
        cls.left = None
        for _ in range(LIMIT):
            cls.left = step(cls.visit)
            if cls.left:
                break
        cls.toured = isinstance(cls.left, str) and cls.left.startswith(TOUR)
        cls.end = cls.visit.board
        if cls.toured:
            bm_tour._close(bm_tour.record(policy), "test-not-simulated")
            for _ in range(5):
                cls.left = step(cls.visit)
                if cls.left:
                    break

    @classmethod
    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: constructed extra cases beside the recorded board
    def control_answers(cls):
        """What the rule offers on variants of the stop's board (nothing is decided on them)."""
        policy, board = cls.policy, cls.board
        weaker = min(cls.staves, key=lambda item: item.charges)
        mold = next(item for item in board.inventory if item.name.startswith("スライムモルド"))

        def offers(changed):
            return [item.charges for item in policy._carried_identify_staves(changed)
                    if town_pack_headroom.identify_top_up_gives_way(policy, changed, item)]

        def pack(items):
            # TEST_FAKERY_LINT_ALLOW: recorded-mutated: a constructed extra case beside the recorded board
            return replace(board, inventory=tuple(items))
        answers = {
            "recorded": offers(board),
            "free-slots": offers(pack(board.inventory[:4] + board.inventory[10:])),
            "room-for-the-food": offers(pack(board.inventory[:7] + board.inventory[8:])),
            "no-gold": offers(replace(board, player=replace(board.player, gold=0))),
            "one-staff": offers(pack(item for item in board.inventory if item is not weaker)),
            "both-at-the-floor": offers(pack(
                replace(item, charges=4) if item in cls.staves else item for item in board.inventory)),
            "food-for-a-trip": offers(pack(
                replace(item, count=19) if item is mold else item for item in board.inventory)),
        }
        with patch.dict(policy._town_supplier_stock):
            del policy._town_supplier_stock[GENERAL]
            answers["no-food-seen"] = offers(board)
        bought = policy._item_signature(weaker)
        policy._town_visit_purchases.add(bought)
        answers["bought-this-visit"] = offers(board)
        policy._town_visit_purchases.discard(bought)
        return answers

    def test_recorded_rows_replay(self):
        self.assertEqual(self.differ, [])
        self.assertEqual(self.journal[-1]["reason"], STOP)

    def test_the_staves_were_only_the_top_up(self):
        self.assertEqual([item.charges for item in self.staves], [18, 17])
        self.assertEqual(self.fates, [item_fate.HOME, item_fate.HOME])
        self.assertEqual(self.offered.charges, 17)
        self.assertFalse(town_pack_headroom.preservable(self.policy, self.board, self.offered))

    def test_the_staff_goes_home_then_the_food_is_bought(self):
        moved = [event for event in self.visit.events if event[0] in ("deposit", "take", "buy", "sell")]
        self.assertEqual(moved, [("deposit", f"{STAFF} (17回分)", 1), ("buy", GENERAL, RATION, 4)])
        self.assertEqual(self.visit.refusals, [])

    def test_departs(self):
        self.assertNotIn(STOP, [reason for _key, reason in self.visit.rows])
        self.assertTrue(self.toured, self.visit.rows[-8:])
        failing = tuple(name for name, met in quiet(
            lambda: self.policy._town_departure_conjuncts(self.end, commit=False)).items() if not met)
        self.assertNotIn("food_ready", failing)
        self.assertEqual(set(failing), set(quiet(
            departure_leaf_classes.town_end_waivable, self.policy, self.end, failing)))
        self.assertEqual(readiness_table(self.policy, self.end).leaves["food_ready"].items[0].have, 12)
        self.assertTrue(self.left is True or "recall" in self.left, (self.left, self.visit.rows[-6:]))

    def test_controls_keep_both_staves(self):
        self.assertEqual(self.controls, {
            "recorded": [17], "free-slots": [], "room-for-the-food": [], "no-gold": [],
            "one-staff": [], "both-at-the-floor": [], "bought-this-visit": [],
            "food-for-a-trip": [], "no-food-seen": []})


class HomeIdentificationControlTest(unittest.TestCase):
    """Free slots and the open Home identification (耐劣化の指輪 {未鑑定}): the same keys with and
    without the rule (DECLARED CONSTRUCTED: six optional stacks left out of the recorded pack)."""

    LEFT_OUT = ("体力回復の薬", "耐性の薬", "*解呪*", "*破壊*の巻物", "岩石溶解", "テレポート・アウェイ")
    DECISIONS = 12

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: a constructed control with free slots, driven twice
    def drive(self, rule):
        with patch.object(town_pack_headroom, "identify_top_up_gives_way", rule):
            _policy, journal, _board, visit, _differ = arrive(self)
            raw = copy.deepcopy(json.loads(journal[START]["line"]))
            raw["inventory"] = [item for item in raw["inventory"]
                                if not item["name"].startswith(self.LEFT_OUT)]
            for item, letter in zip(raw["inventory"], "abcdefghijklmnopqrstuvw"):
                item["slot"] = letter
            run = visit(raw)
            for _ in range(self.DECISIONS):
                if step(run):
                    break
            return run

    def test_identification_runs_as_before(self):
        deposits_held_off(self)
        with_rule = self.drive(town_pack_headroom.identify_top_up_gives_way)
        without = self.drive(lambda *_args: False)
        self.assertEqual(with_rule.rows, without.rows)
        self.assertEqual(with_rule.events, without.events)
        self.assertTrue([event for event in with_rule.events
                         if event[0] != "deposit" and "耐劣化の指輪" in str(event)], with_rule.rows)
        self.assertFalse([event for event in with_rule.events
                          if event[0] == "deposit" and STAFF in str(event)])


class UnreadHomeTest(unittest.TestCase):
    def test_the_home_list_is_read_before_the_deposit(self):
        policy, journal, _board, visit, differ = arrive(self, UNREAD_HOME)
        self.assertEqual(differ, [])
        self.assertFalse(policy._equipment_catalog.home_scan_complete)
        run = visit(json.loads(journal[UNREAD_HOME]["line"]))
        left = None
        for _ in range(LIMIT):
            left = step(run)
            if left:
                break
        story = (left, run.rows, run.events)
        self.assertFalse([reason for _key, reason in run.rows
                          if "town:blocked" in reason or "scan-incomplete" in reason], story)
        # The first decision is the recorded one: the Home list.
        self.assertEqual(run.rows[0], (journal[UNREAD_HOME]["key"], journal[UNREAD_HOME]["reason"]))
        self.assertEqual(run.rows[0][1], "home:request-knowledge-scan")
        self.assertIn(("deposit", "*解呪*の巻物", 1), run.events, story)
        self.assertTrue([event for event in run.events if event[:3] == ("buy", GENERAL, RATION)], story)
        # The visit reaches its recall, or the tour before it (its inn leg is not simulated).
        self.assertTrue(left is True or str(left).startswith(TOUR), story)
        self.assertEqual(run.refusals, [])


class ShedFirstTest(unittest.TestCase):
    def test_the_room_is_made_before_the_stop(self):
        policy, journal, _board, visit, differ = arrive(self, UNREAD_HOME)
        self.assertEqual(differ, [])
        run = visit(json.loads(journal[UNREAD_HOME]["line"]))
        left = None
        for _ in range(LIMIT):
            left = step(run)
            if left:
                break
        if isinstance(left, str) and left.startswith(TOUR):
            bm_tour._close(bm_tour.record(policy), "test-not-simulated")
            for _ in range(5):
                left = step(run)
                if left:
                    break
        story = (left, run.rows, run.events)
        self.assertTrue(left is True or "recall" in str(left), story)
        self.assertFalse([reason for _key, reason in run.rows if "town:blocked" in reason], story)
        for name in ("*破壊*の巻物", "*解呪*の巻物"):
            self.assertTrue([event for event in run.events if event[:2] == ("deposit", name)], story)
        self.assertEqual(len([event for event in run.events
                              if event[0] == "deposit" and STAFF in str(event)]), 1, story)
        # One free slot on arrival; three deposits and the bought food leave three.  The target is
        # five, but no owner gives up another stack, so the visit departs as before.
        self.assertEqual(23 - len(run.raw["inventory"]), 3, story)
        self.assertEqual(departure_shed._dispensable(policy, run.board), [])
        self.assertEqual(run.refusals, [])


if __name__ == "__main__":
    unittest.main()
