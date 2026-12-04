"""scripts/weight_halt_lint.py: every weight-caused town halt is named in overweight_departure
(maintainability review 2026-11-30)."""
import tests  # noqa: F401  -- live runtime-file isolation, also for bare module runs

import sys
import unittest
import unittest.mock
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



class WeightLadderLintTest(unittest.TestCase):
    """(i) acquisitions ask the one weight answer; (ii) the halt is the ladder's last step
    (n1-a life-546 2026-12-01 03:38:54)."""

    def test_the_bot_passes_the_ladder_checks(self):
        self.assertEqual(weight_halt_lint.ladder_findings(), [])

    def test_a_new_acquisition_path_is_rejected(self):
        mutant = '''
def take(policy, snapshot, item):
    if not home_take_fits(snapshot, item, 1, policy=None):
        return None
    if purchase_fits(snapshot, item, 1):
        return reserved_item_command(policy, snapshot, "buy", item, "shop-buy")
    return reserved_item_command(policy, snapshot, kind, item)
'''
        found = weight_halt_lint.acquisition_sites(mutant, "policy_shop.py")
        self.assertEqual(len(found), 4, found)
        self.assertIn("without policy=", found[0])
        self.assertTrue(any("'buy' key outside" in line for line in found))
        self.assertTrue(any("non-literal kind" in line for line in found))

    def test_a_halt_before_the_give_way_is_rejected(self):
        import ast
        raiser = ast.parse('''
def _town_blocked_key(self, snapshot):
    self.last_reason = f"town:blocked:{self._town_blocked_reason}"
    relieved = overweight_departure.blocked_relief(self, snapshot)
''').body[0]
        ladder = ast.parse('''
def blocked_relief(policy, board):
    cause = relief_cause(policy._town_blocked_reason)
    if cause is None or not policy._inventory_overweight(board):
        return UNANSWERED
    key = relief_spent_key(policy, board, cause)
    if key is None:
        return UNANSWERED
    if not give_way(policy, board, cause):
        return UNANSWERED
    return key
''').body[0]
        found = weight_halt_lint.halt_findings(raiser, ladder)
        self.assertEqual(len(found), 2, found)
        self.assertIn("must ask overweight_departure.blocked_relief", found[0])
        self.assertIn("line 8: names the halt before the give-way", found[1])

    def test_a_shed_the_disposal_may_refuse_is_rejected(self):
        # (iii), n1-a life-546 2026-12-04 12:47: a weight answer counting reserved quantities the
        # relief's destruction refuses admitted a Home take the town could not leave with.
        mutant = '''
def take_departs(policy, snapshot, added):
    shed = shed_candidates(policy, snapshot, [], extra=added)
    return bool(shed)

def sheddable(policy, board):
    return bool(shed_candidates(policy, board, [], composable=True))

def swap_departs(policy, snapshot, load, chosen):
    return shed_candidates(policy, snapshot, chosen)
'''
        found = weight_halt_lint.shed_sites(mutant, "overweight_departure.py")
        self.assertEqual(len(found), 1, found)
        self.assertIn("overweight_departure.py:take_departs: line 3", found[0])

    def test_the_disposal_names_the_predicates_sink(self):
        from hengbot import overweight_departure
        self.assertEqual(weight_halt_lint.shed_findings(), [])
        with unittest.mock.patch.object(overweight_departure, "DISPOSAL_SINK", "destroy"):
            found = weight_halt_lint.shed_findings()
        self.assertEqual(len(found), 1, found)
        self.assertIn("composable_quantity answers for another disposal", found[0])


if __name__ == "__main__":
    unittest.main()
