"""scripts/transaction_room_lint.py: the room of an equipment swap's step has one answer
(town_pack_budget, 2026-12-02 pack-room-one-answer).  The lint fails on each injected per-site
exception and passes on the tree."""

import tests  # noqa: F401
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import transaction_room_lint  # noqa: E402

SOURCE = '''
from hengbot import town_pack_budget as budget
from hengbot.town_pack_budget import permits, reserve_swap_slot


def takeoff(snapshot, item):
    return permits(snapshot, 1, reserve_used=reserve_swap_slot(item))


def wear(snapshot):
    return permits(snapshot, 0)


def capacity():
    return budget.PACK_CAPACITY - budget.MIN_TERMINAL_FREE_PACK_SLOTS
'''


class TransactionRoomLintTest(unittest.TestCase):
    def _findings(self, name):
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / name
            path.write_text(SOURCE, encoding="utf-8")
            return transaction_room_lint.findings_of(path)

    def test_an_equipment_module_with_its_own_exception_fails(self):
        findings = self._findings("equipment_mutation.py")
        self.assertTrue(any("reserve_used" in finding for finding in findings), findings)
        self.assertTrue(any("permits(...) in an equipment module" in finding
                            for finding in findings), findings)
        self.assertTrue(any("PACK_CAPACITY minus a reserve" in finding
                            for finding in findings), findings)
        self.assertTrue(any("imports reserve_swap_slot" in finding for finding in findings),
                        findings)

    def test_a_town_module_may_ask_the_plain_reserve(self):
        findings = self._findings("policy_home.py")
        self.assertFalse(any("permits(...) in an equipment module" in finding
                             for finding in findings), findings)
        self.assertFalse(any("PACK_CAPACITY minus" in finding for finding in findings), findings)
        self.assertTrue(any("reserve_used" in finding for finding in findings), findings)

    def test_the_tree_passes(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(transaction_room_lint.main(), 0)


if __name__ == "__main__":
    unittest.main()
