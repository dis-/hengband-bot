"""A full Home's *Identify* backlog takes its means from the Home's own *Identify* (2026-12-21).

Recorded (server jsonlog/town-arrival 20261221-223423.195504171-turn15039381, the 22:34 visit of
n1-a life-550, Lv50 Chaos Warrior, in the Outpost): Home 240 of 240, 145 known Home pieces still
owing their *Identify* (policy_home ``_home_full_identify_targets``), 241 *Identify* scrolls on
the Home's own shelves (99, 99, 43), none carried.  The source answer read the pack only, so the
full-Home relief could never identify the backlog, the Home stayed full, the visit departed with
one free slot (``<town-end-waived> free_pack_slots_ready cause=top-up-adequate``) and the first
pickup sent the character back ("pack-full"), six times in eight minutes.

Pin: replaying journal rows 0..21 of that ONE restored policy, on row 22's recorded Home page
(pack 22 of 23, the Home full) the Home's first *Identify* stack is a Home-procurement shortage of
the working stack (home_identify_backlog ``WORKING_STACK`` = 20), the town pack budget admits it
into the last free slot, and the identification means answer is "home".

DECLARED: no hand-built board; the fixture is the checkpoint's policy.pkl and its first 24
journal rows, unchanged (tests/fixtures/n1a-550-home-identify-1221, xz).  Not verified here: the
withdrawal itself and the relief's identifications and sales after it (the game's answers to
those keys are not in the journal), and this visit's row 6 binding of the Light take first while
the pack was overweight (the take of *Identify* then waits for the next Home page).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import gzip
import io
import lzma
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot.home_disposal import HOME_HISTORY_DIR_ENV
from hengbot.model import SV_SCROLL_STAR_IDENTIFY, STORE_HOME, TVAL_SCROLL
from hengbot.policy import staged_prompt_chain_matches
from hengbot.town_arrival_checkpoint import JOURNAL_FILE, POLICY_FILE
from hengbot.town_pack_budget import home_take_fits
from replay_town_arrival import decisions, restore

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-home-identify-1221"
HOME_PAGE_ROW = 22


class N1a550HomeIdentify1221Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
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
        steps = list(decisions(policy, visit, runtime))
        for _record, supply in steps[:HOME_PAGE_ROW]:
            board = supply()
            with contextlib.redirect_stdout(io.StringIO()):
                key = policy.choose_key(board)
            if key:
                policy.confirm_key_posted(key)
                chain = policy.peek_staged_prompt_chain()
                if chain is not None and staged_prompt_chain_matches(chain, key):
                    policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})
        cls.policy = policy
        cls.board = steps[HOME_PAGE_ROW][1]()

    @classmethod
    def tearDownClass(cls):
        cls.holder.cleanup()

    def star_stack(self):
        return next(item for item in self.policy._home_knowledge_items
                    if item.tval == TVAL_SCROLL and item.sval == SV_SCROLL_STAR_IDENTIFY)

    def test_recorded_shape(self):
        board = self.board
        self.assertEqual(board.store.store_type, STORE_HOME)
        self.assertEqual(len(board.inventory), 22)
        self.assertTrue(self.policy._home_is_full(board))
        self.assertEqual(len(self.policy._home_full_identify_targets()), 145)
        self.assertIsNone(self.policy._carried_identification_source(board, full=True))

    def test_home_identify_is_the_backlog_means(self):
        from hengbot import home_identify_backlog
        self.assertEqual(home_identify_backlog.source_available(self.policy, self.board, full=True),
                         "home")

    def test_working_stack_is_a_home_shortage(self):
        star = self.star_stack()
        self.assertEqual(star.count, 99)
        self.assertTrue(self.policy._home_procurement_batch_member(self.board, star))
        self.assertEqual(self.policy._home_take_missing(self.board, star), 20)

    def test_take_fits_the_last_free_slot(self):
        star = self.star_stack()
        self.assertTrue(home_take_fits(self.board, star, 20, policy=self.policy, batch_slots=1))


if __name__ == "__main__":
    unittest.main()


class N1a550HomeIdentifyTownEnd1221Test(unittest.TestCase):
    """Row 28 (turn 15040004, pack 22 of 23): recorded ``town:repetition-depart:recall`` 'zlh'
    with ``<town-end-waived> free_pack_slots_ready cause=top-up-adequate free=1``.  With the Home's
    *Identify* as the backlog's means the town end walks back to the Home with the working stack
    bound (home_identify_backlog ``room_work_key``) instead.  DECLARED: rows 23..27 are replayed
    as recorded although the Light take of row 23 diverged from the recorded approach (the
    recorded journal has no board after the replayed withdrawal)."""

    def test_town_end_makes_room_instead_of_waiving(self):
        with (TemporaryDirectory() as holder,
              mock.patch.dict(os.environ, {HOME_HISTORY_DIR_ENV: holder})):
            visit = Path(holder) / "town-arrival"
            visit.mkdir()
            (visit / POLICY_FILE).write_bytes(
                lzma.decompress((FIXTURE / "policy.pkl.xz").read_bytes()))
            (visit / JOURNAL_FILE).write_bytes(gzip.compress(
                lzma.decompress((FIXTURE / "journal.jsonl.xz").read_bytes())))
            runtime = Path(holder) / "runtime"
            runtime.mkdir()
            policy = restore(visit, runtime)
            steps = list(decisions(policy, visit, runtime))
            for index, (_record, supply) in enumerate(steps[:29]):
                board = supply()
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    key = policy.choose_key(board)
                if index == 28:
                    break
                if key:
                    policy.confirm_key_posted(key)
                    chain = policy.peek_staged_prompt_chain()
                    if chain is not None and staged_prompt_chain_matches(chain, key):
                        policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})
            self.assertEqual(len(board.inventory), 22)
            self.assertNotIn("<town-end-waived>", out.getvalue())
            self.assertEqual(policy.last_reason, "town:home-identify-backlog:travel-home")
            self.assertEqual(policy._home_pending_quantity, 20)
            self.assertIsNotNone(policy._home_pending_item)
