"""n1-a life-545's death on Angband 90F to せっかくだから『コンバット越前』 (supervisor 2026-11-29).

n1-a life-545 (Amberite Rogue CL42, HP 865, speed +11 permanent and +10 hasted, no shard resistance)
was hit by a rocket of 500 (min(hp/4, 800), mspell-damage-calculator.cpp:81-83) on 8584552: HP 365,
a deep gash (cut rank 6).  The 即死 sum read 1000 (two rockets); the emergency ladder drank Cure
Critical Wounds (``emergency:cure-critical``, 'qg') because the cut was a status the cure treats
before the escape, and the next rocket killed it with Teleportation scrolls carried.  A cut stops no
read (cmd-read.cpp:37 refuses the blind and the confused only): on the 即死 board the escape goes
first.

Recorded (tests/extract_n1a_545_echizen_death_1128_fixture.py): the 90F boards 8584400-8584556 and
the live decisions.

DECLARED CONSTRUCTED: the window is replayed from a fresh production policy primed with its first
board (partial state: the early boards decide a Recall the live policy did not, and each decision is
completed with the live key).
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

from hengbot import threat_tiers
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-545-echizen-death-1128"
DEATH_BOARD = 8584556


def _xz(name):
    return lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8")


class N1a545EchizenDeath1128RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards-90f.jsonl.xz").splitlines() if line.strip()]
        cls.live = {turn: (reason, key) for turn, reason, key in json.loads(_xz("live-decisions.json.xz"))}

    def replay(self, asked):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        start = parse_snapshot(copy.deepcopy(self.boards[0]), self.monrace)
        policy.prime(start)
        policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
        previous = None
        for count, raw in enumerate(self.boards):
            raw = copy.deepcopy(raw)
            if previous is not None:
                raw["_completed_operation_sequence"] = count
                raw["_completed_operation_owner"] = previous
            board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
            if raw["turn"] == asked:
                return policy, board
            with contextlib.redirect_stdout(io.StringIO()):
                policy.choose_key(board)
            live_reason, live_key = self.live[raw["turn"]]
            previous = live_reason if live_key else None
            if live_key:
                policy.confirm_key_posted(live_key)
        raise AssertionError(f"board {asked} is not in the fixture")

    def test_the_cut_takes_no_cure_before_the_escape_on_the_instant_death_board(self):
        policy, board = self.replay(DEATH_BOARD)
        self.assertEqual(board.player.hp, 365)
        self.assertTrue(board.player.cut)
        self.assertFalse(board.player.blind or board.player.confused)
        self.assertEqual(self.live[DEATH_BOARD], ("emergency:cure-critical", "qg"))
        with contextlib.redirect_stdout(io.StringIO()):
            key = policy.choose_key(board)
        self.assertTrue(threat_tiers.instant_death(
            policy, board, threat_tiers.engagement(policy, board)).holds)
        self.assertEqual((policy.last_reason, key), ("emergency:teleport", "rk"))
        self.assertTrue(next(item for item in board.inventory if item.slot == "k").is_teleport_scroll)


if __name__ == "__main__":
    unittest.main()
