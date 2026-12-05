"""Property: a refused Home route of an equipment swap ends in a visit closure, never an alternation.

The blocker ``home-route-unavailable`` is one the abandonment (``_abandon_blocked_equipment_transaction``)
keeps no failure memory for, so the optimizer plans the abandoned swap again unchanged.  Each of its
causes must therefore end in a closure of the swap for the visit (scripts/designed_stop_lint.py
``EQUIPMENT_REFUSAL_RESOLUTIONS``):

* the visit's full-Home record stands (``_equipment_home_deposit_tombstone``):
  ``_close_equipment_home_full_route`` closes at once (closure ``home-full-route``);
* the Home has no route step from this board (``_shopping_approach_step`` answers None):
  the second refusal on the unchanged board closes on its repeat (``_close_equipment_route_repeat``,
  closure ``home-route-repeat``).

The base state is the recorded town visit of n1-a life-546 2026-12-05 (fixture
``n1a-546-equip-home-route-1205``), replayed through rows 0-15: the bow swap (takeoff, deposit,
withdraw, equip) is planned, nothing is moved, and the full-Home record stands (``record`` uses it
as recorded).  Constructed for ``route``: the record released and the equipment's Home route step
None.  The board of row 17 is then decided repeatedly through the public
``choose_key``, each key posted, as an unchanged board would be.  The property: within
``BOUND`` decisions the swap is gone and the visit's closure names the cause's resolver; after
that no decision is the equipment transaction's.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot.policy import HengbotPolicy, staged_prompt_chain_matches
from hengbot.policy_constants import HOME_FULL_ROUTE_CLOSURE, HOME_ROUTE_REPEAT_CLOSURE, STORE_HOME
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-equip-home-route-1205"
BASE_ROWS = 16
BOARD_ROW = 17
DECISIONS = 8
# Block, abandon, block again on the same board, abandon into the repeat closure.
BOUND = 4
BLOCKER = "home-route-unavailable"
RESOLVERS = {
    "record": ("_close_equipment_home_full_route", HOME_FULL_ROUTE_CLOSURE),
    "route": ("_close_equipment_route_repeat", HOME_ROUTE_REPEAT_CLOSURE),
}


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def drive(cause: str):
    """[(key, reason, session alive, closure reason)] over DECISIONS decisions of the cause."""
    out = []
    with contextlib.ExitStack() as stack:
        scratch = Path(stack.enter_context(TemporaryDirectory()))
        driver = cli_driver(scratch)
        policy, _journal, steps = load(FIXTURE, scratch, driver=driver)
        for row, supply in steps[:BASE_ROWS]:
            board = supply()
            with contextlib.redirect_stdout(io.StringIO()):
                driver(policy, board, policy.choose_key(board))
            post(policy, row["key"])
        assert policy._equipment_transaction_session is not None
        board = steps[BOARD_ROW][1]()
        if cause == "record":
            # The recorded state: the record stands (written at row 2, kept by the relief).
            assert policy._equipment_home_full_refused_this_visit()
        else:
            # Constructed: the record released, and no Home route step from this board.
            policy._clear_equipment_home_deposit_tombstone()
            approach = HengbotPolicy._shopping_approach_step

            def no_home_step(self, snapshot, store_type, *args, **kwargs):
                if store_type == STORE_HOME and kwargs.get("requester") == "equipment-txn":
                    self._shopping_approach_store_type = None
                    return None
                return approach(self, snapshot, store_type, *args, **kwargs)
            stack.enter_context(mock.patch.object(
                HengbotPolicy, "_shopping_approach_step", no_home_step))
        for _ in range(DECISIONS):
            with contextlib.redirect_stdout(io.StringIO()):
                key = driver(policy, board, policy.choose_key(board))
            closure = policy._equipment_transaction_visit_closure
            out.append((key, policy.last_reason, policy._equipment_transaction_session is not None,
                        None if closure is None else closure.get("reason")))
            post(policy, key)
    return out


class EquipmentRouteRefusalPropertyTest(unittest.TestCase):
    def check(self, cause):
        _resolver, closure = RESOLVERS[cause]
        rows = drive(cause)
        closed = next((index for index, row in enumerate(rows) if row[3] == closure), None)
        self.assertIsNotNone(closed, rows)
        self.assertLess(closed, BOUND, rows)
        after = rows[closed + 1:]
        self.assertFalse([row for row in after if row[2]], rows)
        self.assertFalse([row for row in after
                          if row[1].startswith("equipment-transaction:")
                          or ":blocked:" in row[1]], rows)
        return rows

    def test_a_standing_full_home_record_closes_the_swap_at_once(self):
        rows = self.check("record")
        self.assertEqual(rows[0][1], "equipment-transaction:home-full-route-closed")
        self.assertNotIn(f"equipment-transaction:{BLOCKER}", [row[1] for row in rows])

    def test_a_home_without_a_route_step_closes_the_swap_on_its_repeat(self):
        rows = self.check("route")
        self.assertEqual(rows[0][1], f"equipment-transaction:{BLOCKER}")


if __name__ == "__main__":
    unittest.main()
