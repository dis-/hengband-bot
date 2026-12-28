"""A pack of standing kit: the town makes the departure's room, a dive it could not make room for is
not ended by the pack, and a drained experience is restored (n1-b life-472, 2026-12-27).

Recorded (tests/extract_n1b_472_pack_full_churn_1227_fixture.py): the Lv40 Warrior-Mage left the town
66 times between 11:02 and 12:50 with 21 or 22 of 23 stacks, all of them kept by an owner; 36 of the
dives were ended for ``pack-full`` by the first one or two pickups.

1. The visit of 12:48:13, simulated from its second board (tests/support/town_visit_sim.py, DECLARED
   CONSTRUCTED: the stores' observable effects only; the Home's list is the next visit's; the trips to
   other towns are held off), shelves the three carried books that hold no spell the character casts,
   and the *Remove Curse*, the *Destruction* scroll only while the pack is still short of the
   departure's slots (departure_shed, 2026-12-28), and leaves by the ordinary departure.
2. The recorded visit, the shelving and the potion of 3. held off (DECLARED), leaves with 22 of 23 as
   it did; the recorded board after the pickup that filled the pack starts no return.
3. The recorded tour of the next visit, its shelving held off (DECLARED), buys the Temple's Restore
   Life Levels with one free slot.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import json
import lzma
import os
import re
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import (armor_smith, bm_tour, departure_shed, dive_haul, realm_spell_book,
                     town_pack_budget, wand_tower_recharge)
from hengbot.destruction_means import Means, dive_does_without, is_scroll
from hengbot.home_disposal import HOME_HISTORY_DIR_ENV
from hengbot.model import (STORE_TEMPLE, SV_POTION_RESTORE_EXP, TVAL_ARCANE_BOOK, TVAL_ARROW,
                           TVAL_CHAOS_BOOK, TVAL_POTION, parse_snapshot)
from hengbot.policy import HengbotPolicy
from hengbot.policy_constants import (MIN_FREE_PACK_SLOTS, MIN_TERMINAL_FREE_PACK_SLOTS,
                                      PACK_CAPACITY)
from hengbot.runtime_paths import RUNTIME_DIR_ENV, runtime_path
from replay_town_arrival import cli_driver
from support import town_visit_sim
from support.town_arrival_fixture import load
from support.town_visit_sim import TownVisit, post

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-472-pack-full-churn-1227"
ARCANE, CHAOS = TVAL_ARCANE_BOOK, TVAL_CHAOS_BOOK
UNCAST_BOOKS = {(ARCANE, 1), (ARCANE, 3), (CHAOS, 2)}
CAST_BOOKS = {(ARCANE, 0), (ARCANE, 2), (CHAOS, 1)}
STAR_REMOVE_CURSE, STAR_DESTRUCTION = (70, 15), (70, 41)


def packed(name):
    return json.loads(lzma.decompress((FIXTURE / name).read_bytes()))


def kinds(items):
    return {(item["tval"], item.get("sval")) for item in items}


def held_off():
    """The build's pack: the books and the *Remove Curse* stay carried, and nothing is shed."""
    observe = HengbotPolicy._observe_star_remove_curse_reserve_inflight

    def unowed(policy, snapshot):
        with mock.patch.object(HengbotPolicy, "_carried_star_remove_curse_count",
                               staticmethod(lambda _snapshot: 0)):
            observe(policy, snapshot)

    stack = contextlib.ExitStack()
    stack.enter_context(mock.patch.object(realm_spell_book, "shelved", lambda *_args: False))
    stack.enter_context(mock.patch.object(
        HengbotPolicy, "_observe_star_remove_curse_reserve_inflight", unowed))
    stack.enter_context(mock.patch.object(departure_shed, "_shed", lambda *_args: []))
    return stack


def unbought():
    """The build's Restore Life Levels: no store sells it to a pack without the reserve's room."""
    real = town_pack_budget.drunk_at_once_purchase
    return mock.patch.object(
        town_pack_budget, "drunk_at_once_purchase",
        lambda snapshot, item: item.sval != SV_POTION_RESTORE_EXP and real(snapshot, item))


