"""A holder's interrupted walk goes on, and a released holder leaves its board to the others (2026-12-26).

n1-b life-472 stopped at 2026-12-26 12:12:27 on no-key-exhausted.  Row 15: the equipment
transaction walks to the Home for the catalogue it owes (``equipment-transaction:travel-home``).  A
town monster woke and the game cut the walk short.  Row 16: ``_choose_key``'s interrupted-entry
branch sent the walk again under the store router's name; the approach yielded to the town's
holder, the owner of that walk, and the branch returned its None.  The progress seam released
the holder ("nothing unresolved") and the decision went out as
``ownership:holder-released:equipment-txn`` with no key.

Fix (holder-released-nokey-1226, hengbot.holder_walk): (A) the branch goes on to the ladder when
the walk it lost is the holder's own; (B) a decision that released a holder and has no key is
decided again by the remaining owners on the same board.

Recorded (tests/extract_n1b_472_holder_released_1226_fixture.py): the visit's town-arrival
checkpoint, its 17 rows and the 19 boards the restarted process saw after the same first key.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import gzip
import io
import lzma
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import holder_walk
from hengbot.policy import HengbotPolicy, staged_prompt_chain_matches
from hengbot.policy_constants import WAIT_KEY
from hengbot.town_arrival_checkpoint import JOURNAL_FILE
from hengbot.town_hold import hold_claims, standing_claim
from replay_town_arrival import cli_driver, live_decisions
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-472-holder-released-1226"
STOP_ROW = 16
WALK = ("\x1b`n(.", "equipment-transaction:travel-home")
SCAN = ("~9\x1b\x1b", "home:request-knowledge-scan")


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


class Visit:
    """The recorded visit replayed up to the stop's board (not yet decided)."""

    def __init__(self, scratch: Path):
        self.scratch = scratch
        self.driver = cli_driver(scratch)
        self.policy, _journal, steps = load(FIXTURE, scratch, driver=self.driver)
        self.rows = []
        for recorded, supply in steps[:STOP_ROW]:
            key = self.decide(supply())
            self.rows.append((recorded["key"], recorded["reason"], key, self.policy.last_reason))
            post(self.policy, recorded["key"])
        self.recorded_stop, supply = steps[STOP_ROW]
        self.stop_board = supply()

    def decide(self, board):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return self.driver(self.policy, board, self.policy.choose_key(board))

    def decide_stop(self):
        return self.decide(self.stop_board), self.policy.last_reason

    def after(self):
        """The recorded boards after the stop's, as (recorded row, board supplier)."""
        visit = self.scratch / "after"
        visit.mkdir()
        (visit / JOURNAL_FILE).write_bytes(gzip.compress(
            lzma.decompress((FIXTURE / "after.jsonl.xz").read_bytes())))
        return live_decisions(self.policy, visit, self.scratch / "runtime", self.driver)


@contextlib.contextmanager
def visit():
    with TemporaryDirectory(ignore_cleanup_errors=True) as raw:
        yield Visit(Path(raw))


def not_the_holders_walk():
    """Part A off: the interrupted-entry branch returns the yielded approach's None, as before."""
    return mock.patch.object(holder_walk, "owns_interrupted_walk", lambda *_args: False)


def count_passes():
    """The passes of the decision over its board (one ``_choose_key`` each)."""
    return mock.patch.object(HengbotPolicy, "_choose_key", autospec=True,
                             side_effect=HengbotPolicy._choose_key)


