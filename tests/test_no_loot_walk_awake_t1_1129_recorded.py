"""No walk before a *Destruction* while the awake target can reach the player (supervisor 2026-11-29).

Owner 2026-11-29 (verbatim): 「危険なモンスターを事前に破壊で排除できなかったことに問題があると思う。」
destruction_loot ``target_closes``: the fetch, the frontier walk and the clean place before a use
that waits for no blow end at once while a hostile the use leaves is shown awake and its actions
over the walk (policy ``_monster_actions``, action_count's p95) could bring the player into its
spells' range (``MONSTER_SPELL_MAX_RANGE``).

Recorded (the fixture of tests/test_n1a_545_echizen_death_1128_recorded.py): n1-a life-545 (Amberite
Rogue CL42, HP 865) on Angband 90F.  せっかくだから『コンバット越前』 (race 873, speed +60, awake from
its first board) was sensed by the telepathy from 8584531, 20 off; on 8584539, 12 off, the use on it
was due at (27,29) and live walked toward the frontier nearest a detected pile
('destruction-loot:fetch-frontier') on 8584539, 8584544 (Echizen blinked to 6 off), 8584546 and
8584548; its rocket of 500 on 8584552 and the next killed the player on 8584556.  The danger line
(``worsened``) did not end the walk: Echizen was awake on the walk's first board already.

DECLARED CONSTRUCTED: the window is replayed from a fresh production policy primed with its first
board, each decision completed with the live key (as the death test); the boards before the one asked
are decided without the rule (``target_closes`` False), so the policy's memory is the one live had.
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

from hengbot import destruction_loot
from hengbot.model import game_distance, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-545-echizen-death-1128"
WALK_BOARDS = (8584539, 8584544, 8584546, 8584548)
ECHIZEN = 873
STAFF_DESTRUCTION_KEY = "uq"


def _xz(name):
    return lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8")


class NoLootWalkAwakeT11129RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards-90f.jsonl.xz").splitlines() if line.strip()]
        cls.live = {turn: (reason, key) for turn, reason, key in json.loads(_xz("live-decisions.json.xz"))}

    def decide_at(self, asked, *, revert=False):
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
            with contextlib.ExitStack() as stack:
                stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
                if raw["turn"] < asked or revert:
                    # DECLARED CONSTRUCTED (module docstring): the prefix as live decided it.
                    stack.enter_context(mock.patch.object(
                        destruction_loot, "target_closes", return_value=False))
                key = policy.choose_key(board)
            if raw["turn"] == asked:
                return policy, board, key, policy.last_reason
            live_reason, live_key = self.live[raw["turn"]]
            previous = live_reason if live_key else None
            if live_key:
                policy.confirm_key_posted(live_key)
        raise AssertionError(f"board {asked} is not in the fixture")

    def test_the_awake_target_ends_the_walk_and_the_use_is_made(self):
        for turn in WALK_BOARDS:
            self.assertEqual(self.live[turn][0], destruction_loot.FRONTIER_REASON, turn)
            policy, board, key, reason = self.decide_at(turn)
            echizen = next(m for m in board.detected_monsters if m.race_id == ECHIZEN)
            self.assertFalse(echizen.asleep, turn)
            self.assertLessEqual(game_distance(board.player.position, echizen.position), 12, turn)
            self.assertEqual((reason, key), ("emergency:destruction", STAFF_DESTRUCTION_KEY), turn)
            self.assertEqual(destruction_loot.declined(policy, board), destruction_loot.AWAKE_TARGET_CAUSE)

    def test_reverted_the_walk_goes_on(self):
        for turn in WALK_BOARDS:
            _policy_, _board, _key, reason = self.decide_at(turn, revert=True)
            self.assertEqual(reason, destruction_loot.FRONTIER_REASON, turn)


if __name__ == "__main__":
    unittest.main()
