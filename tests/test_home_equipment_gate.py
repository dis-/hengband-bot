"""The Home's one gate for the visit's equipment work (home_cap ``holds_home``).

Supervisor 2026-12-02 (equip-atomic-1201): while an equipment transaction is open in a visit, no
other owner takes from, puts into or reorders the Home.  Every Home rung of the town's terminal
table is either gated (``HOME_GATED_RUNGS``, read at the town entry, policy
``_town_producer_entry``) or exempt with its reason (``HOME_GATE_EXEMPT``); the catalogue
shortage, filed outside a rung, reads ``equipment_work_open`` in its binder.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import inspect
import unittest
from types import SimpleNamespace
from unittest import mock

from hengbot import home_cap, town_terminal
from hengbot.policy import HengbotPolicy


class HomeEquipmentGateTest(unittest.TestCase):
    def test_every_home_rung_is_gated_or_exempt(self):
        home_rungs = {name for name in town_terminal.TERMINALS
                      if "home" in name.lower() or name == "_town_space_deposit_key"}
        listed = home_cap.HOME_GATED_RUNGS | set(home_cap.HOME_GATE_EXEMPT)
        self.assertEqual(home_rungs - listed, set())
        self.assertEqual(home_cap.HOME_GATED_RUNGS & set(home_cap.HOME_GATE_EXEMPT), set())
        self.assertTrue(all(home_cap.HOME_GATE_EXEMPT.values()))

    def test_only_the_destruction_book_passes_a_plan_that_cannot_start(self):
        """The binder under the gate: test_n1a_550_destruction_book_withdraw_0101_recorded."""
        book, ware = object(), object()
        for blockers, item, waits in (((), book, True), ((), ware, True),
                                      (("pack-space-required:2",), book, False),
                                      (("pack-space-required:2",), ware, True)):
            with self.subTest(blockers=blockers, book=item is book), \
                    mock.patch("hengbot.equipment_target.loadout_target_blockers",
                               return_value=blockers), \
                    mock.patch("hengbot.destruction_means.spell_books",
                               side_effect=lambda _policy, _board, items: [
                                   each for each in items if each is book]):
                self.assertIs(home_cap.shortage_waits(None, None, item), waits)

    def test_a_gated_rung_waits_while_a_swap_runs(self):
        entry = inspect.getsource(HengbotPolicy._town_producer_entry)
        self.assertIn("home_cap.holds_home(self, rung_name, board)", entry)
        policy = SimpleNamespace(_equipment_transaction_session=object())
        with mock.patch.object(home_cap, "relief_of", return_value=None):
            for rung in sorted(home_cap.HOME_GATED_RUNGS):
                with self.subTest(rung=rung):
                    self.assertTrue(home_cap.holds_home(policy, rung))
            for rung in sorted(home_cap.HOME_GATE_EXEMPT):
                with self.subTest(rung=rung):
                    self.assertFalse(home_cap.holds_home(policy, rung))
        idle = SimpleNamespace(_equipment_transaction_session=None, _town_visit_epoch=1,
                               _equipment_transaction_visit_closure=None)
        with mock.patch.object(home_cap, "relief_of", return_value=None), \
                mock.patch("hengbot.equipment_target.loadout_target", return_value=None):
            for rung in sorted(home_cap.HOME_GATED_RUNGS):
                with self.subTest(idle=rung):
                    self.assertFalse(home_cap.holds_home(idle, rung))


if __name__ == "__main__":
    unittest.main()
