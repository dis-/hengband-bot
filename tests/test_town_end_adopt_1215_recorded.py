"""The town end adopts an open mining set; the General page buys past an unbindable sale (n1-a 550).

Recorded (tests/extract_town_end_adopt_1215_fixture.py, ``town-end-adopt-1215/n1a-550-1621``): n1-a
life-550 (Amberite Chaos Warrior Lv1, 5287 gold) came back from the second run of its 1F mining set
(fundraising ``mine``) and stopped at 2026-12-15 16:21:29 on town:blocked:survival:food_ready
(journal row 10), the stdout's last lines ``<town-end-mining-close> mode=mine`` and the stop.

Why: Rations were 0 of 7; the General store sold them at 4 gold.  On its page (rows 1 and 4) the
surplus-torch sale came first (policy_shop ``_find_light_sale``), but the torch is inscribed
``@v0=g``, a command binding the sale never overwrites, so the sale had no operation and answered
the leave (``shop:sale-inscription-unavailable-leave``) before the page's purchase was asked; the
store was settled as observed without operation.  The set's 1F departure then refused for food
(``fundraising-no-food``), no owner answered, and the town end -- the set open, the food a
mandatory leaf -- closed the set (town_end_mining ``close_unfinishable``) and named the stop.

Now (1) a sale with no operation lets the page's purchase answer (shop_purchase_dispatch
``past_unbindable_sale``), and (2) the town end never closes an open set that can still leave
town: it adopts it as its own 1F cycle (town_end_mining ``adopt``, verdict ``adopt``).

Pins: (a) the record and the replay's fidelity to it; (b) row 1, the General page: the food is
bought (unfixed: the recorded ``ESC`` town-progress-invariant:continue-observed-shop); (c) the stop
board with the page's purchase held to the record: the adoption, the set still open, no stop
(unfixed: the recorded ``('5', STOP)`` with ``<town-end-mining-close>``); (d) the boards after it:
no town:blocked.

DECLARED RECONSTRUCTED: the capture's town-arrival checkpoint restored and every journalled board
decided through the public ``choose_key`` and the live CLI's owner-retirement entrance
(--owner-retired-log-only, as the viewing bots run).  The boards are the captured ones, unmodified.
DECLARED CONSTRUCTED for (c) and (d) only: ``past_unbindable_sale`` is held to its sale key, so
rows 0-9 decide as recorded and the stop board is reached with the live state; (d) decides the
stop board again (the capture ends there).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import base64
import contextlib
import copy
import gzip
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import mock

from hengbot import policy_shop
from hengbot.cli import _handle_owner_retirement
from hengbot.model import STORE_GENERAL
from hengbot.policy import staged_prompt_chain_matches
from hengbot.town_arrival_checkpoint import (
    JOURNAL_FILE, POLICY_FILE, SIDECAR_DIRECTORY, SIDECAR_MANIFEST,
)
from replay_town_arrival import adopt_calibration, decisions, journal, restore

FIXTURE = Path(__file__).with_name("fixtures") / "town-end-adopt-1215" / "n1a-550-1621"
LOG_ONLY = SimpleNamespace(owner_retired_log_only=True, decision_log=None)
STOP = "town:blocked:survival:food_ready"
ADOPT = "town:end-mining-adopt"
GENERAL_ROW = 1
STOP_ROW = 10


class TownEndAdopt550Test(unittest.TestCase):
    def setUp(self):
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.scratch = Path(holder.name)

    def load(self):
        """The arrival policy, the journal rows and their board suppliers."""
        visit = self.scratch / "town-arrival"
        (visit / SIDECAR_DIRECTORY).mkdir(parents=True)
        (visit / POLICY_FILE).write_bytes(lzma.decompress((FIXTURE / "policy.pkl.xz").read_bytes()))
        (visit / JOURNAL_FILE).write_bytes(gzip.compress(
            lzma.decompress((FIXTURE / "journal.jsonl.xz").read_bytes())))
        sidecars = json.loads(lzma.decompress((FIXTURE / "sidecars.json.xz").read_bytes()))
        (visit / SIDECAR_MANIFEST).write_text(
            json.dumps(sidecars["manifest"], ensure_ascii=False), encoding="utf-8")
        for role, data in sidecars["files"].items():
            (visit / SIDECAR_DIRECTORY / role).write_bytes(base64.b64decode(data))
        runtime = self.scratch / "runtime"
        runtime.mkdir()
        policy = restore(visit, runtime)
        adopt_calibration(policy, visit / SIDECAR_DIRECTORY / "_character_calibration_path",
                          runtime)
        return policy, journal(visit), list(decisions(policy, visit, runtime))

    @staticmethod
    def decide(policy, board):
        """One live decision on ``board``: the key, the reason and the stdout."""
        visit_before = copy.copy(policy._store_visit)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            chosen = policy.choose_key(board)
            reason = policy.last_reason
            key = policy.validate_read_key(board, chosen)
            key = _handle_owner_retirement(LOG_ONLY, board, key, policy, visit_before)
        if key:
            policy.confirm_key_posted(key)
            chain = policy.peek_staged_prompt_chain()
            if chain is not None and staged_prompt_chain_matches(chain, key):
                policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})
        return chosen, reason, out.getvalue()

    def replay_as_recorded(self, policy, recorded, steps):
        for row, supply in steps:
            chosen, reason, out = self.decide(policy, supply())
            index = row["row"]
            self.assertEqual((chosen, reason),
                             (recorded[index]["key"], recorded[index]["reason"]), (index, out))

    # (a) ----------------------------------------------------------------------------------
    def test_the_record(self):
        policy, recorded, steps = self.load()
        self.assertEqual(len(recorded), STOP_ROW + 1)
        self.assertEqual((recorded[STOP_ROW]["key"], recorded[STOP_ROW]["reason"]), ("5", STOP))
        self.assertEqual((recorded[GENERAL_ROW]["key"], recorded[GENERAL_ROW]["reason"]),
                         ("\x1b", "town-progress-invariant:continue-observed-shop"))
        self.assertEqual(policy._fundraising_mode, "mine")
        self.replay_as_recorded(policy, recorded, steps[:GENERAL_ROW])
        page = steps[GENERAL_ROW][1]()
        self.assertEqual(page.store.store_type, STORE_GENERAL)
        self.assertEqual(page.player.gold, 5287)
        self.assertTrue(any(item.price == 4 and item.letter == "b" for item in page.store.items))
        self.assertTrue(any("@v0" in item.name for item in page.inventory if item.is_torch))
        self.assertIsNone(policy._find_edible(page))

    # (b) ----------------------------------------------------------------------------------
    def test_the_general_page_buys_the_food(self):
        policy, recorded, steps = self.load()
        self.replay_as_recorded(policy, recorded, steps[:GENERAL_ROW])
        chosen, reason, out = self.decide(policy, steps[GENERAL_ROW][1]())
        # Unfixed: ESC town-progress-invariant:continue-observed-shop (the torch's sale left).
        self.assertTrue(chosen.startswith("pb"), (chosen, reason, out))
        self.assertEqual(reason, "shop:in-store-buy")

    # (c) ----------------------------------------------------------------------------------
    # Constructed part (declared): the shop fix is held off so rows 0-9 replay as recorded and the
    # stop board is reached with the live state of the record; the stop board itself is unmodified.
    def test_the_stop_board_adopts_the_open_set(self):
        policy, recorded, steps = self.load()
        with mock.patch.object(policy_shop, "past_unbindable_sale",
                               lambda _policy, _snapshot, key: key, create=True):
            self.replay_as_recorded(policy, recorded, steps[:STOP_ROW])
            chosen, reason, out = self.decide(policy, steps[STOP_ROW][1]())
        # Unfixed: ('5', STOP) with <town-end-mining-close> mode=mine.
        self.assertEqual(reason, ADOPT, out)
        self.assertNotIn("<town-end-mining-close>", out)
        self.assertIn("<town-end-mining-adopt> mode=mine", out)
        self.assertEqual(policy._fundraising_mode, "mine")
        self.assertIsNone(policy._town_blocked_reason)

    # (d) ----------------------------------------------------------------------------------
    def test_the_adopted_set_is_taken_up(self):
        policy, recorded, steps = self.load()
        with mock.patch.object(policy_shop, "past_unbindable_sale",
                               lambda _policy, _snapshot, key: key, create=True):
            self.replay_as_recorded(policy, recorded, steps[:STOP_ROW])
            board = steps[STOP_ROW][1]()
            rows = [self.decide(policy, board) for _ in range(4)]
        reasons = [reason for _chosen, reason, _out in rows]
        self.assertEqual(reasons[0], ADOPT)
        self.assertFalse([r for r in reasons if (r or "").startswith("town:blocked")], reasons)
        self.assertIn(policy._fundraising_mode, {"prepare", "mine", "scavenge"}, reasons)


if __name__ == "__main__":
    unittest.main()
