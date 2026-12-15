"""The poverty set turns to the 1F scavenge without a Home it has no errand at (n1-a 548, 1215).

Recorded (tests/extract_n1a_deaths_1215_fixture.py ``town548``, ``n1a-deaths-1215-town548``):
n1-a life-548 (Amberite Chaos Warrior, a new character, Lv1, build a83b0a9e6) stopped on its first
town visit at 2026-12-15 14:12:44 on town:blocked:survival:recall_departure_ready (decision 24,
turn 862; the stdout's last lines ``<keep-running> hard_stop cause=top-up-adequate`` and
``<town-end-mining-close> mode=prepare``).  life-549 stopped the same way at turn 820.

The record: decisions 6-9 bought at the General store (266 -> 202 gold), decision 10 opened the
poverty mining set (fundraising ``prepare``, fundraising_route POVERTY: under the start gold),
11-14 bought at the store 0 again (202 -> 6 gold), 15-22 observed the stores 5, 4, 6 and 3 and
left, 23 stepped off the entrance (town:end-step-off) and 24 stopped.  Treasure Detection was 0
of the set's 5 and 6 gold bought none: from turn 417 the 1F scavenge was open (policy_fundraising
``_scavenge_allowed``).  The set's settlement (policy_town ``_town_terminal_transitions``) waited
for a Home attempt; the plan held no Home stop (the Home of a new character holds nothing), the
town end found the set open, closed it (town_end_mining ``close_unfinishable``), forbade any
other set this visit and named the stop.  Now a Home whose current knowledge holds no Treasure
Detection counts as tried: the set settles into the scavenge and the visit walks to the entrance.

Not a regression of 611ebbac86: that commit only yields a set opened in the same decision; this
set was opened 14 decisions earlier and the replay of main stops exactly as recorded.

Pins: (a) the record; (b) the stop board: the walk to the entrance with the scavenge set open
(unfixed: ``('5', STOP)`` and ``<town-end-mining-close>``); (c) the step-off board before it
already walks to the entrance (unfixed: ``town:entrance-step-off:town:end-step-off``).

DECLARED RECONSTRUCTED: a fresh production policy primed on the capture's first board (turn 1, the
new character), every recorded knowledge line consumed in order and every recorded board decided
in order (decisions whose keys differ from the record still see the recorded next board).
Nothing constructed.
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

from hengbot.cli import _consume_response_sequence
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy import staged_prompt_chain_matches
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-deaths-1215-town548"
STOP = "town:blocked:survival:recall_departure_ready"
STEP_OFF = "town:entrance-step-off:town:end-step-off"
BOARDS = ("player_turn", "store")


def _xz(name):
    return json.loads(lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8"))


RESPONSES = _xz("responses.json.xz")
DECISIONS = _xz("decisions.json.xz")
EXTRA = _xz("extra.json.xz")
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
BOARD_LINES = [line for line, raw in enumerate(RESPONSES) if raw.get("type") in BOARDS]
STOP_BOARD = BOARD_LINES[-1]
STEP_OFF_BOARD = BOARD_LINES[-2]


class PovertySetHomeTest(unittest.TestCase):
    def replay(self, upto):
        """The policy and its answers on every board before ``upto``."""
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        scratch = Path(holder.name)
        policy = _policy(scratch, dict(MONRACE))
        policy._in_store_ops_enabled = True
        rows = {}
        for line, raw in enumerate(RESPONSES[:upto]):
            if raw.get("type") not in BOARDS:
                with contextlib.redirect_stdout(io.StringIO()):
                    _consume_response_sequence(
                        [json.dumps(raw, ensure_ascii=False) + "\n"], policy, lambda _key: True,
                        MONRACE, parse_snapshots=False, knowledge_ledger_path=scratch / "k.jsonl")
                continue
            if not rows:
                policy.prime(parse_snapshot(copy.deepcopy(raw), MONRACE))
            rows[line] = self.decide(policy, line)[:2]
        return policy, rows

    @staticmethod
    def decide(policy, line):
        board = policy.with_known_skill_exp(parse_snapshot(copy.deepcopy(RESPONSES[line]), MONRACE))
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

    # (a) ----------------------------------------------------------------------------------
    def test_the_record(self):
        last = DECISIONS[-1]
        self.assertEqual((last["sequence"], last["key"], last["reason"]), (24, "5", STOP))
        self.assertEqual(last["turn"], RESPONSES[STOP_BOARD]["turn"])
        self.assertEqual(DECISIONS[-2]["reason"], STEP_OFF)
        self.assertIn("<town-end-mining-close> mode=prepare", EXTRA["stdout_tail"])
        stop = parse_snapshot(copy.deepcopy(RESPONSES[STOP_BOARD]), MONRACE)
        self.assertTrue(stop.in_town)
        self.assertEqual((stop.player.level, stop.player.gold), (1, 6))

    # (b) ----------------------------------------------------------------------------------
    def test_the_stop_board_walks_to_the_scavenge(self):
        policy, _rows = self.replay(STOP_BOARD)
        key, reason, out = self.decide(policy, STOP_BOARD)
        # Unfixed: ('5', STOP) with <town-end-mining-close> mode=prepare in the stdout.
        self.assertNotEqual(reason, STOP, out)
        self.assertNotIn("<town-end-mining-close>", out)
        self.assertEqual(policy._fundraising_mode, "scavenge")
        self.assertEqual(reason, "town:travel-entrance")
        self.assertIsNone(policy._town_blocked_reason)

    # (c) ----------------------------------------------------------------------------------
    def test_the_step_off_board_already_leaves(self):
        policy, _rows = self.replay(STEP_OFF_BOARD)
        key, reason, out = self.decide(policy, STEP_OFF_BOARD)
        # Unfixed: ('1', STEP_OFF), the town end's step off the entrance before the stop.
        self.assertNotEqual(reason, STEP_OFF, out)
        self.assertEqual(policy._fundraising_mode, "scavenge")


if __name__ == "__main__":
    unittest.main()
