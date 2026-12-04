"""An emergency escape the decision sent joins the floor's escape count (n1-c life-230, 1204).

Recorded (Angband 89F, the zombie Magic-Eater Lv39, max HP 613; the fixture of
tests/extract_n1c_230_landing_death_1204_fixture.py): four Teleportation scrolls were read on the
floor (4017451, 4017536, 4017598, 4017761), each on the 50F+ 即死 board of the monsters with a line
of fire (deep_teleport ``allows``: the in-fire p95 1130, 623, 630, 721 against HP 613, read with
line_of_fire ``danger``, owner 2026-11-15 Q5).  The escape count (owner 2026-11-09 「全部の逃げを
数え2回で帰還」) counted none of them: it judged each again with line_of_fire ``counting`` (an
unknown grid a wall, owner 2026-11-14 「射線が通っている場合のみ」), which saw no line.  The decision
record's ``dive_emergencies`` stayed 0 to the death, 225 game turns after the second read.

Coordinator 2026-12-04: the emergency escape the decision sent joins the count (escape_count
``joins``, the one answer of the observation and the return latch); the 11-14 line of fire stays
with the relocating escapes.

- 4017536, the second teleport: the return latches (``emergency-repeat``); on 4017549 the count is
  2 and Recall is read ('re'), not the recorded *Destruction* ('mA3').  Reverted (the
  ``counting`` veto): the recorded *Destruction*, the count 0.

Machine checks of the class:

- ``EmergencyEscapeJoinsOnceTest``: on a pair of consecutive boards of every recorded 50F+ fixture
  (tests/fixtures), with the producers' line of fire noted as none (the veto that dropped 230's
  escapes), each reason of the registry's ``EMERGENCY`` kind sent on the first board raises the
  floor's count by exactly one on the second through the observation choose_key runs
  (policy_observation ``_observe``), and latches the return as the
  second escape of the floor (but on a climb floor, owner 2026-11-22).
- ``OneAnswerTest``: line_of_fire ``counts`` / ``counted`` are read by escape_count alone, so no
  caller asks the line of fire of an escape beside the count's answer.

DECLARED CONSTRUCTED: the replay is a fresh production policy primed with the landing board (as
test_n1c_230_landing_death_1204_recorded); the class check sets the previous decision's reason
on a recorded board.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import glob
import io
import json
import lzma
import os
import re
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from hengbot import deep_teleport, escape_count, line_of_fire, reasons
from hengbot.model import parse_snapshot
from hengbot.policy_constants import DEEP_FLOOR_DEPTH, EMERGENCY_ESCAPE_REASONS
from tests.support.recorded import _policy
from tests.test_n1c_230_landing_death_1204_recorded import _Floor

FIXTURES = Path(__file__).with_name("fixtures")
SRC = Path(__file__).resolve().parents[1] / "src" / "hengbot"
SECOND_TELEPORT = 4017536
NEXT_BOARD = 4017549


def _veto_reverted():
    """The count before 2026-12-04: every escape asked the ``counting`` line of fire."""
    return mock.patch.object(escape_count, "_emergency", lambda _reason: False)


class SecondTeleportReturnsTest(_Floor):
    def walk(self, last):
        """{turn: (reason, key, count, returning, trigger, in-fire 即死, counting line)}."""
        policy = self.policy()
        out, previous = {}, None
        for count, raw in enumerate(self.boards):
            raw = copy.deepcopy(raw)
            if previous is not None:
                raw["_completed_operation_sequence"] = count
                raw["_completed_operation_owner"] = previous
            board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
            with contextlib.redirect_stdout(io.StringIO()):
                key = policy.choose_key(board)
            out[board.turn] = (policy.last_reason, key, policy._dive_emergencies,
                               bool(getattr(policy, "_returning_to_town", False)),
                               getattr(policy, "_last_return_trigger", None),
                               deep_teleport.instant_death_in_fire(policy, board),
                               line_of_fire.counts(policy, board, policy.last_reason))
            if board.turn >= last:
                return out
            policy.confirm_key_posted(self.live[board.turn][1])
            previous = self.live[board.turn][0]
        return out

    def test_second_teleport_latches_the_return_and_recall_is_read(self):
        rows = self.walk(NEXT_BOARD)
        self.assertEqual(self.live[SECOND_TELEPORT], ("emergency:teleport", "rd"))
        reason, key, _count, returning, trigger, lethal_in_fire, counting_line = rows[SECOND_TELEPORT]
        self.assertEqual((reason, key), ("emergency:teleport", "rd"))
        # The decision's reading (the 即死 board in fire) and the old count's (no line) disagree.
        self.assertTrue(lethal_in_fire)
        self.assertFalse(counting_line)
        self.assertEqual((returning, trigger), (True, "emergency-repeat"))
        self.assertEqual(rows[NEXT_BOARD][:3], ("return:recall", "re", 2))
        self.assertEqual(self.live[NEXT_BOARD], ("emergency:destruction:absorbed-power", "mA3"))

    def test_revert_counts_none_and_casts_destruction(self):
        with _veto_reverted():
            rows = self.walk(NEXT_BOARD)
        self.assertEqual(rows[NEXT_BOARD][:3], ("emergency:destruction:absorbed-power", "mA3", 0))


def _deep_pairs():
    """(fixture name, board, next board): the first two consecutive boards of one 50F+ floor in
    each recorded boards file of tests/fixtures."""
    pairs = []
    for path in sorted(glob.glob(str(FIXTURES / "*" / "boards*.jsonl.xz"))):
        lines = lzma.decompress(Path(path).read_bytes()).decode("utf-8").splitlines()
        boards = [json.loads(line) for line in lines if line.strip()]
        for first, second in zip(boards, boards[1:]):
            floor = lambda b: (b.get("floor") or {})  # noqa: E731
            if (isinstance(first, dict) and isinstance(second, dict)
                    and (floor(first).get("level") or 0) >= DEEP_FLOOR_DEPTH
                    and floor(first) == floor(second) and second["turn"] > first["turn"]):
                pairs.append((os.path.relpath(path, FIXTURES), first, second))
                break
    return pairs


class EmergencyEscapeJoinsOnceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from hengbot.monrace_knowledge import load_monrace_knowledge
        from tests.support.recorded import EDIT

        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.pairs = _deep_pairs()
        cls.reasons = sorted(EMERGENCY_ESCAPE_REASONS)
        # One fresh production policy, copied for each pair (building one loads the game's data).
        cls.directory = TemporaryDirectory()
        cls.pristine = _policy(Path(cls.directory.name), cls.monrace)

    @classmethod
    def tearDownClass(cls):
        cls.directory.cleanup()

    def counted(self, first, second, reason):
        """(the count's rise on ``second`` after ``reason`` was sent on ``first`` with no line of
        fire noted, whether ``reason`` latched the return as the floor's second escape)."""
        policy = copy.deepcopy(self.pristine, {id(self.monrace): self.monrace})
        board = parse_snapshot(copy.deepcopy(first), self.monrace)
        with contextlib.redirect_stdout(io.StringIO()):
            policy.prime(board)  # observes the first board
        # The latch on the first board: the floor's second escape.
        policy._dive_emergencies, policy._returning_to_town = 1, False
        setattr(policy, line_of_fire.RECORD, False)
        policy._latch_repeat_emergency_return(board, reason)
        latched = bool(policy._returning_to_town) == escape_count.returns_on(policy, board, board.floor_key)
        # The count on the next board.
        escape_count.reset(policy)
        policy._returning_to_town = False
        policy.last_reason = policy._decision_entry_reason = reason
        setattr(policy, line_of_fire.RECORD, False)
        setattr(policy, line_of_fire.BOARD, board)
        nxt = parse_snapshot(copy.deepcopy(second), self.monrace)
        # The observation choose_key runs first on a board (policy_observation ``_observe``): the
        # whole decision is not run, as a first decision of a fresh policy asks the game for its
        # lists before any board is observed.
        with contextlib.redirect_stdout(io.StringIO()):
            policy._observe(policy._with_grid_memory(nxt))
        return policy._dive_emergencies, latched

    def test_every_emergency_reason_raises_the_count_by_one(self):
        self.assertGreaterEqual(len(self.pairs), 20)
        self.assertEqual({row.pattern for row in reasons.ROWS if row.kind == reasons.EMERGENCY},
                         set(self.reasons))  # no pattern row: every one is sent as written
        wrong, seen = [], set()
        for number, (name, first, second) in enumerate(self.pairs):
            reason = self.reasons[number % len(self.reasons)]
            seen.add(reason)
            rise, latched = self.counted(first, second, reason)
            if (rise, latched) != (1, True):
                wrong.append((name, reason, rise, latched))
        self.assertEqual(wrong, [])
        self.assertEqual(seen, set(self.reasons))

    def test_revert_lets_the_line_of_fire_veto_the_count(self):
        with _veto_reverted():
            rows = [self.counted(first, second, "emergency:teleport")
                    for _name, first, second in self.pairs[:3]]
        self.assertEqual([rise for rise, _latched in rows], [0, 0, 0])


class OneAnswerTest(unittest.TestCase):
    def test_only_the_count_reads_the_escape_line_of_fire(self):
        readers = sorted(
            path.name for path in SRC.glob("*.py")
            if path.name not in {"escape_count.py", "line_of_fire.py"}
            and re.search(r"line_of_fire\.counte?d?s?\(", path.read_text(encoding="utf-8")))
        self.assertEqual(readers, [])


if __name__ == "__main__":
    unittest.main()
