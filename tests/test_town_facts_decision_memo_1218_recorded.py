"""n1-e life-020 2026-12-18 22:05 (BOT-SLOW slow-town): the decision row's facts took 535 ms a
town decision against choose_key's 227 ms (recorded).

Recorded: tests/fixtures/town-facts-memo-n1b-421-20261128.jsonl.gz, four town boards of a
Magic-Eater (n1-b life-421, capture 20261128-110736 snapshots-20261128-103631-ec7f82.jsonl
lines 391-394, turns 1126638-1126649, reasons me-staff:read-powers and
town:blocked:stage-deadline:home on a fresh-policy replay).  The facts capture ran outside
choose_key's decision scope, so every ``decision_memo`` answer was rebuilt on each read: the
known fixed quests about 500 times a board.  The capture now has its own decision scope
(``reservation_decision_scope``): each answer is built once for the board, and the facts are
the ones the cache-free capture writes.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import gzip
import hashlib
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot.cli import _capture_decision_facts
from hengbot.item_reservation import decision_caches_disabled
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy import HengbotPolicy

from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "town-facts-memo-n1b-421-20261128.jsonl.gz"
SHA256 = "cd57ca188e83e65b9a08989487b29fa5d43b7564d7ad0ac1e94600262f4ab3cc"


def _facts_text(facts):
    return json.dumps(facts, sort_keys=True, ensure_ascii=False, default=repr)


class TownFactsDecisionMemoRecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        assert hashlib.sha256(FIXTURE.read_bytes()).hexdigest() == SHA256
        with gzip.open(FIXTURE, "rt", encoding="utf-8") as stream:
            cls.rows = [json.loads(line) for line in stream]
        cls.monraces = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")

    def _decided(self):
        """The recorded boards through choose_key, as the driver does before the facts."""
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        policy = _policy(Path(holder.name), self.monraces)
        boards = [parse_snapshot(raw, self.monraces) for raw in self.rows]
        policy.prime(policy.with_known_skill_exp(boards[0]))
        for board in boards:
            self.assertTrue(board.in_town)
            self.assertEqual(board.player.class_id, 16)  # a Magic-Eater, as n1-e
            # DECLARED: the skill experience already read (the recording's periodic ~f).
            policy._skill_exp_cache = (0, 0, board.player.level, policy._town_visit_epoch)
            policy.choose_key(board)
            yield policy, board

    def test_the_facts_build_each_decision_answer_once_per_board(self):
        for policy, board in self._decided():
            with mock.patch.object(
                HengbotPolicy, "_build_known_fixed_quests", autospec=True,
                side_effect=HengbotPolicy._build_known_fixed_quests,
            ) as built:
                _capture_decision_facts(board, policy)
            # Before: 400-600 builds a board (one per read).  The facts read this answer on the
            # decided board and on the store-page boards the shop dry runs build from it.
            self.assertGreater(built.call_count, 0)
            self.assertLessEqual(built.call_count, 4, policy.last_reason)

    def test_the_facts_are_those_of_the_cache_free_capture(self):
        for policy, board in self._decided():
            shared = _capture_decision_facts(board, policy)
            with decision_caches_disabled():
                rebuilt = _capture_decision_facts(board, policy)
            self.assertEqual(_facts_text(shared), _facts_text(rebuilt), policy.last_reason)


if __name__ == "__main__":
    unittest.main()
