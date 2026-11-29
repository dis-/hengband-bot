"""scripts/weight_halt_lint.py: every weight-caused town halt is named in overweight_departure
(maintainability review 2026-11-30)."""
import tests  # noqa: F401  -- live runtime-file isolation, also for bare module runs

import sys
import unittest
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import weight_halt_lint  # noqa: E402


class WeightHaltLintTest(unittest.TestCase):
    def test_the_bot_names_weight_halts_only_in_overweight_departure(self):
        self.assertEqual(weight_halt_lint.findings(), [])

    def test_a_weight_halt_named_elsewhere_is_rejected(self):
        mutant = '''
HALT = "overweight-home-unreachable"
def f(self, snapshot):
    self._town_blocked_reason = "overweight-retained-only"
    self._town_blocked_reason = HALT
    self._town_blocked_reason = OVERWEIGHT_HOME_UNREACHABLE if snapshot else None
    self.last_reason = "town:blocked:overweight-surplus-rebuy-loop"
    blocked_reason = "weight-overload"
'''
        self.assertEqual([line for _, line in weight_halt_lint.sites(mutant)], [4, 5, 6, 7, 8])

    def test_other_reasons_and_the_container_pass(self):
        allowed = '''
def f(self, snapshot):
    self._town_blocked_reason = "pack-full-no-room"
    self._town_blocked_reason = None
    self.last_reason = ("home:weight-overload-deposit" if self._inventory_overweight(snapshot)
                        else "home:deposit")
'''
        self.assertEqual(weight_halt_lint.sites(allowed), [])
        container = 'def f(p):\n    p._town_blocked_reason = "overweight-retained-only"\n'
        self.assertEqual(weight_halt_lint.sites(container, weight_halt_lint.CONTAINER), [])

    def test_a_baseline_site_that_is_gone_is_reported(self):
        found = weight_halt_lint.findings(baseline={"nowhere.py:f": 1, **weight_halt_lint.BASELINE})
        self.assertEqual(len(found), 1)
        self.assertIn("nowhere.py:f", found[0])


if __name__ == "__main__":
    unittest.main()
