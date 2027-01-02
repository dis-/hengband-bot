"""The melee finale through the preparation phase, once its style is played (supervisor
2026-12-05, melee S3).

The phase (finale_prep, owner 2026-11-21 「専用の準備フェイズを作って準備して」) owns the switch from
the 95F exploration to 99F/100F: home, check, (ammo), supplies, loadout, swap, recall.  Stage S3
makes it answer for a melee character from the melee table: the check and the swap read the melee
gates (finale_prep ``set_missing``, angband_finale ``board_missing``), there is no ammunition
step (the melee finale keeps its launcher), the supplies step takes the next target's column out
of the Home (angband_finale ``phase_targets`` / melee_finale ``carry_counts``: the *Destruction*
uses less the carried staves' charges in scrolls, the stat restores as mushrooms), and the loadout
step fixes the set of the melee rank.  The finale loadout is worn for the descent only: while the
style is not played (finale_style ``ACTIVE_STYLES`` without ``MELEE``, today) no phase starts
and the everyday order holds.

The swap-and-revert property: from the loadout step on, every later board of the visit keeps the
finale's order (``dedicated_order``) and the same target, and the search over the owned gear with
the swap's exclusions (``excluded_ids``) chooses that target again -- no board of the visit asks
for the everyday set back.

Recorded: n1-a life-546, tests/fixtures/n1a-546-melee-finale-1205 (the town-arrival board of game
turn 12767104); the searches are the policy's own (warrior_optimization over its candidates).

DECLARED CONSTRUCTED: ``ACTIVE_STYLES`` patched to play ``MELEE`` (the activation is a later step
of the supervisor's), the Angband recall depth 95, the supplied Home of
tests/test_melee_finale_ready_for_1205.py, the pack without five stacks (slots l, m, r, s, w: room for the
terminal reserve), the pack without four other stacks and the Home cut to 230 stacks (the tidy's
deposit), a refused deposit, the Home
without its mushrooms (the pairs' test), and the phase's check and loadout searches handed to
finale_prep as policy_equipment hands them (``_angband_finale_feasibility``, ``fix_target``).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import angband_cap, angband_finale, finale_prep, finale_style
from hengbot import melee_finale_table as table
from hengbot.home_cap import HOME_CAPACITY
from hengbot.model import DUNGEON_ANGBAND, STORE_HOME
from support.town_arrival_fixture import load
from test_melee_finale_ready_for_1205 import search, supplied

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-melee-finale-1205"
PLAYED = frozenset({finale_style.DEVICE, finale_style.MELEE})
STAR_HEALING, DESTRUCTION_SCROLL, MUSHROOM = (75, 38), (70, 41), (80, 19)
ROOM = frozenset("lmrsw")
TIDY_ROOM = frozenset("abrs")  # two of the spellbooks and the two identify staves (DECLARED)


class MeleePhaseTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = TemporaryDirectory()
        policy, _journal, steps = load(FIXTURE, Path(cls.scratch.name))
        board = policy._with_cached_skill_exp(steps[0][1]())
        cls.board = replace(board, dungeon_recall_depths={
            **(board.dungeon_recall_depths or {}), DUNGEON_ANGBAND: 95})
        cls.policy = supplied(policy, cls.board)

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def test_not_played_no_phase(self):
        """Today (MELEE not played): the supplied melee candidate keeps exploring, no step."""
        policy = copy.deepcopy(self.policy)
        angband_finale.observe(policy, self.board)
        self.assertEqual(finale_prep.phase(policy).step, finale_prep.IDLE)
        self.assertFalse(finale_prep.dedicated_order(policy))
        self.assertLessEqual(angband_cap.cap(DUNGEON_ANGBAND, policy), 95)

    def test_the_carry_down(self):
        """Oberon's column: the *Destruction* 12 uses less the staves' 3 charges in scrolls, the
        three stat restores as mushrooms."""
        with mock.patch.object(finale_style, "ACTIVE_STYLES", PLAYED):
            targets = angband_finale.phase_targets(self.policy, self.board)
        self.assertEqual(targets[STAR_HEALING], 20)
        self.assertEqual(targets[DESTRUCTION_SCROLL], 9)
        self.assertEqual(targets[MUSHROOM], 3)
        self.assertNotIn(angband_finale.RECHARGING, targets)
        self.assertEqual(len(targets), len(table.CARRIED_DOWN))
        # The whole column, the Restore Mana's 5 included (not the Magic-Eater's computed carry).
        self.assertEqual(targets, {
            STAR_HEALING: 20, (75, 39): 4, (75, 37): 20, (75, 36): 10, (75, 29): 15,
            (75, 32): 15, angband_finale.RESTORE_MANA: 5, (70, 9): 40, DESTRUCTION_SCROLL: 9,
            (65, 6): 3, (66, 6): 2, MUSHROOM: 3})

    def test_the_restore_pairs_stand_in_for_missing_mushrooms(self):
        """Without the mushrooms (DECLARED), Oberon's 3 stat restores go down as 3 Restore
        Strength and 3 Restore Dexterity."""
        policy = copy.deepcopy(self.policy)
        policy._home_knowledge_items = tuple(
            item for item in policy._home_knowledge_items if (item.tval, item.sval) != MUSHROOM)
        with mock.patch.object(finale_style, "ACTIVE_STYLES", PLAYED):
            targets = angband_finale.phase_targets(policy, self.board)
        self.assertNotIn(MUSHROOM, targets)
        self.assertEqual((targets[table.RESTORE_STR], targets[table.RESTORE_DEX]), (3, 3))

    def test_the_phase_reaches_the_swap_and_holds_it(self):
        policy = copy.deepcopy(self.policy)
        with mock.patch.object(finale_style, "ACTIVE_STYLES", PLAYED):
            board = self.board
            self.assertTrue(angband_finale.preparing(board))
            angband_finale.observe(policy, board)
            held = finale_prep.phase(policy)
            self.assertEqual(held.step, finale_prep.CHECK, held.log)
            self.assertFalse(finale_prep.dedicated_order(policy))
            # The check step's read-only search (melee rank): every melee gate met.  On the
            # recorded pack and Home the tidy cannot make the room (test_the_tidy_step_*); with
            # the room (DECLARED: ``TIDY_ROOM``, ``home_room``) the tidy step follows with no
            # ammunition step, and here the supplies step is entered directly.
            roomy = replace(board, inventory=[item for item in board.inventory
                                              if item.slot not in TIDY_ROOM])
            saved = policy._home_knowledge_items
            home_room(policy, roomy, 10)
            policy._angband_finale_feasibility = search(policy, roomy)
            finale_prep.check_done(policy, roomy)
            self.assertEqual(held.step, finale_prep.TIDY, held.log)
            self.assertEqual(held.log[-1][2], "no-ammo-step")
            policy._home_knowledge_items = saved
            finale_prep._go(policy, held, finale_prep.SUPPLIES)
            # The supplies step's first short row is the *Healing* (20 of the column, at Home).
            kind, stack, missing, _addressable = finale_prep._short_stack(policy, board)
            self.assertEqual((kind, missing), (STAR_HEALING, 20))
            # The recorded pack holds 23 stacks (full): the town pack budget refuses the take of
            # a new kind, no errand is filed (the tidy step stands before it for this).
            spare = copy.deepcopy(policy)
            self.assertIsNone(finale_prep.town_key(policy, board))
            self.assertIsNone(policy._home_errand.request)
            # With five stacks fewer (DECLARED: the terminal reserve of town_pack_budget keeps 4
            # slots free) the errand is filed for 20.
            roomy = replace(board, inventory=[item for item in board.inventory
                                              if item.slot not in ROOM])
            self.assertIsNone(finale_prep.town_key(spare, roomy))
            request = spare._home_errand.request
            self.assertEqual((request.purpose, request.quantity), (finale_prep.PURPOSE, 20))
            # The loadout step: the worn loadout's search in the melee rank fixes the target.
            finale_prep._go(policy, held, finale_prep.LOADOUT)
            self.assertTrue(finale_prep.dedicated_order(policy))
            preparation = search(policy, board)
            finale_prep.fix_target(policy, board, preparation)
            self.assertEqual(held.step, finale_prep.SWAP, held.log)
            target = held.target
            names = [owned.item.name for _slot, owned in preparation.result.best.loadout.slots]
            self.assertTrue(any("r呪" in name for name in names))
            catalog = policy._equipment_catalog.items
            excluded = finale_prep.excluded_ids(policy, catalog)
            # Property: every later board of the visit holds the order and the target, and the
            # search restricted by the swap's exclusions chooses the target again.
            for _board in range(5):
                angband_finale.observe(policy, board)
                self.assertEqual(held.step, finale_prep.SWAP, held.log)
                self.assertEqual(held.target, target)
                self.assertTrue(finale_prep.dedicated_order(policy))
                self.assertFalse(held.lifted)
                self.assertEqual(finale_prep.excluded_ids(policy, catalog), excluded)
            restricted = search(policy, board)
            again = frozenset(finale_prep._signature(owned.id)
                              for _slot, owned in restricted.result.best.loadout.slots)
            self.assertEqual(again, target)

    def checked(self, policy, board):
        """The phase at its tidy step (the check's search as policy_equipment hands it); started
        on the recorded board (the phase's start reads its readiness there), then the Home given
        10 free stacks (``home_room``) and the check run on ``board``."""
        angband_finale.observe(policy, self.board)
        home_room(policy, board, 10)
        policy._angband_finale_feasibility = search(policy, board)
        finale_prep.check_done(policy, board)
        held = finale_prep.phase(policy)
        self.assertEqual(held.step, finale_prep.TIDY, held.log)
        return held

    def test_the_tidy_step_on_the_full_pack_and_home(self):
        """The recorded 23-of-23 pack: the five new kinds of Oberon's column (the supplies step
        takes each into a new stack) and the town's reserve of 4 want 9 free slots.  Of the
        stacks the descent does not carry (i the Resistance potion, l *Remove Curse*, m *Enchant
        Armour*, r and s the Staves of Identify, v the Orb, w the Halberd; the Rods of Recall and
        Teleport Other stay: finale_use ``claim``, coordinator 2026-12-26)
        three merge into Home stacks and the Home (240 stacks and more) takes no new one.  The
        tidy deposits those three, and the phase goes on to its supplies with the room still
        short (coordinator 2027-01-02: no room question ends the preparation)."""
        policy = copy.deepcopy(self.policy)
        with mock.patch.object(finale_style, "ACTIVE_STYLES", PLAYED):
            angband_finale.observe(policy, self.board)
            held = finale_prep.phase(policy)
            self.assertEqual(held.step, finale_prep.CHECK, held.log)
            self.assertEqual(finale_prep.room_short(policy, self.board), 9)
            self.assertEqual([item.slot for item in finale_prep.releases(policy, self.board)],
                             ["i", "l", "m"])
            self.assertEqual([item.slot for item in
                              finale_prep._release_candidates(policy, self.board)],
                             ["i", "l", "m", "r", "s", "v", "w"])
            policy._angband_finale_feasibility = search(policy, self.board)
            finale_prep.check_done(policy, self.board)
            self.assertEqual((held.step, held.stopped), (finale_prep.TIDY, None), held.log)
            angband_finale.observe(policy, self.board)
            self.assertEqual(held.step, finale_prep.TIDY, held.log)
            done = replace(self.board, inventory=[item for item in self.board.inventory
                                                  if item.slot not in ("i", "l", "m")])
            angband_finale.observe(policy, done)
            self.assertEqual((held.step, held.stopped), (finale_prep.SUPPLIES, None), held.log)
            self.assertGreater(finale_prep.room_short(policy, done), 0)
            self.assertFalse(held.lifted)
            self.assertFalse(finale_prep.dedicated_order(policy))
        self.assertLessEqual(angband_cap.cap(DUNGEON_ANGBAND, policy), 95)

    def test_the_tidy_step_deposits_then_the_supplies(self):
        """DECLARED: from the tidy step on, the pack without four stacks (``TIDY_ROOM``: 4 free,
        5 short) and a Home of 10 free stacks.  The tidy routes the ordinary Home deposit (need
        ``deposit``), whose candidates are the 5 releases (whole stacks: three merge, two take
        new Home stacks); with them gone from the pack the supplies step follows."""
        policy = copy.deepcopy(self.policy)
        roomy = replace(self.board, inventory=[item for item in self.board.inventory
                                               if item.slot not in TIDY_ROOM])
        with mock.patch.object(finale_style, "ACTIVE_STYLES", PLAYED):
            held = self.checked(policy, roomy)
            self.assertEqual(finale_prep.room_short(policy, roomy), 5)
            releases = finale_prep.releases(policy, roomy)
            self.assertEqual([item.slot for item in releases], ["i", "l", "m", "v", "w"])
            self.assertTrue(finale_prep.tidy_routed(policy, roomy))
            self.assertIn((STORE_HOME, "deposit"),
                          {(need.store_type, need.category)
                           for need in quiet(lambda: policy._town_need_candidates(roomy))})
            for item in releases:
                self.assertTrue(policy._home_deposit_candidate(item, roomy), item.name)
                self.assertEqual(policy._home_deposit_quantity(roomy, item), item.count)
            # No device is a release (the Rods of Recall and Teleport Other: the escapes).
            self.assertFalse(any(item.tval in (55, 65, 66) for item in releases))
            angband_finale.observe(policy, roomy)
            self.assertEqual(held.step, finale_prep.TIDY, held.log)
            deposited = {item.slot for item in releases}
            done = replace(roomy, inventory=[item for item in roomy.inventory
                                             if item.slot not in deposited])
            angband_finale.observe(policy, done)
            self.assertEqual(held.step, finale_prep.SUPPLIES, held.log)
            self.assertFalse(finale_prep.tidy_routed(policy, done))

    def test_the_tidy_step_goes_on_past_a_refused_deposit(self):
        """A release the Home refused (``_home_rejected_deposits``) is none any more; the others
        go, and with every one refused the phase goes on to its supplies."""
        policy = copy.deepcopy(self.policy)
        roomy = replace(self.board, inventory=[item for item in self.board.inventory
                                               if item.slot not in TIDY_ROOM])
        with mock.patch.object(finale_style, "ACTIVE_STYLES", PLAYED):
            held = self.checked(policy, roomy)
            refused, *others = finale_prep.releases(policy, roomy)
            policy._home_rejected_deposits.add(policy._item_signature(refused))
            self.assertTrue(finale_prep.tidy_routed(policy, roomy))
            self.assertEqual([item.slot for item in finale_prep.releases(policy, roomy)],
                             [item.slot for item in others])
            policy._home_rejected_deposits.update(
                policy._item_signature(item) for item in roomy.inventory)
            self.assertFalse(finale_prep.tidy_routed(policy, roomy))
            angband_finale.observe(policy, roomy)
            self.assertEqual((held.step, held.stopped), (finale_prep.SUPPLIES, None), held.log)


def home_room(policy, board, count):
    """DECLARED: the Home without ``count`` + its overflow stacks, none a kind of the target's
    column, equipment, or a stack a pack item merges into (the census filtered, order kept)."""
    from hengbot.pack_carry import _merges
    kinds = set(angband_finale.phase_targets(policy, board))
    drop = len(policy._home_knowledge_items) - (HOME_CAPACITY - count)
    kept = []
    for item in policy._home_knowledge_items:
        if (drop > 0 and (item.tval, item.sval) not in kinds and not item.is_equipment
                and not any(_merges(item, carried) for carried in board.inventory)):
            drop -= 1
            continue
        kept.append(item)
    policy._home_knowledge_items = tuple(kept)


def quiet(call):
    with contextlib.redirect_stdout(io.StringIO()):
        return call()


if __name__ == "__main__":
    unittest.main()
