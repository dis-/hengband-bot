"""Inside a 50F+ T1's zone the LEAVE walks off it before any Stone to Mud or Recall
(deep_t1_verdict ``zone_exit_step``, asked by deep_teleport ``stuck_key`` and the Recall's
countdown, 2026-12-05).

The zone (t1_spell_range ``zone``) is the known cells whose danger reaches the HP; every walk keeps
off it (``refresh_zone`` puts it in the walk veto).  A player already standing in it, every
neighbour in it, had no step from any walk: the leave's stairs walk, its frontier tour and the
countdown's walk all answered nothing, ``stuck_key`` read Word of Recall
(``stuck:deep-recall``) and the countdown then waited on the same cell.  n1-c life-231 (zombie
Magic-Eater Lv46, Angband 87-90F, 2026-12-04 22:55 - 2026-12-05 01:32) read 38
``stuck:deep-recall`` in 1.86 hours at 50F+, 19 of them on such a cell (the T1 15-17 cells off,
the danger 734-1632 against HP 725-940).

Recorded: tests/fixtures/n1c-231-zone-exit-1205 (tests/extract_n1c_231_zone_exit_1205_fixture.py),
two of those reads: 90F 00:50:47 (turn 3921733, 111 decided boards) and 88F 01:00:10 (turn
3945183, 67 decided boards), each from its window's start to the read.

DECLARED CONSTRUCTED:
* each case is replayed from a fresh production policy primed with its first board, the overextend
  ceiling of the live rows set, each decision completed with the live key;
* the absorbed-power lists are a later checkpoint's of the same life (the town arrival of 01:13);
* the walk on the last board (``walk``) moves the player by the replay's own keys on that one board
  (the monsters do not move, the turn goes up by one a step);
* the revert: ``zone_exit_step`` answering None (no walk off the zone: the rule before this
  change), patched in deep_t1_verdict.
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

from hengbot import deep_t1_verdict, deep_teleport, t1_spell_range
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy_constants import DIRECTION_KEYS
from tests.support.recorded import EDIT, _policy

DIRECTORY = Path(__file__).with_name("fixtures") / "n1c-231-zone-exit-1205"
CASES = ("90f-0050", "88f-0100")
OFFSETS = {key: offset for offset, key in DIRECTION_KEYS.items()}


def _xz(name):
    return lzma.decompress((DIRECTORY / name).read_bytes()).decode("utf-8")


def _aim(cell, key):
    key = (key or "").lstrip("T")
    if key not in OFFSETS:
        return None
    dy, dx = OFFSETS[key]
    return Position(cell.y + dy, cell.x + dx)


def revert():
    """The rule before this change: no walk off the zone."""
    return (mock.patch.object(deep_t1_verdict, "zone_exit_step", lambda policy, snapshot: None),)


def in_zone(policy, board):
    """Whether the player stands on a cell whose danger reaches the HP."""
    found = t1_spell_range.threats(policy, board)
    return bool(found) and t1_spell_range.danger_at(
        policy, board, board.player.position, found) >= board.player.hp


class DeepZoneExit1205RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = {name: [json.loads(line) for line in _xz(f"boards-{name}.jsonl.xz").splitlines()
                             if line.strip()] for name in CASES}
        cls.live = json.loads(_xz("live-decisions.json.xz"))
        cls.lists = json.loads(_xz("me-device-lists.json.xz"))

    def _fresh(self, name):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        start = parse_snapshot(copy.deepcopy(self.boards[name][0]), self.monrace)
        policy.prime(start)
        policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
        policy._me_device_lists = {kind: (start.turn, tuple(rows)) for kind, (_turn, rows) in self.lists.items()}
        policy._overextend_ceiling = self.live[name]["ceiling"]
        return policy

    def _decide(self, policy, raw):
        board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
        with contextlib.redirect_stdout(io.StringIO()):
            key = policy.choose_key(board)
        return board, key

    def _live(self, name, count):
        _turn, reason, key = self.live[name]["decisions"][count]
        return reason, key

    def replay(self, name, *, revert=()):
        """(policy, [(board, reason, key)]) of every board of the case."""
        decided = []
        with contextlib.ExitStack() as stack:
            for patch in revert:
                stack.enter_context(patch)
            policy = self._fresh(name)
            previous = None
            for count, raw in enumerate(self.boards[name]):
                raw = copy.deepcopy(raw)
                if previous is not None:
                    raw["_completed_operation_sequence"] = count
                    raw["_completed_operation_owner"] = previous
                board, key = self._decide(policy, raw)
                decided.append((board, policy.last_reason, key))
                live_reason, live_key = self._live(name, count)
                previous = live_reason if live_key else None
                if live_key:
                    policy.confirm_key_posted(live_key)
        return policy, decided

    def walk(self, name, *, steps=12):
        """[(cell, reason, in the zone)] of the replay's own walk keys on the last board."""
        policy = self._fresh(name)
        boards = self.boards[name]
        for count, raw in enumerate(boards[:-1]):
            self._decide(policy, copy.deepcopy(raw))
            _reason, key = self._live(name, count)
            if key:
                policy.confirm_key_posted(key)
        last = boards[-1]
        cell = Position(last["player"]["y"], last["player"]["x"])
        walked = []
        for step in range(steps):
            raw = copy.deepcopy(last)
            raw["turn"] = last["turn"] + step
            raw["player"]["y"], raw["player"]["x"] = cell.y, cell.x
            board, key = self._decide(policy, raw)
            walked.append((cell, policy.last_reason, in_zone(policy, board)))
            aim = _aim(cell, key)
            if policy.last_reason != deep_teleport.STUCK_WALK_REASON or aim is None:
                break
            policy.confirm_key_posted(key)
            cell = aim
        return walked

    def test_the_record(self):
        for name in CASES:
            with self.subTest(name):
                reason, key = self._live(name, -1)
                self.assertEqual(reason, deep_teleport.STUCK_RECALL_REASON)
                self.assertTrue(key.startswith("r"), key)

    def test_revert_reads_recall_as_live_inside_the_zone(self):
        for name in CASES:
            with self.subTest(name):
                policy, decided = self.replay(name, revert=revert())
                board, reason, _key = decided[-1]
                self.assertEqual(reason, deep_teleport.STUCK_RECALL_REASON)
                self.assertTrue(in_zone(policy, board))
                self.assertTrue(t1_spell_range.zone(policy, board) >= set(
                    policy._walkable_neighbors(board, board.player.position)))

    def test_the_read_walks_off_the_zone(self):
        for name in CASES:
            with self.subTest(name):
                policy, decided = self.replay(name)
                board, reason, key = decided[-1]
                self.assertEqual(reason, deep_teleport.STUCK_WALK_REASON)
                self.assertIsNotNone(_aim(board.player.position, key), key)
                self.assertNotIn(deep_teleport.STUCK_RECALL_REASON, {row[1] for row in decided})

    def test_the_walk_leaves_the_zone_without_recall(self):
        for name in CASES:
            with self.subTest(name):
                walked = self.walk(name)
                self.assertTrue(walked[0][2], walked)
                self.assertIn(False, [inside for _cell, _reason, inside in walked], walked)
                self.assertNotIn(deep_teleport.STUCK_RECALL_REASON, [reason for _cell, reason, _in in walked])
                cells = [cell for cell, _reason, _in in walked]
                self.assertEqual(len(cells), len(set(cells)), cells)


if __name__ == "__main__":
    unittest.main()
