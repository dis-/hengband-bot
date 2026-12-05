"""n1-a life-546: a swap refused by the visit's full-Home record ends for the visit instead of
alternating two waits until the stage deadline.

n1-a life-546 (Amberite Rogue Lv50, HP 1129, build bot-575541e4c) halted on 2026-12-05 11:13:47
(turn 12769637) on town:blocked:stage-deadline:equipment after a 33-decision town visit (fixture
``n1a-546-equip-home-route-1205``, the capture's town arrival, all 33 rows):

* rows 0-5: the visit's swap (the worn ★管子のヘヴィ・クロスボウ out to the Home, the Home's
  ★ロング・ボウ『天鹿児弓』 ``home:74bcf9b72e3f43a6:0`` in) took the crossbow off inside the
  240/240 Home ('tc'), its deposit was refused ('dt', deposit-refused), the full-Home record
  (``_equipment_home_deposit_tombstone``) was written, and the restoration wore the crossbow
  again ('wt'): every slot worn from then on;
* rows 6-13: the full-Home relief (for the 14 rations' deposit) took a 鑑定の杖 (21回分) out of
  the Home ('5 pi\x1b') and sold it at the magic shop (store 5, 519 gold).  Its end dropped the
  Home's capacity fact; the record stands (the earned slot is the rations', step 1.5a pin4);
* row 13: with the capacity fact gone the optimizer read the Home as having room and planned
  the same swap again (takeoff, deposit, withdraw, equip; index 0, nothing moved);
* rows 16-31: the town key read the record and refused that swap's Home route
  (home-route-unavailable, a wait); the next decision abandoned the blocked session
  (abandon-blocked, a wait) and the optimizer planned it again.  The repeat closure that ends
  such a cycle (``_close_equipment_route_repeat``) is off while the record stands, so the two
  answers alternated 8 times each until the stage deadline (row 32).

The fix: a swap the standing record refuses is closed for the visit
(``_close_equipment_home_full_route``, closure ``home-full-route``) instead of waiting; the worn
kit departs and the next visit plans again.  ``reverted`` patches the old answer back.

Nothing is constructed.  All rows are replayed through the public ``choose_key`` with the live
CLI's rewrites, each step posting the recorded key.  After the first decision that differs from
the recording the boards are still the recorded ones (the replay does not move the game).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot.policy import HengbotPolicy, staged_prompt_chain_matches
from hengbot.policy_constants import HOME_FULL_ROUTE_CLOSURE, WAIT_KEY
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-equip-home-route-1205"
REPLAN_ROW = 13
REFUSAL_ROW = 16
STOP_ROW = 32
STOP = "town:blocked:stage-deadline:equipment"
SWAP = [("takeoff", "equipped:282af5dc96680d61:0", "bow"),
        ("deposit", "equipped:282af5dc96680d61:0", None),
        ("withdraw", "home:74bcf9b72e3f43a6:0", None),
        ("equip", "home:74bcf9b72e3f43a6:0", "bow")]
CYCLE = ("equipment-transaction:home-route-unavailable", "equipment-transaction:abandon-blocked")


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def _refused_route_wait(self, snapshot, session):
    """The town key's answer before the fix: block the session on the route and wait."""
    self._block_equipment_transaction("home-route-unavailable")
    self.last_reason = "equipment-transaction:home-route-unavailable"
    return self._equipment_town_outcome(WAIT_KEY, label="home-route-unavailable")


def patched(*, reverted: bool = False) -> contextlib.ExitStack:
    stack = contextlib.ExitStack()
    if reverted:
        stack.enter_context(mock.patch.object(
            HengbotPolicy, "_close_equipment_home_full_route", _refused_route_wait))
    return stack


def replay(**flags):
    """(recorded rows, decided (key, reason) rows, per-row (session plan, tombstone?, closure))."""
    rows, states = [], []
    with contextlib.ExitStack() as stack:
        raw = stack.enter_context(TemporaryDirectory())
        stack.enter_context(patched(**flags))
        scratch = Path(raw)
        driver = cli_driver(scratch)
        policy, _journal, steps = load(FIXTURE, scratch, driver=driver)
        recorded = [row for row, _supply in steps]
        for row, supply in steps:
            board = supply()
            with contextlib.redirect_stdout(io.StringIO()):
                key = driver(policy, board, policy.choose_key(board))
            rows.append((key, policy.last_reason))
            session = policy._equipment_transaction_session
            closure = policy._equipment_transaction_visit_closure
            states.append((
                None if session is None else [
                    (action.kind, action.item_id, action.target_slot)
                    for action in session.plan.actions],
                policy._equipment_home_full_refused_this_visit(),
                None if closure is None else closure.get("reason"),
            ))
            post(policy, row["key"])
    return recorded, rows, states


class EquipHomeRoute546Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.recorded, cls.reverted_rows, cls.reverted_states = replay(reverted=True)
        _recorded, cls.fixed_rows, cls.fixed_states = replay()

    def recorded_rows(self, end):
        return [(row["key"], row["reason"]) for row in self.recorded[:end]]

    def test_the_recording_alternates_the_two_refusals_until_the_deadline(self):
        self.assertEqual(len(self.recorded), STOP_ROW + 1)
        self.assertEqual(self.recorded[STOP_ROW]["reason"], STOP)
        self.assertEqual(self.reverted_rows, self.recorded_rows(STOP_ROW + 1))
        cycle = [reason for _key, reason in self.reverted_rows[REFUSAL_ROW + 1:STOP_ROW]]
        self.assertEqual(set(cycle), set(CYCLE))
        # The swap planned again after the relief, against the standing record.
        plan, record, _closure = self.reverted_states[REPLAN_ROW]
        self.assertEqual((plan, record), (SWAP, True))

    def test_the_standing_record_closes_the_swap_for_the_visit(self):
        self.assertEqual(self.fixed_rows[:REFUSAL_ROW], self.recorded_rows(REFUSAL_ROW))
        self.assertEqual(self.fixed_states[REPLAN_ROW][0], SWAP)
        self.assertTrue(self.fixed_rows[REFUSAL_ROW][1].endswith(
            "equipment-transaction:home-full-route-closed"))
        plan, record, closure = self.fixed_states[REFUSAL_ROW]
        self.assertEqual((plan, record, closure), (None, True, HOME_FULL_ROUTE_CLOSURE))
        later = self.fixed_rows[REFUSAL_ROW + 1:]
        self.assertFalse([reason for _key, reason in later
                          if reason.startswith("equipment-transaction:") or reason == STOP])
        self.assertTrue(all(state[0] is None for state in self.fixed_states[REFUSAL_ROW:]))


if __name__ == "__main__":
    unittest.main()
