"""The finale preparation does not wait for a stack the pack has no room for (n1-a life-550,
2026-12-29 04:19).

Recorded (tests/extract_n1a_550_finale_prep_stall_1229_fixture.py): the supplies step carried every
row of the 95F readiness, 19 stacks with four free slots (the town's reserve), and waited for the
Scrolls of *Destruction* the pack-room shed had left at Home at 03:09: ``town:finale-hold:phase`` 93
times, then ``town:blocked:repetition``.  Five empty Wands of Stone to Mud held the missing slot.

1. From the tidy step on, the visit is simulated (tests/support/town_visit_sim.py, DECLARED
   CONSTRUCTED: the stores' observable effects only; the Home's list is the one read at row 5): the
   tidy also leaves the empty wands at Home, the scrolls come along, the swap is made and the recall
   is read.
2. The recorded visit, its empty wands claimed as before (DECLARED): nothing can be released, and the
   supplies step does not wait for the scrolls.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import json
import unittest
from dataclasses import replace
from unittest import mock

from hengbot import angband_finale, finale_prep, finale_use, town_pack_budget
from hengbot.model import SV_WAND_STONE_TO_MUD, TVAL_WAND
from hengbot.policy_constants import MIN_TERMINAL_FREE_PACK_SLOTS
import test_n1b_472_pack_full_churn_1227_recorded as n1b

FIXTURE = n1b.FIXTURE.with_name("n1a-550-finale-prep-stall-1229")
HOME = 7
# The town board before the tidy's deposits, and the first held board of the supplies step.
TIDY_ROW, HELD_ROW = 25, 58
STAR_DESTRUCTION, STONE_TO_MUD = (70, 41), (TVAL_WAND, SV_WAND_STONE_TO_MUD)


class Visit(n1b.Visit):
    """DECLARED CONSTRUCTED: the preference command changes an option, nothing on the board."""

    def reply(self, key):
        if self.policy.last_reason == "angband-finale:small-floor":
            return copy.deepcopy(self.raw)
        return super().reply(key)


def kinds(items):
    return {(item.tval, item.sval) for item in items}


class _Base(n1b._Base):
    def setUp(self):
        super().setUp()
        fixture = mock.patch.object(n1b, "FIXTURE", FIXTURE)
        fixture.start()
        self.addCleanup(fixture.stop)
        self.policy, self.journal, self.steps = self.load("")

    def replayed(self, row):
        self.differ = self.replay(self.policy, self.steps[:row])
        return json.loads(self.journal[row]["line"])


class DepartsTest(_Base):
    def test_the_visit_ends_in_the_recall(self):
        raw = self.replayed(TIDY_ROW)
        # Recorded, the fixed quests' return paid the inn from the phase's steps; since 2027-01-01
        # the phase does its work in the town it runs in (finale_prep ``holds_town``).
        self.assertEqual([(index, reason, now) for index, _key, reason, _now_key, now in self.differ],
                         [(index, "fixedquest:q2-teleport", "shop:travel") for index in (9, 23, 24)])
        pages, knowledge = {}, None
        for index, row in enumerate(self.journal):
            for board in (json.loads(line) for line in [*row["inputs"], row["line"]] if line):
                store = board.get("store")
                if store and store["store_type"] != HOME and not store.get("page_top"):
                    pages.setdefault(str(store["store_type"]), store)
                if index < TIDY_ROW and (board.get("knowledge") or {}).get("items"):
                    knowledge = board
        town = Visit(self.policy, raw, pages=pages, shelf=knowledge["knowledge"]["items"],
                         home_answer=knowledge, driver=self.driver, scratch=self.scratch)
        town.reflect_worn_abilities = True
        self.assertTrue(town.run(200), (town.rows, town.events))
        self.assertNotIn("town:finale-hold:phase", [reason for _key, reason in town.rows])
        self.assertIn(("deposit", "岩石溶解の魔法棒 (0回分)", 5), town.events)
        self.assertIn(("withdraw", "*破壊*の巻物", 5), town.events)
        self.assertEqual(angband_finale.board_missing(self.policy, town.board), [])
        self.assertTrue(finale_prep.phase(self.policy).lifted)
        self.assertEqual(town.refusals, [])


class HeldBoardTest(_Base):
    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the recorded boards; at the end the last one without its wands (constructed)
    def test_the_step_does_not_wait_for_a_stack_without_room(self):
        used = finale_use._device_used
        with mock.patch.object(finale_use, "_device_used", lambda board, item, food: (
                (item.tval, item.sval) == STONE_TO_MUD or used(board, item, food))):
            self.replayed(HELD_ROW)
            policy, board = self.policy, self.steps[HELD_ROW][1]()
            held = finale_prep.phase(policy)
            self.decide(policy, board)
            self.assertIn((finale_prep.SUPPLIES, ""), [row[1:] for row in held.log])
            self.assertNotEqual(held.step, finale_prep.SUPPLIES)
            # The room is wanted, not owed: nothing to release, nothing to wait or stop for.
            self.assertEqual(town_pack_budget.free_slots(board), MIN_TERMINAL_FREE_PACK_SLOTS)
            self.assertEqual((finale_prep.room_short(policy, board),
                              finale_prep.room_wanted(policy, board)), (0, 1))
            self.assertEqual(finale_prep.releases(policy, board), [])
            self.assertIsNone(finale_prep._kept_stack(policy, board))
            self.assertEqual(self.after(held, finale_prep.TIDY, finale_prep.tidy_done, board),
                             finale_prep.SUPPLIES)
        # An empty wand has no user: the tidy gives it for the scrolls.
        self.assertEqual(kinds(finale_prep.releases(policy, board)), {STONE_TO_MUD})
        self.assertEqual(self.after(held, finale_prep.TIDY, finale_prep.tidy_done, board),
                         finale_prep.TIDY)
        # The ammunition step (the Magic-Eater's finale) hands over to the same tidy.
        self.assertEqual(self.after(
            held, finale_prep.AMMO,
            lambda policy, board, _held: finale_prep.observe(policy, board, {}), board),
            finale_prep.TIDY)
        self.assertTrue(held.packed)
        roomy = replace(board, inventory=tuple(
            item for item in board.inventory if (item.tval, item.sval) != STONE_TO_MUD))
        kind, _item, count, _addressable = finale_prep._kept_stack(policy, roomy)
        self.assertEqual((kind, count), (STAR_DESTRUCTION, 5))

    def after(self, held, step, done, board):
        with mock.patch.object(held, "step", step):
            done(self.policy, board, held)
            return held.step


if __name__ == "__main__":
    unittest.main()
