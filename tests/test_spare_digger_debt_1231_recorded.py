"""A digger the swap took off is not owed back beside the combat weapon.

n1-c life-257 (Zombie Magic-Eater Lv22, build bot-84cbe7a0f) 2026-12-31 12:11:11, and 12:00:05 the
same way: back from mining with a shovel in each hand, the swap took both off, held the Lochaber
Axe in both hands and shelved the plain shovel; the last shovel's deposit was refused because the
set keeps one (retain-reserved).  The abandonment owed that shovel to the sub hand, the departure
check's optimizer dropped the restoration's session, the next rebuild counted the piece as failed
and dropped the debt, and the owner named equipment-transaction:restore-blocked-terminal with
nothing owed and nothing missing.  Twice in 30 minutes retired the character.

Fixed: a carried digger is no debt while the main hand holds a combat weapon (mining_loadout
``spare_digger_debts``), and a rebuild that leaves no debt is no stop (policy_equipment
``_equipment_transaction_town_owner_key``).  A piece that is gone still stops.

Recorded (tests/extract_spare_digger_debt_1231_fixture.py).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import mining_loadout
from hengbot.equipment_optimizer import equipment_move_identity
from test_toolless_set_1226_recorded import Visit

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-257-spare-digger-debt-1231"
STRIPPED, REFUSED, STOP = 15, 19, 20   # both hands empty; retain-reserved; the recorded stop
TERMINAL = "equipment-transaction:restore-blocked-terminal"


@contextlib.contextmanager
def visit():
    with TemporaryDirectory(ignore_cleanup_errors=True) as raw:
        yield Visit(FIXTURE, Path(raw))


def diggers(board):
    return [item for item in board.inventory if item.is_digging_tool]


class SpareDiggerDebtTest(unittest.TestCase):
    def test_the_visit_goes_on_with_the_kept_shovel_carried(self):
        with visit() as replayed:
            policy = replayed.policy
            rows = list(replayed.rows(STOP + 1))
            self.assertEqual([row[1:3] for row in rows[:STOP]],
                             [(row[0]["key"], row[0]["reason"]) for row in rows[:STOP]])
            self.assertEqual(rows[REFUSED][2],
                             "town:entrance-step-off:equipment-transaction:retain-reserved")
            self.assertEqual(rows[STOP][0]["reason"], TERMINAL)
            self.assertEqual(rows[STOP][2], "fixedquest:q2-travel")
            board = rows[STOP][3]
            self.assertFalse(mining_loadout.worn_in_slot(board, "main_hand").is_digging_tool)
            self.assertIsNone(mining_loadout.worn_in_slot(board, "sub_hand"))
            self.assertEqual(len(diggers(board)), 1)
            self.assertEqual(policy._equipment_transaction_owned_items, [])
            self.assertFalse(policy._equipment_transaction_restoring)
            self.assertIsNone(policy._equipment_transaction_restore_terminal)

    def test_a_rebuild_that_leaves_no_debt_is_no_stop(self):
        # DECLARED CONSTRUCTED policy state on the recorded board: both restorations already failed.
        with visit() as replayed:
            policy = replayed.policy
            board = list(replayed.rows(STRIPPED + 1))[-1][3]
            policy._equipment_transaction_session = None
            policy._equipment_transaction_restoring = True
            policy._equipment_transaction_failed_items.update(
                f"restore:{identity}" for identity, _ in policy._equipment_transaction_owned_items)
            self.assertEqual(len(policy._equipment_transaction_owned_items), 2)
            self.assertIsNone(policy._equipment_transaction_town_owner_key(board))
            self.assertIsNone(policy._equipment_transaction_restore_terminal)
            self.assertFalse(policy._equipment_transaction_restoring)

    def test_a_piece_that_is_gone_still_stops(self):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the kept shovel is out of the pack
        with visit() as replayed:
            policy = replayed.policy
            rows = list(replayed.rows(REFUSED))
            debt = list(policy._equipment_transaction_owned_items)
            self.assertEqual([slot for _, slot in debt], ["sub_hand"])
            board = rows[-1][3]
            gone = replace(replayed.steps[REFUSED][1](), inventory=[
                item for item in board.inventory if not item.is_digging_tool])
            policy._equipment_transaction_session = None
            policy._equipment_transaction_town_owner_key(gone)
            self.assertEqual(policy.last_reason, TERMINAL)
            self.assertEqual(policy._equipment_transaction_restore_remainder, (debt[0][0],))

    def test_the_debt_stands_while_the_main_hand_is_empty(self):
        with visit() as replayed:
            rows = list(replayed.rows(STRIPPED + 2))
            stripped, armed = rows[STRIPPED][3], rows[STRIPPED + 1][3]
            owned = [(equipment_move_identity(item), slot)
                     for item, slot in zip(diggers(stripped), mining_loadout.HANDS)]
            self.assertEqual(len(owned), 2)
            self.assertEqual(mining_loadout.spare_digger_debts(stripped, owned), [])
            self.assertEqual(mining_loadout.spare_digger_debts(armed, owned), owned)
            self.assertEqual(mining_loadout.spare_digger_debts(armed, [("other", "sub_hand")]), [])


if __name__ == "__main__":
    unittest.main()
