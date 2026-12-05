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
terminal reserve), the Home without its mushrooms (the pairs' test), and the phase's check and loadout searches handed to
finale_prep as policy_equipment hands them (``_angband_finale_feasibility``, ``fix_target``).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import angband_cap, angband_finale, finale_prep, finale_style
from hengbot import melee_finale_table as table
from hengbot.model import DUNGEON_ANGBAND
from support.town_arrival_fixture import load
from test_melee_finale_ready_for_1205 import search, supplied

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-melee-finale-1205"
PLAYED = frozenset({finale_style.DEVICE, finale_style.MELEE})
STAR_HEALING, DESTRUCTION_SCROLL, MUSHROOM = (75, 38), (70, 41), (80, 19)
ROOM = frozenset("lmrsw")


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
            # The check step's read-only search (melee rank): every melee gate met, so the
            # supplies step follows with no ammunition step.
            policy._angband_finale_feasibility = search(policy, board)
            finale_prep.check_done(policy, board)
            self.assertEqual(held.step, finale_prep.SUPPLIES, held.log)
            # The supplies step's first short row is the *Healing* (20 of the column, at Home).
            kind, stack, missing, _addressable = finale_prep._short_stack(policy, board)
            self.assertEqual((kind, missing), (STAR_HEALING, 20))
            # The recorded pack holds 23 stacks (full): the town pack budget refuses the take of
            # a new kind, no errand is filed (the gap the report names: a pack plan before the
            # style is played).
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


if __name__ == "__main__":
    unittest.main()
