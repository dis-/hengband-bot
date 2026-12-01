"""The Home's one gate for the visit's equipment work (home_cap ``holds_home``).

Supervisor 2026-12-02 (equip-atomic-1201): while an equipment transaction is open in a visit, no
other owner takes from, puts into or reorders the Home.  Every Home rung of the town's terminal
table is either gated (``HOME_GATED_RUNGS``, read at the town entry, policy
``_town_producer_entry``) or exempt with its reason (``HOME_GATE_EXEMPT``); the catalogue
shortage, filed outside a rung, reads ``equipment_work_open`` at its call.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import inspect
import re
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from hengbot import home_cap, town_terminal
from hengbot.policy import HengbotPolicy

POLICY_SOURCE = Path(inspect.getsourcefile(HengbotPolicy)).read_text(encoding="utf-8")


class HomeEquipmentGateTest(unittest.TestCase):
    def test_every_home_rung_is_gated_or_exempt(self):
        home_rungs = {name for name in town_terminal.TERMINALS
                      if "home" in name.lower() or name == "_town_space_deposit_key"}
        listed = home_cap.HOME_GATED_RUNGS | set(home_cap.HOME_GATE_EXEMPT)
        self.assertEqual(home_rungs - listed, set())
        self.assertEqual(home_cap.HOME_GATED_RUNGS & set(home_cap.HOME_GATE_EXEMPT), set())
        self.assertTrue(all(home_cap.HOME_GATE_EXEMPT.values()))

    def test_the_catalogue_shortage_reads_the_gate(self):
        calls = [line for line in POLICY_SOURCE.splitlines()
                 if "_queue_home_catalogue_shortages" in line and "def " not in line
                 and re.search(r"_queue_home_catalogue_shortages['(,]", line)]
        self.assertTrue(calls)
        for line in calls:
            with self.subTest(line=line.strip()[:80]):
                self.assertIn("home_cap.equipment_work_open(self)", line)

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
