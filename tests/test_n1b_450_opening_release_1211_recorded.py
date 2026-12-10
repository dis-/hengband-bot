"""The Magic-Eater's opening goes on after the Q34 -> kit -> Q1 route releases it (n1-b life-450,
2026-12-10; supervisor 2026-12-11 under the owner's 2026-11-26 / 12-02 delegation, owner 2026-12-11
「n1-b開始直後のルーティーンについて…守られていないものが多くあるが意図的なものかバグか検証」).

n1-b life-450 (Mindflayer Magic-Eater, the 2026-12-10 template: CL1 HP 31) did Q34 at CL7 and was
released from the route short of Q1 (HP 88 against the class-16 floor 96 at 22:17:28; the
22:46:40 checkpoint holds the release as ``supplier-route-unavailable:quest-throwing-items``).
Q1 stayed approved and untaken until the life's end (01:36).

(a) Cause: ``_opening_q1_torches_reserved`` held the twenty Q1 torches only while the route owned the
town (``_opening_q1_active``, which a released route answers False), so from 22:17:44 the ordinary
ranged rung threw them at 7F-10F monsters (``ranged:throw-torch``, 20 -> 0 by CL10).  They were
never bought back: every town board of 22:20-22:46 listed "Quest throwing torches 0/20" (the
supply gate admitted Q1), but the purchase did not fit the weight (the pack 92.3-99.6 lb of
100.0 lb at STR 13 on the 22:20-22:22 boards; 19 torches are 57 lb: ``_store_purchase_fits_pack``
False in the 22:46 visit).  Fix: the torches are Q1's while Q1 is pending
(``_opening_q1_pending``: Q34 done, Q1 approved and untaken or taken), released or not.

(b) Cause: ``me_staff_sequence.applies`` waited for the Q1 reward, so the owner's staff sequence
(2026-10-30/31: one Identify and one Treasure Detection staff, rumour, Morivant, maximum recharge,
absorb; stage 2; no second Identify staff) never started: no absorption, no recharge, and six Staffs
of Identify bought by tail:identify-staff.  Fix: a released route starts it, as a skipped Q1 does,
and 「2本目は買わない」 holds from then.

Recorded: the boards of the four ``ranged:throw-torch`` decisions after the Q34 reward
(tests/extract_n1b_450_opening_release_1211_fixture.py), decided by the life's own policy of its
22:46:40 town-arrival checkpoint (tests/fixtures/n1b-450-overweight-recall-1210; the earliest saved
policy after the release, with the same quest state: Q34 finished, Q1 untaken and approved, the
route released).  Three of them are decided as recorded before the fix (turn 572266's recorded
``vn4`` is answered by a device there, the checkpoint's device list being later); the fourth is kept
for the board count only.

Revert proofs: with ``_opening_q1_pending`` read as the route's ownership the boards throw again;
with ``applies`` read as before (Q1 rewarded only) the sequence does not start.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import me_staff_sequence
from hengbot.model import SV_STAFF_IDENTIFY, TVAL_STAFF, parse_snapshot
from hengbot.policy import HengbotPolicy
from hengbot.policy_constants import QUEST_STATUS_FINISHED, QUEST_STATUS_UNTAKEN
from hengbot.policy_opening import OPENING_Q1_RELEASED
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import TownVisit, UnknownKey, post

FIXTURES = Path(__file__).with_name("fixtures")
POLICY_FIXTURE = FIXTURES / "n1b-450-overweight-recall-1210"
BOARDS = FIXTURES / "n1b-450-opening-release-1211" / "throw-torch-boards.jsonl.xz"
RELEASED = "supplier-route-unavailable:quest-throwing-items"
THROW = "ranged:throw-torch"
# turn -> the recorded key of the throw (bot-decisions.jsonl.1)
RECORDED_THROWS = {572217: "vn6", 572870: "vn6", 574523: "vn8"}
# The periodic power-list reads the checkpoint's policy asks first on a dungeon board.
PERIODIC = "periodic:"
Q1_TORCHES = 20


def pre_1211_staff_sequence_applies(policy, snapshot):
    """``me_staff_sequence.applies`` before 2026-12-11: the Q1 reward (or a skipped Q1) only."""
    from hengbot.magic_eater_devices import PLAYER_CLASS_MAGIC_EATER
    from hengbot.policy_constants import QUEST_STATUS_REWARDED
    if snapshot.player.class_id != PLAYER_CLASS_MAGIC_EATER or not snapshot.quests:
        return False
    if policy.fixed_quest_skipped(1):
        return True
    q1 = policy._known_fixed_quests(snapshot).get(1)
    return q1 is not None and q1.status in {QUEST_STATUS_REWARDED, QUEST_STATUS_FINISHED}


class OpeningRelease450Test(unittest.TestCase):
    def setUp(self):
        self._tmp = TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.lines = lzma.decompress(BOARDS.read_bytes()).decode("utf-8").splitlines()
        self.loads = 0

    def policy(self):
        self.loads += 1
        policy, _journal, steps = load(POLICY_FIXTURE, self.root / str(self.loads))
        policy._home_disposal.history_path.unlink(missing_ok=True)
        self.addCleanup(policy._home_disposal.history_path.unlink, missing_ok=True)
        return policy, steps

    def decide(self, line):
        """The first decision past the periodic power-list reads, on a fresh checkpoint policy."""
        policy, _steps = self.policy()
        for _ in range(8):
            board = parse_snapshot(json.loads(line), policy._monrace_knowledge)
            key = policy.choose_key(board)
            if not policy.last_reason.startswith(PERIODIC):
                return policy, board, key
            policy.confirm_key_posted(key)
        self.fail("only periodic decisions")

    def throw_boards(self):
        rows = [(json.loads(line)["turn"], line) for line in self.lines]
        self.assertEqual(len(rows), 4)
        return [(turn, line) for turn, line in rows if turn in RECORDED_THROWS]

    def test_the_route_state_of_the_boards(self):
        policy, steps = self.policy()
        board = steps[0][1]()
        self.assertEqual(getattr(policy, OPENING_Q1_RELEASED), RELEASED)
        quests = policy._known_fixed_quests(board)
        self.assertEqual((quests[34].status, quests[1].status), (QUEST_STATUS_FINISHED, QUEST_STATUS_UNTAKEN))
        self.assertIsNotNone(policy.approved_quest_strategy(1))
        self.assertFalse(policy._opening_q1_active(board))
        self.assertTrue(policy._opening_q1_pending(board))

    def test_released_q1_torches_are_not_thrown(self):
        for turn, line in self.throw_boards():
            with self.subTest(turn=turn):
                policy, board, key = self.decide(line)
                self.assertLessEqual(policy._count_throwing_torches(board), Q1_TORCHES)
                self.assertTrue(policy._opening_q1_torches_reserved(board))
                self.assertNotEqual(policy.last_reason, THROW)
                self.assertFalse(key.startswith("v"), key)

    def test_revert_throws_as_recorded(self):
        with mock.patch.object(HengbotPolicy, "_opening_q1_pending", HengbotPolicy._opening_q1_active):
            for turn, line in self.throw_boards():
                with self.subTest(turn=turn):
                    policy, _board, key = self.decide(line)
                    self.assertEqual((key, policy.last_reason), (RECORDED_THROWS[turn], THROW))

    def test_released_route_starts_the_staff_sequence(self):
        policy, steps = self.policy()
        board = steps[0][1]()
        self.assertTrue(me_staff_sequence.applies(policy, board))
        # 「2本目は買わない」: the carried Staff of Identify's kind is no purchase from now on.
        staff = next(item for item in board.inventory
                     if item.tval == TVAL_STAFF and item.sval == SV_STAFF_IDENTIFY)
        self.assertTrue(me_staff_sequence.purchase_excluded(policy, board, staff))
        reasons = self.visit_reasons(policy, steps)
        self.assertTrue(any(reason.startswith("me-staff:") for reason in reasons), reasons)

    def test_revert_waits_for_the_q1_reward(self):
        with mock.patch.object(me_staff_sequence, "applies", pre_1211_staff_sequence_applies):
            policy, steps = self.policy()
            board = steps[0][1]()
            self.assertFalse(me_staff_sequence.applies(policy, board))
            staff = next(item for item in board.inventory
                         if item.tval == TVAL_STAFF and item.sval == SV_STAFF_IDENTIFY)
            self.assertFalse(me_staff_sequence.purchase_excluded(policy, board, staff))
            reasons = self.visit_reasons(policy, steps)
            self.assertFalse(any(reason.startswith("me-staff:") for reason in reasons), reasons)

    def visit_reasons(self, policy, steps, limit=40):
        """The 22:46:40 visit simulated from its arrival board (tests/support/town_visit_sim, as
        tests/test_n1b_450_overweight_recall_1210_recorded.py does), up to the first me-staff
        decision, a departure, or a key the simulation cannot answer."""
        driver = cli_driver(self.root / "driver")
        policy._in_store_ops_enabled = True
        _row, supply = steps[0]
        board = supply()
        driver.visit_before = copy.copy(policy._store_visit)
        with contextlib.redirect_stdout(io.StringIO()):
            key = driver(policy, board, policy.choose_key(board))
        post(policy, key)
        pages = json.loads(lzma.decompress((POLICY_FIXTURE / "boards.json.xz").read_bytes()))
        knowledge = pages["knowledge"]
        journal = lzma.decompress((POLICY_FIXTURE / "journal.jsonl.xz").read_bytes()).splitlines()
        town = TownVisit(policy, json.loads(json.loads(journal[1])["line"]), pages=pages["pages"],
                         shelf=knowledge["knowledge"]["items"], home_answer=knowledge, driver=driver,
                         scratch=self.root, sale_price=lambda item: item.get("price", 0) or 0)
        reasons = []
        with contextlib.redirect_stdout(io.StringIO()):
            for _ in range(limit):
                _last, key = town.decide()
                reasons.append(policy.last_reason)
                if policy.last_reason.startswith(("me-staff:", "town:blocked:", "town:recall-to-",
                                                  "town:repetition-depart:", "town:depart")):
                    break
                try:
                    following = town.reply(key)
                except UnknownKey:
                    break
                post(policy, key)
                town.raw = following
                if key.startswith("~9"):
                    town.consume_home_answer()
        return reasons

if __name__ == "__main__":
    unittest.main()
