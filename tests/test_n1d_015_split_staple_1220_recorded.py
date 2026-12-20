"""The finale's split Wands of Wonder are all the staple food (n1-d life-015, 2026-12-20 23:37:44,
town:blocked:survival:food_ready).

n1-d life-015 (Zombie Magic-Eater Lv50, 266,412 gold, build bot-aff89baa7) came home from the
dungeon in the 99F/100F preparation.  The finale's food step (finale_prep ``_food_key``, owner
2026-11-21 「謎の魔法棒を銘を分けて3本持って食料とする」) had split its staple into two inscribed
Wands of Wonder, 19 charges each (@E1, @E2).  The food count (magic_eater_devices
``staple_charges``) read only the most charged stack, 19, against the departure's 21 (one dive's
15 and the Zul trip's extra), so the supply ledger named "Device charges for food 19/21"; the Magic
shop and the Black Market had no Wand of Wonder, the Tower's recharge is asked only below 15
(``staple_needs_recharge``), and the town end stopped on the survival leaf.  The pack held 38
charges: the shortage was a misread, not a stock-out.

Fix: ``staple_charges`` sums every carried staple stack (a stack's pval is already its total), so
the split wands count as the one stack they were.

Recorded (tests/extract_n1d_015_split_staple_1220_fixture.py, ``n1d-015-split-staple-1220``): the
capture's 73 boards (the last dungeon boards, the recall, the town visit), driven in order through
the public ``choose_key`` of ONE production policy, each decided key posted.

DECLARED RECONSTRUCTED: the policy is a fresh production policy primed on the first recorded board
with the ~f skill values set at their maximum (not recorded) and the stop's absorbed powers (policy-state.json ``_me_staff_sequence.absorbed``; the power
lists are no state line).  The visit's Home knowledge, finale phase and supplier pages are what
the replay itself observes.  ``test_the_visit_and_the_wait`` then feeds the stop board again
WAIT_BOARDS times (no later board was recorded): the boards the bot would read while nothing
changes, to show the decision does not loop back to the stop.
"""
import copy
import io
import json
import lzma
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import me_staff_sequence
from hengbot.cli import NON_BOARD_SNAPSHOT_TYPES, _dispatch_response_lines
from hengbot.magic_eater_devices import staple_charges
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy import staged_prompt_chain_matches
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1d-015-split-staple-1220"
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
CASE = json.loads(lzma.decompress((FIXTURE / "case.json.xz").read_bytes()).decode("utf-8", "surrogateescape"))
STOP_REASON = "town:blocked:survival:food_ready"
WAIT_BOARDS = 6


def _board(raw):
    return parse_snapshot(copy.deepcopy(raw), MONRACE)


def _post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


class N1d015SplitStaple1220Test(unittest.TestCase):
    def fresh(self):
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        policy = _policy(Path(holder.name), dict(MONRACE))
        with redirect_stdout(io.StringIO()):
            policy.prime(_board(CASE["boards"][0]))
        me_staff_sequence.state(policy).absorbed = dict(CASE["absorbed"])
        # DECLARED: the ~f skill list the live process had read is no recorded line; 0 at their
        # maximum, so the replay does not ask for it (the boards carry no reply).
        policy._skill_exp_cache = (0, 0, CASE["boards"][0]["player"]["level"],
                                   policy._town_visit_epoch)
        policy._skill_exp_at_max = (True, True)
        return policy

    def drive(self, policy, raws):
        """Each row as the soak CLI takes it: a requested menu response (the Home list, the
        character sheet) through the CLI's response consumer, a board through ``choose_key``."""
        ledger = TemporaryDirectory()
        self.addCleanup(ledger.cleanup)
        reasons = []
        for raw in raws:
            _dispatch_response_lines([json.dumps(raw)], policy, lambda *_: None, decoded_lines=[raw],
                                     knowledge_ledger_path=Path(ledger.name) / "knowledge.jsonl")
            if raw.get("type") in NON_BOARD_SNAPSHOT_TYPES:
                continue
            board = _board(raw)
            with redirect_stdout(io.StringIO()):
                key = policy.choose_key(board)
            reasons.append((raw["turn"], policy.last_reason, key))
            _post(policy, key)
        return reasons

    def test_record(self):
        self.assertEqual(CASE["decisions"][-1][2], STOP_REASON)
        stop = _board(CASE["boards"][-1])
        wands = [item for item in stop.inventory if item.tval == 65 and item.sval == 24]
        self.assertEqual(sorted((item.inscription, item.charges) for item in wands),
                         [("@E1", 19), ("@E2", 19)])
        policy = self.fresh()
        # Before: 19 (the most charged stack only), the ledger's "Device charges for food 19/21".
        self.assertEqual(staple_charges(stop), 38)
        food = policy._supply_ledger(stop, policy._planned_depth())["food"]
        self.assertGreaterEqual(food.count, food.required_departure)

    def test_the_visit_and_the_wait(self):
        policy = self.fresh()
        visit = self.drive(policy, CASE["boards"])
        stop = _board(CASE["boards"][-1])
        # The capture holds no town-arrival checkpoint: the fresh policy's visit differs from the
        # live one after the recall (no finale phase, no Home record at arrival), so what is pinned
        # is the departure's food question on the stop board, asked by the same instance.
        food = policy._supply_ledger(stop, policy._planned_depth())["food"]
        # The live ledger read "Device charges for food 19/21".  The replayed instance's target
        # differs (41: its own Zul trip record, not the live one), so the count is what is pinned
        # here; test_record asks the target on the stop board.
        self.assertEqual(food.count, 38, (food.count, food.required_departure))
        wait = self.drive(policy, [CASE["boards"][-1]] * WAIT_BOARDS)
        # Before: the food leaf failed (19 of 21) and the live stop named it.
        self.assertEqual([row for row in visit + wait if row[1] == STOP_REASON], [])
        self.assertTrue(all(key for _turn, _reason, key in wait))


if __name__ == "__main__":
    unittest.main()
