"""A known 50F+ T1 that can act but threatens nothing yet no longer leaves the floor
(deep_t1_verdict ``PENDING``, supervisor 2026-12-03).

n1-c life-228 (zombie Magic-Eater Lv50, HP 1006-1028, speed +12, Angband 80-90F, build
bot-6680a7f3a) left most 80-90F floors within a few decisions of arriving: of 266 floor visits in
the 3.3 retained hours (2026-12-03 03:06-06:25) 154 ended under the deep_t1_verdict ``LEAVE``
begun on their 3rd-5th decision (107 by the up staircase underfoot).  The winners of 11-24..11-29
explored those floors (median 35-47 game minutes a floor against 228's 6).  The leave came with
6c5d47fac5 (2026-12-01): its (c) answered "a T1 can act and no safe walk to a *Destruction* use
cell" by leaving, where until then the sensed approach walked or explored toward it (owner
2026-11-10, supervisor 2026-11-22 approach-pending).  The awake T1s of these boards cast nothing
that reaches the HP and stand far outside the spell range:

  90F 39028925  アンバーの強者『ジェラード』 35 off, no cast            -> PENDING (was LEAVE)
  89F 39028947  『シアエガ』 55 off, 412 a player turn (HP 1023)        -> PENDING (was LEAVE)
  88F 39029301  金色の怪人『ワッハマン』 25 off, no cast                -> PENDING (was LEAVE)
  86F 39029897  クトゥルフの落とし子 24 off, 1088 a player turn (HP 1028),
                禁断の護り手 20 off, 558                                 -> LEAVE (kept)

Recorded: tests/fixtures/n1c-228-deep-pending-1203 (tests/extract_n1c_228_deep_pending_1203_fixture.py).

DECLARED CONSTRUCTED: each floor visit is replayed from a fresh production policy primed with its
first board, each decision completed with the live key (the boards are live's); the revert
patches ``deep_t1_verdict.threatens_now`` to True (the 2026-12-01 reading: every acting T1
threatens) and ``_redetect`` to False (no re-detection before the leave then).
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

from hengbot import deep_t1_verdict, deep_teleport, threat_tiers
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

DIRECTORY = Path(__file__).with_name("fixtures") / "n1c-228-deep-pending-1203"
# (first board, the live LEAVE onset board) of each floor visit kept.
GERARD = (39028364, 39028925)
SHIAEGA = (39028938, 39028947)
WAHHAMAN = (39029293, 39029301)
SPAWN = (39029886, 39029897)
LEAVE_REASONS = (deep_teleport.STUCK_WALK_REASON, threat_tiers.SENSED_LEAVE_PREFIX + "stairs")


def _xz(name):
    return lzma.decompress((DIRECTORY / name).read_bytes()).decode("utf-8")


class DeepT1Pending1203RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards.jsonl.xz").splitlines() if line.strip()]
        cls.live = {turn: (reason, key) for turn, reason, key in json.loads(_xz("live-decisions.json.xz"))}
        cls.lists = json.loads(_xz("me-device-lists.json.xz"))

    def replay(self, visit, *, revert=False):
        """(verdict report, reason, key) of the visit's onset board."""
        first, onset = visit
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        boards = [board for board in self.boards if first <= board["turn"] <= onset]
        self.assertEqual(boards[-1]["turn"], onset)
        with contextlib.ExitStack() as stack:
            if revert:
                stack.enter_context(mock.patch.object(deep_t1_verdict, "threatens_now", lambda *args: True))
                # Nor the re-detection before the leave (2026-12-08, ``_redetect``).
                stack.enter_context(mock.patch.object(deep_t1_verdict, "_redetect", lambda *args: False))
            policy = _policy(Path(directory.name), self.monrace)
            start = parse_snapshot(copy.deepcopy(boards[0]), self.monrace)
            policy.prime(start)
            policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
            policy._me_device_lists = {kind: (start.turn, tuple(rows)) for kind, (_turn, rows) in self.lists.items()}
            previous = None
            for count, raw in enumerate(boards):
                raw = copy.deepcopy(raw)
                if previous is not None:
                    raw["_completed_operation_sequence"] = count
                    raw["_completed_operation_owner"] = previous
                board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
                with contextlib.redirect_stdout(io.StringIO()):
                    key = policy.choose_key(board)
                if raw["turn"] == onset:
                    return deep_t1_verdict.report(policy, board), policy.last_reason, key
                live_reason, live_key = self.live[raw["turn"]]
                previous = live_reason if live_key else None
                if live_key:
                    policy.confirm_key_posted(live_key)
        raise AssertionError("onset board not reached")

    def test_the_record(self):
        for _first, onset in (GERARD, SHIAEGA, WAHHAMAN, SPAWN):
            self.assertIn(self.live[onset][0], LEAVE_REASONS)

    def assert_pending(self, visit):
        report, reason, _key = self.replay(visit)
        self.assertEqual(report.get("kind"), deep_t1_verdict.PENDING)
        self.assertNotIn(reason, LEAVE_REASONS)
        reverted, reverted_reason, _key = self.replay(visit, revert=True)
        self.assertEqual(reverted.get("kind"), deep_t1_verdict.LEAVE)
        self.assertIn(reverted_reason, LEAVE_REASONS)

    def test_far_melee_amberite_does_not_leave(self):
        self.assert_pending(GERARD)

    def test_far_weak_caster_does_not_leave(self):
        self.assert_pending(SHIAEGA)

    def test_far_melee_unique_does_not_leave(self):
        self.assert_pending(WAHHAMAN)

    def test_a_spell_without_damage_threatens_inside_the_range(self):
        """A T1 whose spells do no damage (summons, teleport-to, time stop, mana drain) threatens
        within the spell range plus its moves; one without spells does not (CONSTRUCTED)."""
        policy = mock.Mock()
        policy._monster_actions.return_value = 1
        snapshot = mock.Mock()
        snapshot.player.hp = 1000
        monster = mock.Mock(race_id=1, speed=20, fast=False, slow=False)
        with mock.patch.object(deep_t1_verdict.t1_spell_range, "cast_sum", return_value=0), \
                mock.patch.object(deep_t1_verdict, "_nearest_distance", return_value=15):
            policy._monrace_knowledge = {1: mock.Mock(abilities=("S_MONSTERS", "TELE_TO"), names=())}
            self.assertTrue(deep_t1_verdict.threatens_now(policy, snapshot, monster))
            policy._monrace_knowledge = {1: mock.Mock(abilities=(), names=())}
            self.assertFalse(deep_t1_verdict.threatens_now(policy, snapshot, monster))

    def test_casts_reaching_the_hp_still_leave(self):
        report, reason, _key = self.replay(SPAWN)
        self.assertEqual(report.get("kind"), deep_t1_verdict.LEAVE)
        self.assertIn(reason, LEAVE_REASONS)


if __name__ == "__main__":
    unittest.main()
