"""Every Home take the executor composes asks the take admission, or its branch is named exempt.

n1-a life-550 2026-12-17 01:12:16: a queued batch take ("home-pending-batch") of the bolts the
weight relief had just sold passed neither the ammunition target nor home_take_admission
``refusal``; only "home-pending-item" asked them (town:blocked:overweight-surplus-rebuy-loop).
The recorded case is tests/test_n1a_550_batch_take_1217_recorded.py.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import ast
import inspect
import textwrap
import unittest

import tests.test_policy_home as home_tests
from hengbot import policy_home



class HomeTakeAdmissionBranchesTest(unittest.TestCase):
    def test_each_selecting_branch_is_admitted_or_named_exempt(self):
        source = textwrap.dedent(
            inspect.getsource(policy_home.HomeMixin._atomic_home_withdraw_dispatch_key))
        branches = {
            node.value.value
            for node in ast.walk(ast.parse(source))
            if isinstance(node, ast.Assign)
            and any(isinstance(target, ast.Name) and target.id == "selecting_branch"
                    for target in node.targets)
            and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)
        }
        admitted = policy_home.ADMITTED_HOME_TAKE_BRANCHES
        exempt = set(policy_home.ADMISSION_EXEMPT_HOME_TAKE_BRANCHES)
        self.assertIn("home-pending-batch", branches)
        self.assertFalse(admitted & exempt)
        self.assertEqual(branches - admitted - exempt, set(),
                         "a new Home take branch must ask home_take_admission or be named exempt")
        self.assertIn("home_take_admission.refusal(", source)
        self.assertIn("ADMITTED_HOME_TAKE_BRANCHES", source)


class BatchTakeTest(unittest.TestCase):
    def _shelf(self):
        wares = [
            home_tests.store_item(str(index), home_tests.TVAL_POTION, 1000 + index,
                                  name=f"home {index}")
            for index in range(34)
        ]
        restore = home_tests.store_item("21", 36, 1, name="captured restore")
        wares[21] = restore
        policy = home_tests.HomeOneOperationPerEntryTest._catalogued_withdrawal_policy(self, wares, page_size=52)
        policy._home_pending_batch = [policy._item_signature(restore),
                                      policy._item_signature(wares[5])]
        entrance = home_tests.HomeOneOperationPerEntryTest._entrance_snapshot(self, [], turn=1178696)
        return policy, restore, wares[5], entrance

    def test_ordinary_batch_take_is_composed_and_the_rest_stays_queued(self):
        policy, restore, other, entrance = self._shelf()
        self.assertEqual(
            policy._atomic_home_withdraw_key(entrance, entrance.player.position),
            home_tests.WAIT_KEY + policy._store_visit.operation_key,
        )
        self.assertEqual(policy._home_atomic_withdraw_pending[2].name, restore.name)
        self.assertEqual(policy._home_atomic_withdraw_telemetry["selecting_branch"],
                         "home-pending-batch")
        self.assertIn(policy._item_signature(other), policy._home_pending_batch)

    def test_refused_batch_entry_leaves_the_batch_and_the_rest_stays(self):
        policy, restore, other, entrance = self._shelf()
        # The visit's weight relief sold the restore's kind.
        policy._overweight_surplus_ledger = {
            "epoch": policy._town_visit_epoch,
            "sold": [policy._sale_item_identity(restore)], "sold_counts": []}
        policy._atomic_home_withdraw_key(entrance, entrance.player.position)
        # Unfixed: the take of the sold restore is composed and posted.
        self.assertIsNone(policy._home_atomic_withdraw_pending)
        self.assertEqual(policy.last_reason,
                         "town:entrance-step-off:home:atomic-withdraw-round-trip")
        self.assertEqual(list(policy._home_pending_batch), [policy._item_signature(other)])
        self.assertTrue(policy._home_withdrawal_queued)


if __name__ == "__main__":
    unittest.main()
