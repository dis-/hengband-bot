"""A continuation page's emitted purchase is checked against the selector's answer before the
emission binds it, and a required page operation the entry cannot compose is dropped for the visit,
not a stop (n1-b life-424, MAINTAINABILITY.md 2-3).

Recorded (tests/extract_n1b_424_required_uncomposable_1129_fixture.py,
``n1b-424-required-uncomposable-1129``): the town-arrival checkpoint of 2026-11-29 16:58:02
(Klackon Magic-Eater CL1, build bot-bcca557e7, arrival turn 10243), 4 rows.  Row 1 bought a
Shovel (93), row 2 four flasks of oil (4 each).  On row 3, the same General Store entry's third
page (gold 156, pack 10 slots: rations 4 of the 5 the departure wants, 1 shovel of the digger
target 2), the in-store selection named the departure-blocking ration (row a, 1) and ``_shop``
emitted the ordinary order's second shovel (row j, 1, 93 gold).  The emitted-row check then read
the ordinary selector *after* ``_shop`` had bound the shovel's purchase: the bound unit counts as
carried, so the pure selector no longer wanted it (None), the check failed, and the unfinished
ration stopped the visit: town:blocked:shop-required-operation-uncomposable (cause
selection-emission-mismatch).  The same replay on 70f8cc06d8^ (2026-11-28 04:46) stops the same
way: the defect is older than the 2026-11-28/29 changes.

The fix: the ordinary answer is read before ``_shop`` binds (and its own purchase watch is no
old-path operation); a required page operation that still cannot be composed is dropped for the
visit (``_drop_required_page_operation``): the entry leaves and the shop is settled until the
game shows a different state.

Rows 0-2 replay through the public ``choose_key`` posting the recorded key (they reproduce).
DECLARED CONSTRUCTED: the shovel purchase's reply (row-3 page with a second shovel and the gold
less 93), and the forced mismatch of the drop test (``_in_store_emit`` returning None).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot.latch_onset_capture import checkpoint_bytes, restore_checkpoint_bytes
from hengbot.model import STORE_GENERAL
from hengbot.policy import HengbotPolicy, staged_prompt_chain_matches
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-424-required-uncomposable-1129"
STOP_ROW = 3
STOP = ("\x1b", "town:blocked:shop-required-operation-uncomposable")
SHOVEL = ("pj1\r\r", "shop:in-store-buy")
SHOVEL_PRICE = 93


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def decide(policy, board):
    with contextlib.redirect_stdout(io.StringIO()) as out:
        key = policy.choose_key(board)
    return key, policy.last_reason, out.getvalue()


class RequiredUncomposable424RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = TemporaryDirectory()
        policy, cls.journal, steps = load(FIXTURE, Path(cls.scratch.name))
        cls.decided = []
        for row, (recorded, supply) in enumerate(steps):
            board = supply()
            if row == STOP_ROW:
                cls.page, cls.checkpoint = board, checkpoint_bytes(policy)
                break
            key, reason, _ = decide(policy, board)
            cls.decided.append((key, reason))
            post(policy, recorded["key"])

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def recorded(self, row):
        return self.journal[row]["key"], self.journal[row]["reason"]

    def restored(self):
        return restore_checkpoint_bytes(HengbotPolicy, self.checkpoint)

    def test_the_replay_follows_the_record_to_the_stop(self):
        self.assertEqual(self.recorded(STOP_ROW), STOP)
        self.assertEqual(self.decided, [self.recorded(row) for row in range(STOP_ROW)])
        self.assertEqual(self.page.store.store_type, STORE_GENERAL)
        self.assertEqual(self.page.player.gold, 156)

    def test_the_emitted_shovel_is_verified_and_bought(self):
        policy = self.restored()
        key, reason, _ = decide(policy, self.page)
        self.assertEqual((key, reason), SHOVEL)
        self.assertFalse(reason.startswith("town:blocked"))

    def test_after_the_shovel_the_entry_ends_without_a_stop(self):
        policy = self.restored()
        key, _reason, _ = decide(policy, self.page)
        post(policy, key)
        stack = next(item for item in self.page.inventory if item.slot == "j")
        page = replace(self.page, turn=self.page.turn + 3,
                       inventory=tuple(replace(item, count=item.count + 1) if item is stack
                                       else item for item in self.page.inventory),
                       player=replace(self.page.player,
                                      gold=self.page.player.gold - SHOVEL_PRICE))
        key, reason, _ = decide(policy, page)
        self.assertTrue(key, reason)
        self.assertFalse(reason.startswith("town:blocked"), reason)

    def test_an_uncomposable_required_operation_is_dropped_not_stopped(self):
        policy = self.restored()
        with mock.patch.object(HengbotPolicy, "_in_store_emit", lambda *_a, **_k: None):
            key, reason, out = decide(policy, self.page)
        self.assertEqual((key, reason), ("\x1b", "shop:in-store-done"))
        record = policy._shop_selector_diagnostics["required-page-continuation"]
        self.assertEqual((record["cause"], record["row"], record.get("dropped")),
                         ("selection-emission-mismatch", "a", True))
        self.assertIn("<required-operation-dropped> store=0", out)
        self.assertIn(STORE_GENERAL, policy._town_store_attempted)


if __name__ == "__main__":
    unittest.main()
