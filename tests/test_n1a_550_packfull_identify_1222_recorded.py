"""A full Home's identification backlog is worked in a free pack slot (2026-12-22).

Recorded (jsonlog/town-arrival 20261222-061542.902473027-turn15428581, the 06:15:42 visit of n1-a
life-550, Amberite Chaos-Warrior Lv50, in the Outpost): the Home held 240 of 240 stacks, 143 of
them known pieces owing *Identify*, and 216 *Identify* scrolls; the pack carried 21 of 23 stacks
and five *Identify* scrolls.  On the Home page of row 10 the cap tidy (home_cap ``begin``: the
Home errand was active) and the junk sweep (a Home deposit was waiting) declined, the full-Home
relief was not asked, and the page answered ``home:route-claim-unfulfilled``, which deferred the
141 incomplete Home pieces for the visit; the town end departed with two free slots
(``town:repetition-depart:recall``) and the dive came back "pack-full" a few hundred game turns
after landing.

Pin: replaying journal rows 0..11 of ONE restored policy (soak CLI flags as
test_n1a_550_home_identify_take_1222_recorded), the full-Home relief asked on the Home page of row 10
chooses a shelf piece owing *Identify* in a free pack slot (home_identify_backlog ``round_trip_identify``,
policy_home ``_home_full_relief_choice``) instead of closing, the page no longer answers
``home:route-claim-unfulfilled``, and on row 11 (the recorded board after the same ESC) the
entrance composes the Home take of a piece owing *Identify* (``home-errand:atomic-withdraw``).

DECLARED hand-given values: none.  Fixture: the checkpoint's policy.pkl, its first 12 journal rows
and the arrival's calibration sidecar, unchanged (tests/fixtures/n1a-550-packfull-1222, xz).
Not verified here: the reading of the *Identify* after the take, the sale or put-back, and the
deposit that follows (the recorded boards after row 11 follow the recorded walk to another store).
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
from hengbot.home_full_relief import relief_of
from hengbot.model import STORE_HOME, item_requires_full_identification
from hengbot.policy import staged_prompt_chain_matches
from hengbot.town_arrival_checkpoint import JOURNAL_FILE, POLICY_FILE
from replay_town_arrival import adopt_calibration, cli_driver, decisions, restore

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-packfull-1222"
HOME_PAGE_ROW = 10
TAKE_ROW = 11


class N1a550PackfullIdentify1222Test(unittest.TestCase):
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
        cls.rows = {}
        for index, (record, supply) in enumerate(decisions(policy, visit, runtime)):
            board = supply()
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                chosen = policy.choose_key(board)
                key = driver(policy, board, chosen)
            cls.rows[index] = (board, chosen, policy.last_reason, out.getvalue(),
                               relief_of(policy) is not None)
            if index == TAKE_ROW:
                break
            if index < HOME_PAGE_ROW and chosen != record["key"]:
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
        self.assertEqual(self.mismatches, [])
        board = self.rows[HOME_PAGE_ROW][0]
        self.assertEqual(board.store.store_type, STORE_HOME)
        self.assertEqual(len(board.inventory), 21)
        self.assertTrue(self.policy._home_is_full(board))
        self.assertIsNotNone(self.policy._carried_identification_source(board, full=True))

    def test_home_page_keeps_the_round_trip_relief(self):
        _board, key, reason, out, relief = self.rows[HOME_PAGE_ROW]
        # main: home:route-claim-unfulfilled, no relief, the backlog deferred for the visit.
        self.assertNotEqual(reason, "home:route-claim-unfulfilled")
        self.assertEqual(key, "\x1b")
        self.assertTrue(relief)
        self.assertNotIn("home-route-claim-unfulfilled",
                         set(getattr(self.policy, "_deferred_home_item_sites", {}).values()))

    def test_entrance_takes_a_piece_owing_identify(self):
        _board, key, reason, _out, _relief = self.rows[TAKE_ROW]
        # main: shop:approach to the Alchemist ('%'), no Home take.
        self.assertTrue(reason.startswith("home-errand:atomic-withdraw"), reason)
        request = self.policy._home_errand.request
        self.assertIsNotNone(request)
        taken = [item for item in self.policy._home_knowledge_items
                 if self.policy._item_signature(item) == request.signature]
        self.assertTrue(taken)
        self.assertTrue(item_requires_full_identification(taken[0]))
        self.assertTrue(taken[0].known and not taken[0].fully_known)


if __name__ == "__main__":
    unittest.main()
