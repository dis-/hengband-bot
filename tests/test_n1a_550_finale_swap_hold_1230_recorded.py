"""The finale's swap keeps a worn ring on its hand (n1-a life-550, 2026-12-30 00:26).

Recorded (tests/extract_n1a_550_finale_swap_hold_1230_fixture.py): the 12-piece Mana Storm set wears
the worn Ring of Speed and the Home's second one in place of Tulkas.  The search wrote the pair in
the ids' order, the worn ring on the other hand: both rings off at once, two slots over the pack's
reserve (19 of 23 carried, pack-space-required:2).  The other five pieces were worn, and the swap
step waited for the ring under ``town:finale-hold:phase`` until ``town:blocked:repetition``.

1. From the supplies step on, the visit is simulated (tests/support/town_visit_sim.py, DECLARED
   CONSTRUCTED: the stores' observable effects only; the Home's list is the recorded one): the
   whole set is worn and the recall is read.
2. The recorded visit with the pair written as before (DECLARED CONSTRUCTED): the step stops by name
   on the first board that waited.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import json
import unittest
from dataclasses import replace
from unittest import mock

from hengbot import finale_prep, warrior_loadout_search
from hengbot.equipment_optimizer import SLOT_MAIN_RING, SLOT_SUB_RING
import test_n1a_550_finale_prep_stall_1229_recorded as stall

n1b = stall.n1b
FIXTURE = n1b.FIXTURE.with_name("n1a-550-finale-swap-hold-1230")
HOME = 7
# The supplies step's Home read, whose answer the next row delivered; the first held board.
READ_ROW, HELD_ROW = 88, 140
SPEED_WORN, SPEED_HOME, TULKAS = "7851b95e1e851920:0", "0b9db34e2ea57d5d:0", "069050d4e3db9895:0"


# TEST_FAKERY_LINT_ALLOW: recorded-mutated: the search's ring pairs written in the build's order; the boards are the recorded ones
def in_id_order(legal, pinned, relevant, order, _choices=warrior_loadout_search._finale_ring_choices):
    """DECLARED CONSTRUCTED: the build's pairs, each ring's hand by its id."""
    return [replace(choice, slots=tuple(zip(
        (SLOT_MAIN_RING, SLOT_SUB_RING),
        sorted((ring for _slot, ring in choice.slots), key=lambda ring: ring.id))))
        for choice in _choices(legal, pinned, relevant, order)]


class _Base(n1b._Base):
    def setUp(self):
        super().setUp()
        fixture = mock.patch.object(n1b, "FIXTURE", FIXTURE)
        fixture.start()
        self.addCleanup(fixture.stop)
        self.policy, self.journal, self.steps = self.load("")

    def worn(self):
        return {owned.equipped_slot: finale_prep._signature(owned.id)
                for owned in self.policy._equipment_catalog.items if owned.origin == "equipped"}


class SwapEndsTest(_Base):
    def test_the_whole_set_is_worn_and_the_recall_read(self):
        self.assertEqual(self.replay(self.policy, self.steps[:READ_ROW]), [])
        pages, knowledge = {}, None
        for index, row in enumerate(self.journal[:READ_ROW + 2]):
            for board in (json.loads(line) for line in [*row["inputs"], row["line"]] if line):
                store = board.get("store")
                if store and store["store_type"] != HOME and not store.get("page_top"):
                    pages.setdefault(str(store["store_type"]), store)
                if index == READ_ROW + 1 and (board.get("knowledge") or {}).get("items"):
                    knowledge = board
        town = stall.Visit(self.policy, json.loads(self.journal[READ_ROW]["line"]), pages=pages,
                           shelf=knowledge["knowledge"]["items"], home_answer=knowledge,
                           driver=self.driver, scratch=self.scratch)
        town.reflect_worn_abilities = True
        self.assertTrue(town.run(200), (town.rows, town.events))
        self.assertNotIn("town:finale-hold:phase", [reason for _key, reason in town.rows])
        held = finale_prep.phase(self.policy)
        self.assertTrue(held.lifted, held.log)
        worn = self.worn()
        self.assertEqual(set(worn.values()), set(held.target))
        # The worn ring never left its hand; Tulkas alone made room for the Home's.
        self.assertEqual((worn[SLOT_MAIN_RING], worn[SLOT_SUB_RING]), (SPEED_HOME, SPEED_WORN))
        self.assertEqual(town.refusals, [])


class HeldBoardTest(_Base):
    def test_a_swap_without_room_stops_by_name(self):
        with mock.patch.object(warrior_loadout_search, "_finale_ring_choices", in_id_order):
            self.assertEqual(self.replay(self.policy, self.steps[:HELD_ROW]), [])
            held = finale_prep.phase(self.policy)
            self.assertEqual(set(held.target) ^ set(self.worn().values()), {SPEED_HOME, TULKAS})
            self.decide(self.policy, self.steps[HELD_ROW][1]())
        self.assertEqual((held.step, held.stopped),
                         (finale_prep.STOPPED, "swap:pack-space-required:2"))
        # The board stands on a store's entrance: the recorded wait stepped off it too.
        self.assertEqual(self.policy.last_reason,
                         "town:entrance-step-off:"
                         "town:blocked:finale-prep-stopped:swap:pack-space-required:2")


if __name__ == "__main__":
    unittest.main()
