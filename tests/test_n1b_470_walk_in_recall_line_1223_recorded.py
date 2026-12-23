"""A departure the town end committed walks in at the recall it was committed on (2026-12-23).

Recorded (n1-b life-470, Warrior-Mage, Lv2, 2026-12-23 18:32:40, turn 107746, decision_sequence
1380): the Alchemist's Word of Recall ran out at 2 scrolls, short of the stock target 3.  The town
end found 2 adequate, waived the leaf and committed the walk into Yeek Cave 1F
(``<keep-running> forced_departure cause=top-up-adequate method=walk``, ``<town-end-waived>
recall_departure_ready``).  ``_descent_is_blocked`` then asked the stock target again and refused
the walk (descent_refusal recall-departure-shortage), no other leg answered, and the bot stopped
under town:blocked:repetition.  Life-467's three stops (17:56:53, 17:57:17, 17:57:33) show the same
refusal but have no walk-in to take (1 scroll, Orc Cave by recall): this fix does not free them.

The fix (policy_navigation._descent_is_blocked): a committed departure is held to its own minimum
(``_departure_refusals``, asked further down in the same function), not to the stock target.

Fixtures (tests/fixtures/n1b-470-walk-in-recall-line-1223, xz).  The process stopped before any
town-arrival checkpoint of this visit was captured, so the arrival policy is REBUILT: a new policy
was fed life-470's recorded responses from its first board (server ~/hengbot-soak/n1-b/life-470:
jsonlog/snapshots/snapshots-current.jsonl.gz sha256
b636ac002658dab0c6c8fafb5c76cf64d9e7be927d332229523cffdb95cda0dc,
jsonlog/bot-decisions.jsonl sha256
2c766e56a0b7a15ceb224798c55a70df0c8dcbcf0ebc244c442b5da69a952574)
with each recorded key acknowledged as posted; 1,377 of the 1,387 recorded decisions came back with
the same key and reason (the other ten are nine town:kill-mob-approach boards and one replan against
store:entry-await-observation and its follow-ups), the stop included.  policy.pkl is that policy at
the visit's first board (sha256
8bddd5ad6debdf17fad1f9e78131fffbdbf0414d453f86da5ba8714fef891c74),
journal.jsonl the visit's 75 decisions (decision_sequence 1307 to 1380) with the recorded lines and
keys, sidecars its runtime files.

Pin: the visit is decided through choose_key, acknowledging the recorded key of each row.  The rows
before the stop come back as recorded; the stop's board now walks toward the entrance.  Without the
fix the last row is the recorded halt (no key, town:blocked:repetition).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import gzip
import io
import lzma
import tarfile
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot.policy import staged_prompt_chain_matches
from hengbot.town_arrival_checkpoint import JOURNAL_FILE, POLICY_FILE
from replay_town_arrival import cli_driver, live_decisions, restore

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-470-walk-in-recall-line-1223"


def replay():
    """Decide every row; return (recorded row, key, reason, descent refusal, committed cause)."""
    seen = []
    with TemporaryDirectory() as raw:
        root = Path(raw)
        visit, runtime = root / "town-arrival", root / "runtime"
        visit.mkdir()
        runtime.mkdir()
        (visit / POLICY_FILE).write_bytes(lzma.decompress((FIXTURE / "policy.pkl.xz").read_bytes()))
        (visit / JOURNAL_FILE).write_bytes(gzip.compress(
            lzma.decompress((FIXTURE / "journal.jsonl.xz").read_bytes())))
        with tarfile.open(FIXTURE / "sidecars.tar.xz") as archive:
            archive.extractall(visit, filter="data")
        policy = restore(visit, runtime)
        policy._in_store_ops_enabled = True
        driver = cli_driver(runtime)
        for record, supply in live_decisions(policy, visit, runtime, driver):
            board = supply()
            with contextlib.redirect_stdout(io.StringIO()):
                key = driver(policy, board, policy.choose_key(board))
            seen.append((record, key, policy.last_reason, policy._descent_refusal_reason,
                         policy._visit_departure_committed))
            posted = record["key"]
            if posted:
                policy.confirm_key_posted(posted)
                chain = policy.peek_staged_prompt_chain()
                if chain is not None and staged_prompt_chain_matches(chain, posted):
                    policy.commit_staged_prompt_chain({"outcome": "released", "posted": posted})
    return seen


class N1b470WalkInRecallLineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.seen = replay()

    def test_the_rows_before_the_stop_come_back_as_recorded(self):
        for record, key, reason, _refusal, _committed in self.seen[-12:-1]:
            self.assertEqual((key, reason), (record["key"], record["reason"]), record["row"])

    def test_an_uncommitted_departure_is_still_held_to_the_stock_target(self):
        _record, _key, _reason, refusal, committed = self.seen[-2]
        self.assertIsNone(committed)
        self.assertEqual(refusal, "recall-departure-shortage")

    def test_the_committed_departure_walks_in(self):
        record, key, reason, refusal, committed = self.seen[-1]
        self.assertEqual((record["key"], record["reason"]), (None, "town:blocked:repetition"))
        self.assertEqual(committed, "top-up-adequate")
        self.assertIsNone(refusal)
        self.assertTrue(key)
        self.assertEqual(reason, "town:repetition-depart")


if __name__ == "__main__":
    unittest.main()
