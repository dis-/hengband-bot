"""A failed *Destruction* cast is asked again before Teleport Away on the 即死 board (n1-e life-002, 1206).

Recorded (鉄獄 90F; the Zombie Magic-Eater Lv40, max HP 716;
tests/extract_n1e_002_destruction_retry_1206_fixture.py):

- 5055561 (the arrival): 'emergency:teleport' 'rf' (a Teleportation scroll on the 即死 board).
- 5055572 (the landing at [15,67], 怒りの魔王『炎のバイケタル』 10 cells away in view, the teleport
  follower 禁断の護り手 adjacent, so no teleport is an escape): the absorbed *Destruction*
  'emergency:destruction:absorbed-power' 'mA3'.  The cast failed (「呪文をうまく唱えられなかった！」,
  the charge kept, the list's success 90%).
- 5055581 (HP 244): 'emergency:teleport-follower:teleport-away:absorbed-power' 'mBd6' -- Teleport
  Away at the follower alone; the unique stayed in view and killed the character.

Why: the failed cast leaves every later ask of that decision to the rung's own read
(destruction_use ``_falls_back``); the use was asked again only by deep_teleport off the 即死
board (``retry_key``, 2026-12-01).  The emergency ladder's own ask (policy_combat
``_emergency_item``) and the Teleport Away's (``before_teleport_away``) fell back, so the ladder
went on to Teleport Away.  Owner order 「*破壊* > テレポート・アウェイ > 戦う」: both now ask
``retry_key`` after their ``key``, bounded by me_powers ``FAILURES_PER_PLACE`` as before.

DECLARED CONSTRUCTED: a fresh production policy primed with the arrival board, with the
absorbed-power lists of the capture's town-arrival policy (5052765; the live process read the lists
again in town at 5055293, not kept); each decision is completed with the live key, and the next
board carries the live reason as the completed operation's owner.  The no-Teleport-Away case empties
the Teleport Away row of the wand list; the bound case sets the failures in a row to the bound; the
spent case empties the *Destruction* row.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import io
import json
import lzma
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from hengbot import destruction_use, me_powers
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

DIRECTORY = Path(__file__).with_name("fixtures") / "n1e-002-destruction-retry-1206"
ARRIVAL, CAST, DEATH = 5055561, 5055572, 5055581
CAST_DECISION = ("emergency:destruction:absorbed-power", "mA3")
LIVE_DEATH = ("emergency:teleport-follower:teleport-away:absorbed-power", "mBd6")
BEFORE_AWAY = ("emergency:destruction:before-teleport-away:absorbed-power", "mA3")
FAILED = "呪文をうまく唱えられなかった！"


def _xz(name):
    return lzma.decompress((DIRECTORY / name).read_bytes()).decode("utf-8")


class DestructionRetryRecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards.jsonl.xz").splitlines() if line.strip()]
        cls.live = {turn: (reason, key) for turn, reason, key in json.loads(_xz("live-decisions.json.xz"))}
        cls.lists = json.loads(_xz("me-device-lists.json.xz"))

    def replay(self, *, lists=None, at_death=None):
        """{turn: (reason, key)} of the three boards; ``lists`` edits the absorbed lists,
        ``at_death`` the policy before the last decision."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        start = parse_snapshot(copy.deepcopy(self.boards[0]), self.monrace)
        policy.prime(start)
        policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
        rows = copy.deepcopy(self.lists)
        if lists is not None:
            lists(rows)
        policy._me_device_lists = {kind: (start.turn, tuple(found)) for kind, (_turn, found) in rows.items()}
        decided, previous = {}, None
        for count, raw in enumerate(self.boards):
            raw = copy.deepcopy(raw)
            if previous is not None:
                raw["_completed_operation_sequence"] = count
                raw["_completed_operation_owner"] = previous
            board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
            if board.turn == DEATH and at_death is not None:
                at_death(policy, board)
            with contextlib.redirect_stdout(io.StringIO()):
                key = policy.choose_key(board)
            decided[board.turn] = (policy.last_reason, key)
            live_reason, live_key = self.live[board.turn]
            policy.confirm_key_posted(live_key)
            previous = live_reason
        return decided

    def test_the_record(self):
        self.assertEqual(sorted(self.live), [ARRIVAL, CAST, DEATH])
        self.assertEqual(self.live[CAST], CAST_DECISION)
        self.assertEqual(self.live[DEATH], LIVE_DEATH)
        death = self.boards[-1]
        self.assertIn(FAILED, death["messages"])
        self.assertEqual(death["floor"]["level"], 90)
        names = {monster["name"] for monster in death["visible_monsters"]}
        self.assertIn("怒りの魔王『炎のバイケタル』", names)
        self.assertIn("禁断の護り手", names)

    def test_the_failed_cast_is_cast_again(self):
        decided = self.replay()
        self.assertEqual(decided[ARRIVAL], self.live[ARRIVAL])
        self.assertEqual(decided[CAST], CAST_DECISION)
        self.assertEqual(decided[DEATH], CAST_DECISION)

    def test_revert_aims_teleport_away(self):
        with mock.patch.object(destruction_use, "retry_key", lambda *args, **kwargs: None):
            decided = self.replay()
        self.assertEqual(decided[DEATH], LIVE_DEATH)

    def test_teleport_away_asks_the_retry_too(self):
        """Without the ladder's own retry, the Teleport Away's ask casts it again."""
        retry = destruction_use.retry_key

        def not_the_ladder(*args, **kwargs):
            if sys._getframe(1).f_code.co_name == "_emergency_item":
                return None
            return retry(*args, **kwargs)

        with mock.patch.object(destruction_use, "retry_key", not_the_ladder):
            decided = self.replay()
        self.assertEqual(decided[DEATH], BEFORE_AWAY)

    def test_without_teleport_away_the_ladder_casts_again(self):
        def no_away(rows):
            for row in rows["wand"][1]:
                if row["name"] == "テレポート・アウェイ":
                    row["current"] = 0

        self.assertEqual(self.replay(lists=no_away)[DEATH], CAST_DECISION)
        with mock.patch.object(destruction_use, "retry_key", lambda *args, **kwargs: None):
            reverted = self.replay(lists=no_away)[DEATH]
        self.assertNotIn("destruction", reverted[0])

    def test_the_failures_in_a_row_stay_bounded(self):
        def at_bound(policy, board):
            memory = destruction_use._memory(policy)
            memory.failed_casts = (board.floor_key, me_powers.FAILURES_PER_PLACE)

        self.assertEqual(self.replay(at_death=at_bound)[DEATH], LIVE_DEATH)

    def test_a_spent_means_is_not_cast_again(self):
        def spent(policy, board):
            kind_turn, rows = policy._me_device_lists["staff"]
            policy._me_device_lists["staff"] = (kind_turn, tuple(
                dict(row, current=0) if row["name"] == "*破壊*" else row for row in rows))

        reason, _key = self.replay(at_death=spent)[DEATH]
        self.assertNotIn("destruction", reason)


if __name__ == "__main__":
    unittest.main()
