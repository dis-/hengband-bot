"""home_supply_scan: the Home's supply answer is kept for one Home record object only.

Supervisor 2026-12-17 (decision-speed-1217): the supply ledger scanned the whole remembered Home
per supply kind about 300 times a town decision.  The answer is reused only while the policy holds
the same (immutable) record tuple; a new record or a list is scanned again.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import unittest

from hengbot import home_supply_scan


class Counting:
    def __init__(self, supplies):
        self.supplies = supplies
        self.calls = 0

    def __call__(self, item, kind):
        self.calls += 1
        return (item, kind) in self.supplies


class HoldsSupplyTest(unittest.TestCase):
    def test_the_same_record_is_scanned_once_per_kind(self):
        test = Counting({("scroll", "recall")})
        record = ("potion", "scroll", "food")
        self.assertTrue(home_supply_scan.holds_supply(record, "recall", test))
        calls = test.calls
        self.assertTrue(home_supply_scan.holds_supply(record, "recall", test))
        self.assertEqual(test.calls, calls)
        self.assertFalse(home_supply_scan.holds_supply(record, "teleport", test))
        self.assertEqual(test.calls, calls + len(record))

    def test_a_new_record_is_scanned_again(self):
        test = Counting({("scroll", "recall")})
        self.assertTrue(home_supply_scan.holds_supply(("scroll",), "recall", test))
        self.assertFalse(home_supply_scan.holds_supply(("potion",), "recall", test))
        self.assertEqual(test.calls, 2)

    def test_a_list_is_never_kept(self):
        test = Counting({("scroll", "recall")})
        record = ["potion"]
        self.assertFalse(home_supply_scan.holds_supply(record, "recall", test))
        record.append("scroll")
        self.assertTrue(home_supply_scan.holds_supply(record, "recall", test))


if __name__ == "__main__":
    unittest.main()
