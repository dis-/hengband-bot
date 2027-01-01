"""The finale's supplies and its gear are one set's (n1-a life-550, 2027-01-01 20:23:34-20:23:49).

Recorded (tests/extract_n1a_550_finale_set_supplies_0101_fixture.py): the preparation phase entered for
a set whose plan asks 15 Potions of Restore Mana, 15 owned.  The check step's search chose another set
(428 MP, 12% failure: 16 potions).  Nothing asked the supplies again: the supplies step took all 15,
found none for the sixteenth, and the town stopped as
``town:blocked:finale-prep-stopped:supplies:not-at-home:75-40``.  The stop ended the finale's weight
allowance too, so the relief then put the supplies back (1973 over the ordinary limit of 1950).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import unittest
from unittest import mock

from hengbot import angband_finale, finale_prep, spell_finale
import test_n1a_550_finale_funds_treadmill_1231_recorded as treadmill

ENTERED = 30         # the decision that enters the phase and ends its check
TIDY = 32            # the walk to the Home for the tidy's deposits
SHORT = 43           # the supplies taken; the sixteenth Restore Mana asked
RESTORE_MANA = angband_finale.RESTORE_MANA
TELMORA = 1
SLING, LONG_BOW = "強力射のスリング", "『ベルスロンディング』"


class FinaleSetSuppliesTest(treadmill._Base):
    FIXTURE = treadmill.FIXTURE.with_name("n1a-550-finale-set-supplies-0101")

    def bow(self):
        worn = dict(angband_finale.owned_set(self.policy).loadout.slots)
        return worn["bow"].item.name

    def needed(self, board):
        return spell_finale.storm_plan(self.policy, board).carry

    def notes(self):
        return [row[1:] for row in finale_prep.phase(self.policy).log]

    def test_the_visit_ends_in_the_finales_recall(self):
        policy = self.policy
        self.replay(policy, self.steps[:ENTERED])
        board = self.steps[ENTERED][1]()
        self.assertIn(SLING, self.bow())
        self.assertEqual((self.needed(board), angband_finale.owned(policy, board, RESTORE_MANA)), (15, 15))
        self.replay(policy, self.steps[ENTERED:TIDY])
        # The check's search chose the long bow's set; the phase keeps the one it entered for.
        self.assertEqual(finale_prep.phase(policy).step, finale_prep.TIDY)
        self.assertIn(SLING, self.bow())
        self.assertEqual(self.needed(board), 15)
        town = self.visit(TIDY)
        loads = []
        decide = town.decide

        def weighed():
            answer = decide()
            if finale_prep.carrying(policy):
                loads.append((policy._inventory_weight(town.board),
                              policy._weight_deposit_limit(town.board)))
            return answer
        town.decide = weighed
        self.assertTrue(town.run(200), (town.rows, town.events))
        reasons = [reason for _key, reason in town.rows]
        self.assertNotIn("home:weight-overload-deposit", reasons)
        self.assertEqual([reason for reason in reasons if "blocked" in reason], [])
        self.assertIn(("withdraw", "魔力復活の薬 {50%引き}", 15), town.events)
        self.assertEqual(angband_finale.carried(town.board, RESTORE_MANA), 15)
        self.assertTrue(finale_prep.phase(policy).lifted)
        self.assertEqual(angband_finale.board_missing(policy, town.board), [])
        self.assertIn(SLING, " ".join(item.name for item in town.board.equipment))
        # The load is within the finale's allowance all the way, and the town stays Telmora.
        self.assertTrue(loads)
        self.assertTrue(all(load <= limit for load, limit in loads), loads)
        self.assertEqual(policy._effective_town_id(town.board), TELMORA)

    def test_without_the_entrys_set_the_phase_goes_back_to_idle(self):
        """DECLARED CONSTRUCTED: a piece of the entry's set is gone."""
        with mock.patch.object(finale_prep, "_keep_entry_set", return_value=None):
            self.replay(self.policy, self.steps[:TIDY])
        self.assertIn(LONG_BOW, self.bow())
        self.assertIn((finale_prep.IDLE, "check:restore_mana"), self.notes())
        held = finale_prep.phase(self.policy)
        self.assertEqual((held.step, held.stopped), (finale_prep.IDLE, None))

    def test_a_stack_just_taken_out_is_not_counted_twice(self):
        """The recorded take of the 15 potions for a set that asks 16 (DECLARED: the check's question
        is held, as before): the report of that decision counts them in the pack and at Home."""
        keep = mock.patch.object(finale_prep, "_keep_entry_set", return_value=object())
        reports = []
        measured = finale_prep._short_stack

        def short_stack(policy, snapshot):
            reports.append(angband_finale.memory(policy).report["owned"]["restore_mana"]["measured"])
            return measured(policy, snapshot)
        with keep, mock.patch.object(finale_prep, "_short_stack", short_stack), contextlib.suppress(IndexError):
            self.replay(self.policy, self.steps[:SHORT + 1])
        self.assertEqual(reports[-1], 30)
        held = finale_prep.phase(self.policy)
        self.assertEqual((held.step, held.stopped), (finale_prep.IDLE, None))
        self.assertEqual(self.notes()[-1], (finale_prep.IDLE, "supplies:restore_mana"))
        self.assertIn("restore_mana", angband_finale.unowned(angband_finale.memory(self.policy).report))


if __name__ == "__main__":
    unittest.main()