class InterruptedHolderWalkTest(unittest.TestCase):
    def test_the_owner_keeps_its_walk_and_the_next_boards_reach_for_the_home(self):
        with visit() as replayed:
            # The visit up to the stop is unchanged, and ends on the holder's walk.
            for index, (key, reason, own_key, own_reason) in enumerate(replayed.rows):
                with self.subTest(row=index):
                    self.assertEqual((own_key, own_reason), (key, reason))
            self.assertEqual(replayed.rows[-1][:2], WALK)
            self.assertEqual((replayed.recorded_stop["key"], replayed.recorded_stop["reason"]),
                             (None, "ownership:holder-released:equipment-txn"))
            policy = replayed.policy
            holder = standing_claim(policy)
            self.assertEqual(holder.owner.value, "equipment-txn")
            # The ladder answers: the visible town monster is fought first (a survival rung, above
            # every errand), the key the restarted process posted on this board.  The holder is
            # suspended under it, not released.
            self.assertEqual(replayed.decide_stop(), ("7", "town:kill-mob-approach"))
            post(policy, "7")
            self.assertIn(holder.claim_id, holder_walk.open_claims(policy))
            reasons = []
            for index, (recorded, supply) in enumerate(replayed.after()):
                key = replayed.decide(supply())
                with self.subTest(after=index):
                    self.assertEqual(key, recorded["key"], policy.last_reason)
                reasons.append(policy.last_reason)
                post(policy, key)
            # The monster dies on the 8th board; the walk's owner then takes its walk up again.
            self.assertEqual(reasons[7], "melee")
            self.assertEqual(set(reasons[10:]), {"equipment-transaction:acquire-home-catalog"})
            self.assertEqual(len(reasons), 19)


class ReleasedHolderTest(unittest.TestCase):
    def test_the_next_owner_answers_in_the_decision_that_released_the_holder(self):
        with visit() as replayed, not_the_holders_walk():
            policy = replayed.policy
            holder = standing_claim(policy)
            sequence = policy._decision_sequence
            with count_passes() as passes:
                # Before: None under ownership:holder-released:equipment-txn (the halt).
                self.assertEqual(replayed.decide_stop(), SCAN)
            self.assertEqual(passes.call_count, 2)
            self.assertNotIn(holder.claim_id, holder_walk.open_claims(policy))
            # One board, one decision number.
            self.assertEqual(policy._decision_sequence, sequence + 1)

    def test_a_posted_unobserved_operation_keeps_its_holder(self):
        # An extra case: the recorded board, with the holder's catalogue request counted as posted.
        with visit() as replayed, not_the_holders_walk():
            policy = replayed.policy
            policy._home_knowledge_scan_requested = True
            register = type(hold_claims(policy))
            with count_passes() as passes, mock.patch.object(
                    register, "release", autospec=True, side_effect=register.release) as release:
                key, reason = replayed.decide_stop()
            self.assertEqual((key, reason), (WAIT_KEY, "home:scan-await-observation"))
            self.assertEqual(passes.call_count, 1)
            self.assertNotIn("no-step:unposted", [call.args[1] for call in release.call_args_list])

    def test_an_unresolved_holder_is_not_released_and_stops_by_its_name(self):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the holder's claim is made non-discardable
        with visit() as replayed, not_the_holders_walk():
            policy = replayed.policy
            register = hold_claims(policy)
            register._claim = holder = replace(register.current, non_discardable=True)
            with count_passes() as passes:
                self.assertEqual(replayed.decide_stop(),
                                 (None, "ownership:holder-silent:equipment-txn"))
            self.assertEqual(passes.call_count, 1)
            self.assertIn(holder.claim_id, holder_walk.open_claims(policy))

    def test_a_board_nobody_answers_keeps_the_release_stop_after_bounded_passes(self):
        with visit() as replayed:
            policy = replayed.policy
            bound = 1 + len(holder_walk.open_claims(policy))

            def nobody(self, _snapshot):
                self._decision_sequence += 1
                self.last_reason = "store:entry-interrupted-replan"
                return None

            with mock.patch.object(HengbotPolicy, "_choose_key", autospec=True,
                                   side_effect=nobody) as passes:
                key, _reason = replayed.decide_stop()
            self.assertIsNone(key)
            self.assertGreater(passes.call_count, 1)
            self.assertLessEqual(passes.call_count, bound)


if __name__ == "__main__":
    unittest.main()
