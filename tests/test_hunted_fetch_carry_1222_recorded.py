"""The hunted-fetch counts of one level are not carried to the next level of its depth (1222).

Owner 2026-12-14 「…アイテムの回収率を高めなければならない。」; 2026-12-15 「80F以降の判断の更新は効果を測定
できるようにして」; 2026-11-15 Q7 「階が変わったら全部消す」.

Measured (hunted-fetch-abandon-1222, the arrival lines of n1-a..e, Angband 80-90F, permanent speed
below +25, 2026-12-19..22): of 314 lines with ``hf``, 146 followed a line of the same depth that
had ended by Recall and began by Recall, and carried its hunted piles (known 368 counted, 203
when the carried ones are taken off); 4 fetches were counted on carried lines with no new pile.
The memories compared a dict's "floor" with the floor key, which is the same for every level of a
depth, and none was in floor_visit_memory ``VISIT_MEMORIES``.

Recorded (tests/fixtures/hunted-carry-d017-20261222.snapshots.jsonl.gz, its provenance file):
n1-d life-017's boards of turn 4346149 (Angband 90F, a Ring of Speed at (61,14)), 4355061 (the
town) and 4357251 (a later Angband 90F level, no Ring of Speed on it), each answered through the
public ``choose_key``.  And tests/fixtures/hunted-erased-e023-20261222.snapshots.jsonl.gz: n1-e
life-023's boards of turn 5521465 (Angband 88F, a Ring of Speed at (25,26) 14 off) and 5521468
(the bot's own *Destruction* flash; the ring gone).

Revert-proof (run): with the hunted_fetch and hunt_items rows taken out of ``VISIT_MEMORIES``,
``test_a_later_level_of_the_depth_starts_with_no_hunted_pile`` fails (the 4357251 report is
``kn`` 1); with hunted_fetch ``_gone``'s flash branch disabled (the pile counted ``vn``),
``test_the_own_cast_is_recorded_as_the_fate`` fails.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import gzip
import json
import tempfile
import unittest
from pathlib import Path

from hengbot import floor_visit_memory, hunt_items, hunted_fetch
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, FIXTURES, _policy, decide

CARRY = FIXTURES / "hunted-carry-d017-20261222.snapshots.jsonl.gz"
ERASED = FIXTURES / "hunted-erased-e023-20261222.snapshots.jsonl.gz"
_MONRACE = None


def monrace():
    global _MONRACE
    if _MONRACE is None:
        _MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
    return _MONRACE


def boards(path):
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream]


class HuntedCarryTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.policy = _policy(Path(self.directory.name), monrace())

    def tearDown(self):
        self.directory.cleanup()

    def answer(self, raw):
        decide(self.policy, raw)
        return parse_snapshot(raw, monrace())

    def test_a_later_level_of_the_depth_starts_with_no_hunted_pile(self):
        first, town, later = boards(CARRY)
        board = self.answer(first)
        self.assertEqual(hunt_items.hunted_piles(self.policy, board), {Position(61, 14)})
        self.assertEqual(hunted_fetch.report(self.policy, board)["kn"], 1)
        self.answer(town)
        board = self.answer(later)
        self.assertEqual(tuple(board.floor_key), tuple(parse_snapshot(first, monrace()).floor_key))
        self.assertEqual(hunt_items.hunted_piles(self.policy, board), frozenset())
        self.assertIsNone(hunted_fetch.report(self.policy, board))

    def test_the_own_cast_is_recorded_as_the_fate(self):
        before, flash = boards(ERASED)
        board = self.answer(before)
        self.assertEqual(hunt_items.hunted_piles(self.policy, board), {Position(25, 26)})
        board = self.answer(flash)
        counts = hunted_fetch.report(self.policy, board)
        self.assertEqual((counts["kn"], counts["fe"], counts["ab"], counts["er"], counts["vn"]),
                         (1, 0, 1, 1, 0))

    def test_the_registry_holds_the_floor_keyed_memories(self):
        rows = {row[0] for row in floor_visit_memory.VISIT_MEMORIES}
        for attribute in ("_hunted_fetch_memory", "_hunt_walk_memory", "_drop_seek_memory",
                          "_drop_hunt_memory", "_kill_drops_memory", "_deep_fall_guard",
                          "_deep_detection_rod"):
            self.assertIn(attribute, rows)


if __name__ == "__main__":
    unittest.main()
