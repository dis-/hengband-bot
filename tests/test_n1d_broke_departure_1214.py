"""The board that opens the departure shortage's mining set yields it, no stop (n1-d life-010, 1214).

Recorded (tests/extract_n1d_broke_departure_1214_fixture.py, ``n1d-broke-departure-1214``): n1-d
life-010 (Zombie Magic-Eater Lv34, build bot-37d42c1b4) restarted in the Outpost at 2026-12-14
14:02:52 with Word of Recall 2 of the departure's 11 (the stock target 10 from 21F plus the read,
policy ``_recall_target``; the Castle climb the unsafe-recall fallback chose is entered by Recall,
dive_floor).  The visit bought one item at the Alchemist (-> 18 gold), found the Temple's and the
Black market's shelves of no use (``shop:observe-and-leave``) and stopped at 14:03:04 on
town:blocked:survival:recall_departure_ready (decision 31), the stdout's last lines
``<restock-unwaitable> recall adequate=False purchase_after_wait=False gold=18``,
``<town-end-mining-close> mode=prepare``.

Why: on that board the objectives layer's recall-shortage rung (ladder_objectives
``recall_shortage_key``) opened the departure shortage's mining set (``_start_fundraising``,
fundraising_route DEPARTURE_SHORTAGE: mode "prepare", the kit secured), asked ``_fundraising_key``
(which steps only a "mine" or "scavenge" set) and fell on to the recall restock in the same
decision.  Nothing there could be bought (restock_wait ``unwaitable_key``), so the town end answered
with the set just opened: the verdict read it as an open set it could not finish, closed it
(town_end_mining ``close_unfinishable``, which also forbids another set this visit) and, the recall
a mandatory leaf below its adequacy line, named the stop.  Now the opening board yields to the town
owners (``fundraise:departure-shortage-mining``), as the town end's own cycle does
(town_end_mining ``start``); a later board promotes the secured kit to "mine" (policy_town
``_town_special_key``) and walks to the entrance.

Pins: (a) the recording; (b) the stop board's decision: the yield with the set open, not the stop
(unfixed: the recorded ``('5', STOP)`` with the recorded stdout); (c) the boards after it: the set
promoted to "mine" and the walk to the entrance, no town:blocked.

DECLARED RECONSTRUCTED: a fresh production policy (the restarted process read its runtime files,
which the capture does not hold) with the capture checkpoint's Magic-Eater staff record, every
recorded knowledge line consumed first, primed on the Alchemist's page; the three recorded store
pages (the Alchemist's after the buy, the Temple, the Black market) are decided, each left with
the recorded ESC (the Alchemist's under ``shop:observe-and-leave`` where the record has
``shop:in-store-done``: the buy itself is not replayed), then the stop board.  DECLARED CONSTRUCTED: the Home is marked
attempted before each stop-board decision (``_set_town_store_attempted``): the recorded visit
walked to the Home (decisions 5-6) before the restart's replay window, and without it the fresh
policy walks there again.  The boards after the stop board are the stop board again (the capture
ends there).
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

from hengbot import ladder_objectives
from hengbot.cli import _consume_response_sequence
from hengbot.me_staff_sequence import MeStaffSequence
from hengbot.model import STORE_HOME, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy import staged_prompt_chain_matches
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1d-broke-departure-1214"
STOP = "town:blocked:survival:recall_departure_ready"
BOARDS = ("player_turn", "store")
STORE_PAGES = (32, 36, 40)   # response lines: the Alchemist after the buy, the Temple, the Black market
STOP_BOARD = 42              # the response line decision 31 was taken on


def _xz(name):
    return json.loads(lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8"))


RESPONSES = _xz("responses.json.xz")
DECISIONS = _xz("decisions.json.xz")
STAFF = _xz("staff-record.json.xz")
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")


class BrokeDepartureTest(unittest.TestCase):
    def policy(self):
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        scratch = Path(holder.name)
        policy = _policy(scratch, dict(MONRACE))
        policy._in_store_ops_enabled = True
        policy._me_staff_sequence = MeStaffSequence(
            absorbed=dict(STAFF["absorbed"]), powers_read=True, stage=STAFF["stage"])
        first = self.board(STORE_PAGES[0])
        policy.prime(first)
        for raw in RESPONSES:
            if raw.get("type") not in BOARDS:
                with contextlib.redirect_stdout(io.StringIO()):
                    _consume_response_sequence(
                        [json.dumps(raw, ensure_ascii=False) + "\n"], policy, lambda _key: True,
                        MONRACE, parse_snapshots=False, knowledge_ledger_path=scratch / "k.jsonl")
        # The restarted process had read its skill list and Magic-Eater lists (decisions 0-3)
        # before the replayed window.
        policy._skill_exp_cache = (0, 0, first.player.level, policy._town_visit_epoch)
        policy._me_power_resume_reads = False
        return policy

    @staticmethod
    def board(line):
        return parse_snapshot(copy.deepcopy(RESPONSES[line]), MONRACE)

    def decide(self, policy, line):
        if line == STOP_BOARD:
            policy._set_town_store_attempted(
                STORE_HOME, RESPONSES[line]["turn"], "constructed", if_absent=True)
        board = policy.with_known_skill_exp(self.board(line))
        policy.observe_store_screen(board.store is not None)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            key = policy.choose_key(board)
        if key:
            policy.confirm_key_posted(key)
            chain = policy.peek_staged_prompt_chain()
            if chain is not None and staged_prompt_chain_matches(chain, key):
                policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})
        return key, policy.last_reason, out.getvalue()

    def to_stop_board(self):
        policy = self.policy()
        pages = [self.decide(policy, line)[0] for line in STORE_PAGES]
        self.assertEqual(pages, ["\x1b"] * 3)  # each page left, as recorded
        return policy, self.decide(policy, STOP_BOARD)

    # (a) ----------------------------------------------------------------------------------
    def test_the_record(self):
        self.assertEqual([row["sequence"] for row in DECISIONS], list(range(32)))
        self.assertEqual((DECISIONS[-1]["key"], DECISIONS[-1]["reason"]), ("5", STOP))
        self.assertEqual(DECISIONS[-1]["turn"], RESPONSES[STOP_BOARD]["turn"])
        self.assertEqual([row["reason"] for row in DECISIONS if row["turn"] in {
            RESPONSES[line]["turn"] for line in STORE_PAGES}][-3:],
            ["shop:in-store-done", "shop:observe-and-leave", "shop:observe-and-leave"])
        self.assertEqual(STAFF["stdout_tail"][:2], [
            "<restock-unwaitable> recall adequate=False purchase_after_wait=False gold=18",
            "<town-end-mining-close> mode=prepare"])
        policy = self.policy()
        stop = self.board(STOP_BOARD)
        self.assertTrue(stop.in_town)
        self.assertEqual(stop.player.gold, 18)
        recall = policy._supply_ledger(stop, policy._planned_depth())["recall"]
        self.assertEqual((recall.count, recall.required_departure), (2, 11))
        self.assertFalse(policy._recall_adequate(stop))

    # (b) ----------------------------------------------------------------------------------
    def test_the_stop_board_yields_the_opened_set(self):
        policy, (key, reason, out) = self.to_stop_board()
        # Unfixed: ('5', STOP), the stdout the recorded <restock-unwaitable> and
        # <town-end-mining-close> mode=prepare.
        self.assertEqual((key, reason), ("5", ladder_objectives.DEPARTURE_SHORTAGE_MINING), out)
        self.assertNotIn("<town-end-mining-close>", out)
        self.assertEqual(policy._fundraising_mode, "prepare")
        self.assertIsNone(policy._town_blocked_reason)

    # (c) ----------------------------------------------------------------------------------
    def test_the_set_is_then_mined(self):
        policy, _decided = self.to_stop_board()
        after = [self.decide(policy, STOP_BOARD)[:2] for _ in range(2)]
        self.assertFalse([row for row in after if (row[1] or "").startswith("town:blocked")], after)
        self.assertEqual(after[-1], ("\x1b`n>.", "town:travel-entrance"), after)
        self.assertEqual(policy._fundraising_mode, "mine")
        self.assertIsNone(policy._town_blocked_reason)


if __name__ == "__main__":
    unittest.main()