class Visit(TownVisit):
    """DECLARED CONSTRUCTED: a Staff of Identify use makes the pack item known for one charge (a
    plain piece: the fields a known worn piece shows and it lacks are empty), and the zapped Rod of
    Recall starts the recall."""

    def reply(self, key):
        use = re.fullmatch(r"u([a-z])([a-z])\r?", key)
        zap = re.fullmatch(r"z([a-z])[a-z]?\r?", key)
        following = copy.deepcopy(self.raw)
        following["turn"] += 10
        if use and self.policy.last_reason.startswith("identify:"):
            self._pack_item(following, use.group(1))["charges"] -= 1
            item = self._pack_item(following, use.group(2))
            for worn in following["equipment"]:
                for field, value in worn.items():
                    item.setdefault(field, type(value)())
            item["known"] = item["fully_known"] = True
            return following
        if zap and "recall" in self.policy.last_reason:
            following["player"]["recalling"] = True
            return following
        return super().reply(key)


class _Base(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.scratch = Path(holder.name)
        paths = mock.patch.dict(os.environ, {RUNTIME_DIR_ENV: holder.name,
                                             HOME_HISTORY_DIR_ENV: holder.name})
        paths.start()
        self.addCleanup(paths.stop)
        self.driver = cli_driver(self.scratch)

    def load(self, name):
        return load(FIXTURE / name, self.scratch, driver=self.driver)

    def decide(self, policy, board):
        self.driver.visit_before = copy.copy(policy._store_visit)
        with contextlib.redirect_stdout(io.StringIO()):
            return self.driver(policy, board, policy.choose_key(board))

    def replay(self, policy, steps):
        differ = []
        for index, (row, supply) in enumerate(steps):
            key = self.decide(policy, supply())
            if (key, policy.last_reason) != (row["key"], row["reason"]):
                differ.append((index, row["key"], row["reason"], key, policy.last_reason))
            post(policy, row["key"])
        return differ


class TownMakesRoomTest(_Base):
    def test_the_visit_departs_with_the_departure_slots(self):
        policy, journal, steps = self.load("visit")
        boards = packed("boards.json.xz")
        # The first decision (a rest of the arrival's stun or wound) as recorded.
        self.assertEqual(self.replay(policy, steps[:1]), [])
        arrival = json.loads(journal[1]["line"])
        self.assertEqual(len(arrival["inventory"]), 22)
        self.assertLessEqual(UNCAST_BOOKS | CAST_BOOKS | {STAR_REMOVE_CURSE, STAR_DESTRUCTION},
                             kinds(arrival["inventory"]))
        town = Visit(policy, arrival, pages=boards["pages"],
                     shelf=boards["knowledge"]["knowledge"]["items"],
                     home_answer=boards["knowledge"], driver=self.driver, scratch=self.scratch)
        with (mock.patch.object(bm_tour, "town_key", lambda *_args: None),
              mock.patch.object(armor_smith, "town_key", lambda *_args: None),
              mock.patch.object(wand_tower_recharge, "town_key", lambda *_args: None),
              mock.patch.object(town_visit_sim, "MERGING_TVALS",
                                town_visit_sim.MERGING_TVALS | {TVAL_ARROW})):
            self.assertTrue(town.run(120), (town.rows, town.events))
        left = kinds(town.raw["inventory"])
        self.assertLessEqual(CAST_BOOKS, left)
        self.assertFalse((UNCAST_BOOKS | {STAR_REMOVE_CURSE}) & left, town.events)
        # The standing kit leaves the departure's slots; the visit's own errands with the new room
        # (two empty staves taken for a recharge, *Identify* scrolls) may use one of them.
        self.assertGreaterEqual(PACK_CAPACITY - len(left & kinds(arrival["inventory"])),
                                MIN_FREE_PACK_SLOTS)
        self.assertGreaterEqual(PACK_CAPACITY - len(town.raw["inventory"]),
                                MIN_TERMINAL_FREE_PACK_SLOTS, (town.events, town.rows))
        self.assertFalse([row for row in town.rows if "repetition-depart" in row[1]], town.rows)
        # What left the pack waits at Home: nothing of the kit is sold or destroyed.
        self.assertLessEqual(UNCAST_BOOKS | {STAR_REMOVE_CURSE}, kinds(town.shelf))
        self.assertFalse({item["name"] for item in arrival["inventory"]}
                         & {event[-2] for event in town.events if event[0] in ("sell", "destroy")})
        self.assertEqual(town.refusals, [])

    def test_the_scroll_is_spared_only_beside_a_means(self):
        policy, _journal, steps = self.load("visit")
        board = steps[0][1]()
        scroll = next(item for item in board.inventory if is_scroll(item))
        means = Means(policy, board)
        self.assertTrue(means.carried())
        self.assertTrue(means.retains(scroll, True))
        self.assertTrue(dive_does_without(policy, board, scroll))
        with mock.patch.object(Means, "carried", lambda _means: False):
            self.assertFalse(dive_does_without(policy, board, scroll))


class DiveGoesOnTest(_Base):
    def test_a_pack_sent_out_short_does_not_end_the_dive(self):
        dive = packed("dive.json.xz")
        policy, _journal, steps = self.load("visit")
        with held_off(), unbought():
            self.assertEqual(self.replay(policy, steps), [])
        recorded = {row["turn"]: row for row in dive["decisions"]}
        for raw in dive["boards"]:
            board = policy.with_known_skill_exp(
                parse_snapshot(copy.deepcopy(raw), policy._monrace_knowledge))
            key = self.decide(policy, board)
            post(policy, key)
        # The last board: the pickup before it filled the pack.
        self.assertEqual(len(raw["inventory"]), PACK_CAPACITY)
        row = recorded[raw["turn"]]
        self.assertEqual((row["key"], row["reason"]), ("rm", "return:recall"))
        self.assertEqual(row["over_extension"]["last_return_trigger"], "pack-full")
        self.assertFalse(policy.last_reason.startswith("return:"), (key, policy.last_reason))
        self.assertFalse(dive_haul.filled_pack(policy, board))
        # The dive's first board wrote the free slots it left the town with (departure_shed).
        rows = [json.loads(line) for line in runtime_path(
            "keep-running-events.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual([(row["free_pack_slots"], row["shed"]) for row in rows
                          if row["outcome"] == "dive-start"], [(1, [])])
        # The same pack in a dive the town sent out with the departure's room is a filled one.
        roomy = copy.copy(policy._dive_start_stacks)
        for kind in list(roomy)[:MIN_TERMINAL_FREE_PACK_SLOTS]:
            del roomy[kind]
        with mock.patch.object(policy, "_dive_start_stacks", roomy):
            self.assertTrue(dive_haul.filled_pack(policy, board))


class DrainedExperienceTest(_Base):
    def test_the_restore_is_bought_with_one_free_slot(self):
        policy, journal, steps = self.load("tour")
        with held_off():
            with unbought():
                self.assertEqual(self.replay(policy, steps[:-1]), [])
            row, supply = steps[-1]
            self.assertEqual(row["reason"], "shop:observe-and-leave")
            board = supply()
            self.assertEqual(board.store.store_type, STORE_TEMPLE)
            self.assertEqual(PACK_CAPACITY - len(board.inventory), 1)
            self.assertGreaterEqual(1 - board.player.exp / board.player.max_exp, 0.3)
            key = self.decide(policy, board)
        ware = next(item for item in board.store.items
                    if (item.tval, item.sval) == (TVAL_POTION, SV_POTION_RESTORE_EXP))
        self.assertTrue(key.startswith("p" + ware.letter), (key, policy.last_reason))


if __name__ == "__main__":
    unittest.main()
