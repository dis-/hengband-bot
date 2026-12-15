"""Every melee blow leaves by one exit that re-arms a digger first (2026-12-16).

n1-a life-548 and life-549 (2026-12-15, Lv1 Chaos Warrior, Yeek cave 1F) died swinging shovels:
the blow answer's re-arm (combat_answer ``_digger_off``) answered only the rungs that went through
``strike_key``/``adjacent_attack``.  Other rungs composed their blow themselves (the unseen and
blind strikes, the escape-blocker bump, the walled-off strike, the quest plans' melee, the
no-wait attack, the town's friendly blow).  They now leave by combat_answer ``armed_blow_key``,
and scripts/melee_site_lint.py fails a blow composed outside it.

Board: n1-a life-549's decision 268 (``n1a-deaths-1215-swarm549``, tests/
test_n1a_549_two_shovels_cornered_1215_recorded.py): a shovel in each hand, ブロード・ソード in the
pack, a 巨大ハツカネズミ beside the player.  Used unmodified.

DECLARED RECONSTRUCTED: a fresh production policy fed every recorded response before the board and
decided on every recorded board before it.  DECLARED CONSTRUCTED: the skill list marked read
before each decision (``_skill_exp_cache``: the capture holds no ``~f`` answer); the blind
strike's remembered attacker cell (``blind_strike.remembered_cells``, policy memory, not the
board) is the mouse's cell; the unseen strike is asked with ``blow_landed`` (its caller's
re-blinding latch).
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

from hengbot import blind_strike, unseen_strike
from hengbot.cli import _consume_response_sequence
from hengbot.combat_answer import DIGGER_OFF_REASON
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy import staged_prompt_chain_matches
from melee_site_lint import blows_outside_exit
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-deaths-1215-swarm549"
BOARDS = ("player_turn", "store")
FIRST_BLOW = 268
SRC = Path(__file__).resolve().parents[1] / "src" / "hengbot"


def _xz(name):
    return json.loads(lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8"))


RESPONSES = _xz("responses.json.xz")
DECISIONS = _xz("decisions.json.xz")
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")


def _line_of(sequence):
    turn = next(row["turn"] for row in DECISIONS if row["sequence"] == sequence)
    return next(index for index, raw in enumerate(RESPONSES)
                if raw.get("type") in BOARDS and raw.get("turn") == turn)


def _known_skills(policy, raw):
    board = parse_snapshot(copy.deepcopy(raw), MONRACE)
    policy._skill_exp_cache = (0, 0, board.player.level, policy._town_visit_epoch)
    return policy.with_known_skill_exp(board)


class StrikeExitOnTwoShovelsTest(unittest.TestCase):
    """The strikes that composed their own blow ask the re-arm on 549's two-shovel board."""

    def setUp(self):
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        scratch = Path(holder.name)
        self.policy = _policy(scratch, dict(MONRACE))
        line = _line_of(FIRST_BLOW)
        primed = False
        for raw in RESPONSES[:line]:
            if raw.get("type") not in BOARDS:
                with contextlib.redirect_stdout(io.StringIO()):
                    _consume_response_sequence(
                        [json.dumps(raw, ensure_ascii=False) + "\n"], self.policy, lambda _key: True,
                        MONRACE, parse_snapshots=False, knowledge_ledger_path=scratch / "k.jsonl")
                continue
            if not primed:
                self.policy.prime(parse_snapshot(copy.deepcopy(raw), MONRACE))
                primed = True
            board = _known_skills(self.policy, raw)
            with contextlib.redirect_stdout(io.StringIO()):
                key = self.policy.choose_key(board)
            if key:
                self.policy.confirm_key_posted(key)
                chain = self.policy.peek_staged_prompt_chain()
                if chain is not None and staged_prompt_chain_matches(chain, key):
                    self.policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})
        self.board = _known_skills(self.policy, RESPONSES[line])
        self.policy._map_predicate_snapshot = self.board
        self.hostiles = self.policy._physical_hostiles(self.board)

    def assert_rearms(self, key):
        hands = [item for item in self.board.equipment if item.slot in {"main_hand", "sub_hand"}]
        self.assertTrue(hands and all(item.is_digging_tool for item in hands), hands)
        weapons = {item.slot for item in self.board.inventory
                   if item.is_melee_weapon and not item.is_digging_tool}
        self.assertTrue(weapons)
        # Unfixed: the alter blow under the strike's own reason, with the shovels in hand.
        self.assertEqual(self.policy.last_reason, DIGGER_OFF_REASON, key)
        self.assertIn(key[1:2], weapons, key)

    def test_unseen_strike_rearms_first(self):
        key = unseen_strike.key(self.policy, self.board, self.hostiles,
                                unseen_strike.EMERGENCY_REASON, blow_landed=True)
        self.assert_rearms(key)

    def test_blind_strike_rearms_first(self):
        beside = [monster.position for monster in self.hostiles if monster.distance <= 1]
        self.assertTrue(beside)
        with mock.patch.object(blind_strike, "remembered_cells", return_value=beside[:1]):
            key = blind_strike.strike_key(self.policy, self.board, blind_strike.EMERGENCY_REASON)
        self.assert_rearms(key)


class BlowsOutsideExitLintTest(unittest.TestCase):
    def test_repository_has_no_blow_outside_the_exit(self):
        sources = {path.name: path.read_text(encoding="utf-8") for path in sorted(SRC.glob("*.py"))}
        self.assertEqual(blows_outside_exit(sources), [])

    def test_a_bare_blow_fails(self):
        source = ("def rung(policy, snapshot, target):\n"
                  "    return policy._direction_key(snapshot.player.position, target.position)\n")
        self.assertEqual(len(blows_outside_exit({"new_rung.py": source})), 1)

    def test_direct_blow_outside_a_blow_callback_fails(self):
        source = ("def rung(policy, snapshot, target):\n"
                  "    return combat_answer.direct_blow(policy, snapshot, target)\n")
        self.assertEqual(len(blows_outside_exit({"new_rung.py": source})), 1)

    def test_a_blow_callback_passes(self):
        source = ("def rung(policy, snapshot, target):\n"
                  "    return combat_answer.armed_blow_key(policy, snapshot, target, 'r',\n"
                  "        blow=lambda cell: ALTER_KEY + policy._direction_key(snapshot.player.position, cell))\n")
        self.assertEqual(blows_outside_exit({"new_rung.py": source}), [])


if __name__ == "__main__":
    unittest.main()
