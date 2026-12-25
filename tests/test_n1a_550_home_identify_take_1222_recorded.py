"""The full-Home relief takes the Home's own *Identify* on the Home page (2026-12-22).

Recorded (server jsonlog/town-arrival 20261222-002637.112463099-turn15043682, the 00:26 visit of
n1-a life-550 in the Outpost): the town end bound the working stack of *Identify* (20 of the
Home's 99) and walked back to the Home (``town:home-identify-backlog:travel-home``, row 274).  On
the two Home pages (rows 308 and 311, 00:30:24 and 00:30:26) the page belongs to the full-Home
relief (policy ``_choose_key``: a Home page with a relief goes to ``_home_full_relief_key``), the
relief waited for a carried identification source (``awaiting_identification_source``) and
answered None, and both pages left as ``policy:none-store-exit``; the visit departed.

Pin: replaying journal rows 0..307 of ONE restored policy (soak CLI flags: owner-retired
log-only and in-store shop ops, the recorded calibration sidecar), on row 308's recorded Home
page the relief itself leaves for the bound take of the *Identify* stack
(``home:full-identify-backlog-take``) with the 20-scroll take still bound.

DECLARED hand-given value: before row 51 ``_home_knowledge_invalidated`` is set True.  The
restored policy otherwise decides row 51 ``home:scan-incomplete-open-page`` where the recorded
row is ``home:request-knowledge-scan`` (the invalidation is not in the checkpoint); with it rows
0..307 replay the recorded keys.  Fixture: the checkpoint's policy.pkl and its first 310 journal rows and the
arrival's calibration sidecar, unchanged (tests/fixtures/n1a-550-home-identify-1222, xz).  Not verified here: the
entrance withdrawal after the page (row 309's recorded board follows the recorded ESC, not
this take) and the relief's identifications and sales with the scrolls carried.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import gzip
import io
import lzma
import os
import unittest
from unittest import mock
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import item_fate, item_need
from hengbot.home_disposal import HOME_HISTORY_DIR_ENV
from hengbot.model import STORE_HOME
from hengbot.policy import staged_prompt_chain_matches
from hengbot.town_arrival_checkpoint import JOURNAL_FILE, POLICY_FILE
from replay_town_arrival import adopt_calibration, cli_driver, decisions, restore

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-home-identify-1222"
INVALIDATED_ROW = 51
HOME_PAGE_ROW = 308


class N1a550HomeIdentifyTake1222Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Since 2026-12-25 the full Home sells its unused torches (item_fate ``unused-torch``) and
        # the finished quest 34's tagged pieces (item_need ``_quest_over``), and takes one out first;
        # held off: this test pins the *Identify* take.
        for owner, rule in ((item_fate, "_unused_torch"), (item_need, "_quest_over")):
            held = mock.patch.object(owner, rule, lambda *args: False)
            held.start()
            cls.addClassCleanup(held.stop)
        holder = TemporaryDirectory()
        cls.holder = holder
        # Its own Home history: one shared with another restored visit refuses to shrink.
        history = mock.patch.dict(os.environ, {HOME_HISTORY_DIR_ENV: holder.name})
        history.start()
        cls.addClassCleanup(history.stop)
        visit = Path(holder.name) / "town-arrival"
        visit.mkdir()
        (visit / POLICY_FILE).write_bytes(lzma.decompress((FIXTURE / "policy.pkl.xz").read_bytes()))
        (visit / JOURNAL_FILE).write_bytes(gzip.compress(
            lzma.decompress((FIXTURE / "journal.jsonl.xz").read_bytes())))
        runtime = Path(holder.name) / "runtime"
        runtime.mkdir()
        policy = restore(visit, runtime)
        adopt_calibration(policy, FIXTURE / "_character_calibration_path", runtime)
        policy._in_store_ops_enabled = True
        driver = cli_driver(runtime)
        cls.mismatches = []
        for index, (record, supply) in enumerate(decisions(policy, visit, runtime)):
            board = supply()
            if index == INVALIDATED_ROW:
                policy._home_knowledge_invalidated = True  # DECLARED (module docstring)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                chosen = policy.choose_key(board)
                key = driver(policy, board, chosen)
            if index == HOME_PAGE_ROW:
                cls.board, cls.key, cls.out = board, chosen, out.getvalue()
                cls.reason = policy.last_reason
                break
            if chosen != record["key"]:
                cls.mismatches.append(index)
            if key:
                policy.confirm_key_posted(key)
                chain = policy.peek_staged_prompt_chain()
                if chain is not None and staged_prompt_chain_matches(chain, key):
                    policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})
        cls.policy = policy

    @classmethod
    def tearDownClass(cls):
        cls.holder.cleanup()

    def test_recorded_shape(self):
        self.assertEqual(self.board.store.store_type, STORE_HOME)
        self.assertEqual(len(self.board.inventory), 20)
        self.assertTrue(self.policy._home_is_full(self.board))
        self.assertIsNone(self.policy._carried_identification_source(self.board, full=True))

    def test_home_page_leaves_for_the_identify_take(self):
        # main: policy:none-store-exit (the relief waits, nothing else is asked).
        self.assertEqual(self.reason, "home:full-identify-backlog-take")
        self.assertEqual(self.key, "\x1b")
        self.assertIn("<home-identify-backlog> relief-take take=20", self.out)
        pending = self.policy._home_pending_item
        self.assertIsNotNone(pending)
        self.assertTrue(pending[0].startswith("*鑑定*の巻物"))
        self.assertEqual(self.policy._home_pending_quantity, 20)


if __name__ == "__main__":
    unittest.main()
