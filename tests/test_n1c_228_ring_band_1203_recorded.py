"""A Ring of Speed hunter below its band goes back down: on Angband 50-79F the escape's descent
cooldown refuses no down staircase but the fled floor's stair back (ring_band ``cooldown_lifted``,
policy_navigation ``_descent_is_blocked``; supervisor decision 2026-12-03).

n1-c life-228 (zombie Magic-Eater Lv50, permanent speed +12 under the speed ceiling 90, build
bot-06975e862), 2026-12-02, Angband 77F (turns 31202971 - 31205368): the visit arrived on a down
staircase at (5,183) and explored and walked for 581 decisions with no descent, until
``livelock:recall-escape`` read Recall to town.  In 2026-12-03 03:06-06:10 (build 6680a7f3a)
4,519 of the 7,346 decisions on 50-79F (62%) carried the refusal ``descent-cooldown``, 12.5% of
the 50F+ time was spent there, and 29 of the 47 arrivals on 70-79F came from another 70-79F
floor (80 -> 79 -> 78 -> 77 -> 76 -> 75, 03:55:59-04:00:28).

And on a band floor the emergency *Destruction* is no over-extension evidence (ring_band
``destruction_judged``, policy_observation): in 03:06-06:10, 29 dives advanced the over-extension
streak, 20 of them with only such *Destruction* and no escape, and the ceiling dropped from the
saved 90F to 80F twice (26 and 32 minutes); on 12-02 it fell to 71F, 70F and 64F (saved 81F, 80F
and 74F), below the band.  The same life's 87F visit (turns of the capture's event 31465507)
decided the emergency ladder's *Destruction* (``emergency:destruction:*``) on 4 of its 166
decided boards.

Recorded: tests/fixtures/n1c-228-ring-band-1203 and n1c-228-band-destruction-1203
(tests/extract_n1c_228_ring_band_1203_fixture.py), the first 120 decided boards of the 77F visit
and the 166 of the 87F visit.

DECLARED CONSTRUCTED:
* the floor is replayed from a fresh production policy primed with its first board, each decision
  completed with the live key;
* the escape descent cooldown and the stair back are armed as an up-stair escape leaves them
  (policy ``_defer_descent``: ``DESCENT_BLOCK_DECISIONS``, fled_floor_stairs memory of the
  arrival's down staircase); the live rows of the window carry the refusal, the escape itself is
  before the capture.  The revert replays the live reasons on 119 of the 120 boards;
* the absorbed-power lists are an earlier checkpoint's of the same life;
* the revert: ``ring_band.below_band`` answering False (the cooldown and the leave's stairs as
  before this change), ``ring_band.destruction_judged`` answering True (every emergency
  *Destruction* counted, as before this change).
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

from hengbot import escape_count, fled_floor_stairs, reasons, ring_band
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy import DESCENT_BLOCK_DECISIONS
from tests.support.recorded import EDIT, _policy

DIRECTORY = Path(__file__).with_name("fixtures") / "n1c-228-ring-band-1203"
BAND = Path(__file__).with_name("fixtures") / "n1c-228-band-destruction-1203"
STAIR_BACK = Position(5, 183)
DESCENT_REASONS = frozenset({"approach-descent", "seek-downstairs", "descend"})


def _xz(name, directory=DIRECTORY):
    return lzma.decompress((directory / name).read_bytes()).decode("utf-8")


def above_band_rules():
    """Before this change: the cooldown and the leave's stairs as for any character."""
    return mock.patch.object(ring_band, "below_band", lambda policy, snapshot: False)


def every_destruction_judged():
    """Before this change: every emergency *Destruction* is over-extension evidence."""
    return mock.patch.object(ring_band, "destruction_judged", lambda policy, floor_key: True)


