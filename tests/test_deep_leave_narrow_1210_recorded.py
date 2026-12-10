"""The Recall wait's pickup stops while an unseen hit stands on an 80F+ floor (supervisor
2026-12-10, the narrow fix in place of the dropped deep_leave verdict).

n1-e life-007 (Magic-Eater, Angband 83F; tests/fixtures/n1e-007-83f-unseen-death-1210, cut by
tests/extract_n1e_007_83f_unseen_death_1210_fixture.py from the server capture): an unseen
はぐれメタル's Fire Ball hit the player (715 -> 634) on the board the Recall was read
(5809537, ``deep-teleport:recall``); the wait then walked four ``return:seek-loot-unknown``
steps (5809541-5809553) toward unseen cells, and the next two unseen hits (5809556, 5809560)
killed it.  With the fix the four boards are the countdown's wait (``return:wait-recall``),
and the ladder answers as on main from 5809556 on.

n1-c life-228 (90F, a survivor floor; tests/fixtures/n1c-228-deep-pending-1203): no unseen hit,
every decision as on main through its pickup at 39028383.

DECLARED CONSTRUCTED: each floor is replayed from a fresh production policy primed with its first
board, with the absorbed-power lists of the capture's town-arrival policy; each decision is
completed with the live key.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import io
import json
import lzma
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from hengbot import policy as policy_module
from hengbot import threat_projection
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURES = Path(__file__).with_name("fixtures")
E007 = ("n1e-007-83f-unseen-death-1210", "boards.jsonl.xz", {})
C228 = ("n1c-228-deep-pending-1203", "boards.jsonl.xz", {})
SEEK = "return:seek-loot-unknown"

_MONRACE = None


def _monrace():
    global _MONRACE
    if _MONRACE is None:
        _MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
    return _MONRACE


def _xz(directory, name):
    return lzma.decompress((FIXTURES / directory / name).read_bytes()).decode("utf-8")


def replay(fixture, last, *, probe=None):
    """{turn: (reason, key)} of the floor's decisions up to ``last``; ``probe(policy, board)`` is
    asked before each decision."""
    directory, boards_name, extra = fixture
    monrace = _monrace()
    boards = [json.loads(line) for line in _xz(directory, boards_name).splitlines() if line.strip()]
    live = {turn: (reason, key) for turn, reason, key in json.loads(_xz(directory, "live-decisions.json.xz"))}
    lists = json.loads(_xz(directory, "me-device-lists.json.xz"))
    temporary = TemporaryDirectory()
    try:
        policy = _policy(Path(temporary.name), monrace)
        start = parse_snapshot(copy.deepcopy(boards[0]), monrace)
        policy.prime(start)
        for name, value in extra.items():
            setattr(policy, name, value)
        policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
        policy._me_device_lists = {kind: (start.turn, tuple(rows)) for kind, (_turn, rows) in lists.items()}
        decided, previous = {}, None
        for count, raw in enumerate(boards):
            raw = copy.deepcopy(raw)
            if previous is not None:
                raw["_completed_operation_sequence"] = count
                raw["_completed_operation_owner"] = previous
            board = policy.with_known_skill_exp(parse_snapshot(raw, monrace))
            if probe is not None:
                probe(policy, board)
            with contextlib.redirect_stdout(io.StringIO()):
                key = policy.choose_key(board)
            decided[board.turn] = (policy.last_reason, key)
            if board.turn >= last:
                break
            live_reason, live_key = live[board.turn]
            if live_key:
                policy.confirm_key_posted(live_key)
            previous = live_reason if live_key else None
        return decided
    finally:
        temporary.cleanup()


def off():
    """The revert: the gate's depth past every floor."""
    return mock.patch.object(policy_module, "UNSEEN_HIT_CALM_DEPTH", 1000)


class UnseenHitStopsTheRecallWaitPickupTest(unittest.TestCase):
    HIT, LOOT, NEXT = 5809537, (5809541, 5809545, 5809548, 5809553), 5809556

    def test_the_wait_instead_of_the_walks(self):
        decided = replay(E007, self.NEXT)
        self.assertEqual(decided[self.HIT][0], "deep-teleport:recall")
        for turn in self.LOOT:
            self.assertEqual(decided[turn], ("return:wait-recall", "5"), turn)
        self.assertEqual(decided[self.NEXT][0], "unseen-recall:move")

    def test_revert_walks_to_the_loot(self):
        with off():
            decided = replay(E007, self.LOOT[-1])
        for turn in self.LOOT:
            self.assertEqual(decided[turn][0], SEEK, turn)

    def test_without_the_standing_hit_the_walks_stay(self):
        """DECLARED CONSTRUCTED: the standing hits masked (threat_projection ``pressure_hits``
        answers none); the gate reads nothing else."""
        with mock.patch.object(threat_projection, "pressure_hits", lambda *_args: ()):
            decided = replay(E007, self.LOOT[0])
        self.assertEqual(decided[self.LOOT[0]][0], SEEK)


class SurvivorFloorAsOnMainTest(unittest.TestCase):
    LAST, PICKUP = 39028400, 39028383

    def test_every_decision_as_on_main(self):
        decided = replay(C228, self.LAST)
        with off():
            main = replay(C228, self.LAST)
        self.assertEqual(decided, main)
        self.assertEqual(decided[self.PICKUP][0], "pickup")


if __name__ == "__main__":
    unittest.main()
