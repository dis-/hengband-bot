"""The bound *Identify* working stack is withdrawn at the Home entrance and kept (2026-12-22).

Recorded (jsonlog/town-arrival 20261222-075501.762846908-turn15619571, the 07:55:01 visit of n1-a
life-550 in the Outpost, build ff5473c1a): the Home held 240 of 240 stacks (144 pieces owing
*Identify*) and *Identify* in three rows of one kind (99, 99, 17); the pack carried 22 of 23
stacks and no *Identify*.  The town end bound the working stack and walked back to the Home
(``town:home-identify-backlog:travel-home``, row 21), the Home page left (row 22), and on the
entrance (row 23) the take's composer resolved the bound kind to the row of 17, which
home_identify_backlog ``home_missing`` refused (it matched the first row by identity only); the
take was refused as an ordinary one against the pack reserve and the visit departed with one
free slot (``town:repetition-depart:recall``, row 24), "pack-full" again 13 game turns of dive
later.

Pin: replaying journal rows 0..22 of ONE restored policy (soak CLI flags as
test_n1a_550_home_identify_take_1222_recorded) reproduces the recorded keys; on row 23 the
entrance composes the Home take of *Identify* (``home:atomic-withdraw``; main:
``town:entrance-step-off:town:end-step-off``).  On row 24's recorded board with the taken stack in
the pack, the visit departs as committed and the retention keeps the 17 for the backlog.

DECLARED hand-given values: the board after the take is row 24's recorded board with its
``*解呪*の巻物`` row (slot letter kept) replaced by the 17 *Identify* scrolls the take moved
(the game's board after the take was not recorded: the live take never happened).
Fixture: the checkpoint's policy.pkl, its first 25 journal rows and the arrival's calibration
sidecar, unchanged (tests/fixtures/n1a-550-packfull-live3-1222, xz).
Not verified here: the *Identify* read (the committed repetition departure comes first; the next
visit carries the means), the sale or put-back, and the following departures' free slots.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import gzip
import io
import lzma
import os
import unittest
from unittest import mock
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import item_fate, item_need, pack_full_room
from hengbot.home_disposal import HOME_HISTORY_DIR_ENV
from hengbot.model import SV_SCROLL_STAR_IDENTIFY, TVAL_SCROLL
from hengbot.policy import staged_prompt_chain_matches
from hengbot.runtime_paths import RUNTIME_DIR_ENV
from hengbot.town_arrival_checkpoint import JOURNAL_FILE, POLICY_FILE
from replay_town_arrival import adopt_calibration, cli_driver, decisions, restore
from test_n1b_472_pack_full_churn_1227_recorded import unbought

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-packfull-live3-1222"
TAKE_ROW = 23
AFTER_ROW = 24
TAKEN = 17


class N1a550PackfullLive31222Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the board after the take (module docstring)
        # Since 2026-12-25 the full Home sells its unused torches (item_fate ``unused-torch``) and
        # the finished quest 34's tagged pieces (item_need ``_quest_over``), and takes one out first;
        # held off: this test pins the *Identify* take.
        for owner, rule in ((item_fate, "_unused_torch"), (item_need, "_quest_over")):
            held = mock.patch.object(owner, rule, lambda *args: False)
            held.start()
            cls.addClassCleanup(held.stop)
        holder = TemporaryDirectory()
        cls.holder = holder
        # Its own runtime and Home history files: a suite process may hold a longer history from
        # another restored visit, which refuses to shrink (home_disposal ``_save_history``).
        paths = mock.patch.dict(os.environ, {RUNTIME_DIR_ENV: holder.name,
                                             HOME_HISTORY_DIR_ENV: holder.name})
        paths.start()
        cls.addClassCleanup(paths.stop)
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
        cls.take = cls.read = None
        # The sales of the dive-ending shape (pack_full_room, 2026-12-22) are held off: this test
        # pins the take of the bound stack; the same visit's sale is pinned in
        # tests/test_n1a_550_packfull_all_visits_1222_recorded.py (visit 0755a).
        shape = mock.patch.object(pack_full_room, "armed", lambda *args: False)
        shape.start()
        cls.addClassCleanup(shape.stop)
        # Since 2026-12-27 the drained experience's Restore Life Levels is bought without the pack
        # reserve's room (town_pack_budget ``drunk_at_once_purchase``): the Temple trip is held off.
        cls.enterClassContext(unbought())
        for index, (record, supply) in enumerate(decisions(policy, visit, runtime)):
            board = supply()
            if index == AFTER_ROW:
                inventory = tuple(
                    replace(item, name="*鑑定*の巻物", count=TAKEN, tval=TVAL_SCROLL,
                            sval=SV_SCROLL_STAR_IDENTIFY, aware=True, known=True,
                            fully_known=True)
                    if item.name.startswith("*解呪*") else item
                    for item in board.inventory)
                board = replace(board, inventory=inventory)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                chosen = policy.choose_key(board)
                key = driver(policy, board, chosen)
            if index == TAKE_ROW:
                cls.take = (chosen, policy.last_reason)
            if index == AFTER_ROW:
                cls.read = (chosen, policy.last_reason)
                cls.after = board
                break
            if index < TAKE_ROW and chosen != record["key"]:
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

    def test_recorded_rows_replay(self):
        self.assertEqual(self.mismatches, [])

    def test_entrance_withdraws_the_identify_stack(self):
        key, reason = self.take
        # main: town:entrance-step-off:town:end-step-off ('3'), no take.
        self.assertEqual(reason, "home:atomic-withdraw")
        self.assertIn(f"{TAKEN}\r", key)

    def test_the_carried_identify_is_kept_for_the_backlog(self):
        # The board after the take departs (the visit's committed repetition departure,
        # town:repetition-depart:recall): the read waits for the next visit, which carries the
        # stack (the retention keeps it while the backlog lasts).
        _key, reason = self.read
        self.assertEqual(reason, "town:repetition-depart:recall")
        from hengbot import home_identify_backlog
        stack = next(item for item in self.after.inventory
                     if home_identify_backlog.is_star_identify(item))
        self.assertEqual(home_identify_backlog.retained_count(self.policy, self.after, stack), TAKEN)


if __name__ == "__main__":
    unittest.main()