class N1c228RingBand1203RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards-77f.jsonl.xz").splitlines() if line.strip()]
        record = json.loads(_xz("live-decisions.json.xz"))
        by_turn = {turn: (reason, key) for turn, reason, key in record["kept"]}
        cls.live = [by_turn[board["turn"]] for board in cls.boards]
        cls.last = record["last"]
        cls.lists = json.loads(_xz("me-device-lists.json.xz"))

    def replay(self, *, revert=()):
        """[(turn, cell, reason, key, below the band)] of every board."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        decided = []
        with contextlib.ExitStack() as stack:
            for patch in revert:
                stack.enter_context(patch)
            policy = _policy(Path(directory.name), self.monrace)
            start = parse_snapshot(copy.deepcopy(self.boards[0]), self.monrace)
            policy.prime(start)
            policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
            policy._me_device_lists = {kind: (start.turn, tuple(rows)) for kind, (_turn, rows) in self.lists.items()}
            policy._descent_blocked = True
            policy._descent_block_countdown = DESCENT_BLOCK_DECISIONS
            setattr(policy, fled_floor_stairs.MEMORY, {start.floor_key: frozenset({start.player.position})})
            previous = None
            for count, raw in enumerate(self.boards):
                raw = copy.deepcopy(raw)
                if previous is not None:
                    raw["_completed_operation_sequence"] = count
                    raw["_completed_operation_owner"] = previous
                board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
                with contextlib.redirect_stdout(io.StringIO()):
                    key = policy.choose_key(board)
                decided.append((board.turn, board.player.position, policy.last_reason, key,
                                ring_band.below_band(policy, board)))
                live_reason, live_key = self.live[count]
                previous = live_reason if live_key else None
                if live_key:
                    policy.confirm_key_posted(live_key)
        return decided

    def test_the_record(self):
        self.assertEqual(self.boards[0]["floor"]["level"], 77)
        self.assertEqual((self.boards[0]["player"]["y"], self.boards[0]["player"]["x"]),
                         (STAIR_BACK.y, STAIR_BACK.x))
        self.assertEqual(self.last[1], "deep-t1:recall-wait")
        self.assertFalse(DESCENT_REASONS & {reason for reason, _key in self.live})

    def test_the_hunter_heads_down(self):
        decided = self.replay()
        self.assertTrue(all(row[4] for row in decided))
        descents = [row for row in decided if row[2] in DESCENT_REASONS]
        self.assertGreaterEqual(len(descents), 20, decided)
        # Not by the stair back to the fled floor (fled_floor_stairs).
        self.assertNotIn((STAIR_BACK, ">"), {(row[1], row[3]) for row in decided})

    def test_revert_explores_as_live(self):
        decided = self.replay(revert=(above_band_rules(),))
        self.assertFalse(DESCENT_REASONS & {row[2] for row in decided})
        same = sum(row[2] == live[0] for row, live in zip(decided, self.live))
        # The replay sends the recorded keys, so a power the replay casts again (trap detection on
        # rows 31202988-995) or the live haste dose (31203068) differs by reason; none is a descent.
        # On main c75349709f four rows differ (two on the branch's base 6680a7f3a8).
        self.assertGreaterEqual(same, len(decided) - 4)



class N1c228BandDestruction1203RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards-87f.jsonl.xz", BAND).splitlines() if line.strip()]
        record = json.loads(_xz("live-decisions.json.xz", BAND))
        by_turn = {turn: (reason, key) for turn, reason, key in record["kept"]}
        cls.live = [by_turn[board["turn"]] for board in cls.boards]
        cls.lists = json.loads(_xz("me-device-lists.json.xz", BAND))

    def replay(self, *, revert=()):
        """(the replay's emergency *Destruction* decisions, the dive's over-extension total, the
        floor a band floor)."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        with contextlib.ExitStack() as stack:
            for patch in revert:
                stack.enter_context(patch)
            policy = _policy(Path(directory.name), self.monrace)
            start = parse_snapshot(copy.deepcopy(self.boards[0]), self.monrace)
            policy.prime(start)
            policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
            policy._me_device_lists = {kind: (start.turn, tuple(rows)) for kind, (_turn, rows) in self.lists.items()}
            previous, destructions = None, 0
            for count, raw in enumerate(self.boards):
                raw = copy.deepcopy(raw)
                if previous is not None:
                    raw["_completed_operation_sequence"] = count
                    raw["_completed_operation_owner"] = previous
                board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
                with contextlib.redirect_stdout(io.StringIO()):
                    policy.choose_key(board)
                destructions += reasons.emergency_destruction(policy.last_reason)
                live_reason, live_key = self.live[count]
                previous = live_reason if live_key else None
                if live_key:
                    policy.confirm_key_posted(live_key)
            return destructions, escape_count.dive_total(policy), ring_band.band_floor(policy, start.floor_key)

    def test_the_record(self):
        self.assertEqual(self.boards[0]["floor"]["level"], 87)
        self.assertEqual(sum(reasons.emergency_destruction(reason) for reason, _key in self.live), 4)

    def test_band_destruction_is_no_overextension_evidence(self):
        destructions, total, band = self.replay()
        self.assertTrue(band)
        self.assertEqual(destructions, 4)
        self.assertEqual(total, 0)

    def test_revert_counts_every_destruction(self):
        destructions, total, _band = self.replay(revert=(every_destruction_judged(),))
        self.assertEqual(destructions, 4)
        self.assertEqual(total, 4)


if __name__ == "__main__":
    unittest.main()
